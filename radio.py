# ETS2 Radio. Local playback only. Starts the encoder on demand.
import argparse
import ctypes
import socket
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

WINDOWS = sys.platform == "win32"
PROC = {"creationflags": subprocess.CREATE_NO_WINDOW} if WINDOWS else {}
SYSTEM = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
CURL = str(SYSTEM / "curl.exe") if WINDOWS else "/usr/bin/curl"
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
    # 交通与驾车
    "/nm-traffic.mp3": ("内蒙古交通之声广播（本地）", "https://satellitepull.cnr.cn/live/wx32nmgjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/jl-traffic.mp3": ("吉林交通广播（本地）", "https://satellitepull.cnr.cn/live/wxjljtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/hl-driver.mp3": ("黑龙江私家车频道广播（本地）", "https://satellitepull.cnr.cn/live/wx32hljsjcgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/hl-traffic.mp3": ("黑龙江交通广播（本地）", "https://satellitepull.cnr.cn/live/wx32hljjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/jx-traffic.mp3": ("江西交通广播（本地）", "https://satellitepull.cnr.cn/live/wx32jiangxjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/sz-driver.mp3": ("深圳私家车广播（本地）", "https://satellitepull.cnr.cn/live/wxszsjcgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/xz-traffic.mp3": ("西藏对外交通广播（本地）", "https://satellitepull.cnr.cn/live/wxxzdwjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/gs-traffic.mp3": ("甘肃交通广播（本地）", "https://satellitepull.cnr.cn/live/wxgsjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/xj-traffic.mp3": ("新疆交通广播（本地）", "https://satellitepull.cnr.cn/live/wxxjjtgb/playlist.m3u8", "Traffic,News", "ZH"),
    "/xj-driver.mp3": ("新疆私家车广播（本地）", "https://satellitepull.cnr.cn/live/wxxjsjcgb/playlist.m3u8", "Traffic,News", "ZH"),
    # 新闻与综合
    "/hebei-general.mp3": ("河北综合广播（本地）", "https://satellitepull.cnr.cn/live/wxhebzhgb/playlist.m3u8", "News,Talk", "ZH"),
    "/shanxi-general.mp3": ("山西综合广播（本地）", "https://satellitepull.cnr.cn/live/wxssxxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/nm-news.mp3": ("内蒙古新闻综合广播（本地）", "https://satellitepull.cnr.cn/live/wx32nmghyzhxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/ln-general.mp3": ("辽宁综合广播（本地）", "https://satellitepull.cnr.cn/live/wxlnzhgb/playlist.m3u8", "News,Talk", "ZH"),
    "/jl-news.mp3": ("吉林新闻综合广播（本地）", "https://satellitepull.cnr.cn/live/wxjlxwzhgb/playlist.m3u8", "News,Talk", "ZH"),
    "/yanbian-news.mp3": ("延边新闻广播（本地）", "https://satellitepull.cnr.cn/live/wxybxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/hl-news.mp3": ("黑龙江新闻广播（本地）", "https://satellitepull.cnr.cn/live/wx32hljxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/js-general.mp3": ("江苏新闻综合广播（本地）", "https://satellitepull.cnr.cn/live/wx32jsxwzhgb/playlist.m3u8", "News,Talk", "ZH"),
    "/ah-news.mp3": ("安徽新闻广播（本地）", "https://satellitepull.cnr.cn/live/wxahxxgb/playlist.m3u8", "News,Talk", "ZH"),
    "/jx-news.mp3": ("江西新闻广播（本地）", "https://satellitepull.cnr.cn/live/wx32jiangxxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/hi-news.mp3": ("海南新闻广播（本地）", "https://satellitepull.cnr.cn/live/wxhainxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/sc-general.mp3": ("四川综合广播（本地）", "https://satellitepull.cnr.cn/live/wxsczhgb/playlist.m3u8", "News,Talk", "ZH"),
    "/gz-general.mp3": ("贵州综合广播（本地）", "https://satellitepull.cnr.cn/live/wx32gzwxwzhgb/playlist.m3u8", "News,Talk", "ZH"),
    "/yn-news.mp3": ("云南新闻广播（本地）", "https://satellitepull.cnr.cn/live/wxynxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/gs-news.mp3": ("甘肃新闻综合广播（本地）", "https://satellitepull.cnr.cn/live/wxgsxwzhgb/playlist.m3u8", "News,Talk", "ZH"),
    "/qh-news.mp3": ("青海新闻综合广播 青海之声（本地）", "https://satellitepull.cnr.cn/live/wx32qhwxzhgb/playlist.m3u8", "News,Talk", "ZH"),
    "/nx-news.mp3": ("宁夏新闻广播（本地）", "https://satellitepull.cnr.cn/live/wxnxxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/xj-news.mp3": ("新疆新闻广播（本地）", "https://satellitepull.cnr.cn/live/wxxjxwgb/playlist.m3u8", "News,Talk", "ZH"),
    "/xpcc-general.mp3": ("新疆兵团综合广播（本地）", "https://satellitepull.cnr.cn/live/wxbtzs/playlist.m3u8", "News,Talk", "ZH"),
    # 财经
    "/hebei-economy.mp3": ("河北经济广播（本地）", "https://satellitepull.cnr.cn/live/wxhebjjgb/playlist.m3u8", "Business,News", "ZH"),
    "/ln-economy.mp3": ("辽宁经济广播（本地）", "https://satellitepull.cnr.cn/live/wxlnjjtb/playlist.m3u8", "Business,News", "ZH"),
    "/jl-economy.mp3": ("吉林经济广播（本地）", "https://satellitepull.cnr.cn/live/wxjljjgb/playlist.m3u8", "Business,News", "ZH"),
    "/js-finance.mp3": ("江苏财经广播（本地）", "https://satellitepull.cnr.cn/live/wx32jscjgb/playlist.m3u8", "Business,News", "ZH"),
    "/zj-economy.mp3": ("浙江经济广播（本地）", "https://satellitepull.cnr.cn/live/wxzjjjgb/playlist.m3u8", "Business,News", "ZH"),
    "/ah-economy.mp3": ("安徽经济广播（本地）", "https://satellitepull.cnr.cn/live/wxahjjgb/playlist.m3u8", "Business,News", "ZH"),
    "/fj-961.mp3": ("福建经济电台961（本地）", "https://satellitepull.cnr.cn/live/wx32fjdnjjgb/playlist.m3u8", "Business,News", "ZH"),
    "/sd-economy.mp3": ("山东经济广播（本地）", "https://satellitepull.cnr.cn/live/wxsdjjgb/playlist.m3u8", "Business,News", "ZH"),
    "/henan-economy.mp3": ("河南经济广播（本地）", "https://satellitepull.cnr.cn/live/wxhnjjgb/playlist.m3u8", "Business,News", "ZH"),
    "/hb-economy.mp3": ("湖北经济广播（本地）", "https://satellitepull.cnr.cn/live/wx32hubjjgb/playlist.m3u8", "Business,News", "ZH"),
    "/gd-zhujiang.mp3": ("广东珠江经济台（本地）", "https://satellitepull.cnr.cn/live/wxgdzjjjt/playlist.m3u8", "Business,News", "ZH"),
    "/gx-economy.mp3": ("广西经济广播（本地）", "https://satellitepull.cnr.cn/live/wx32gxjjgb/playlist.m3u8", "Business,News", "ZH"),
    "/cq-economy.mp3": ("重庆经济广播（本地）", "https://satellitepull.cnr.cn/live/wxcqjjgb/playlist.m3u8", "Business,News", "ZH"),
    "/gz-economy.mp3": ("贵州经济广播（本地）", "https://satellitepull.cnr.cn/live/wx32gzjjgb/playlist.m3u8", "Business,News", "ZH"),
    "/yn-economy.mp3": ("云南经济广播（本地）", "https://satellitepull.cnr.cn/live/wxynjjgb/playlist.m3u8", "Business,News", "ZH"),
    "/shaanxi-economy.mp3": ("陕西经济广播（本地）", "https://satellitepull.cnr.cn/live/wxsxxjjgb/playlist.m3u8", "Business,News", "ZH"),
    "/qh-economy.mp3": ("青海广播电视台经济广播（本地）", "https://satellitepull.cnr.cn/live/wx32qhjjgb/playlist.m3u8", "Business,News", "ZH"),
    # 城市与生活
    "/hebei-life.mp3": ("河北生活广播（本地）", "https://satellitepull.cnr.cn/live/wxhebshgb/playlist.m3u8", "Talk,Local", "ZH"),
    "/js-jinling.mp3": ("江苏金陵之声（本地）", "https://satellitepull.cnr.cn/live/wx32jsqctp/playlist.m3u8", "Talk,Local", "ZH"),
    "/zj-city.mp3": ("浙江城市之声（本地）", "https://satellitepull.cnr.cn/live/wxzjcszs/playlist.m3u8", "Talk,Local", "ZH"),
    "/ah-life.mp3": ("安徽生活广播（本地）", "https://satellitepull.cnr.cn/live/wxahshgb/playlist.m3u8", "Talk,Local", "ZH"),
    "/fj-city.mp3": ("福建都市广播（本地）", "https://satellitepull.cnr.cn/live/wx32fjdndsgb/playlist.m3u8", "Talk,Local", "ZH"),
    "/hunan-xiaoxiang.mp3": ("湖南电台潇湘之声（本地）", "https://satellitepull.cnr.cn/live/wx32hunyygb/playlist.m3u8", "Talk,Local", "ZH"),
    "/gd-city.mp3": ("广东城市之声（本地）", "https://satellitepull.cnr.cn/live/wxgdcszs/playlist.m3u8", "Talk,Local", "ZH"),
    "/gd-nanyue.mp3": ("广东南粤之声（本地）", "https://satellitepull.cnr.cn/live/wxnyzs/playlist.m3u8", "Talk,Local", "ZH"),
    "/gd-life.mp3": ("广东南方生活广播（本地）", "https://satellitepull.cnr.cn/live/wxgdnfshgb/playlist.m3u8", "Talk,Local", "ZH"),
    "/gx-life.mp3": ("广西教育生活广播（本地）", "https://satellitepull.cnr.cn/live/wx32gbjyshgb/playlist.m3u8", "Talk,Local", "ZH"),
    "/cq-city.mp3": ("重庆都市广播（本地）", "https://satellitepull.cnr.cn/live/wxcqdsgb/playlist.m3u8", "Talk,Local", "ZH"),
    "/gz-city.mp3": ("贵州都市广播（本地）", "https://satellitepull.cnr.cn/live/wx32gzqcgb/playlist.m3u8", "Talk,Local", "ZH"),
    "/xz-city.mp3": ("西藏都市生活广播（本地）", "https://satellitepull.cnr.cn/live/wxxzdsshgb/playlist.m3u8", "Talk,Local", "ZH"),
    "/gs-city.mp3": ("甘肃都市调频（本地）", "https://satellitepull.cnr.cn/live/wxgsdstb/playlist.m3u8", "Talk,Local", "ZH"),
    "/gs-yellowriver.mp3": ("甘肃黄河之声（本地）", "https://satellitepull.cnr.cn/live/wxgshhzs/playlist.m3u8", "Talk,Local", "ZH"),
    "/sh-dongfang.mp3": ("上海东方广播电台（本地）", "https://satellitepull.cnr.cn/live/wx32dfgbdt/playlist.m3u8", "Talk,Local", "ZH"),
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
            CURL, "-q", "--silent", "--fail", "--compressed", "--noproxy", "*",
            "--max-filesize", "2000000", "--max-time", "8", "--proto", "=https",
            "--header", "Content-Type: application/json", "--data", "{}", LIST_URL,
            stdout=aio.subprocess.PIPE, stderr=aio.subprocess.DEVNULL, **PROC)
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

def find_ffmpeg():
    if WINDOWS:
        root = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
        links = Path(os.environ["LOCALAPPDATA"]) / "Microsoft/WinGet/Links"
        for path in (root / "ffmpeg.exe", links / "ffmpeg.exe"):
            if path.is_file():
                return str(path)
    return shutil.which("ffmpeg") or "ffmpeg"


FF = [find_ffmpeg(), "-nostdin", "-hide_banner", "-loglevel", "error"]
ENC = ["-map", "0:a:0", "-vn", "-ac", "2", "-ar", "48000", "-c:a", "libmp3lame",
       "-b:a", "128k", "-reservoir", "0", "-id3v2_version", "0", "-write_xing", "0",
       "-flush_packets", "1", "-f", "mp3", "pipe:1"]
# 5 independent MPEG1 Layer III frames at 48 kHz, 128 kbps.
BLOCK, STEP, START = 1920, 0.120, 100
ACTIVE = set()
SERVING = {}
# Let the decoder see >20 KiB of valid 128k MP3 in the first write.
PRIME = 11
TUNE_GRACE = 0.07
FAST_START = 40       # 4.8 seconds of audio for short live windows
REFILL = 75           # extra reserve after a dropout


def short_window(path):
    return STATIONS[path][1].startswith(("https://satellitepull.cnr.cn/", "https://sk.cri.cn/"))


report = None


def message(info):
    if report is not None:
        report(info)
    elif sys.stdout:
        print(time.strftime("%H:%M:%S"), info, flush=True)

def quiet_block():
    out = subprocess.run(FF + ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                              "-frames:a", "5"] + ENC,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=8, **PROC).stdout
    out = out[:BLOCK]
    if len(out) != BLOCK or any(out[i:i+3] != b"\xff\xfb\x94" for i in range(0, BLOCK, 384)):
        raise RuntimeError("无法初始化 MP3 编码器")
    return out

def source_command(url, quick=False):
    probe = ["-analyzeduration", "750000", "-probesize", "65536"] if quick else []
    # The Windows build uses Schannel. Apple/Homebrew builds use a PEM bundle.
    trust = [] if WINDOWS else ["-ca_file", "/etc/ssl/cert.pem"]
    return FF + probe + trust + ["-protocol_whitelist", "https,tls,tcp", "-tls_verify", "1",
                 "-rw_timeout", "12000000",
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
            # On a retry, allow full input probing for unusual streams.
            proc = await aio.create_subprocess_exec(*source_command(url, short_window(path) and delay == 1),
                        stdout=aio.subprocess.PIPE, stderr=aio.subprocess.DEVNULL, **PROC)
            try:
                while True:
                    data = await aio.wait_for(proc.stdout.readexactly(BLOCK), 16)
                    await queue.put(data)
                    delay = 1
            finally:
                await cleanup(proc)
        except (OSError, aio.IncompleteReadError, TimeoutError) as err:
            detail = ("读取直播流超时" if isinstance(err, TimeoutError)
                      else "上游音频中断" if isinstance(err, aio.IncompleteReadError)
                      else "直播目录或转码器不可用")
            message(f"{label} {detail}，{delay} 秒后重试。缓冲耗尽时会暂时静音。")
            await aio.sleep(delay)
            delay = min(15, delay * 2)

def make_room():
    # FMOD may open the next station before the previous writer's next 120 ms tick.
    # Only reclaim a closing connection, never evict a healthy reader.
    if len(SERVING) < 4:
        return True
    for task, (previous, stream) in tuple(SERVING.items()):
        if previous.at_eof() or stream.is_closing():
            SERVING.pop(task, None)
            stream.close()
    return len(SERVING) < 4


async def relay(writer, silence, path, started):
    label = STATIONS[path][0]
    queue = aio.Queue(250)
    slot = aio.current_task()
    source = None
    ever_played = False
    playing = False
    threshold = FAST_START if short_window(path) else START
    next_report = started + 4
    try:
        # Avoid launching FFmpeg for a connection abandoned during rapid tuning.
        await aio.sleep(TUNE_GRACE)
        if slot not in SERVING or writer.is_closing():
            return
        source = aio.create_task(produce(queue, path, label))
        due = time.monotonic()
        while slot in SERVING:
            if source.done():
                await source
                return
            now = time.monotonic()
            if not playing and queue.qsize() >= threshold:
                playing = True
                verb = "恢复发送" if ever_played else "开始发送"
                ever_played = True
                message(f"{label} {verb}，已连接 {now-started:.1f} 秒，缓冲 {queue.qsize()*STEP:.1f} 秒。")
            if playing and queue.empty():
                playing = False
                threshold = REFILL if short_window(path) else START
                next_report = now + 5
                message(f"{label} 缓冲耗尽，正重新缓冲。")
            if not playing and now >= next_report:
                message(f"{label} 仍在等待音频，已缓冲 {queue.qsize()*STEP:.1f}/{threshold*STEP:.1f} 秒。")
                next_report = now + 8
            writer.write(queue.get_nowait() if playing else silence)
            await aio.wait_for(writer.drain(), 5)
            due = max(due + STEP, time.monotonic())
            await aio.sleep(max(0, due - time.monotonic()))
    finally:
        # Release the client before waiting for a possibly slow FFmpeg shutdown.
        SERVING.pop(slot, None)
        writer.close()
        if source is not None:
            source.cancel()
        note = "已发出音频" if ever_played else "尚未发出节目音频"
        message(f"{label} 本机连接结束，持续 {time.monotonic()-started:.1f} 秒，{note}。")
        if source is not None:
            with contextlib.suppress(aio.CancelledError):
                await source


async def client(reader, writer, silence):
    task = aio.current_task()
    ACTIVE.add(task)
    try:
        header = await aio.wait_for(reader.readuntil(b"\r\n\r\n"), 5)
        first = header.split(b"\r\n", 1)[0].decode("ascii", "ignore").split()
        path = first[1].split("?", 1)[0] if len(first) == 3 else ""
        if len(first) != 3 or first[0] not in ("HEAD", "GET") or path not in STATIONS:
            writer.write(b"HTTP/1.0 404 Not Found\r\nContent-Length: 0\r\n\r\n")
        elif first[0] == "GET" and not make_room():
            writer.write(b"HTTP/1.0 503 Busy\r\nContent-Length: 0\r\n\r\n")
            message(f"{STATIONS[path][0]} 未连接，已有四路播放连接。")
        else:
            response = (b"HTTP/1.0 200 OK\r\nContent-Type: audio/mpeg\r\n"
                        b"Cache-Control: no-store\r\nicy-br: 128\r\nConnection: close\r\n\r\n")
            if first[0] == "HEAD":
                writer.write(response)
            else:
                started = time.monotonic()
                SERVING[task] = (reader, writer)
                # Send the headers and valid MP3 frames together, before opening an upstream.
                writer.write(response + silence * PRIME)
                message(f"正在连接 {STATIONS[path][0]}。")
                await relay(writer, silence, path, started)
                return
        await writer.drain()
    except (OSError, TimeoutError, aio.IncompleteReadError, aio.LimitOverrunError):
        pass
    finally:
        SERVING.pop(task, None)
        writer.close()
        ACTIVE.discard(task)


def activated_socket():
    """Adopt exactly the named loopback listener provided by macOS launchd."""
    if sys.platform != "darwin":
        raise ValueError("此模式只适用于 macOS 的按需启动。")
    lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib")
    fds, count = ctypes.POINTER(ctypes.c_int)(), ctypes.c_size_t()
    activate = lib.launch_activate_socket
    activate.argtypes = [ctypes.c_char_p, ctypes.POINTER(type(fds)), ctypes.POINTER(ctypes.c_size_t)]
    activate.restype = ctypes.c_int
    err = activate(b"Radio", ctypes.byref(fds), ctypes.byref(count))
    if err:
        raise OSError(err, os.strerror(err))
    try:
        if count.value != 1:
            for i in range(count.value):
                os.close(fds[i])
            raise ValueError("按需启动的监听端口数量不正确。")
        listener = socket.socket(fileno=fds[0])
    finally:
        lib.free.argtypes = [ctypes.c_void_p]
        lib.free.restype = None
        lib.free(fds)
    if listener.getsockname() != (HOST, PORT):
        listener.close()
        raise ValueError("拒绝本机回环地址以外的监听请求。")
    return listener


async def main(activated=False, closing=None, ready=None, idle_seconds=45):
    stop = aio.Event()
    if not WINDOWS:
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            aio.get_running_loop().add_signal_handler(sig, stop.set)
    silence = quiet_block()
    opts = {"sock": activated_socket()} if activated else {"host": HOST, "port": PORT}
    server = await aio.start_server(lambda r, w: client(r, w, silence), limit=16384, **opts)
    try:
        async with server:
            if ready:
                ready()
            message(f"电台已就绪，共 {len(STATIONS)} 个频道（快速起播版）。")
            if not activated and closing is None:
                print("请保持此窗口打开。选台后请等待“开始发送”。只在收听时联网，网络中断时会重试。")
                for path, (label, _, _, _) in STATIONS.items():
                    print(f"  {label}  http://{HOST}:{PORT}{path}")
                print("停止收听后按 Control+C 退出。", flush=True)
                await stop.wait()
            else:
                empty_since = time.monotonic()
                while not stop.is_set() and not (closing and closing.is_set()):
                    if ACTIVE:
                        empty_since = time.monotonic()
                    elif activated and time.monotonic() - empty_since >= idle_seconds:
                        break
                    await aio.sleep(0.25 if closing else 1)
    finally:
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


def win_folder(code):
    buf = ctypes.create_unicode_buffer(32768)
    if ctypes.windll.shell32.SHGetFolderPathW(None, code, None, 0, buf) or not buf.value:
        raise OSError("无法定位 Windows 用户文件夹，请手动选择电台清单。")
    return Path(buf.value)


def game_file(selection):
    root = Path.home()
    name = "live_streams.sii"
    locations = {
        "crossover": root / "Documents/Euro Truck Simulator 2" / name,
        "mac": root / "Library/Application Support/Euro Truck Simulator 2" / name,
    }
    if WINDOWS:
        locations = {} if selection and selection != "windows" else {
            "windows": win_folder(5) / "Euro Truck Simulator 2" / name}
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
    if WINDOWS:
        running = subprocess.check_output([str(SYSTEM / "tasklist.exe"), "/FO", "CSV", "/NH"],
                                          timeout=12, **PROC)
        if b'"eurotrucks2.exe"' in running.lower():
            raise ValueError("欧卡 2 还在运行。请正常退出游戏后重试。")
        return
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


def update(path, restore=False, log=print):
    ensure_closed()
    before = path.read_bytes()
    backup = path.with_name("live_streams.sii.ets2-radio.bak")
    if restore:
        if not backup.is_file() or backup.is_symlink():
            raise ValueError("没有找到可用的自动备份。")
        saved = backup.read_bytes()
        if before == saved:
            log("当前清单与备份一致。")
            return
        if merge(saved)[0] != before:
            raise ValueError("电台或收藏已改变，取消恢复以保护你的更改。请手动比对备份。")
        atomic(path, before, saved)
        log("已恢复上次安装前的电台清单。")
        return
    updated, n = merge(before)
    if not n:
        log("频道均已添加，清单保持原样。")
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
    log(f"已新增 {n} 个频道。保留原有电台和收藏，备份位于 {backup}")
    if not WINDOWS:
        log("请打开「欧卡电台稳定版.command」，再到游戏电台收藏中选台。")


def cli():
    if WINDOWS and sys.stdout and not sys.stdout.isatty():
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="欧卡 2 中文电台 · macOS / Windows")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--install", action="store_true", help="备份后添加缺失的频道")
    options.add_argument("--restore", action="store_true", help="安全恢复安装前的清单")
    options.add_argument("--check", action="store_true", help="离线检查编码器与清单")
    options.add_argument("--activation", action="store_true", help=argparse.SUPPRESS)
    options.add_argument("--list", action="store_true", help="列出频道")
    parser.add_argument("--target", help="crossover、mac、windows 或 live_streams.sii 完整路径")
    args = parser.parse_args()
    if args.list:
        for p,(title,_,genre,lang) in STATIONS.items():
            print(title, lang, genre, p)
        return
    if args.restore:
        update(game_file(args.target), True)
        return
    if not shutil.which(FF[0]):
        raise ValueError("未找到 FFmpeg，请先安装 FFmpeg。")
    if args.install or args.check:
        quiet_block()
        if args.install:
            update(game_file(args.target))
        else:
            print(f"MP3 编码器正常，共 {len(STATIONS)} 个频道。未连接电台。")
        return
    aio.run(main(activated=args.activation))


if __name__ == "__main__":
    try:
        cli()
    except KeyboardInterrupt:
        print("电台已停止。")
    except (ValueError, RuntimeError, OSError, EOFError, subprocess.SubprocessError) as exc:
        print(f"无法完成操作。请检查依赖、文件或电台是否已在运行。\n{exc}", file=sys.stderr)
        raise SystemExit(1)
