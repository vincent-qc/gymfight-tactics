"""Sequential worker execution with wall-time and process-group RSS limits."""
import os
import math
from pathlib import Path
import signal
import subprocess
import time


def execute(command, cwd, log, timeout=60, memory_mb=512):
    log = Path(log)
    log.parent.mkdir(parents=True, exist_ok=True)
    if not math.isfinite(timeout) or not math.isfinite(memory_mb) or timeout <= 0 or memory_mb < 32:
        raise ValueError('Use positive timeout and at least 32 MB worker budget')
    started = time.monotonic()
    peak = 0
    failure = None
    monitor_error = None
    with log.open('wb') as stream:
        child = subprocess.Popen(command, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT,
            env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONHASHSEED': '0'}, start_new_session=True)
        try:
            while child.poll() is None:
                if time.monotonic() - started > timeout:
                    failure = 'wall_time_limit'
                    break
                usage = subprocess.run(['ps', '-axo', 'pgid=,rss='], capture_output=True, text=True, timeout=5, check=True)
                rss = sum(int(parts[1]) for line in usage.stdout.splitlines()
                          if len(parts := line.split()) == 2 and parts[0] == str(child.pid)) / 1024
                peak = max(peak, rss)
                if rss > memory_mb:
                    failure = 'memory_limit'
                    break
                if log.stat().st_size > 2 * 1024 * 1024:
                    failure = 'log_size_limit'
                    break
                time.sleep(.15)
        except (OSError, subprocess.SubprocessError) as error:
            failure = 'monitoring_failed'
            monitor_error = str(error)
        except BaseException:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()
            raise
        finally:
            # Also remove descendants left by a crashed or timed-out worker.
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait()
    return {'ok': failure is None and child.returncode == 0, 'returncode': child.returncode,
            'failure': failure, 'monitor_error': monitor_error, 'peak_group_rss_mb': round(peak, 2),
            'seconds': round(time.monotonic() - started, 3), 'log': str(log)}
