"""Execute one hidden browser operation per call, serializing access to its profile."""
import fcntl
import json
import os
import subprocess
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("BOSS_DATA_DIR", Path.home() / "Library/Application Support/boss-zhipin-mcp")).expanduser()
BINARY = ROOT.parent / "node_modules/electron/dist/Electron.app/Contents/MacOS/Electron"


@contextmanager
def session():
    DATA.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (DATA / "browser.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def run(mode, **params):
    try:
        result = subprocess.run([BINARY, ROOT / "boss-electron.cjs", mode],
                                input=json.dumps(params), capture_output=True, text=True, timeout=45,
                                env={**os.environ, "BOSS_DATA_DIR":str(DATA)})
        response = json.loads(result.stdout.strip().splitlines()[-1])
    except (OSError, subprocess.TimeoutExpired, ValueError, IndexError) as exc:
        raise ValueError("Electron 未能确认操作结果；发送操作请先核对会话") from exc
    if response.get("window_shown") or response.get("window_focused"):
        raise ValueError("Electron 窗口状态异常")
    return response


def ready(mode, **params):
    response = run(mode, **params)
    if response["state"] != "ready":
        raise ValueError(response["state"])
    return response
