"""Playlist fixing: dead-path removal, relative-path rewriting, sorting,
ID3-based grouping and deduplication."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .id3 import read_id3
from .m3u import Track


@dataclass
class FixReport:
    total: int = 0
    alive: int = 0
    dead: int = 0
    duplicates: int = 0
    retagged: int = 0  # paths rewritten (moved files re-found)

    def summary(self) -> str:
        return (
            f"{self.total} tracks: {self.alive} kept, {self.dead} dead removed, "
            f"{self.duplicates} duplicates dropped, {self.retagged} retitled"
        )


def resolve_track(track: Track, playlist_dir: Path, music_root: Optional[Path] = None) -> Optional[Path]:
    """Find the file a track points at. Tries:
    1. as written (relative to the playlist)
    2. relative to music_root
    3. by file name, anywhere directly under music_root (one level)
    Returns None when nothing matches.
    """
    p = Path(track.path)
    candidates = [playlist_dir / p]
    if p.is_absolute():
        candidates.append(p)
    if music_root:
        candidates.append(music_root / p)
        candidates.append(music_root / p.name)
    for c in candidates:
        if c.is_file():
            return c
    # last resort: search by file name under music_root (recursive, cached by caller)
    if music_root:
        name = p.name
        for dirpath, _dirs, files in os.walk(music_root):
            if name in files:
                return Path(dirpath) / name
    return None


def dedupe_key(track: Track) -> str:
    return os.path.normcase(track.path.strip())


def sort_tracks(tracks: List[Track], key: str = "path", reverse: bool = False) -> List[Track]:
    """Sort by 'path', 'title', 'artist' or 'duration'."""
    def sort_value(t: Track):
        if key == "title":
            return (t.title or t.display_name()).lower()
        if key == "artist":
            return (t.artist or "").lower()
        if key == "duration":
            return t.duration if t.duration is not None else float("inf")
        return t.path.lower()

    return sorted(tracks, key=sort_value, reverse=reverse)


def group_tracks(tracks: List[Track], by: str = "artist") -> Dict[str, List[Track]]:
    """Group by artist/album (from tags, falling back to EXTINF text)."""
    groups: Dict[str, List[Track]] = {}
    for t in tracks:
        value = None
        if by == "album":
            value = None  # albums need tags; filled in by the caller-provided tags
        value = value or t.artist or "Unknown"
        groups.setdefault(value, []).append(t)
    return groups


def enrich_with_tags(tracks: List[Track]) -> List[Track]:
    """Fill title/artist from ID3 tags when the EXTINF text is missing."""
    for t in tracks:
        if t.title and t.artist:
            continue
        tags = read_id3(t.path)
        if tags is None:
            continue
        if not t.title and tags.title:
            t.title = tags.title
        if not t.artist and tags.artist:
            t.artist = tags.artist
    return tracks


def fix_playlist(
    tracks: List[Track],
    playlist_path: Path,
    music_root: Optional[Path] = None,
    relative: bool = True,
    sort_key: Optional[str] = None,
    reverse: bool = False,
    dedupe: bool = True,
    check_files: bool = True,
) -> Tuple[List[Track], FixReport]:
    """The full pipeline: resolve -> drop dead -> dedupe -> sort -> rewrite."""
    playlist_dir = playlist_path.parent.resolve()
    report = FixReport(total=len(tracks))
    kept: List[Track] = []

    for t in tracks:
        if check_files:
            resolved = resolve_track(t, playlist_dir, music_root)
            if resolved is None:
                report.dead += 1
                continue
        kept.append(t)

    if dedupe:
        unique: List[Track] = []
        seen_norm = set()
        for t in kept:
            key = dedupe_key(t)
            if key in seen_norm:
                report.duplicates += 1
                continue
            seen_norm.add(key)
            unique.append(t)
        kept = unique

    if sort_key:
        kept = sort_tracks(kept, sort_key, reverse)

    # rewrite paths relative to the playlist location
    for t in kept:
        resolved = resolve_track(t, playlist_dir, music_root)
        if resolved and relative:
            try:
                t.path = os.path.relpath(resolved, playlist_dir).replace(os.sep, "/")
            except ValueError:  # different drive on windows
                t.path = str(resolved)
            report.retagged += 1

    if not dedupe:
        report.alive = len(kept)
        return kept, report

    # Different source paths can refer to the same track after rewriting.
    seen_final = set()
    final: List[Track] = []
    for t in kept:
        key = dedupe_key(t)
        if key in seen_final:
            report.duplicates += 1
            continue
        seen_final.add(key)
        final.append(t)
    report.alive = len(final)
    return final, report
