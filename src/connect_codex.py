"""Connect this checkout's plugin via the Codex CLI."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tomllib

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "bin/boss-mcp"
LINK = Path.home() / ".local/bin/boss-mcp"
MARKET = "boss-zhipin-local"
PLUGIN = "boss-zhipin@" + MARKET


def link_launcher(link, target):
    link.parent.mkdir(parents=True, exist_ok=True)
    try:
        link.symlink_to(target)
    except FileExistsError:
        if link.resolve() != target.resolve():
            raise SystemExit(f"Another installation owns {link}. Resolve the path before continuing.")


def install_launcher():
    link_launcher(LINK, LAUNCHER)
    link_launcher(LINK.with_name("jobdesk"), ROOT / "bin/jobdesk")


def connect():
    install_launcher()
    candidates = [shutil.which("codex"), "/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex", "/opt/homebrew/bin/codex"]
    override = os.environ.get("BOSS_CODEX_BIN")
    for cli in ([override] if override else candidates):
        if cli and os.access(cli, os.X_OK) and subprocess.run([cli,"plugin","marketplace","add","--help"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0:
            break
    else:
        raise SystemExit("Install a Codex CLI with plugin marketplace support, or set BOSS_CODEX_BIN.")

    def run(*args):
        return json.loads(subprocess.check_output([cli, *args, "--json"]))

    run("plugin", "marketplace", "add", str(ROOT))
    run("plugin", "add", PLUGIN)
    installed = run("plugin", "list", "--marketplace", MARKET)["installed"]
    if not any(p.get("pluginId") == PLUGIN and p.get("enabled") for p in installed):
        raise SystemExit("Codex did not report an enabled BOSS plugin.")
    # Migrate only the exact manual command documented in v0.1.x.
    config_dir = Path(os.environ.get("CODEX_HOME", Path.home() / ".codex"))
    config = config_dir / "config.toml"
    if config.is_file():
        with config.open("rb") as stream:
            manual = tomllib.load(stream).get("mcp_servers", {}).get("boss-zhipin")
        if manual == {"command": str(LAUNCHER), "args": ["stdio"]}:
            subprocess.run([cli, "mcp", "remove", "boss-zhipin"], check=True)
    print(f"Installed {PLUGIN}. Open a new Codex chat to use it.")


if __name__ == "__main__":
    connect()
