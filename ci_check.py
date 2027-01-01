"""Offline platform integration checks, for ephemeral GitHub-hosted runners only."""
from pathlib import Path
import asyncio
import ctypes
import http.client
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import radio

ROOT = Path(__file__).resolve().parent


def check_headers():
    for station in radio.STATIONS:
        c = http.client.HTTPConnection(radio.HOST, radio.PORT, timeout=12)
        try:
            c.request("HEAD", station)
            r = c.getresponse()
            assert (r.status, r.getheader("Content-Type"), r.getheader("icy-br")) == (200, "audio/mpeg", "128")
            assert r.read() == b""
        finally:
            c.close()
    print("All local endpoints OK", flush=True)


def test_temporary_list(folder):
    p = folder / "live_streams.sii"
    data = b"SiiNunit\n{\nlive_stream_def : .streams {\n stream_data: 0\n}\n}\n"
    p.write_bytes(data)
    assert radio.game_file(str(p)) == p
    radio.update(p)
    radio.update(p)
    assert p.read_bytes().count(radio.URL) == len(radio.STATIONS)
    radio.update(p, True)
    assert p.read_bytes() == data


async def test_encoder():
    silent = radio.quiet_block()
    orig_cmd, orig_resolve = radio.source_command, radio.resolve

    async def offline(*args):
        return "local"

    radio.resolve = offline
    radio.source_command = lambda _, quick=False: radio.FF + [
        "-f", "lavfi", "-i", "anoisesrc=r=44100:a=0.02:c=pink:s=77", "-t", "22"] + radio.ENC
    server = await asyncio.start_server(lambda r, w: radio.client(r, w, silent), radio.HOST, 0)
    try:
        async with server:
            r, w = await asyncio.open_connection(*server.sockets[0].getsockname())
            w.write(b"GET /zgzs.mp3 HTTP/1.0\r\n\r\n")
            assert b"200 OK" in await r.readuntil(b"\r\n\r\n")
            assert await r.readexactly(radio.PRIME * radio.BLOCK) == silent * radio.PRIME
            for _ in range(80):
                block = await r.readexactly(radio.BLOCK)
                if block != silent:
                    assert block[:3] == b"\xff\xfb\x94"
                    break
            else:
                raise AssertionError("Only silence received")
            w.close()
            await w.wait_closed()
            for _ in range(80):
                if not radio.ACTIVE:
                    break
                await asyncio.sleep(0.1)
            assert not radio.ACTIVE and not radio.SERVING
    finally:
        radio.resolve, radio.source_command = orig_resolve, orig_cmd
    print("Local noise to MP3 and disconnect OK", flush=True)


def test_windows_terminal(folder):
    cli = folder / "命令行 ETS2 Radio"
    cli.mkdir()
    for f in ("radio.py", "radio.cmd", "install.cmd", "restore.cmd"):
        shutil.copyfile(ROOT / f, cli / f)
    assert not list(cli.glob("*.exe"))
    cmd = [os.environ["COMSPEC"], "/d", "/c", "radio.cmd"]
    def run(*args):
        return subprocess.check_output(cmd + list(args), cwd=cli, timeout=20)
    assert str(len(radio.STATIONS)).encode() in run("--check")
    assert len(run("--list").splitlines()) == len(radio.STATIONS)
    path = cli / "live_streams.sii"
    data = b"SiiNunit\r\n{\r\nlive_stream_def : .streams {\r\n stream_data: 0\r\n}\r\n}\r\n"
    path.write_bytes(data)
    run("--install", "--target", str(path))
    run("--install", "--target", str(path))
    assert path.read_bytes().count(radio.URL) == len(radio.STATIONS)
    run("--restore", "--target", str(path))
    assert path.read_bytes() == data
    proc = subprocess.Popen([sys.executable, "-I", "-B", "radio.py"], cwd=cli,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        for _ in range(12):
            assert proc.poll() is None
            try:
                check_headers()
                break
            except ConnectionRefusedError:
                time.sleep(0.3)
        else:
            raise RuntimeError("CLI did not start")
    finally:
        if proc.poll() is None:
            proc.terminate()
        proc.wait(timeout=8)
    print("Windows terminal ZIP: check, list, custom path, merge twice, restore and all endpoints OK")


def windows(folder):
    import windows_app as gui
    from ctypes import wintypes
    import imageio_ffmpeg
    assert radio.win_folder(5).is_dir()
    assert radio.CURL and Path(radio.CURL).is_file()
    exe = folder / "ETS2 Radio 测试" / "ETS2Radio.exe"
    shutil.copytree(ROOT / "dist/ETS2Radio", exe.parent)
    shutil.copyfile(imageio_ffmpeg.get_ffmpeg_exe(), exe.with_name("ffmpeg.exe"))
    assert not list((ROOT / "dist").rglob("ffmpeg.exe"))
    link = folder / gui.SHORTCUT
    user = ctypes.windll.user32
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    proc = subprocess.Popen([str(exe), "--autostart"], cwd=folder)
    try:
        for _ in range(50):
            assert proc.poll() is None
            try:
                check_headers()
                break
            except ConnectionRefusedError:
                time.sleep(0.3)
        else:
            raise RuntimeError("The packaged application did not start")
        time.sleep(1)
        closed = []

        @enum_proc
        def close_ours(hwnd, _):
            pid = wintypes.DWORD()
            user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == proc.pid:
                title = ctypes.create_unicode_buffer(1024)
                user.GetWindowTextW(hwnd, title, len(title))
                if gui.TITLE in title.value:
                    closed.append(title.value)
                    user.PostMessageW(hwnd, 0x10, 0, 0)
            return True

        user.EnumWindows(close_ours, 0)
        assert closed, "Window not found"
        assert proc.wait(timeout=12) == 0
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=8)
    gui.set_login(True, link, exe)
    gui.set_login(True, link, exe)
    gui.set_login(False, link, exe)
    assert not link.exists()
    print("Windows portable GUI, temporary shortcut, and shutdown OK")


def mac():
    import mac_service as agent
    assert not agent.launch("print", f"gui/{os.getuid()}/{agent.LABEL}", check=False)
    assert not any(p.exists() for p in agent.locations(Path.home()))
    try:
        subprocess.run(["/bin/sh", str(ROOT / "启用按需启动.command")], check=True)
        check_headers()
        job = f"gui/{os.getuid()}/{agent.LABEL}"
        for _ in range(70):
            status = subprocess.check_output(["/bin/launchctl", "print", job])
            if b"state = running" not in status:
                break
            time.sleep(1)
        else:
            raise RuntimeError("Idle relay remained running")
        print("Idle relay exited, checking reactivation")
        check_headers()
    finally:
        subprocess.run(["/bin/sh", str(ROOT / "停用按需启动.command")], check=True)
    assert not agent.launch("print", f"gui/{os.getuid()}/{agent.LABEL}", check=False)
    assert not any(p.exists() for p in agent.locations(Path.home()))
    print("macOS launchd load, sleep, reactivation and removal OK")


if __name__ == "__main__":
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise SystemExit("Run only on a disposable GitHub-hosted runner.")
    with tempfile.TemporaryDirectory() as tmp:
        test_temporary_list(Path(tmp))
        asyncio.run(asyncio.wait_for(test_encoder(), timeout=20))
        if sys.platform == "win32":
            test_windows_terminal(Path(tmp))
            windows(Path(tmp))
        elif sys.platform == "darwin":
            mac()
