"""Opt-in macOS socket activation. Only the current user's launchd domain is used."""
import contextlib
import http.client
import os
from pathlib import Path
import plistlib
import runpy
import shutil
import socket
import subprocess
import sys
import tempfile
import time

LABEL = "io.github.0731shayne.ets2-radio"
SOURCE = Path(__file__).resolve().with_name("radio.py")
RADIO = runpy.run_path(str(SOURCE))
HOST, PORT = RADIO["HOST"], RADIO["PORT"]


def locations(home):
    return (home / "Library/LaunchAgents" / (LABEL + ".plist"),
            home / "Library/Application Support/ETS2Radio/radio.py")


def config(core, encoder):
    return {
        "Label": LABEL,
        "ProgramArguments": [sys.executable, "-I", "-B", str(core), "--activation"],
        "EnvironmentVariables": {"PATH": f"{Path(encoder).parent}:/usr/bin:/bin:/usr/sbin:/sbin"},
        "Sockets": {"Radio": {"SockNodeName": HOST, "SockServiceName": str(PORT),
                              "SockFamily": "IPv4", "SockType": "stream"}},
        "ProcessType": "Standard",
    }


def launch(*args, check=True):
    r = subprocess.run(["/bin/launchctl", *args], capture_output=True, text=True, timeout=20)
    if check and r.returncode:
        raise RuntimeError(r.stderr.strip() or f"launchctl {args[0]} 未成功。")
    return r.returncode == 0


def unload(service):
    # bootout can return before the last tracked process has left the domain.
    launch("bootout", service)
    for _ in range(100):
        if not launch("print", service, check=False):
            return
        time.sleep(0.15)
    raise RuntimeError("系统尚未释放本机电台服务，请稍后再试。")


def write(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(data)
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def probe():
    conn = http.client.HTTPConnection(HOST, PORT, timeout=10)
    try:
        conn.request("HEAD", "/zgzs.mp3")
        reply = conn.getresponse()
        if reply.status != 200 or reply.getheader("Content-Type") != "audio/mpeg":
            raise RuntimeError("电台服务未正常响应。")
    finally:
        conn.close()


def configure(enable):
    if sys.platform != "darwin":
        raise ValueError("按需启动仅支持 macOS。")
    domain = f"gui/{os.getuid()}"
    service = domain + "/" + LABEL
    plist, core = locations(Path.home())
    if any(p.is_symlink() for p in (plist, core, core.parent)):
        raise ValueError("安装目录有符号链接，已停止。")
    active = launch("print", service, check=False)
    if plist.exists():
        cfg = plistlib.loads(plist.read_bytes())
        if cfg.get("Label") != LABEL or str(core) not in cfg.get("ProgramArguments", []):
            raise ValueError("同名服务不属于本工具，已停止。")
    elif active or core.exists():
        raise ValueError("检测到同名文件或服务，未修改。请先检查 ETS2Radio 目录。")
    if not enable:
        if active:
            unload(service)
        plist.unlink(missing_ok=True)
        core.unlink(missing_ok=True)
        with contextlib.suppress(OSError):
            core.parent.rmdir()
        print("已停用按需启动。游戏清单不变，可继续手动收听。")
        return
    encoder = shutil.which("ffmpeg")
    if not encoder:
        raise ValueError("请先安装 FFmpeg。")
    RADIO["quiet_block"]()
    new_plist = plistlib.dumps(config(core, encoder))
    old = {p: p.read_bytes() if p.exists() else None for p in (core, plist)}
    if active and old[core] == SOURCE.read_bytes() and old[plist] == new_plist:
        probe()
        print("按需启动已经启用。")
        return
    if not active:
        try:
            with socket.socket() as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind((HOST, PORT))
        except OSError as exc:
            raise ValueError("请先停止手动版电台，再启用按需启动。") from exc
    if active:
        unload(service)
    started = False
    try:
        write(core, SOURCE.read_bytes())
        write(plist, new_plist)
        started = launch("bootstrap", domain, str(plist))
        probe()
    except BaseException:
        if started:
            unload(service)
        for p, data in old.items():
            if data is None:
                p.unlink(missing_ok=True)
            else:
                write(p, data)
        if active:
            launch("bootstrap", domain, str(plist), check=False)
        raise
    print("已启用按需启动并通过本机检查。请直接在游戏里选台，无需再打开手动版。")


if __name__ == "__main__":
    try:
        if sys.argv[1:] not in (["enable"], ["disable"]):
            raise ValueError("请选择 enable 或 disable。")
        configure(sys.argv[1] == "enable")
    except (ValueError, RuntimeError, OSError, plistlib.InvalidFileException,
            http.client.HTTPException, subprocess.SubprocessError) as exc:
        raise SystemExit(f"未完成。请检查后台项目授权及端口占用。{exc}")
