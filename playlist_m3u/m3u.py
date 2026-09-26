"""M3U/M3U8 playlist parsing and rendering."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

# EXTINF rest: [duration][ attributes],title   — title may contain commas
EXTINF_RE = re.compile(r"^(?P<dur>-?\d+(?:\.\d+)?)?(?P<attrs>(?:\s+[A-Za-z0-9_-]+=\"[^\"]*\")*)\s*,(?P<title>.*)$")
ARTIST_TITLE_RE = re.compile(r"^(?P<artist>[^-]{1,80}?)\s+-\s(?P<title>.+)$")


@dataclass
class Track:
    path: str  # exactly as written in the playlist
    duration: Optional[float] = None  # seconds, from #EXTINF
    title: Optional[str] = None
    artist: Optional[str] = None  # split from "Artist - Title"
    attrs: dict = field(default_factory=dict)  # EXTINF key=value attributes

    def display_name(self) -> str:
        if self.artist and self.title:
            return f"{self.artist} - {self.title}"
        return self.title or self.path


def _parse_extinf(rest: str) -> Track:
    m = EXTINF_RE.match(rest)
    attrs: dict = {}
    dur: Optional[float] = None
    title = rest
    if m:
        if m.group("dur"):
            try:
                dur = float(m.group("dur"))
            except ValueError:
                pass
        for k, v in re.findall(r'([A-Za-z0-9_-]+)="([^"]*)"', m.group("attrs") or ""):
            attrs[k] = v
        title = m.group("title")
    t = Track(path="", duration=dur, title=title.strip(), attrs=attrs)
    if t.title:
        at = ARTIST_TITLE_RE.match(t.title)
        if at:
            t.artist = at.group("artist").strip()
            t.title = at.group("title").strip()
    return t


def parse(text: str) -> List[Track]:
    """Parse M3U/M3U8 content. Plain (non-extended) lists yield bare tracks."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    tracks: List[Track] = []
    pending: Optional[Track] = None
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#EXTM3U"):
            continue
        if line.startswith("#EXTINF:"):
            pending = _parse_extinf(line[len("#EXTINF:"):])
            continue
        if line.startswith("#"):
            continue  # other directives (#EXTGRP:, #PLAYLIST:) are dropped
        if pending is not None:
            pending.path = line
            tracks.append(pending)
            pending = None
        else:
            tracks.append(Track(path=line))
    return tracks


def render(tracks: List[Track], extended: bool = True) -> str:
    out: List[str] = []
    if extended:
        out.append("#EXTM3U")
    for t in tracks:
        if extended:
            if t.duration is not None:
                dur = str(int(t.duration)) if float(t.duration).is_integer() else str(t.duration)
            else:
                dur = "-1"
            attrs = "".join(f' {k}="{v}"' for k, v in t.attrs.items())
            out.append(f"#EXTINF:{dur}{attrs},{t.display_name()}")
        out.append(t.path)
    return "\n".join(out) + "\n"
