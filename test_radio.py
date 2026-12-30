"""Offline tests. No network, game installation or broadcast required."""
import asyncio
import contextlib
import io
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlparse

radio = runpy.run_path(str(Path(__file__).resolve().with_name("radio.py")))
ctx = radio["client"].__globals__
streams = radio["STATIONS"]
merge = radio["merge"]
empty = b"SiiNunit\n{\nlive_stream_def : .streams {\n# sample\n}\n}\n"
sample = b' stream_data[0]: "http://example.org/test|My Radio|Talk|EN|96|0"'
indexed = empty.replace(b"# sample", b" stream_data: 1\n" + sample).replace(b"\n", b"\r\n")


class CatalogTests(unittest.TestCase):
    def test_metadata(self):
        self.assertEqual(len(streams), 100)
        self.assertEqual(len({v[0] for v in streams.values()}), len(streams))
        self.assertEqual(len({v[1] for v in streams.values()}), len(streams))
        for path, (name, url, genre, lang) in streams.items():
            self.assertRegex(path, r"^/[a-z0-9-]+\.mp3$")
            self.assertNotIn("|", name + genre + lang)
            u = urlparse(url)
            self.assertTrue(u.scheme == "https" and u.hostname.endswith((".cnr.cn", ".cri.cn")))
            self.assertFalse(u.query or u.fragment or u.username or u.password)

    def test_variants_and_reinstall(self):
        free = empty.replace(b"# sample", sample.replace(b"[0]", b"[]"))
        for data in (empty, free, indexed, b"\xef\xbb\xbf" + indexed):
            added, n = merge(data)
            self.assertEqual(n, len(streams))
            self.assertEqual(merge(added), (added, 0))
            self.assertEqual(added.count(b"127.0.0.1:18763"), n)
            if sample in data:
                self.assertIn(sample, added)
                self.assertNotIn(b"\n", added.replace(b"\r\n", b""))
            if data == free:
                self.assertEqual(added.count(b"stream_data[]"), n + 1)

    def test_upgrade_from_v1_1(self):
        # Include a user's own station and a previously unfavorited local station.
        old_paths = list(streams)[:38]
        self.assertEqual(old_paths[-1], "/hubei.mp3")
        rows = [radio["stream_row"](i, p) for i, p in enumerate(old_paths, 1)]
        rows[0] = rows[0].replace(b"|128|1", b"|128|0")
        original = indexed.replace(b"stream_data: 1", b"stream_data: 39")
        original = original.replace(sample, b"\r\n".join([sample, *rows]))
        updated, n = merge(original)
        self.assertEqual(n, 62)
        self.assertIn(b"stream_data: 101", updated)
        self.assertIn(b"\r\n".join([sample, *rows]), updated)
        self.assertEqual(updated.count(radio["URL"]), 100)
        self.assertEqual(merge(updated), (updated, 0))

    def test_partial_and_favorites(self):
        first = radio["stream_row"](0, "/zgzs.mp3").replace(b"|128|1", b"|128|0")
        updated, n = merge(indexed.replace(sample, first))
        self.assertEqual(n, len(streams) - 1)
        self.assertIn(first, updated)
        self.assertEqual(updated.count(b"/zgzs.mp3"), 1)

    def test_reject_malformed(self):
        for data in (b"", b"bad", indexed.replace(b": 1", b": 0"),
                     indexed.replace(b"[0]", b"[3]"), indexed.replace(b"[0]", b"[]")):
            with self.assertRaises(ValueError):
                merge(data)

    def test_backup_and_restore(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(ctx, ensure_closed=lambda: None), \
                contextlib.redirect_stdout(io.StringIO()):
            p = Path(tmp) / "live_streams.sii"
            p.write_bytes(indexed)
            ctx["update"](p)
            after = p.read_bytes()
            ctx["update"](p)
            self.assertEqual(p.read_bytes(), after)
            p.write_bytes(after.replace(b"My Radio", b"Saved change"))
            with self.assertRaises(ValueError):
                ctx["update"](p, True)
            self.assertIn(b"Saved change", p.read_bytes())
            p.write_bytes(after)
            ctx["update"](p, True)
            self.assertEqual(p.read_bytes(), indexed)

    def test_catalog_url_constraint(self):
        base = streams["/cntraffic.mp3"][1]
        def parse(u):
            row = {"other_info11": [{"url": u}]}
            doc = {"data": {"categories": [{"detail": [row]}]}}
            return radio["from_listing"](json.dumps(doc).encode(), base)
        self.assertEqual(parse(base + "?demo=1"), base + "?demo=1")
        for other in ("https://example.org/test.m3u8", base + "2", base + "?a\n", base + "#test"):
            with self.assertRaises(ValueError):
                parse(other)


class Writer:
    def __init__(self):
        self.messages = []
        self.closed = False

    def write(self, data):
        self.messages.append(data)

    async def drain(self):
        pass

    def close(self):
        self.closed = True


class RelayTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_listened_streams(self):
        heard = []
        quiet = b"\x00" * ctx["BLOCK"]
        audio = b"\x01" * ctx["BLOCK"]
        async def fake(queue, path, name):
            heard.append(path)
            for _ in range(ctx["START"]):
                queue.put_nowait(audio)
            await asyncio.Event().wait()
        with patch.dict(ctx, produce=fake, STEP=0, message=lambda s: None):
            for method, path, expected in [("GET", "/invalid", 404), ("POST", "/zgzs.mp3", 404)] + [
                (m, p, 200) for p in streams for m in ("HEAD", "GET")
            ]:
                r, w = asyncio.StreamReader(), Writer()
                r.feed_data(f"{method} {path} HTTP/1.0\r\n\r\n".encode())
                task = asyncio.create_task(ctx["client"](r, w, quiet))
                if expected == 200 and method == "GET":
                    for _ in range(1000):
                        if len(w.messages) > ctx["START"] + 4:
                            break
                        await asyncio.sleep(0)
                    task.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await task
                    self.assertEqual(w.messages.count(audio), ctx["START"])
                    self.assertEqual(w.messages[-1], quiet)
                else:
                    await task
                self.assertTrue(w.closed)
                self.assertIn(str(expected).encode(), w.messages[0])
                self.assertFalse(ctx["ACTIVE"])
        self.assertEqual(heard, list(streams))


if __name__ == "__main__":
    unittest.main()
