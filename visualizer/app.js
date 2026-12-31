'use strict';
const $ = (id) => document.getElementById(id);
const state = {
  champions: {},
  items: {},
  boards: [[], []],
  options: {},
  selectedChampion: null,
  selectedUnit: null,
  mode: 'build',
  replay: null,
  frame: 0,
  cost: null,
  timer: null,
};
const colors = ['#6d7f94', '#7891a4', '#66b999', '#559be0', '#bd91e7', '#e3bb67', '#e3bb67', '#ed887e'];

function el(tag, className, text) {
  const e = document.createElement(tag);
  if (className) e.className = className;
  if (text !== undefined) e.textContent = text;
  return e;
}
function notice(text, error = false) {
  $('notice').textContent = text;
  $('notice').classList.toggle('error', error);
}
function champion(id) {
  return Object.hasOwn(state.champions, id) ? state.champions[id] : { name: id || 'Unknown', cost: 1 };
}
function stop() {
  clearTimeout(state.timer);
  state.timer = null;
  $('play').textContent = '▶';
  $('play').setAttribute('aria-label', 'Play replay');
}
function toGlobal(team, pos) {
  return team === 0 ? [3 - pos[0], pos[1]] : [4 + pos[0], 6 - pos[1]];
}
function toLocal(row, col) {
  return row < 4 ? { team: 0, position: [3 - row, col] } : { team: 1, position: [row - 4, 6 - col] };
}
function currentUnits() {
  if (state.mode === 'replay') return state.replay.snapshots[state.frame].units;
  return state.boards.flatMap((board, team) =>
    board.map((u, i) => ({
      ...u,
      id: `${team}:${i}`,
      team,
      position: toGlobal(team, u.position),
      alive: true,
    })),
  );
}
function renderRoster() {
  const roster = $('roster');
  roster.replaceChildren();
  const search = $('search').value.toLowerCase();
  const entries = Object.entries(state.champions)
    .filter(
      ([id, c]) =>
        (state.cost === null || c.cost === state.cost) &&
        [c.name, id, ...(c.traits || [])].join(' ').toLowerCase().includes(search),
    )
    .sort((a, b) => a[1].cost - b[1].cost || a[1].name.localeCompare(b[1].name));
  $('count').textContent = `${entries.length} ${entries.length === 1 ? 'unit' : 'units'}`;
  for (const [id, c] of entries) {
    const b = el('button', 'champion' + (id === state.selectedChampion ? ' selected' : ''));
    b.style.setProperty('--rarity', colors[c.cost] || colors[1]);
    b.title = `${c.name} · ${c.cost} gold${c.name === 'Akali' ? ' · ' + id : ''}`;
    b.append(
      glyph(c),
      el(
        'span',
        'name',
        c.name === 'Akali' ? (id.includes('TrueDamage') ? 'Akali TD' : 'Akali K/DA') : c.name,
      ),
    );
    b.onclick = () => {
      stop();
      state.mode = 'build';
      state.selectedChampion = id;
      state.selectedUnit = null;
      render();
      if (matchMedia('(max-width:720px)').matches) $('arena').scrollIntoView({ block: 'center' });
    };
    roster.append(b);
  }
}
function renderBoard() {
  const arena = $('arena');
  arena.replaceChildren();
  const units = currentUnits();
  for (let row = 7; row >= 0; row--) {
    const line = el('div', 'hex-row');
    line.style.transform =
      row % 2 ? 'translateX(calc(var(--cell) / -4 - 1.25px))' : 'translateX(calc(var(--cell) / 4 + 1.25px))';
    for (let col = 0; col < 7; col++) {
      const unit = units.find((u) => u.alive !== false && u.position?.[0] === row && u.position?.[1] === col);
      const b = el('button', 'hex');
      b.setAttribute(
        'aria-label',
        `Team ${row < 4 ? 'blue' : 'red'}, row ${toLocal(row, col).position[0] + 1}, column ${toLocal(row, col).position[1] + 1}${unit ? ', ' + champion(unit.champion).name : ''}`,
      );
      if (unit) {
        const c = champion(unit.champion);
        b.classList.add('occupied', unit.team === 1 ? 'red-unit' : 'blue-unit');
        if (state.selectedUnit === unit.id) b.classList.add('selected');
        b.style.setProperty('--rarity', colors[c.cost] || colors[1]);
        b.title = `${c.name}${unit.hp !== undefined ? ' · ' + Math.round(unit.hp) + ' HP' : ''}`;
        b.append(el('span', 'stars', '★'.repeat(unit.star || 1)), glyph(c), el('span', 'unit-name', c.name));
        if (state.mode === 'replay' && Number.isFinite(unit.hp)) {
          const track = el('div', 'hp-track'),
            fill = el('div', 'hp-fill');
          fill.style.width = `${Math.max(0, Math.min(100, (100 * unit.hp) / (unit.max_hp || 1)))}%`;
          track.append(fill);
          const mt = el('div', 'mana-track'),
            mf = el('div', 'mana-fill');
          mf.style.width = `${Math.min(100, (100 * (unit.mana || 0)) / (unit.stats?.max_mana || 100))}%`;
          mt.append(mf);
          b.append(track, mt);
        }
      } else {
        b.title = 'Empty hex';
        b.append(el('span', '', '+'));
      }
      b.onclick = () => boardClick(row, col, unit);
      line.append(b);
    }
    arena.append(line);
  }
  for (const [team, id] of [
    [0, 'blue-count'],
    [1, 'red-count'],
  ]) {
    $(id).textContent = `${units.filter((u) => u.team === team && u.alive !== false).length} units`;
  }
  $('placement-hint').textContent =
    state.mode === 'replay'
      ? ''
      : state.selectedChampion
        ? `Place ${champion(state.selectedChampion).name} on an empty hex.`
        : state.selectedUnit
          ? 'Choose an empty hex on this side to move.'
          : 'Choose a champion to place.';
}
function boardClick(row, col, unit) {
  if (unit) {
    state.selectedChampion = null;
    state.selectedUnit = unit.id;
    render();
    return;
  }
  if (state.mode === 'replay') return;
  if (!state.selectedChampion) {
    const spec = selectedSpec(),
      { team, position } = toLocal(row, col);
    if (spec && String(team) === state.selectedUnit.split(':')[0]) {
      spec.position = position;
      changed();
    }
    return;
  }
  const { team, position } = toLocal(row, col);
  state.boards[team].push({ champion: state.selectedChampion, star: 1, position, items: [] });
  state.selectedUnit = `${team}:${state.boards[team].length - 1}`;
  state.selectedChampion = null;
  changed();
}
function changed() {
  state.replay = null;
  notice('');
  render();
}
function selectedSpec() {
  if (!state.selectedUnit) return null;
  const [team, i] = state.selectedUnit.split(':').map(Number);
  return state.boards[team]?.[i];
}
function renderInspector() {
  const panel = $('inspector');
  panel.replaceChildren();
  const u = currentUnits().find((u) => u.id === state.selectedUnit);
  if (!u) {
    $('team-tag').textContent = '';
    const e = el('div', 'empty');
    e.append(
      el(
        'p',
        '',
        state.selectedChampion ? champion(state.selectedChampion).name : 'Select a unit on the board.',
      ),
    );
    panel.append(e);
    return;
  }
  const c = champion(u.champion);
  $('team-tag').textContent = u.team === 0 ? 'BLUE' : 'RED';
  panel.append(
    el(
      'div',
      'eyebrow',
      `${c.cost} GOLD · ${
        c.role_source
          ?.replace('DA_Role_', '')
          .split('_')[0]
          .replace(/([a-z])([A-Z])/g, '$1 $2') || 'UNIT'
      }`,
    ),
    el('div', 'unit-card-title', c.name),
  );
  if (state.mode === 'build') {
    const spec = selectedSpec(),
      stars = el('div', 'star-picker');
    for (let n = 1; n <= 3; n++) {
      const b = el('button', spec.star === n ? 'active' : '', '★'.repeat(n));
      b.setAttribute('aria-label', `${n} star`);
      b.onclick = () => {
        spec.star = n;
        changed();
      };
      stars.append(b);
    }
    panel.append(stars, el('label', 'field-label', 'Equipped items'));
    for (let i = 0; i < 3; i++) {
      const select = el('select', 'item-select');
      select.setAttribute('aria-label', `Item slot ${i + 1}`);
      select.append(new Option('Empty item slot', ''));
      for (const [id, item] of Object.entries(state.items)
        .filter(([, x]) => !['consumable', 'misc'].includes(x.category_source))
        .sort((a, b) => a[1].name.localeCompare(b[1].name)))
        select.append(new Option(item.name, id));
      select.value = spec.items[i] || '';
      select.onchange = () => {
        const values = [...panel.querySelectorAll('.item-select')].map((x) => x.value);
        spec.items = values.filter(Boolean);
        changed();
      };
      panel.append(select);
    }
    const rm = el('button', 'remove', 'Remove unit');
    rm.onclick = () => {
      const [team, i] = state.selectedUnit.split(':').map(Number);
      // Scheduled equipment follows the original unit when array indices shift.
      if (state.options.item_events) {
        state.options.item_events = state.options.item_events
          .filter((event) => event.unit !== state.selectedUnit)
          .map((event) => {
            const [side, index] = event.unit.split(':').map(Number);
            return side === team && index > i ? { ...event, unit: `${side}:${index - 1}` } : event;
          });
      }
      state.boards[team].splice(i, 1);
      state.selectedUnit = null;
      changed();
    };
    panel.append(rm);
  } else {
    const stats = el('div', 'stats');
    for (const [label, value] of [
      ['Health', Number.isFinite(u.hp) ? `${Math.round(u.hp)} / ${Math.round(u.max_hp || 0)}` : 'Unknown'],
      ['Mana', Number.isFinite(u.mana) ? Math.round(u.mana) : 'Unknown'],
      ['Shield', Math.round(u.shield || 0)],
      ['Damage dealt', Math.round(u.damage_dealt || 0)],
      ['Attacks', u.attacks || 0],
      ['Casts', u.casts || 0],
    ]) {
      const e = el('div', 'stat');
      e.append(el('span', '', label), el('b', '', String(value)));
      stats.append(e);
    }
    panel.append(stats, el('label', 'field-label', 'Equipped items'));
    for (const id of u.items || []) panel.append(el('p', 'muted', state.items[id]?.name || id));
    if (u.alive === false) panel.append(el('p', '', 'Defeated'));
  }
}
function renderEvents() {
  const box = $('events');
  box.replaceChildren();
  if (state.mode !== 'replay') {
    box.append(el('p', 'muted', 'Run a combat to inspect its timeline.'));
    $('event-count').textContent = '';
    return;
  }
  const t = state.replay.snapshots[state.frame].t;
  const events = (state.replay.events || []).filter((e) => e.t <= t + 1e-6);
  $('event-count').textContent = String(events.length);
  const names = state.names;
  for (const e of events.slice(-35).reverse()) {
    const row = el('div', 'event');
    const source = names.get(e.source) || '',
      target = names.get(e.target) || '';
    row.append(
      el('span', 'muted', `${Number(e.t).toFixed(1)}s`),
      el(
        'b',
        '',
        `${source} ${e.kind}${target ? ' → ' + target : ''}${e.amount !== undefined ? ' · ' + Math.round(e.amount) : ''}`,
      ),
    );
    box.append(row);
  }
}
function render() {
  $('build').classList.toggle('active', state.mode === 'build');
  $('replay').classList.toggle('active', state.mode === 'replay');
  $('replay').disabled = !state.replay;
  $('playback').hidden = state.mode !== 'replay';
  $('clear').hidden = state.mode !== 'build';
  $('log').hidden = state.mode !== 'replay';
  $('placement-hint').hidden = state.mode === 'replay';
  document.querySelector('.runbar').hidden = state.mode === 'replay';
  renderBoard();
  renderInspector();
  renderEvents();
  if (state.mode === 'build') renderRoster();
  if (state.mode === 'replay') {
    const snap = state.replay.snapshots[state.frame];
    $('timeline').max = state.replay.snapshots.length - 1;
    $('timeline').value = state.frame;
    $('clock').textContent = `${Number(snap.t).toFixed(2)}s`;
    $('duration').textContent =
      `${Number(state.replay.duration || state.replay.snapshots.at(-1).t).toFixed(2)}s`;
    const winner = state.replay.winner;
    $('summary').textContent =
      state.frame < state.replay.snapshots.length - 1
        ? 'Combat'
        : state.replay.truncated
          ? 'Truncated'
          : winner === 0
          ? 'Blue team wins'
          : winner === 1
            ? 'Red team wins'
            : 'Draw / unresolved';
  } else $('summary').textContent = `${state.boards[0].length} blue vs ${state.boards[1].length} red`;
}
function frame(n) {
  stop();
  state.frame = Math.max(0, Math.min(state.replay.snapshots.length - 1, n));
  render();
}
function play() {
  if (state.timer) {
    stop();
    return;
  }
  if (state.frame === state.replay.snapshots.length - 1) {
    state.frame = 0;
    render();
  }
  $('play').textContent = 'Ⅱ';
  $('play').setAttribute('aria-label', 'Pause replay');
  function advance() {
    if (state.frame >= state.replay.snapshots.length - 1) {
      stop();
      return;
    }
    const a = state.replay.snapshots[state.frame].t,
      b = state.replay.snapshots[state.frame + 1].t;
    state.timer = setTimeout(
      () => {
        state.frame++;
        render();
        advance();
      },
      Math.max(20, ((b - a) * 1000) / Number($('speed').value)),
    );
  }
  advance();
}
function validateBoards(boards) {
  if (!Array.isArray(boards) || boards.length !== 2) throw Error('JSON needs two boards.');
  return boards.map((board) => {
    if (!Array.isArray(board) || board.length > 28)
      throw Error('Each board must be a list of up to 28 units.');
    const taken = new Set();
    return board.map((u) => {
      if (!u || !Object.hasOwn(state.champions, u.champion))
        throw Error(`Unknown champion: ${u?.champion}. Use catalog IDs.`);
      if (![1, 2, 3].includes(u.star ?? 1)) throw Error('Stars must be 1, 2, or 3.');
      const p = u.position;
      if (
        !Array.isArray(p) ||
        p.length !== 2 ||
        !p.every(Number.isInteger) ||
        p[0] < 0 ||
        p[0] > 3 ||
        p[1] < 0 ||
        p[1] > 6
      )
        throw Error('Board positions must be [row 0–3, column 0–6].');
      if (taken.has(p.join())) throw Error('Duplicate board position.');
      taken.add(p.join());
      if (
        !Array.isArray(u.items || []) ||
        (u.items || []).length > 3 ||
        (u.items || []).some((i) => !Object.hasOwn(state.items, i))
      )
        throw Error('A unit must have at most three known items.');
      return {
        champion: u.champion,
        star: u.star ?? 1,
        position: [...p],
        items: [...(u.items || [])],
        ...(u.state ? { state: u.state } : {}),
      };
    });
  });
}
function loadReplay(data) {
  if (!Array.isArray(data.snapshots) || !data.snapshots.length || data.snapshots.length > 50000)
    throw Error('Replay needs a non-empty snapshots list.');
  if (data.events && (!Array.isArray(data.events) || data.events.some((e) => !Number.isFinite(e?.t))))
    throw Error('Invalid event timeline.');
  let previous = -1;
  for (const s of data.snapshots) {
    if (!Number.isFinite(s.t) || s.t < previous || !Array.isArray(s.units))
      throw Error('Replay snapshots need increasing numeric times and unit lists.');
    previous = s.t;
    for (const u of s.units) {
      if (
        !u ||
        ![1, 2, 3, 4].includes(u.star ?? 1) ||
        (u.items && !Array.isArray(u.items)) ||
        (u.position !== null && !Array.isArray(u.position)) ||
        (u.position !== null &&
          (u.position.length !== 2 ||
            !u.position.every(Number.isInteger) ||
            u.position[0] < 0 ||
            u.position[0] > 7 ||
            u.position[1] < 0 ||
            u.position[1] > 6)) ||
        ![0, 1].includes(u.team)
      )
        throw Error('Replay unit needs a team and global board position.');
    }
  }
  stop();
  state.names = new Map(data.snapshots.flatMap((s) => s.units).map((u) => [u.id, champion(u.champion).name]));
  state.replay = data;
  state.frame = 0;
  state.mode = 'replay';
  state.selectedUnit = data.snapshots[0].units[0]?.id;
  render();
}
function matchup() {
  return {
    ...state.options,
    boards: validateBoards(state.boards),
    seed: Number($('seed').value),
    stage: Number($('stage').value),
  };
}
$('run').onclick = async () => {
  stop();
  try {
    const input = matchup();
    if (input.boards.some((b) => !b.length)) throw Error('Place at least one unit on each team.');
    $('simulator').inert = true;
    $('run').disabled = true;
    $('run').textContent = 'Simulating…';
    notice('Running the local simulator…');
    const response = await fetch('/api/simulate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(input),
    });
    const data = await response.json();
    if (!response.ok) throw Error(data.error);
    loadReplay(data);
    notice('');
    if (!$('simulator').hidden) play();
  } catch (e) {
    notice(e.message, true);
  } finally {
    $('simulator').inert = false;
    $('run').disabled = false;
    $('run').replaceChildren(document.createTextNode('Run combat →'));
  }
};
$('build').onclick = () => {
  stop();
  state.mode = 'build';
  state.selectedUnit = null;
  notice('');
  render();
};
$('replay').onclick = () => {
  stop();
  state.mode = 'replay';
  state.selectedUnit = state.replay.snapshots[state.frame].units[0]?.id;
  render();
};
$('clear').onclick = () => {
  state.boards = [[], []];
  state.options = {};
  state.selectedUnit = null;
  state.selectedChampion = null;
  changed();
};
$('search').oninput = renderRoster;
$('timeline').oninput = () => frame(Number($('timeline').value));
$('previous').onclick = () => frame(state.frame - 1);
$('next').onclick = () => frame(state.frame + 1);
$('first').onclick = () => frame(0);
$('last').onclick = () => frame(state.replay.snapshots.length - 1);
$('play').onclick = play;
document.addEventListener('keydown', (e) => {
  if (
    $('simulator').hidden ||
    state.mode !== 'replay' ||
    ['INPUT', 'SELECT', 'TEXTAREA', 'BUTTON'].includes(e.target.tagName)
  )
    return;
  if (e.key === 'ArrowRight') {
    e.preventDefault();
    frame(state.frame + 1);
  }
  if (e.key === 'ArrowLeft') {
    e.preventDefault();
    frame(state.frame - 1);
  }
  if (e.code === 'Space') {
    e.preventDefault();
    play();
  }
});
$('import').onclick = () => $('file').click();
$('file').onchange = async () => {
  try {
    const file = $('file').files[0];
    if (!file) return;
    if (file.size > 25e6) throw Error('Choose a JSON file below 25 MB.');
    const data = JSON.parse(await file.text());
    if (data.observations && !data.snapshots) data.snapshots = data.observations;
    for (const s of data.snapshots || [])
      for (const u of s.units || []) if (u.team === undefined) u.team = Number(String(u.id).split(':')[0]);
    if (data.snapshots) {
      loadReplay(data);
      notice('Imported combat replay.');
    } else if (data.boards) {
      const boards = validateBoards(data.boards);
      const settings = { ...data.config, ...data };
      const { stage = 2, seed = 0, item_events } = settings;
      if (!Number.isInteger(stage) || stage < 1 || stage > 10) throw Error('Stage must be 1–10.');
      if (!Number.isInteger(seed) || seed < -(2 ** 31) || seed >= 2 ** 31)
        throw Error('Seed must be a 32-bit integer.');
      if (item_events != null && (!Array.isArray(item_events) ||
          item_events.some((e) => typeof e?.unit !== 'string')))
        throw Error('Expected a list of timed equipment changes with unit IDs.');
      stop();
      state.boards = boards;
      const { augments, domain_randomization, dt, max_time, traits } = settings;
      state.options = { augments, domain_randomization, dt, max_time, traits, item_events };
      state.replay = null;
      state.selectedChampion = null;
      $('stage').value = stage;
      $('seed').value = seed;
      state.mode = 'build';
      state.selectedUnit = null;
      render();
      notice('Imported starting boards.');
    } else throw Error('Choose a combat replay or two starting boards.');
  } catch (e) {
    notice(e.message, true);
  } finally {
    $('file').value = '';
  }
};
$('export').onclick = () => {
  const data = state.mode === 'replay' ? state.replay : matchup();
  const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }));
  const a = el('a');
  a.href = url;
  a.download = state.mode === 'replay' ? 'combat-replay.data.json' : 'boards.data.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
(async () => {
  try {
    const response = await fetch('/api/catalog');
    const data = await response.json();
    if (!response.ok) throw Error(data.error);
    state.champions = data.champions;
    state.items = data.items;
    state.portraits = data.portraits;
    const costs = [
      null,
      ...new Set(
        Object.values(state.champions)
          .map((c) => c.cost)
          .sort((a, b) => a - b),
      ),
    ];
    for (const cost of costs) {
      const b = el('button', cost === null ? 'active' : '', cost === null ? 'All' : String(cost));
      b.onclick = () => {
        state.cost = cost;
        for (const x of $('costs').children) x.classList.remove('active');
        b.classList.add('active');
        renderRoster();
      };
      $('costs').append(b);
    }
    const id = (name) => Object.keys(state.champions).find((k) => state.champions[k].name === name);
    const unit = (name, row, col) => ({ champion: id(name), star: 1, position: [row, col], items: [] });
    state.boards = [
      [unit('Sett', 0, 3), unit('Taric', 0, 2), unit('Ezreal', 3, 4), unit('Ashe', 2, 1)],
      [unit('Braum', 0, 3), unit('Olaf', 0, 2), unit('Lux', 3, 4), unit('Jhin', 2, 1)],
    ];
    state.selectedUnit = '0:0';
    render();
    notice('');
  } catch (e) {
    notice(e.message, true);
  }
})();

function glyph(c) {
  const icon = el('span', 'glyph');
  icon.setAttribute('aria-hidden', 'true');
  const url = state.portraits?.[c.id];
  if (url) {
    const img = new Image();
    img.alt = '';
    img.onerror = () => { icon.innerHTML = portrait(c.id); };
    img.src = url;
    icon.append(img);
  } else {
    icon.innerHTML = portrait(c.id || c.name);
  }
  return icon;
}

function drawCover() {
  const pieces = {
    11: 'DA_Jhin19', 15: 'DA_Lux19', 23: 'DA_Braum19', 25: 'DA_Olaf19',
    31: 'DA_Sett19', 34: 'DA_Taric19', 42: 'DA_Ezreal19', 45: 'DA_Ashe19',
  };
  const teal = '#a7bfbd', coral = '#d1b398';
  let art = '<svg viewBox="0 0 640 490" xmlns="http://www.w3.org/2000/svg">';
  function hex(x, y) {
    return Array.from({ length: 6 }, (_, i) => {
      const a = (i * Math.PI) / 3 + Math.PI / 6;
      return [x + 42 * Math.cos(a), y + 28 * Math.sin(a)].join(',');
    }).join(' ');
  }
  for (let row = 0; row < 8; row++) {
    for (let col = 0; col < 7; col++) {
      const x = 66 + col * 78 + (row % 2) * 39,
        y = 94 + row * 45,
        id = pieces[row * 7 + col];
      const shade = row < 4 ? coral : teal;
      art += '<polygon points="' + hex(x, y + 8) + '" fill="#0f1724" stroke="#273446"/>';
      art +=
        '<polygon points="' +
        hex(x, y) +
        '" stroke="' +
        shade +
        '" stroke-opacity="' +
        (id ? 0.9 : 0.22) +
        '" fill="' +
        (row < 4 ? '#281f29' : '#132932') +
        '"/>';
      if (!id) continue;
      art += '<g transform="translate(' + x + ',' + y + ')" color="' + shade + '">';
      art += '<ellipse cy="-4" rx="29" ry="15" fill="#161b21" stroke="currentColor" stroke-width="2"/>';
      art += '<ellipse cy="-10" rx="29" ry="14" fill="currentColor"/>';
      art += '<path d="M-27 -10v-32h54v32Q0 5-27-10Z" fill="#232931"/>';
      art += '<circle cy="-41" r="30" fill="#151a21" stroke="currentColor" stroke-width="2"/>';
      art += '<g transform="translate(-26,-67)" style="filter:saturate(.55)">' +
        portrait(id).replace('<svg ', '<svg width="52" height="52" style="clip-path:circle(50%)" ') + '</g></g>';
    }
  }
  $('illustration').innerHTML = art + '</svg>';
}

async function route() {
  const page = ['simulator', 'research'].includes(location.hash.slice(1)) ? location.hash.slice(1) : 'home';
  if (page !== 'simulator') stop();
  for (const main of document.querySelectorAll('main')) main.hidden = main.id !== page;
  for (const a of document.querySelectorAll('nav a')) {
    if (a.hash === '#' + page) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
  }
  document.title =
    page === 'home' ? 'Gymfight Tactics' : page[0].toUpperCase() + page.slice(1) + ' · Gymfight Tactics';
  window.scrollTo(0, 0);
  if (page === 'research' && !$('paper').dataset.ready) {
    try {
      const res = await fetch('/research.html');
      if (!res.ok) throw Error('Research unavailable.');
      $('paper').innerHTML = await res.text();
      $('paper').dataset.ready = 'true';
    } catch (err) {
      $('paper').textContent = err.message;
    }
  }
}
for (const input of [$('seed'), $('stage')]) input.onchange = changed;
window.addEventListener('hashchange', route);
drawCover();
route();
