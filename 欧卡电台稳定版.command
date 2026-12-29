#!/bin/sh
""":"
# macOS Finder starts .command files with a limited PATH.
PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export PATH
for py in python3 python3.14 python3.13 python3.12 python3.11; do
    if command -v "$py" >/dev/null 2>&1 && "$py" -I -c 'import sys; sys.exit(sys.version_info < (3, 11))' >/dev/null 2>&1; then
        exec "$py" -I -B "$0" "$@"
    fi
done
echo '需要 Python 3.11 或更新版本。使用 Homebrew 可运行 brew install python ffmpeg。' >&2
exit 1
":"""
# ETS2 Radio for Mac. No recording, no background launch, loopback only.
import argparse
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import sys
import tempfile

import asyncio as aio
import contextlib
import json
import signal
import subprocess
import time

HOST, PORT = "127.0.0.1", 18763
STATIONS = {
    "/zgzs.mp3": ("中国之声（本地）", "https://ngcdn001.cnr.cn/live/zgzs/index.m3u8", "News,Talk", "ZH"),
    "/cntraffic.mp3": ("中国交通广播（本地）", "https://ngcdn016.cnr.cn/live/gsgljtgb/index.m3u8", "Traffic,News", "ZH"),
    "/jjzs.mp3": ("经济之声（本地）", "https://ngcdn002.cnr.cn/live/jjzs/index.m3u8", "News,Talk", "ZH"),
    "/hqzx.mp3": ("环球资讯广播（本地）", "https://sk.cri.cn/905.m3u8", "News,Talk", "ZH"),
    "/cgtn.mp3": ("CGTN Radio 英语（本地）", "https://sk.cri.cn/am846.m3u8", "News,Talk", "EN"),
    "/taihai.mp3": ("台海之声（本地）", "https://ngcdn005.cnr.cn/live/zhzs/index.m3u8", "News,Talk", "ZH"),
    "/shenzhou.mp3": ("神州之声（本地）", "https://ngcdn006.cnr.cn/live/szzs/index.m3u8", "News,Talk", "ZH"),
    "/greater-bay.mp3": ("大湾区之声（本地）", "https://ngcdn007.cnr.cn/live/hxzs/index.m3u8", "News,Talk", "ZH"),
    "/hk.mp3": ("香港之声（本地）", "https://ngcdn008.cnr.cn/live/xgzs/index.m3u8", "News,Talk", "ZH"),
    "/rural.mp3": ("中国乡村之声（本地）", "https://ngcdn017.cnr.cn/live/xczs/index.m3u8", "News,Talk", "ZH"),
    "/nanhai.mp3": ("南海之声（本地）", "https://sk.cri.cn/nhzs.m3u8", "News,Talk", "ZH"),
    "/senior.mp3": ("老年之声（本地）", "https://ngcdn011.cnr.cn/live/lnzs/index.m3u8", "News,Talk", "ZH"),
    "/bj-news.mp3": ("北京新闻广播（本地）", "https://satellitepull.cnr.cn/live/wxbjxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/jingjinji.mp3": ("北京京津冀之声（本地）", "https://satellitepull.cnr.cn/live/wxbjcsfwgl/playlist.m3u8", "News,Talk", "ZH"),
    "/sh-news.mp3": ("上海新闻广播（本地）", "https://satellitepull.cnr.cn/live/wx32shrmgb/playlist.m3u8", "News,Talk", "ZH"),
    "/gd-news.mp3": ("广东新闻广播（本地）", "https://satellitepull.cnr.cn/live/wxgdxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/gd-traffic.mp3": ("广东羊城交通广播（本地）", "https://satellitepull.cnr.cn/live/wxgdycjtt/playlist.m3u8", "Traffic,News", "ZH"),
    "/sz-traffic.mp3": ("深圳交通频率（本地）", "https://satellitepull.cnr.cn/live/wxszjjpl/playlist.m3u8", "Traffic,News", "ZH"),
    "/js-traffic.mp3": ("江苏交通广播（本地）", "https://satellitepull.cnr.cn/live/wx32jsjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/zj-traffic.mp3": ("浙江交通之声（本地）", "https://satellitepull.cnr.cn/live/wxzjjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/sd-traffic.mp3": ("山东交通广播（本地）", "https://satellitepull.cnr.cn/live/wxsdjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/hunan-news.mp3": ("湖南新闻频道（本地）", "https://satellitepull.cnr.cn/live/wx32hunxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/hebei-traffic.mp3": ("河北交通广播（本地）", "https://satellitepull.cnr.cn/live/wxhebjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/sc-traffic.mp3": ("四川交通广播（本地）", "https://satellitepull.cnr.cn/live/wxscjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/shaanxi-traffic.mp3": ("陕西交通广播（本地）", "https://satellitepull.cnr.cn/live/wxsxxjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/fj-traffic.mp3": ("福建交通广播（本地）", "https://satellitepull.cnr.cn/live/wx32fjdnjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/ah-traffic.mp3": ("安徽交通广播（本地）", "https://satellitepull.cnr.cn/live/wxahjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/ln-traffic.mp3": ("辽宁交通广播（本地）", "https://satellitepull.cnr.cn/live/wxlnjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/gx-traffic.mp3": ("广西交通广播（本地）", "https://satellitepull.cnr.cn/live/wx32gxjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/hi-traffic.mp3": ("海南交通广播（本地）", "https://satellitepull.cnr.cn/live/wxhainjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/yn-traffic.mp3": ("云南交通广播（本地）", "https://satellitepull.cnr.cn/live/wxynjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/js-news.mp3": ("江苏新闻广播（本地）", "https://satellitepull.cnr.cn/live/wx32jsxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/zhejiang.mp3": ("浙江之声（本地）", "https://satellitepull.cnr.cn/live/wxzjzs/playlist.m3u8", "News,Talk", "ZH"),
    "/cq-news.mp3": ("重庆新闻广播（本地）", "https://satellitepull.cnr.cn/live/wxcqxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/shaanxi-news.mp3": ("陕西新闻广播（本地）", "https://satellitepull.cnr.cn/live/wxsxxxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/henan-news.mp3": ("河南新闻广播（本地）", "https://satellitepull.cnr.cn/live/wxhnxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/fj-news.mp3": ("福建新闻广播（本地）", "https://satellitepull.cnr.cn/live/wx32fjxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/hubei.mp3": ("湖北之声（本地）", "https://satellitepull.cnr.cn/live/wx32hubzsgb/playlist.m3u8", "News,Talk", "ZH"),
}
REFRESH = frozenset(['/cntraffic.mp3', '/taihai.mp3', '/shenzhou.mp3', '/greater-bay.mp3', '/hk.mp3', '/rural.mp3', '/senior.mp3'])
LIST_URL = "https://apppc.cnr.cn/national"

def from_listing(raw, expected):
    # Use the public player's exact HTTPS URL, with its current query parameters.
    if len(raw) > 2000000:
        raise ValueError("频道列表过长")
    root = json.loads(raw)
    for cat in root["data"]["categories"]:
        for entry in cat.get("detail", []):
            streams = entry.get("other_info11", [])
            if not isinstance(streams, list):
                continue
            for it in streams[2:3] + streams:
                url = it.get("url") if isinstance(it, dict) else None
                if (isinstance(url, str) and url.partition("?")[0] == expected and
                        len(url) <= 4096 and url.isascii() and url.isprintable() and
                        " " not in url and "#" not in url):
                    return url
    raise ValueError("未找到对应的官方直播地址")

async def resolve(path, refresh):
    url = STATIONS[path][1]
    if path in REFRESH or (refresh and "ngcdn" in url):
        fetch = await aio.create_subprocess_exec(
            "/usr/bin/curl", "-q", "--silent", "--fail", "--compressed", "--noproxy", "*",
            "--max-filesize", "2000000", "--max-time", "8", "--proto", "=https",
            "--header", "Content-Type: application/json", "--data", "{}", LIST_URL,
            stdout=aio.subprocess.PIPE, stderr=aio.subprocess.DEVNULL)
        try:
            raw, _ = await aio.wait_for(fetch.communicate(), 10)
            if fetch.returncode != 0:
                raise OSError("无法更新频道列表")
            return from_listing(raw, url)
        except (ValueError, KeyError, IndexError, AttributeError, TypeError, RecursionError, OSError) as exc:
            if path == "/cntraffic.mp3":
                raise OSError("未能取得交通广播直播地址") from exc
        finally:
            if fetch.returncode is None:
                await cleanup(fetch)
    return url

FF = [shutil.which("ffmpeg") or "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error"]
ENC = ["-map", "0:a:0", "-vn", "-ac", "2", "-ar", "48000", "-c:a", "libmp3lame",
       "-b:a", "128k", "-reservoir", "0", "-id3v2_version", "0", "-write_xing", "0",
       "-flush_packets", "1", "-f", "mp3", "pipe:1"]
# 5 independent MPEG1 Layer III frames at 48 kHz, 128 kbps.
BLOCK, STEP, START = 1920, 0.120, 100
ACTIVE = set()

def message(info):
    print(time.strftime("%H:%M:%S"), info, flush=True)

def quiet_block():
    out = subprocess.run(FF + ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                              "-frames:a", "5"] + ENC,
                         stdout=subprocess.PIPE, check=True, timeout=8).stdout
    out = out[:BLOCK]
    if len(out) != BLOCK or any(out[i:i+3] != b"\xff\xfb\x94" for i in range(0, BLOCK, 384)):
        raise RuntimeError("无法初始化 MP3 编码器")
    return out

def source_command(url):
    return FF + ["-protocol_whitelist", "https,tls,tcp", "-tls_verify", "1",
                 "-ca_file", "/etc/ssl/cert.pem", "-rw_timeout", "12000000",
                 "-live_start_index", "-3", "-i", url] + ENC

async def cleanup(proc):
    if proc.returncode is None:
        with contextlib.suppress(ProcessLookupError):
            proc.terminate()
    try:
        await aio.wait_for(proc.communicate(), 2)
    except TimeoutError:
        with contextlib.suppress(ProcessLookupError):
            proc.kill()
        await proc.communicate()

async def produce(queue, path, label):
    delay = 1
    while True:
        try:
            url = await resolve(path, delay > 1)
            proc = await aio.create_subprocess_exec(*source_command(url),
                        stdout=aio.subprocess.PIPE, stderr=aio.subprocess.DEVNULL)
            try:
                while True:
                    data = await aio.wait_for(proc.stdout.readexactly(BLOCK), 16)
                    await queue.put(data)
                    delay = 1
            finally:
                await cleanup(proc)
        except (OSError, aio.IncompleteReadError, TimeoutError):
            message(f"{label} 连接中断，{delay} 秒后重试。缓冲耗尽时会暂时静音。")
            await aio.sleep(delay)
            delay = min(15, delay * 2)

async def relay(writer, silence, path):
    label = STATIONS[path][0]
    queue = aio.Queue(250)
    source = aio.create_task(produce(queue, path, label))
    try:
        playing = False
        # A small initial burst lets the player fill its own input buffer.
        writer.write(silence * 8)
        due = time.monotonic()
        while True:
            if not playing and queue.qsize() >= START:
                playing = True
                message(f"缓冲就绪，正在发送 {label}。")
            if playing and queue.empty():
                playing = False
                message(f"{label} 正在重新缓冲，暂时静音。")
            writer.write(queue.get_nowait() if playing else silence)
            await aio.wait_for(writer.drain(), 5)
            due = max(due + STEP, time.monotonic())
            await aio.sleep(max(0, due - time.monotonic()))
    finally:
        source.cancel()
        with contextlib.suppress(aio.CancelledError):
            await source

async def client(reader, writer, silence):
    task = aio.current_task()
    ACTIVE.add(task)
    listening = False
    try:
        header = await aio.wait_for(reader.readuntil(b"\r\n\r\n"), 5)
        first = header.split(b"\r\n", 1)[0].decode("ascii", "ignore").split()
        path = first[1].split("?", 1)[0] if len(first) == 3 else ""
        if len(first) != 3 or first[0] not in ("HEAD", "GET") or path not in STATIONS:
            writer.write(b"HTTP/1.0 404 Not Found\r\nContent-Length: 0\r\n\r\n")
        elif len(ACTIVE) > 4:
            writer.write(b"HTTP/1.0 503 Busy\r\nContent-Length: 0\r\n\r\n")
        else:
            writer.write(b"HTTP/1.0 200 OK\r\nContent-Type: audio/mpeg\r\n"
                         b"Cache-Control: no-store\r\nicy-br: 128\r\nConnection: close\r\n\r\n")
            await writer.drain()
            if first[0] == "GET":
                listening = True
                message(f"正在连接 {STATIONS[path][0]}。")
                await relay(writer, silence, path)
        await writer.drain()
    except (OSError, TimeoutError, aio.IncompleteReadError, aio.LimitOverrunError):
        pass
    finally:
        writer.close()
        ACTIVE.discard(task)
        if listening:
            message("播放器已断开，可以重新选台。")

async def main():
    stop = aio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        aio.get_running_loop().add_signal_handler(sig, stop.set)
    silence = quiet_block()
    async with await aio.start_server(lambda r,w: client(r,w,silence), HOST, PORT, limit=16384):
        message(f"电台已就绪，共 {len(STATIONS)} 个频道。请保持此窗口打开。")
        print("选台后请等待缓冲。只在收听时联网，网络中断时会重试。")
        for path, (label, _, _, _) in STATIONS.items():
            print(f"  {label}  http://{HOST}:{PORT}{path}")
        print("停止收听后按 Control+C 退出。", flush=True)
        await stop.wait()
    tasks = list(ACTIVE)
    for task in tasks:
        task.cancel()
    await aio.gather(*tasks, return_exceptions=True)


def stream_row(index, path):
    label, _, genre, language = STATIONS[path]
    name = "".join(chr(c) if 32 <= c < 127 else "\\x%02x" % c for c in label.encode("utf-8"))
    return f' stream_data[{index}]: "http://{HOST}:{PORT}{path}|{name}|{genre}|{language}|128|1"'.encode("ascii")


COUNT = re.compile(rb"(?m)^([ \t]*stream_data[ \t]*:[ \t]*)(\d+)([ \t]*)(?=\r?$)")
ROW = re.compile(rb'(?m)^[ \t]*stream_data\[(\d*)\][ \t]*:[ \t]*"([^"\r\n]+)"[ \t]*(?=\r?$)')
HEADER = re.compile(rb"(?m)^[ \t]*live_stream_def[ \t]*:[ \t]*[\w.]+\s*\{")
URL = f"http://{HOST}:{PORT}".encode("ascii")


def merge(original):
    """Add missing URLs without reformatting other stations, flags or comments."""
    nl = b"\r\n" if b"\r\n" in original else b"\n"
    if not original.lstrip(b"\xef\xbb\xbf \r\n\t").startswith(b"SiiNunit") or b"\x00" in original:
        raise ValueError("无法识别电台文件，请先在游戏里更新一次电台。")
    count, rows, headers = [list(p.finditer(original)) for p in (COUNT, ROW, HEADER)]
    if len(headers) != 1 or len(count) > 1:
        raise ValueError("无法识别电台定义，已停止。")
    end = original.find(b"}", headers[0].end())
    if end < 0 or not original.rstrip().endswith(b"}"):
        raise ValueError("电台文件不完整。")
    block = original[headers[0].end():end]
    lines = re.findall(rb"(?m)^[ \t]*stream_data\b", original)
    if len(lines) != len(rows) + len(count) or len(lines) != len(re.findall(rb"(?m)^[ \t]*stream_data\b", block)):
        raise ValueError("电台格式不受支持，不会覆盖原文件。")
    if count:
        if int(count[0][2]) != len(rows) or any(r[1] != str(i).encode() for i, r in enumerate(rows)):
            raise ValueError("原电台数量或编号不连续，不会覆盖。")
    elif any(r[1] for r in rows):
        raise ValueError("原电台缺少总数。")
    existing = {r[2].split(b"|", 1)[0].partition(b"?")[0] for r in rows}
    missing = [path for path in STATIONS if URL + path.encode() not in existing]
    if not missing:
        return original, 0
    # Keep stream_data[] form for hand-written lists and indexed form for game saves.
    indexed = bool(count) or not rows
    insert_at = (rows[-1].end() if rows else count[0].end() if count else headers[0].end())
    if count and count[0].end() > insert_at:
        raise ValueError("总数位置异常。")
    insert = []
    total = str(len(rows) + len(missing)).encode()
    if not rows and not count:
        insert.append(b" stream_data: " + total)
    for i, path in enumerate(missing, len(rows)):
        insert.append(stream_row(i if indexed else "", path))
    merged = original[:insert_at] + nl + nl.join(insert) + original[insert_at:]
    if count:
        merged = merged[:count[0].start(2)] + total + merged[count[0].end(2):]
    if len(list(ROW.finditer(merged))) != len(rows) + len(missing):
        raise ValueError("新清单校验失败。")
    return merged, len(missing)


def game_file(selection):
    root = Path.home()
    name = "live_streams.sii"
    locations = {
        "crossover": root / "Documents/Euro Truck Simulator 2" / name,
        "mac": root / "Library/Application Support/Euro Truck Simulator 2" / name,
    }
    if selection in locations:
        path = locations[selection]
    elif selection:
        path = Path(selection).expanduser()
    else:
        found = [p for p in locations.values() if p.is_file()]
        if not found:
            raise ValueError("请先在欧卡 2 里打开电台、更新列表并关闭游戏，再重试。")
        if len(found) == 1 or found[0].samefile(found[1]):
            path = found[0]
        else:
            print("找到了两份电台列表。1 为 CrossOver 文稿目录，2 为原生 Mac。")
            choice = input("请输入 1 或 2，其他输入取消 > ").strip()
            if choice not in ("1", "2"):
                raise ValueError("已取消。")
            path = found[int(choice) - 1]
    if path.name != name or path.is_symlink() or not path.is_file():
        raise ValueError("请选择已存在的 live_streams.sii 文件。")
    return path


def ensure_closed():
    names = subprocess.check_output(["/bin/ps", "-axo", "comm="], text=True, errors="replace").lower()
    if any(x in names for x in ("eurotrucks2", "euro truck simulator 2.app/")):
        raise ValueError("欧卡 2 还在运行。请正常退出游戏后重试。")


def atomic(path, before, data):
    mode = stat.S_IMODE(path.stat().st_mode) & 0o777
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".ets2-radio-", delete=False) as f:
        tmp = Path(f.name)
    try:
        tmp.write_bytes(data)
        tmp.chmod(mode)
        if tmp.read_bytes() != data or path.is_symlink() or path.read_bytes() != before:
            raise ValueError("清单已经改变，取消本次写入。")
        ensure_closed()
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def update(path, restore=False):
    ensure_closed()
    before = path.read_bytes()
    backup = path.with_name("live_streams.sii.ets2-radio.bak")
    if restore:
        if not backup.is_file() or backup.is_symlink():
            raise ValueError("没有找到可用的自动备份。")
        saved = backup.read_bytes()
        if before == saved:
            print("当前清单与备份一致。")
            return
        if merge(saved)[0] != before:
            raise ValueError("电台或收藏已改变，取消恢复以保护你的更改。请手动比对备份。")
        atomic(path, before, saved)
        print("已恢复上次安装前的电台清单。")
        return
    updated, n = merge(before)
    if not n:
        print("频道均已添加，清单保持原样。")
        return
    if merge(updated) != (updated, 0):
        raise ValueError("重复安装校验失败。")
    if backup.is_symlink():
        raise ValueError("备份路径异常。")
    if backup.exists() and backup.read_bytes() != before:
        prior = backup.read_bytes()
        archive = backup.with_name(backup.name + "." + hashlib.sha256(prior).hexdigest()[:12])
        if not archive.exists():
            with archive.open("xb") as f:
                f.write(prior)
        if archive.is_symlink() or archive.read_bytes() != prior:
            raise ValueError("无法保存历史备份。")
        atomic(backup, prior, before)
    elif not backup.exists():
        with backup.open("xb") as f:
            f.write(before)
    if backup.read_bytes() != before:
        raise ValueError("未能保存备份，原文件未改动。")
    atomic(path, before, updated)
    print(f"已新增 {n} 个频道。保留原有电台和收藏，备份位于 {backup}")
    print("请打开「欧卡电台稳定版.command」，再到游戏电台收藏中选台。")


def cli():
    parser = argparse.ArgumentParser(description="欧卡 2 中文电台 · macOS")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--install", action="store_true", help="备份后添加缺失的频道")
    options.add_argument("--restore", action="store_true", help="安全恢复安装前的清单")
    options.add_argument("--check", action="store_true", help="离线检查编码器与清单")
    options.add_argument("--list", action="store_true", help="列出频道")
    parser.add_argument("--target", help="crossover、mac 或 live_streams.sii 完整路径")
    args = parser.parse_args()
    if args.list:
        for p,(title,_,genre,lang) in STATIONS.items():
            print(title, lang, genre, p)
        return
    if args.restore:
        update(game_file(args.target), True)
        return
    if not shutil.which(FF[0]):
        raise ValueError("未找到 FFmpeg，可用 Homebrew 安装 brew install ffmpeg。")
    if args.install or args.check:
        quiet_block()
        if args.install:
            update(game_file(args.target))
        else:
            print(f"MP3 编码器正常，共 {len(STATIONS)} 个频道。未连接电台。")
        return
    aio.run(main())


if __name__ == "__main__":
    try:
        cli()
    except (ValueError, RuntimeError, OSError, EOFError, subprocess.SubprocessError) as exc:
        print(f"无法完成操作。请检查依赖、文件或电台是否已在运行。\n{exc}", file=sys.stderr)
        raise SystemExit(1)
