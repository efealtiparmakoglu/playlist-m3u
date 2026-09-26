"""ID3 tag reading (v1 footer + v2 text frames) — just artist/title/album."""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Optional


@dataclass
class Tags:
    title: Optional[str] = None
    artist: Optional[str] = None
    album: Optional[str] = None


def _decode_text(b: bytes) -> str:
    if not b:
        return ""
    if b[0] == 1:  # UTF-16 with BOM
        try:
            return b[1:].decode("utf-16", errors="replace").strip("\x00")
        except UnicodeDecodeError:
            return ""
    if b[0] == 0:  # ISO-8859-1
        return b[1:].decode("latin-1", errors="replace").strip("\x00")
    return b[1:].decode("utf-8", errors="replace").strip("\x00")


def read_id3(path: str) -> Optional[Tags]:
    """Read artist/title/album from ID3v2 (any leading version) or ID3v1."""
    try:
        with open(path, "rb") as f:
            head = f.read(10)
            if head[:3] == b"ID3":
                return _read_v2(path, head, f)
            # ID3v1: last 128 bytes, "TAG" footer
            import os
            size = os.path.getsize(path)
            if size >= 128:
                f.seek(size - 128)
                tail = f.read(128)
                if tail[:3] == b"TAG":
                    return Tags(
                        title=tail[3:33].decode("latin-1", "replace").strip("\x00 "),
                        artist=tail[33:63].decode("latin-1", "replace").strip("\x00 "),
                        album=tail[63:93].decode("latin-1", "replace").strip("\x00 "),
                    )
    except OSError:
        return None
    return None


def _read_v2(path: str, head: bytes, f) -> Optional[Tags]:
    major = head[3]
    flags = head[5]
    size = (head[6] << 21) | (head[7] << 14) | (head[8] << 7) | head[9]
    if size <= 0:
        return None
    body = f.read(size)
    if flags & 0x40:  # extended header: skip its size field
        if len(body) >= 4:
            ext = struct.unpack(">I", body[:4])[0]
            body = body[ext if major == 4 else ext + 4 :]
    tags = Tags()
    pos = 0
    while pos + 10 <= len(body):
        fid = body[pos : pos + 4]
        if not fid or fid == b"\x00\x00\x00\x00":
            break
        if major == 3:
            fsize = struct.unpack(">I", body[pos + 4 : pos + 8])[0]
        else:  # v4: synchsafe
            b4 = body[pos + 4 : pos + 8]
            fsize = (b4[0] << 21) | (b4[1] << 14) | (b4[2] << 7) | b4[3]
        content = body[pos + 10 : pos + 10 + fsize]
        if fid[:1] == b"T" and fid not in (b"TXXX",):
            value = _decode_text(content)
            if fid == b"TIT2":
                tags.title = value
            elif fid == b"TPE1":
                tags.artist = value
            elif fid == b"TALB":
                tags.album = value
        pos += 10 + fsize
    if tags.title or tags.artist or tags.album:
        return tags
    return None
