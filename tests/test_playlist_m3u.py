import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from playlist_m3u.fixer import fix_playlist, group_tracks, sort_tracks
from playlist_m3u.id3 import read_id3
from playlist_m3u.m3u import parse, render
from playlist_m3u.cli import main


class M3UParseTests(unittest.TestCase):
    def test_extended_playlist(self):
        text = (
            "#EXTM3U\n"
            "#EXTINF:221,Dream Theater - Pull Me Under\n"
            "dt/pull.mp3\n"
            "#EXTINF:187,Anathema - Electricity\n"
            "an/electricity.mp3\n"
        )
        tracks = parse(text)
        self.assertEqual(len(tracks), 2)
        self.assertEqual(tracks[0].artist, "Dream Theater")
        self.assertEqual(tracks[0].title, "Pull Me Under")
        self.assertEqual(tracks[0].duration, 221.0)
        self.assertEqual(tracks[1].path, "an/electricity.mp3")

    def test_plain_playlist(self):
        tracks = parse("plain1.mp3\nplain2.flac\n")
        self.assertEqual([t.path for t in tracks], ["plain1.mp3", "plain2.flac"])

    def test_title_with_commas_and_dashes(self):
        text = "#EXTINF:200,Artist, Name - Sing - Song\nx.mp3\n"
        tracks = parse(text)
        # the title is everything after the first comma; the artist/title
        # split uses the first " - " separator
        self.assertEqual(tracks[0].title, "Sing - Song")
        self.assertEqual(tracks[0].artist, "Artist, Name")

    def test_attributes_parsed(self):
        text = '#EXTINF:180 id3v2_portable="yes",Song\na.mp3\n'
        tracks = parse(text)
        self.assertEqual(tracks[0].attrs.get("id3v2_portable"), "yes")

    def test_crlf_input(self):
        tracks = parse("#EXTM3U\r\n#EXTINF:1,A - B\r\na.mp3\r\n")
        self.assertEqual(len(tracks), 1)
        self.assertEqual(tracks[0].path, "a.mp3")

    def test_render_roundtrip(self):
        tracks = parse(
            "#EXTM3U\n#EXTINF:221,Dream Theater - Pull Me Under\ndt/pull.mp3\n"
        )
        out = render(tracks)
        again = parse(out)
        self.assertEqual(len(again), 1)
        self.assertEqual(again[0].artist, "Dream Theater")
        self.assertEqual(again[0].title, "Pull Me Under")
        self.assertEqual(again[0].path, "dt/pull.mp3")
        self.assertIn("#EXTINF:221,Dream Theater - Pull Me Under", out)


class Id3Tests(unittest.TestCase):
    def test_v2_text_frames(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        # ID3v2.3 header: "ID3" ver=3 flags=0 size (synchsafe)
        tit2 = b"\x00Seven Mothers"
        tpe1 = b"\x00Nightrun"
        frames = (
            b"TIT2" + struct.pack(">I", len(tit2)) + b"\x00\x00" + tit2
            + b"TPE1" + struct.pack(">I", len(tpe1)) + b"\x00\x00" + tpe1
        )
        size = len(frames)
        synchsafe = bytes([
            (size >> 21) & 0x7F, (size >> 14) & 0x7F,
            (size >> 7) & 0x7F, size & 0x7F,
        ])
        mp3 = b"ID3\x03\x00\x00" + synchsafe + frames + b"\xff\xfb\x90\x00"
        p = Path(d.name) / "song.mp3"
        p.write_bytes(mp3)
        tags = read_id3(str(p))
        self.assertIsNotNone(tags)
        self.assertEqual(tags.title, "Seven Mothers")
        self.assertEqual(tags.artist, "Nightrun")

    def test_v1_footer(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = Path(d.name) / "old.mp3"
        tail = b"TAG" + b"Old Song".ljust(30) + b"Old Band".ljust(30) + b"LP".ljust(30)
        tail += b"\x00" * (128 - len(tail))
        p.write_bytes(b"\xff\xfb\x00\x00" + tail)
        tags = read_id3(str(p))
        self.assertEqual(tags.title, "Old Song")
        self.assertEqual(tags.artist, "Old Band")

    def test_no_tags(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        p = Path(d.name) / "bare.mp3"
        p.write_bytes(b"\xff\xfb\x00\x00" * 100)
        self.assertIsNone(read_id3(str(p)))


class FixerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        (self.dir / "music").mkdir()
        (self.dir / "music" / "a.mp3").write_bytes(b"\xff\xfb" * 50)
        (self.dir / "music" / "sub").mkdir()
        (self.dir / "music" / "sub" / "b.mp3").write_bytes(b"\xff\xfb" * 50)
        self.playlist = self.dir / "list.m3u"

    def test_dead_paths_removed(self):
        self.playlist.write_text(
            "#EXTM3U\na.mp3\ngone.mp3\ngone2.mp3\n", encoding="utf-8"
        )
        tracks = parse(self.playlist.read_text(encoding="utf-8"))
        fixed, report = fix_playlist(tracks, self.playlist, music_root=self.dir / "music")
        self.assertEqual(report.dead, 2)
        self.assertEqual(len(fixed), 1)
        self.assertIn("a.mp3", fixed[0].path)

    def test_relative_rewrite(self):
        self.playlist.write_text("music/a.mp3\n", encoding="utf-8")
        tracks = parse(self.playlist.read_text(encoding="utf-8"))
        fixed, _ = fix_playlist(tracks, self.playlist, music_root=self.dir / "music")
        self.assertEqual(fixed[0].path, "music/a.mp3")

    def test_sort_by_title_needs_titles(self):
        self.playlist.write_text("music/a.mp3\nmusic/sub/b.mp3\n", encoding="utf-8")
        tracks = parse(self.playlist.read_text(encoding="utf-8"))
        tracks = sort_tracks(tracks, "path")
        self.assertEqual([t.path for t in tracks][0], "music/a.mp3")

    def test_group_by_artist(self):
        text = (
            "#EXTM3U\n"
            "#EXTINF:1,A - one\na.mp3\n"
            "#EXTINF:1,B - two\nb.mp3\n"
            "#EXTINF:1,A - three\nc.mp3\n"
        )
        groups = group_tracks(parse(text), "artist")
        self.assertEqual(sorted(groups), ["A", "B"])
        self.assertEqual(len(groups["A"]), 2)

    def test_dedupe(self):
        self.playlist.write_text("music/a.mp3\nmusic/a.mp3\n", encoding="utf-8")
        tracks = parse(self.playlist.read_text(encoding="utf-8"))
        fixed, report = fix_playlist(tracks, self.playlist)
        self.assertEqual(len(fixed), 1)
        self.assertEqual(report.duplicates, 1)

    def test_keep_dead(self):
        self.playlist.write_text("music/a.mp3\ngone.mp3\n", encoding="utf-8")
        tracks = parse(self.playlist.read_text(encoding="utf-8"))
        fixed, report = fix_playlist(
            tracks, self.playlist, check_files=False
        )
        self.assertEqual(len(fixed), 2)
        self.assertEqual(report.dead, 0)


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        (self.dir / "music").mkdir()
        (self.dir / "music" / "a.mp3").write_bytes(b"\xff\xfb" * 50)
        (self.dir / "list.m3u").write_text(
            "#EXTM3U\nmusic/a.mp3\ngone.mp3\n", encoding="utf-8"
        )

    def test_main_writes_fixed_playlist(self):
        from playlist_m3u.cli import main
        rc = main([str(self.dir / "list.m3u"), "--root", str(self.dir / "music")])
        self.assertEqual(rc, 0)
        out = self.dir / "list.fixed.m3u"
        self.assertTrue(out.is_file())
        content = out.read_text(encoding="utf-8")
        self.assertIn("#EXTM3U", content)
        self.assertIn("music/a.mp3", content)
        self.assertNotIn("gone.mp3", content)

    def test_info_mode(self):
        import io
        from contextlib import redirect_stdout
        from playlist_m3u.cli import main
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = main(["--info", str(self.dir / "list.m3u"), "--root", str(self.dir / "music")])
        self.assertEqual(rc, 0)
        self.assertIn("1 kept", buf.getvalue())
        self.assertIn("dead removed", buf.getvalue())

    def test_missing_playlist_exit_1(self):
        rc = main([str(self.dir / "nope.m3u")])
        self.assertEqual(rc, 1)


class TestRepeatedTracks(unittest.TestCase):
    def test_repeats_after_path_rewrite(self):
        with TemporaryDirectory() as folder:
            playlist = Path(folder) / "set.m3u"
            (playlist.parent / "song.mp3").touch()
            text = "song.mp3\n./song.mp3\nsong.mp3\n"
            for check_files in (True, False):
                with self.subTest(check_files=check_files):
                    tracks, report = fix_playlist(
                        parse(text), playlist, dedupe=False, check_files=check_files
                    )
                    self.assertEqual([t.path for t in tracks], ["song.mp3"] * 3)
                    self.assertEqual((report.alive, report.duplicates), (3, 0))
            tracks, report = fix_playlist(parse(text), playlist)
            self.assertEqual(len(tracks), 1)
            self.assertEqual((report.alive, report.duplicates), (1, 2))


if __name__ == "__main__":
    unittest.main()
