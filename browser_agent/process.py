"""
process.py - lets the app start, follow and stop one agent run. Used by the 🧑‍💻 Browser Agent tab.

The agent runs as a separate program (run_browser_agent.py --json), so the app stays responsive and "Stop" can end the
agent and its browser without touching the app. The program writes one JSON line per turn to a file, which the tab reads.
Only one run at a time: all windows of the app share it.
"""
import json
import random
import subprocess
import sys
import threading

import config

_run = None      # the program of the latest run, or None before the first one
_lock = threading.Lock()   # each app window runs in its own thread, so starting and stopping take turns


def running():
    return _run is not None and _run.poll() is None


def start(task, show):
    """Start a run, unless one is already in progress."""
    global _run
    with _lock:
        if running():
            return
        config.AGENT_RUNS_DIR.mkdir(parents=True, exist_ok=True)
        command = [sys.executable, str(config.ROOT / "run_browser_agent.py"), "--json",
                   f"--tab={task['tab']}", f"--question={task['question']}",
                   "--seed", str(random.randrange(1000))]     # a new shuffle each time, so a second try can go differently
        with open(config.AGENT_LOG, "w", encoding="utf-8") as log:
            _run = subprocess.Popen(command + ["--show"] * show, cwd=config.ROOT, stdout=log, stderr=subprocess.STDOUT)


def stop():
    """End the agent's own program. Its browser closes with it."""
    with _lock:
        if running():
            _run.terminate()
            try:
                _run.wait(timeout=10)
            except subprocess.TimeoutExpired:     # it did not end in time, so it is stopped at once
                _run.kill()
                _run.wait(timeout=10)


def events():
    """The turns so far, oldest first. Other lines, such as a warning from a library, are skipped."""
    found = []
    if config.AGENT_LOG.exists():
        for line in config.AGENT_LOG.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                found.append(json.loads(line))
            except ValueError:
                continue
    return [e for e in found if isinstance(e, dict)]
