# playlist-m3u

**Fix, sort and group local M3U playlists in Python — dead-path cleanup, ID3-aware titles, zero dependencies, no streaming.**

[![CI](https://github.com/efealtiparmakoglu/playlist-m3u/actions/workflows/ci.yml/badge.svg)](https://github.com/efealtiparmakoglu/playlist-m3u/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org)

```
$ playlist-m3u list.m3u --root ~/music
2 tracks: 2 kept, 1 dead removed, 0 duplicates dropped, 2 retitled
written: list.fixed.m3u

$ playlist-m3u list.fixed.m3u --group artist --group-dir groups/
Beast Brigade: 1 track(s) -> groups/Beast Brigade.m3u
Slow Waves: 1 track(s) -> groups/Slow Waves.m3u
```

Points at your music library root, re-finds every track that moved,
drops the ones that are gone, dedupes and sorts by tags.

## Why playlist-m3u

- **Dead-path cleanup.** Missing files are removed — after trying the
  playlist folder, the library root and a recursive filename search, so
  a relocated library still resolves.
- **ID3-aware.** A hand-rolled ID3v2.3/2.4 (and v1 footer) reader fills
  missing titles/artists; EXTINF `Artist - Title` is split when tags
  are absent.
- **Sort and group.** By path, title, artist or duration; `--group
  artist` writes one playlist per artist.
- **Conservative output.** Extended (#EXTM3U/#EXTINF) or plain M3U,
  paths rewritten relative to the playlist.
- **Zero dependencies.** Pure standard library.

## Usage

```sh
playlist-m3u list.m3u --info                    # report only
playlist-m3u list.m3u --root ~/music            # -> list.fixed.m3u
playlist-m3u list.fixed.m3u --sort artist --group artist
playlist-m3u list.m3u --tags                    # dump ID3 tags
```

Exit codes: 0 ok, 1 input error.

## Known limitations

- Only ID3 title/artist/album text frames are read (no artwork, no
  Vorbis/FLAC tags — those files keep their EXTINF text).
- Non-MP3 files resolve by path but expose no tags.

## Development

```sh
python3 -m unittest discover -s tests
```

18 tests cover EXTINF parsing (attributes, commas, CRLF), rendering
round trips, ID3v2/v1 readers, the fixer pipeline (dead removal,
dedupe, relative rewrite) and CLI behavior.

## License

MIT — see [LICENSE](LICENSE).
