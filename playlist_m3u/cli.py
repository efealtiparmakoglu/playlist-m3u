"""CLI for playlist-m3u: fix / sort / group local playlists."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .fixer import fix_playlist, group_tracks
from .id3 import read_id3
from .m3u import parse, render

VERSION = "1.0.0"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="playlist-m3u",
        description="Fix, sort and group local M3U playlists (no streaming).",
    )
    p.add_argument("--version", action="version", version=f"playlist-m3u {VERSION}")
    p.add_argument("playlist", help="M3U/M3U8 file to process")
    p.add_argument("--root", help="music library root for resolving moved files")
    p.add_argument("--info", action="store_true", help="report only, write nothing")
    p.add_argument("-o", "--out", help="output playlist (default: <name>.fixed.m3u)")
    p.add_argument("--keep-dead", action="store_true", help="keep entries whose file is missing")
    p.add_argument("--no-dedupe", action="store_true")
    p.add_argument("--sort", choices=["path", "title", "artist", "duration"])
    p.add_argument("--reverse", action="store_true")
    p.add_argument("--group", choices=["artist", "album"], help="one playlist per group")
    p.add_argument("--group-dir", help="directory for grouped playlists (with --group)")
    p.add_argument("--plain", action="store_true", help="write plain M3U (no #EXTINF)")
    p.add_argument("--tags", action="store_true", help="show ID3 tags found for each track")
    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    playlist = Path(args.playlist)
    if not playlist.is_file():
        print(f"playlist-m3u: no such playlist: {playlist}", file=sys.stderr)
        return 1
    text = playlist.read_text(encoding="utf-8", errors="replace")
    tracks = parse(text)
    music_root = Path(args.root).resolve() if args.root else None

    if args.tags:
        for t in tracks:
            tags = read_id3(t.path if not music_root else str(music_root / t.path))
            if tags:
                print(f"{t.path}: {tags.artist or '?'} — {tags.title or '?'} [{tags.album or '?'}]")
            else:
                print(f"{t.path}: (no tags)")
        return 0

    fixed, report = fix_playlist(
        tracks,
        playlist,
        music_root=music_root,
        sort_key=args.sort,
        reverse=args.reverse,
        dedupe=not args.no_dedupe,
        check_files=not args.keep_dead,
    )

    if args.group:
        by = group_tracks(fixed, args.group)
        gdir = Path(args.group_dir or (playlist.parent / f"{playlist.stem}-groups"))
        gdir.mkdir(parents=True, exist_ok=True)
        for group_name, group_tracks_list in sorted(by.items()):
            safe = "".join(c for c in group_name if c.isalnum() or c in " _-").strip() or "unknown"
            target = gdir / f"{safe}.m3u"
            target.write_text(render(group_tracks_list, extended=not args.plain), encoding="utf-8")
            print(f"{group_name}: {len(group_tracks_list)} track(s) -> {target}")
        return 0

    if args.info:
        print(report.summary())
        for t in fixed:
            print(f"  {t.display_name()}  [{t.path}]")
        return 0

    out = Path(args.out) if args.out else playlist.parent / f"{playlist.stem}.fixed{playlist.suffix}"
    out.write_text(render(fixed, extended=not args.plain), encoding="utf-8")
    print(report.summary())
    print(f"written: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
