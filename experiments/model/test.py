"""Extract timestamped TFT observations from a local video using MLX."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parent
MODEL = 'mlx-community/Qwen3.5-4B-MLX-4bit'
# null means unreadable, [] means visibly empty. No hidden-state guesses.
TEMPLATE = {
    'stage': None, 'phase': None, 'timer': None, 'viewed_player': None,
    'player': {'hp': None, 'gold': None, 'level': None, 'xp': None,
               'streak': None, 'augments': None},
    'units': [{'champion': None, 'stars': None, 'zone': 'board|bench',
               'position': [None, None], 'items': None, 'modifiers': None}],
    'inventory': None, 'shop': [None]*5, 'shop_locked': None,
    'choices': None, 'opponents': None, 'set_state': None,
    'uncertain_fields': []}
PROMPT = '''Extract only visible Teamfight Tactics state from this screenshot.
Return exactly one JSON object matching this template: TEMPLATE
Use null for unreadable or hidden values. Use [] only for visibly empty lists.
Never infer champions or items from a likely composition. Retain duplicates.
Board position is [row,column], row 0 is the player's front row nearest the
opponent, row 3 nearest their bench; columns 0..6 run screen-left to right.
Bench position is [0,slot], slots 0..8 screen-left to right. Include every
visible owned unit, stars and equipped items. Items are names, or null when
an icon is visible but unreadable. Shop preserves all five slots in order.
Opponent entries contain only visible facts. set_state holds visible quests,
unlocks, counters or other mechanics. uncertain_fields lists unreadable paths.
Read regions separately: top center is stage and timer; bottom HUD is level,
XP, gold and streak. Right-hand names are opponents, NEVER augments. Gold is
next to the coin above the shop, NOT the right-hand HP value. Shop cards in
the bottom strip are NOT owned units. Traits are NOT items. Bench is the row
immediately above the HUD. Do not fill empty hexes or repeat a guessed unit.
Emit at most 9 bench units and only the actually visible board units. Do not
list monsters, Little Legends or shop cards as owned units. If champion
identity is uncertain, emit null instead of copying a shop name. Stage uses
format 1-3. Phase is planning or combat. Timer, hp, gold, level, streak and
stars are integers. XP uses format current/required. Keep output below 1500
tokens. No prose, markdown or inferred actions.'''.replace('TEMPLATE', json.dumps(TEMPLATE))


def extract(video, start, end, count, dest):
    import cv2
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise ValueError(f'Cannot open video: {video}')
    duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / cap.get(cv2.CAP_PROP_FPS)
    end = min(end if end is not None else duration - .1, duration - .1)
    if not 0 <= start <= end or count < 2:
        raise ValueError('Need 0 <= start <= end and at least two frames')
    dest.mkdir(parents=True, exist_ok=True)
    frames = []
    try:
        for i in range(count):
            t = start + (end-start)*i/(count-1)
            cap.set(cv2.CAP_PROP_POS_MSEC, t*1000)
            ok, frame = cap.read()
            if not ok:
                raise ValueError(f'Cannot decode timestamp {t}')
            path = dest / f'{i:03d}.png'
            if not cv2.imwrite(str(path), frame):
                raise ValueError(f'Cannot save {path}')
            frames.append((round(t,3),path))
    finally:
        cap.release()
    return frames


def parse_json(text):
    text = text.strip()
    if text.startswith('```'):
        text = text.split('\n',1)[1].rsplit('```',1)[0]
    value = json.loads(text)
    if not isinstance(value, dict):
        raise ValueError('Expected a JSON object')
    missing = set(TEMPLATE) - set(value)
    if missing:
        raise ValueError(f'Missing fields: {sorted(missing)}')
    return value


def memory_guard(minimum=55):
    """Use macOS pressure estimate. Refuse startup below 55% headroom."""
    import re
    report = subprocess.check_output(['/usr/bin/memory_pressure','-Q'], text=True)
    match = re.search(r'memory free percentage: (\d+)%', report)
    if not match or int(match.group(1)) < minimum:
        raise RuntimeError('Insufficient system memory headroom. Inference stopped.')


def monitor_memory():
    # Stop only this process if other apps consume the reserved headroom.
    import threading
    def watch():
        while True:
            time.sleep(5)
            try:
                memory_guard(30)
                rss = int(subprocess.check_output(
                    ['/bin/ps','-o','rss=','-p',str(os.getpid())], text=True)) * 1024
                if rss > 6 * 1024**3:
                    raise RuntimeError('Process resident memory exceeded 6 GiB')
            except Exception:
                print('Memory pressure threshold reached. Stopping model process.', flush=True)
                os._exit(75)
    threading.Thread(target=watch, daemon=True).start()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--video', type=Path, required=True)
    p.add_argument('--start', type=float, default=0)
    p.add_argument('--end', type=float)
    p.add_argument('--frames', type=int, default=2)
    p.add_argument('--output', type=Path, default=ROOT/'test.json')
    p.add_argument('--model', default=str(ROOT/'weights'))
    p.add_argument('--max-tokens', type=int, default=2500)
    p.add_argument('--extract-only', action='store_true')
    p.add_argument('--offline', action='store_true')
    args = p.parse_args()
    if args.offline:
        os.environ['HF_HUB_OFFLINE'] = '1'
    frames = extract(args.video, args.start, args.end, args.frames,
                     args.output.parent/'frames')
    if args.extract_only:
        print(json.dumps([(t,str(f)) for t,f in frames]))
        return
    import mlx.core as mx
    from mlx_vlm import load, generate
    from mlx_vlm.prompt_utils import apply_chat_template
    memory_guard()
    monitor_memory()
    mx.set_memory_limit(6 * 1024**3)
    mx.set_cache_limit(128 * 1024**2)
    begin = time.perf_counter()
    model, processor = load(args.model)
    load_seconds = time.perf_counter()-begin
    observations = []
    for timestamp, path in frames:
        memory_guard(30)
        prompt = apply_chat_template(processor, model.config, PROMPT, num_images=1,
                                     enable_thinking=False)
        begin = time.perf_counter()
        result = generate(model, processor, prompt, image=[str(path)],
                          max_tokens=args.max_tokens, temperature=0, verbose=False,
                          resize_shape=(1280, 1280))
        raw = result.text if hasattr(result,'text') else str(result)
        path.with_suffix('.raw.txt').write_text(raw)
        try:
            state, error = parse_json(raw), None
        except (ValueError, TypeError) as e:
            state, error = None, str(e)
        observations.append({'timestamp':timestamp, 'frame':str(path), 'state':state,
                             'parse_error':error, 'seconds':time.perf_counter()-begin})
        print(f'{timestamp}s: {"ok" if error is None else error}', flush=True)
        mx.clear_cache()
    output = {'schema_version':1, 'set':19, 'patch':None,
              'video':str(args.video.resolve()),
              'video_sha256':hashlib.sha256(args.video.read_bytes()).hexdigest(),
              'model':args.model, 'prompt':PROMPT, 'load_seconds':load_seconds,
              'peak_memory_gb':mx.get_peak_memory()/1e9, 'observations':observations}
    args.output.write_text(json.dumps(output,indent=2))
    if any(o['parse_error'] for o in observations):
        raise SystemExit('Output saved, but one or more predictions failed JSON validation')

if __name__ == '__main__':
    main()
