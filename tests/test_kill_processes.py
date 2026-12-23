import importlib.util
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import psutil
import pytest

# Names that no real program has, so that these tests can't end one.
TOOL = "pvt_fake_tool"
OTHER_TOOL = "pvt_other_tool"
START_AND_WAIT = "import subprocess, sys; p = subprocess.Popen(sys.argv[1:]); print(p.pid, flush=True); p.wait()"
START_AND_LEAVE = "import subprocess, sys; print(subprocess.Popen(sys.argv[1:], stdout=subprocess.DEVNULL).pid)"


@pytest.fixture
def clean_life(monkeypatch):
    # Avoid importing the app configuration and its startup side effects.
    config = ModuleType("videotrans.configure.config")
    config.logger = Mock()
    config.TEMP_ROOT = ""
    config.app_cfg = SimpleNamespace()
    monkeypatch.setitem(sys.modules, "videotrans.configure.config", config)
    path = Path(__file__).resolve().parents[1] / "videotrans/task/clean_life.py"
    spec = importlib.util.spec_from_file_location("clean_life", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def tool(tmp_path):
    """The command line of a program called TOOL that runs for a minute."""
    if sys.platform == "win32":
        path = tmp_path / f"{TOOL}.exe"
        shutil.copy(shutil.which("ping"), path)
        command = [str(path), "-n", "60", "127.0.0.1"]
    else:
        path = tmp_path / TOOL
        path.symlink_to(sys.executable)
        command = [str(path), "-c", "import time; time.sleep(60)"]
    yield command
    for proc in psutil.process_iter(["name"]):
        if (proc.info["name"] or "").startswith(TOOL):
            proc.kill()


def _is_running(proc):
    try:
        return proc.is_running() and proc.status() != psutil.STATUS_ZOMBIE
    except psutil.NoSuchProcess:
        return False


def _wait_until_ended(proc):
    deadline = time.monotonic() + 10
    while _is_running(proc) and time.monotonic() < deadline:
        time.sleep(0.05)
    return not _is_running(proc)


def test_only_kills_processes_started_by_this_instance(clean_life, tool):
    own = psutil.Process(subprocess.Popen(tool, stdout=subprocess.DEVNULL).pid)
    # ffmpeg often runs in a process pool
    worker = subprocess.Popen([sys.executable, "-c", START_AND_WAIT, *tool], stdout=subprocess.PIPE, text=True)
    own_in_worker = psutil.Process(int(worker.stdout.readline()))
    # The same program, started by the user or by another instance
    other = subprocess.run([sys.executable, "-c", START_AND_LEAVE, *tool], stdout=subprocess.PIPE, text=True, check=True)
    foreign = psutil.Process(int(other.stdout))
    assert all(_is_running(proc) for proc in (own, own_in_worker, foreign))

    clean_life.kill_processes([OTHER_TOOL, TOOL])

    assert _wait_until_ended(own)
    assert _wait_until_ended(own_in_worker)
    assert _is_running(foreign)
    worker.wait(timeout=10)


def test_keeps_other_processes_of_this_instance(clean_life, tool):
    own = psutil.Process(subprocess.Popen(tool, stdout=subprocess.DEVNULL).pid)

    clean_life.kill_processes([OTHER_TOOL])

    time.sleep(0.2)
    assert _is_running(own)
