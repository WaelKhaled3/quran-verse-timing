# Verse timing tools

A small, dependency-free validator for word-level timings of Qur'an recitation: the data a player
needs to highlight the word being recited, or to stop playback at the end of one word, without
cutting the recording into pieces.

It ships the file format, the schema and the checks — **not** a dataset. See `PROVENANCE.md` for
why, and for how to build your own.

## Requirements

- Python 3.10 or newer. No packages to install.

## Use

```bash
python3 validate_timings.py data/example-timing.json
python3 validate_timings.py my-timings.json --audio 036.mp3 --strict
python3 validate_timings.py my-timings.json --json > report.json
python3 -m unittest -v          # the validator's own checks
```

Exit codes: `0` valid, `1` invalid, `2` the file could not be read. `--audio` also verifies that the
recording you pass is the one the timings claim to describe, by comparing its SHA-256.

## The file format

One file describes one reciter and one surah inside a single continuous recording:

```json
{
  "schema": 1,
  "reader": "reader-id",
  "surah": 36,
  "ayahs": {
    "36:1": {
      "global": 3706,
      "wordCount": 3,
      "source": "https://example.invalid/recitation/036.mp3",
      "sha256": "…64 lowercase hex characters…",
      "listeningReviewed": true,
      "provenance": "where these timings came from",
      "segments": [[0, 1, 0, 600], [1, 2, 600, 1400], [2, 3, 1400, 2400]]
    }
  }
}
```

`segments` holds one entry per word: `[wordIndex, wordNumber, startMs, endMs]`, counting the word
index from zero and the word number from one. `sha256` is the digest of the recording, so a player
can refuse timings that belong to a different file instead of drifting out of sync. The schema is
in `schema/timing.schema.json`.

## What the validator enforces

- The document is schema version 1, with a reader and a surah from 1 to 114.
- Every verse key belongs to that surah and every verse carries a positive `global` index.
- `source` is an https URL and `sha256` is a full lowercase digest.
- `listeningReviewed` is true and `provenance` is not blank: an unreviewed timing is not a timing.
- Segments count from zero and one in order, never start before the previous word ended, never end
  before they start, and every verse spans at least 300 ms.
- With `--audio`, the recording's digest matches the file.
- With `--strict`, every verse also records its `wordCount`.

`coverage()` returns verses, word spans and the covered duration, for a release note or a table.

## Regenerating timings

See `PROVENANCE.md`. The short version: you must have the right to use both the recording and the
timings you derive from it, and a person must listen to the result before it ships.

## Licence

MIT for the code and the schema: see `LICENSE`. See `NOTICE` for what is deliberately absent.
