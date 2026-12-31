"""stranger: a fresh clone runs the tests and one match from the README alone.

Run: python3.9 checks/stranger.py

The README's first ```sh block is the no-install path. Every line in it is run in a
fresh clone with plain Python and no packages. If the kit is not in the repo the
clone is pointed at this folder's kit through KIT_DIR, as the README must tell a
stranger to do with their own download.
"""
import os
import re
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import ROOT, fail, ok, kit_dir

PART = "stranger"
start = time.time()

with tempfile.TemporaryDirectory() as tmp:
    clone = os.path.join(tmp, "clone")
    p = subprocess.run(["git", "clone", "-q", ROOT, clone], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       universal_newlines=True)
    if p.returncode != 0:
        fail(PART, "a clean git clone", p.stdout)
    readme = os.path.join(clone, "README.md")
    text = open(readme).read() if os.path.isfile(readme) else ""
    block = re.search(r"```sh\n(.*?)```", text, re.S)
    cmds = [l.strip() for l in (block.group(1) if block else "").splitlines() if l.strip() and not l.strip().startswith("#")]
    if not cmds:
        fail(PART, "a ```sh block in README.md with the exact commands to run the tests and one match",
             "README with no sh block (%d words)" % len(text.split()))

    env = dict(os.environ)
    if not os.path.isdir(os.path.join(clone, "kit")):
        env["KIT_DIR"] = kit_dir()
    env.pop("PYTHONPATH", None)
    output = ""
    for cmd in cmds:
        left = 80 - (time.time() - start)
        try:
            p = subprocess.run(cmd, shell=True, cwd=clone, env=env, timeout=max(left, 1),
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
        except subprocess.TimeoutExpired:
            fail(PART, "the README commands to finish inside 80 seconds", "still running: %s" % cmd)
        output += p.stdout
        if p.returncode != 0:
            fail(PART, "`%s` to exit 0 in a fresh clone" % cmd, "exit %s: %s" % (p.returncode, p.stdout[-250:]))

    ran = re.search(r"Ran (\d+) tests? in", output)
    if not ran or int(ran.group(1)) < 1 or "FAILED" in output:
        fail(PART, "the README commands to run the unit tests and pass", "no passing 'Ran N tests' line in the output")
    final = re.search(r"final value[^\n]*\$\s?[\d,]+(\.\d+)?", output, re.I)
    if not final:
        fail(PART, "the README commands to play one match and print a line with 'final value' and a dollar amount",
             output[-250:])
    p = subprocess.run([sys.executable, "-c", "import bot; assert callable(bot.trade)"], cwd=clone, env=env,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    if p.returncode != 0:
        fail(PART, "bot.py at the top of the clone with trade(state)", p.stdout[-200:])

    ok(PART, "fresh clone ran %d README commands in %.0fs, %s tests passed, printed: %s" % (
        len(cmds), time.time() - start, ran.group(1), final.group(0)))
