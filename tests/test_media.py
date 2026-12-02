"""Real library files, SQLite state, decoder previews and HTTP byte ranges."""
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import threading
import time
from types import SimpleNamespace
import unittest
from unittest import mock

from test_storage import VolumeFixture
from offlinewerk.errors import OfflineError
from offlinewerk.library import CHUNK_SIZE, INDEX, MediaLibrary, byte_range, file_id, open_public, subtitle_vtt
import offlinewerk.library as library_module
from offlinewerk.media_http import handle_get, handle_post, stream
from offlinewerk.manager import Manager
from offlinewerk.platform import AppPlatform, AppState
from offlinewerk.server import Handler, LocalServer
from offlinewerk.storage import register_volume
import offlinewerk.storage as storage_module


class MediaFixture(VolumeFixture):
    def setUp(self):
        super().setUp()
        patcher = mock.patch.object(storage_module.shutil, "disk_usage", return_value=SimpleNamespace(
            total=200 * 1024**3, free=100 * 1024**3, used=100 * 1024**3))
        patcher.start(); self.addCleanup(patcher.stop)
        AppPlatform(self.storage).migrate()
        self.library = MediaLibrary(self.storage)

    def add(self, path, data=b"example"):
        target = self.storage.safe_path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return self.library.register(path)


class LibraryTests(MediaFixture):
    def test_browse_and_status_are_read_only_until_explicit_indexing(self):
        self.storage.safe_path("work/readme.txt").write_text("hello")
        self.assertFalse(self.storage.safe_path(INDEX).exists())
        self.assertEqual(self.library.browse("work")["entries"][0]["name"], "readme.txt")
        self.assertFalse(self.library.status()["ready"])
        self.assertFalse(self.storage.safe_path(INDEX).exists())

    def test_scan_resumes_from_hdd_and_does_not_duplicate_collections(self):
        for i in range(7):
            self.storage.safe_path(f"library/music/song-{i}.mp3").write_bytes(b"audio")
        first = self.library.scan(["library/music"], limit=2)
        self.assertFalse(first["complete"])
        self.assertEqual(first["processed_in_batch"], 2)
        restarted_process = MediaLibrary(self.storage)
        for _ in range(10):
            result = restarted_process.scan(limit=2)
            if result["state"] != "running":
                break
        self.assertTrue(result["complete"])
        self.assertEqual(result["id"], first["id"])
        self.assertEqual(self.library.list(kind="audio")["total"], 7)
        self.assertEqual(self.library.list(kind="audio", limit=2)["next_offset"], 2)
        self.storage.safe_path("library/music/song-0.mp3").unlink()
        self.assertTrue(self.library.scan(["library/music"], limit=100)["complete"])
        self.assertEqual(self.library.list(kind="audio")["total"], 6)

    def test_directory_limits_are_incomplete_and_cancel_preserves_index(self):
        row = self.add("work/keep.mp3")
        for name in ("one.txt", "two.txt", "three.txt"):
            self.storage.safe_path("work/" + name).write_text(name)
        with mock.patch.object(library_module, "MAX_DIRECTORY_ENTRIES", 2):
            result = self.library.scan(["work"], restart=True)
        self.assertEqual(result["state"], "incomplete")
        self.assertFalse(result["complete"])
        self.assertEqual(result["warnings"][0]["code"], "directory_limit")
        self.assertEqual(self.library.get(row["id"])["name"], "keep.mp3")
        result = self.library.scan(["work"], restart=True, limit=1)
        self.assertFalse(result["complete"])
        self.assertEqual(self.library.scan(cancel=True)["state"], "cancelled")
        self.assertEqual(self.library.get(row["id"])["id"], row["id"])

    def test_public_roots_and_connector_files_do_not_expose_private_state(self):
        self.add("apps/cloud/instances/account-one/files/photo.jpg")
        self.assertIn("apps/cloud/instances/account-one/files", [root["path"] for root in self.library.roots()])
        for relative in ("config/rclone.conf", "state/content.json", "security/vault/secret", "recovery/host-binding.json", "apps/cloud/instances/account-one/state.sqlite", "apps/media/state/state.sqlite"):
            self.assert_code("forbidden", self.library.register, relative)
        self.assert_code("unsafe_path", self.library.register, "work/../config/rclone.conf")
        self.storage.safe_path("work/link.txt").symlink_to(self.storage.safe_path("config/rclone.conf"))
        self.assert_code("unsafe_path", self.library.register, "work/link.txt")
        original = self.storage.safe_path("work/original.txt"); original.write_text("private link test")
        os.link(original, self.storage.safe_path("work/hardlink.txt"))
        self.assert_code("unsafe_path", self.library.register, "work/hardlink.txt")

    def test_unicode_search_and_metadata_change_require_refresh(self):
        row = self.add("library/music/Äpfel.mp3", b"old")
        self.assertEqual(self.library.list(query="ÄPFEL", kind="media")["items"][0]["id"], row["id"])
        self.storage.safe_path(row["path"]).write_bytes(b"different content")
        with self.assertRaises(OfflineError) as error:
            with open_public(self.storage, row["path"], row):
                pass
        self.assertEqual(error.exception.code, "stale_index")
        refreshed = self.library.register(row["path"])
        self.assertEqual(refreshed["id"], row["id"])
        with open_public(self.storage, refreshed["path"], refreshed) as (handle, _):
            self.assertEqual(handle.read(), b"different content")

    def test_tampered_cache_cannot_turn_user_files_into_active_web_content(self):
        row = self.add("work/untrusted.txt", b"<script>untrusted</script>")
        with sqlite3.connect(self.storage.safe_path(INDEX)) as connection:
            connection.execute("UPDATE files SET kind='image',mime='text/html' WHERE id=?", (row["id"],))
        self.assert_code("state_corrupt", self.library.get, row["id"])

    def test_resume_playlist_album_and_rebind_are_persistent(self):
        song = self.add("library/music/song.mp3")
        picture = self.add("library/pictures/picture.png")
        self.library.resume(song["id"], 21.5, 120)
        playlist = self.library.save_collection("playlist", "favorites", "Favorites", [song["id"]], expected_revision=0)
        album = self.library.save_collection("album", "photos", "Photos", [picture["id"]], expected_revision=0)
        self.assert_code("revision_conflict", self.library.save_collection, "playlist", "favorites", "Stale", [], expected_revision=0)
        self.assert_code("invalid_request", self.library.save_collection, "album", "wrong", "Wrong", [song["id"]])
        self.assert_code("invalid_request", self.library.resume, song["id"], float("nan"), 120)
        destination = self.base / "new host mount"
        self.mount.rename(destination)
        rebound = register_volume(destination, self.storage.filesystem_uuid, inspector=self.inspector)
        restored = MediaLibrary(rebound)
        self.assertEqual(restored.get(song["id"])["id"], file_id(rebound, song["path"]))
        self.assertEqual(restored.resume(song["id"])["position"], 21.5)
        self.assertEqual(restored.collections("playlist"), [playlist])
        self.assertEqual(restored.collections("album"), [album])

    def test_resume_is_not_applied_to_replaced_content(self):
        row = self.add("library/music/song.mp3", b"one")
        self.library.resume(row["id"], 12, 100)
        self.storage.safe_path(row["path"]).write_bytes(b"new different file")
        self.library.register(row["path"])
        value = self.library.resume(row["id"])
        self.assertTrue(value["stale"])
        self.assertEqual(value["position"], 0)

    def test_text_preview_and_subtitles_are_bounded_and_sanitized(self):
        row = self.add("work/notes.txt", b"x" * (128 * 1024 + 30))
        result = self.library.preview(row["id"])
        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["text"]), 128 * 1024)
        raw = b'1\n00:00:01,000 --> 00:00:03,000\n<b>Hello</b><script>alert(1)</script><img src="https://example.test/x">\n\n2\n00:00:04,000 --> 00:00:05,000\nWorld\n'
        subtitle = self.add("library/videos/film.en.srt", raw)
        video = self.add("library/videos/film.mp4")
        result = self.library.subtitles(subtitle["id"])
        self.assertTrue(result.startswith(b"WEBVTT\n"))
        self.assertIn(b"00:00:01.000 --> 00:00:03.000", result)
        self.assertNotIn(b"<script", result)
        self.assertNotIn(b"https://", result)
        self.assertEqual(self.library.associated_subtitles(video["id"])[0]["id"], subtitle["id"])
        self.assert_code("subtitle_invalid", subtitle_vtt, b"not timed subtitles")

    def test_real_image_thumbnail_is_small_and_hdd_owned(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("python3-pil is required for image thumbnail acceptance")
        path = self.storage.safe_path("library/pictures/photo.png")
        Image.new("RGB", (640, 480), (12, 120, 80)).save(path)
        row = self.library.register("library/pictures/photo.png")
        result = self.library.thumbnail(row["id"])
        self.assertTrue(result["created"])
        cache, _ = self.library.thumbnail_path(row["id"])
        self.assertTrue(cache.is_relative_to(self.storage.root / "apps/media/cache"))
        with Image.open(cache) as image:
            self.assertEqual(image.format, "JPEG")
            self.assertLessEqual(image.width, 360)
            self.assertLessEqual(image.height, 240)
        self.assertFalse(self.library.thumbnail(row["id"])["created"])

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is required for real video thumbnail acceptance")
    def test_real_video_thumbnail_uses_bounded_local_decoder(self):
        path = self.storage.safe_path("library/videos/test.mp4")
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=red:s=64x48:d=0.2", "-threads", "1", "-c:v", "mpeg4", str(path)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=15)
        row = self.library.register("library/videos/test.mp4")
        result = self.library.thumbnail(row["id"])
        self.assertTrue(result["created"])
        thumbnail, _ = self.library.thumbnail_path(row["id"])
        self.assertLess(thumbnail.stat().st_size, 2 * 1024 * 1024)
        self.assertTrue(thumbnail.read_bytes().startswith(b"\xff\xd8"))

    def test_rename_is_non_overwriting_and_does_not_discard_record_references(self):
        row = self.add("library/music/old.mp3", b"preserve")
        playlist = self.library.save_collection("playlist", "keep", "Keep", [row["id"]])
        self.add("library/music/exists.mp3", b"other")
        self.assert_code("destination_exists", self.library.rename, row["id"], "exists.mp3")
        result = self.library.rename(row["id"], "new.mp3")
        self.assertEqual(self.storage.safe_path(result["item"]["path"]).read_bytes(), b"preserve")
        self.assertEqual(self.library.collections("playlist"), [playlist])
        self.assert_code("not_found", self.library.get, row["id"])
        self.assert_code("invalid_path", self.library.rename, result["item"]["id"], "../outside")

    def test_native_launch_accepts_only_fixed_program_and_local_file(self):
        row = self.add("library/music/test.mp3")
        self.assert_code("invalid_request", self.library.native, row["id"], "shell")
        process = mock.Mock()
        process.poll.return_value = 0
        with mock.patch.object(Path, "is_file", return_value=True), mock.patch.dict(os.environ, {"DISPLAY": ":test"}), mock.patch.object(library_module.subprocess, "Popen", return_value=process) as launch:
            result = self.library.native(row["id"], "vlc")
        self.assertTrue(result["accepted"])
        argv = launch.call_args.args[0]
        self.assertEqual(argv[:3], ["/usr/bin/vlc", "--no-one-instance", "--no-metadata-network-access"])
        self.assertEqual(argv[-2:], ["--", str(self.storage.safe_path(row["path"]))])
        self.assertNotIn("shell", launch.call_args.kwargs)
        for variable in ("TMPDIR", "XDG_CONFIG_HOME", "XDG_CACHE_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME"):
            self.assertTrue(Path(launch.call_args.kwargs["env"][variable]).is_relative_to(self.storage.root))


class MediaHTTPTests(MediaFixture):
    def setUp(self):
        super().setUp()
        self.manager = Manager(storage_factory=lambda: self.storage)
        self.server = LocalServer(0, self.manager, "known-media-test-token")
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)
        self.data = bytes(range(256)) * 8192
        self.row = self.add("library/videos/sample.mp4", self.data)

    def close_server(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join(timeout=3)

    def request(self, path, *, headers=None, token=True, body=None, head=False):
        client = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        supplied = {"X-Offlinewerk-Token": self.server.token} if token else {}
        supplied.update(headers or {})
        payload = None
        if body is not None:
            supplied["Content-Type"] = "application/json"; payload=json.dumps(body)
        client.request("HEAD" if head else "POST" if body is not None else "GET", path, body=payload, headers=supplied)
        response = client.getresponse(); result=(response.status,dict(response.getheaders()),response.read());client.close();return result

    def test_cookie_is_read_only_scoped_short_lived_and_tamper_checked(self):
        code, headers, _ = self.request('/api/media/session', body={})
        self.assertEqual(code, 200)
        cookie = headers['Set-Cookie']
        for attribute in ('Path=/stream/', 'HttpOnly', 'SameSite=Strict', 'Max-Age=600'):
            self.assertIn(attribute, cookie)
        lease = cookie.split(';', 1)[0]
        code, _, data = self.request('/stream/'+self.row['id'], token=False, headers={'Cookie':lease,'Range':'bytes=0-9'})
        self.assertEqual(code,206); self.assertEqual(data,self.data[:10])
        self.assertEqual(self.request('/api/media/status',token=False,headers={'Cookie':lease})[0],403)
        self.assertEqual(self.request('/stream/'+self.row['id'],token=False,headers={'Cookie':lease,'Origin':'https://foreign.example'})[0],403)
        self.assertEqual(self.request('/stream/'+self.row['id'],token=False,headers={'Cookie':lease+'x'})[0],403)
        with mock.patch('offlinewerk.server.time.time',return_value=time.time()+601):
            self.assertEqual(self.request('/stream/'+self.row['id'],token=False,headers={'Cookie':lease})[0],403)
        self.assertEqual(self.request('/api/media/session',body={},token=False)[0],403)

    def test_real_range_suffix_open_ended_and_head(self):
        path = "/stream/" + self.row["id"]
        for header, expected, content_range in (
            ("bytes=123-200", self.data[123:201], f"bytes 123-200/{len(self.data)}"),
            ("bytes=-12", self.data[-12:], f"bytes {len(self.data)-12}-{len(self.data)-1}/{len(self.data)}"),
            (f"bytes={len(self.data)-8}-", self.data[-8:], f"bytes {len(self.data)-8}-{len(self.data)-1}/{len(self.data)}"),
        ):
            code, headers, raw=self.request(path,headers={"Range":header})
            self.assertEqual(code,206);self.assertEqual(raw,expected);self.assertEqual(headers["Content-Range"],content_range)
        code,headers,raw=self.request(path,head=True)
        self.assertEqual(code,200);self.assertEqual(raw,b"");self.assertEqual(int(headers["Content-Length"]),len(self.data))

    def test_unsatisfiable_multiple_and_invalid_ranges_return_416(self):
        for value in ("bytes=999999999-", "bytes=50-10", "bytes=1-2,4-5", "nonsense", "bytes=-0"):
            code,headers,body=self.request("/stream/"+self.row["id"],headers={"Range":value})
            self.assertEqual(code,416,value);self.assertEqual(body,b"");self.assertEqual(headers["Content-Range"],f"bytes */{len(self.data)}")
        code,_,body=self.request("/stream/"+self.row["id"],headers={"Range":"bytes=0-4","If-Range":"uncertain-validator"})
        self.assertEqual(code,200);self.assertEqual(body,self.data)

    def test_auth_private_paths_missing_disk_and_large_download_cap(self):
        self.assertEqual(self.request("/stream/"+self.row["id"],token=False)[0],403)
        self.assertEqual(self.request("/stream/"+self.row["id"],headers={"Origin":"https://evil.example"})[0],403)
        self.assertEqual(self.request("/api/media/register",body={"path":"config/rclone.conf"})[0],403)
        self.assertEqual(self.request("/api/media/native",body={"id":self.row["id"],"command":"arbitrary"})[0],400)
        large=self.storage.safe_path("library/videos/large.mp4")
        with large.open("wb") as handle:
            handle.truncate(33*1024*1024)
        row=self.library.register("library/videos/large.mp4")
        code,_,body=self.request("/stream/"+row["id"]+"?download=1")
        self.assertEqual(code,400);self.assertEqual(json.loads(body)["code"],"download_limit")
        self.assertEqual(self.request("/stream/"+row["id"],headers={"Range":"bytes=0-3"})[2],b"\0"*4)
        self.missing=True
        self.assertEqual(self.request("/stream/"+self.row["id"])[0],400)

    def test_http_records_and_preview_follow_real_module_paths(self):
        code,_,body=self.request("/api/media/resume",body={"id":self.row["id"],"position":10,"duration":60})
        self.assertEqual(code,200)
        self.assertEqual(json.loads(self.request("/api/media/"+self.row["id"]+"/resume")[2])["position"],10)
        self.assertEqual(self.request("/api/media/collection",body={"kind":"playlist","id":"demo","title":"Demo","items":[self.row["id"]],"expected_revision":0})[0],200)
        collections=json.loads(self.request("/api/media/collections?kind=playlist")[2])["collections"]
        self.assertEqual(collections[0]["data"]["items"],[self.row["id"]])
        text=self.add("work/demo.txt",b"<script>literal text</script>")
        self.assertEqual(json.loads(self.request("/api/media/"+text["id"]+"/preview")[2])["text"],"<script>literal text</script>")
        code,headers,_=self.request("/stream/"+text["id"]+"?download=1")
        self.assertEqual(code,200);self.assertTrue(headers["Content-Disposition"].startswith("attachment"))

    def test_stream_checks_each_bounded_chunk_and_stops_on_disk_loss(self):
        writes=[]
        def write(data):
            writes.append(len(data));self.missing=True
        fake=SimpleNamespace(command="GET",headers={},_headers=lambda *args:None,send_header=lambda *args:None,end_headers=lambda:None,wfile=SimpleNamespace(write=write))
        try:
            self.assert_code("volume_missing",stream,fake,self.library,self.row["id"])
        finally:
            self.missing=False
        self.assertEqual(writes,[CHUNK_SIZE])


if __name__ == "__main__":
    unittest.main()
