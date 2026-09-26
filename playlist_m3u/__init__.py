"""playlist-m3u — fix, sort and group local M3U playlists."""

from .m3u import Track, parse, render
from .fixer import FixReport, fix_playlist, group_tracks, sort_tracks
from .id3 import Tags, read_id3

__version__ = "1.0.0"

__all__ = [
    "Track",
    "Tags",
    "FixReport",
    "parse",
    "render",
    "read_id3",
    "fix_playlist",
    "group_tracks",
    "sort_tracks",
    "__version__",
]
