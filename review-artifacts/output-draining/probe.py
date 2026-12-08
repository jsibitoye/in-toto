"""Bounded subprocess-output regression probe for in-toto PR 961."""

import contextlib
import hashlib
import io
import json
import pathlib
import subprocess
import sys
from unittest.mock import patch

checkout = pathlib.Path(sys.argv[1]).resolve()
sys.path.insert(0, str(checkout))
import in_toto.runlib as runlib

assert pathlib.Path(runlib.__file__).resolve() == checkout / 'in_toto/runlib.py'
real_popen = subprocess.Popen


def completed_child(*args, **kwargs):
    """Force the final-drain path using a real child and finite temp-file output."""
    child = real_popen(*args, **kwargs)
    try:
        child.wait(timeout=10)
    except BaseException:
        child.kill()
        child.wait()
        raise
    return child


chunk = io.DEFAULT_BUFFER_SIZE
cases = [
    ('empty', '', '', 0),
    ('short', 'hello', 'warning', 0),
    ('exact_chunk', 'o' * chunk, 'e' * chunk, 0),
    ('stdout_over_boundary', 'o' * (chunk + 1), '', 0),
    ('stderr_over_boundary', '', 'e' * (chunk + 1), 0),
    ('both_multiple_chunks', 'o' * (3 * chunk + 17), 'e' * (2 * chunk + 9), 0),
    ('unicode_multiple_chunks', '\u20ac' * (3 * chunk + 17), '\u03bb' * (2 * chunk + 9), 0),
    ('nonzero_exit', 'o' * (3 * chunk + 17), 'e' * (2 * chunk + 9), 7),
]
results = []
for name, stdout, stderr, exit_code in cases:
    # Keep the command ASCII and short; the child writes the actual Unicode.
    code = ('import sys;'
            f'sys.stdout.write({ascii(stdout[:1])}*{len(stdout)});'
            f'sys.stderr.write({ascii(stderr[:1])}*{len(stderr)});'
            f'sys.exit({exit_code})')
    # The short control uses different characters and must preserve its text.
    if name == 'short':
        code = "import sys;sys.stdout.write('hello');sys.stderr.write('warning')"
    cmd = [sys.executable, '-c', code]
    displayed_out, displayed_err = io.StringIO(), io.StringIO()
    with patch.object(runlib.subprocess, 'Popen', completed_child), \
            contextlib.redirect_stdout(displayed_out), contextlib.redirect_stderr(displayed_err):
        actual_code, actual_out, actual_err = runlib._subprocess_run_duplicate_streams(cmd, 5)
    checks = dict(returncode=actual_code == exit_code, stdout=actual_out == stdout,
                  stderr=actual_err == stderr, displayed_stdout=displayed_out.getvalue() == stdout,
                  displayed_stderr=displayed_err.getvalue() == stderr)
    results.append(dict(case=name, passed=all(checks.values()), checks=checks,
                        expected_stdout_chars=len(stdout), actual_stdout_chars=len(actual_out),
                        expected_stderr_chars=len(stderr), actual_stderr_chars=len(actual_err)))

# Separately exercise the original live-child timeout path without the wrapper.
with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
    try:
        runlib._subprocess_run_duplicate_streams([sys.executable, '-c', 'import time;time.sleep(1)'], 0.05)
    except subprocess.TimeoutExpired:
        timeout_ok = True
    else:
        timeout_ok = False
results.append(dict(case='live_child_timeout', passed=timeout_ok))
print(json.dumps(dict(checkout=str(checkout),python=sys.version,utf8Mode=sys.flags.utf8_mode,
                     sourceSha256=hashlib.sha256((checkout/'in_toto/runlib.py').read_bytes()).hexdigest(),
                     chunkChars=chunk,results=results),indent=2))
