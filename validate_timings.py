#!/usr/bin/env python3
"""Validate a verse-timing file and report its coverage.

A timing file describes, for one reciter and one surah, where each word of each verse starts and
ends inside a single continuous recording. This tool checks the file against the rules a player
needs in order to trust a timing: the file must match the recording it claims, the segments must
cover every word in order without overlap, and every verse must be reviewed by a listener.

Usage:
    python3 validate_timings.py TIMING.json [--audio RECORDING.mp3] [--strict] [--json]

Exit codes: 0 valid, 1 invalid, 2 unreadable file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
MIN_SPAN_MS = 300          # a verse this short cannot be a real spoken verse
MAX_AUDIO_BYTES = 512 * 1024 * 1024


@dataclass
class Problem:
    where: str
    message: str

    def __str__(self) -> str:
        return f"{self.where}: {self.message}"


@dataclass
class Report:
    reader: str = ""
    surah: int = 0
    verses: int = 0
    segments: int = 0
    duration_ms: int = 0
    problems: list[Problem] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def validate(document: Any, audio: Path | None = None, strict: bool = False) -> Report:
    """Check one timing document. Returns a report; ``report.ok`` says whether it may be shipped."""
    report = Report()

    if not isinstance(document, dict):
        report.problems.append(Problem("file", "the document must be a JSON object"))
        return report

    if document.get("schema") != SCHEMA_VERSION:
        report.problems.append(Problem("schema", f"expected schema {SCHEMA_VERSION}, got {document.get('schema')!r}"))
    reader = document.get("reader")
    if not isinstance(reader, str) or not reader.strip():
        report.problems.append(Problem("reader", "reader must be a non-empty identifier"))
    else:
        report.reader = reader.strip()
    surah = document.get("surah")
    if not _is_int(surah) or not 1 <= surah <= 114:
        report.problems.append(Problem("surah", "surah must be an integer from 1 to 114"))
    else:
        report.surah = surah

    ayahs = document.get("ayahs")
    if not isinstance(ayahs, dict) or not ayahs:
        report.problems.append(Problem("ayahs", "ayahs must be a non-empty object keyed by surah:ayah"))
        return report

    last_end = 0
    for key in sorted(ayahs, key=_ayah_sort_key):
        entry = ayahs[key]
        where = f"ayahs[{key}]"
        if not isinstance(entry, dict):
            report.problems.append(Problem(where, "each ayah must be an object"))
            continue
        prefix, _, verse = key.partition(":")
        if not (_is_int(int(prefix)) if prefix.isdigit() else False) or not verse.isdigit():
            report.problems.append(Problem(where, "the key must look like surah:ayah"))
            continue
        if report.surah and int(prefix) != report.surah:
            report.problems.append(Problem(where, f"belongs to surah {prefix}, not {report.surah}"))

        global_index = entry.get("global")
        if not _is_int(global_index) or global_index <= 0:
            report.problems.append(Problem(where, "global must be the positive index of the verse in the whole book"))

        digest = entry.get("sha256")
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            report.problems.append(Problem(where, "sha256 must be the lowercase hex digest of the recording"))

        source = entry.get("source")
        if not isinstance(source, str) or not source.startswith("https://"):
            report.problems.append(Problem(where, "source must be the https URL the recording was taken from"))

        if entry.get("listeningReviewed") is not True:
            report.problems.append(Problem(where, "listeningReviewed must be true: a listener has to confirm the spans"))

        provenance = entry.get("provenance")
        if not isinstance(provenance, str) or not provenance.strip():
            report.problems.append(Problem(where, "provenance must say where these timings came from"))

        segments = entry.get("segments")
        if not isinstance(segments, list) or not segments:
            report.problems.append(Problem(where, "segments must be a non-empty list"))
            continue
        report.segments += len(segments)
        previous_end = last_end
        for position, segment in enumerate(segments):
            spot = f"{where}.segments[{position}]"
            if not isinstance(segment, list) or len(segment) != 4 or not all(_is_int(v) for v in segment):
                report.problems.append(Problem(spot, "a segment is [wordIndex, wordNumber, startMs, endMs]"))
                continue
            index, number, start, end = segment
            if index != position or number != position + 1:
                report.problems.append(Problem(spot, "word index and number must count from zero and one in order"))
            if start < previous_end:
                report.problems.append(Problem(spot, f"starts at {start}ms, before the previous word ended at {previous_end}ms"))
            if end <= start:
                report.problems.append(Problem(spot, f"ends at {end}ms, not after its start at {start}ms"))
            previous_end = end
        if previous_end > last_end:
            last_end = previous_end
        first_start = segments[0][2] if isinstance(segments[0], list) and len(segments[0]) == 4 else 0
        if previous_end - first_start < MIN_SPAN_MS:
            report.problems.append(Problem(where, f"the verse spans {previous_end - first_start}ms, too short to be spoken"))

        if strict and not entry.get("wordCount"):
            report.problems.append(Problem(where, "strict mode wants wordCount recorded with the segments"))

    report.verses = len(ayahs)
    report.duration_ms = last_end

    if audio is not None:
        if not audio.is_file():
            report.problems.append(Problem("audio", f"{audio} is not a file"))
        elif audio.stat().st_size > MAX_AUDIO_BYTES:
            report.problems.append(Problem("audio", "the recording is larger than this tool will hash"))
        else:
            actual = _sha256(audio)
            declared = {entry.get("sha256") for entry in ayahs.values() if isinstance(entry, dict)}
            if declared and actual not in declared:
                report.problems.append(Problem("audio", "the recording does not match the sha256 in the file: these timings belong to another file"))

    return report


def _ayah_sort_key(key: str) -> tuple[int, int]:
    prefix, _, verse = key.partition(":")
    try:
        return int(prefix), int(verse)
    except ValueError:
        return 10**6, 10**6


def coverage(document: dict) -> dict[str, Any]:
    """What the file actually covers, for a release note or a coverage table."""
    ayahs = document.get("ayahs") or {}
    return {
        "reader": document.get("reader"),
        "surah": document.get("surah"),
        "verses": len(ayahs),
        "segments": sum(len(v.get("segments") or []) for v in ayahs.values() if isinstance(v, dict)),
        "duration_ms": max(
            (seg[-1] for v in ayahs.values() if isinstance(v, dict) for seg in (v.get("segments") or []) if isinstance(seg, list) and len(seg) == 4),
            default=0,
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate a verse-timing file.")
    parser.add_argument("timing", type=Path, help="the timing JSON file")
    parser.add_argument("--audio", type=Path, default=None, help="the recording the timings claim to describe")
    parser.add_argument("--strict", action="store_true", help="also require wordCount on every verse")
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    args = parser.parse_args(argv)

    try:
        document = json.loads(args.timing.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        print(f"cannot read {args.timing}: {error}", file=sys.stderr)
        return 2

    report = validate(document, audio=args.audio, strict=args.strict)
    if args.json:
        print(json.dumps(
            {
                "ok": report.ok,
                "coverage": coverage(document) if isinstance(document, dict) else {},
                "problems": [{"where": p.where, "message": p.message} for p in report.problems],
            },
            ensure_ascii=False,
            indent=2,
        ))
    else:
        if report.ok:
            print(f"valid: {report.reader} surah {report.surah}, {report.verses} verses, "
                  f"{report.segments} word spans, {report.duration_ms}ms")
        else:
            print(f"invalid: {len(report.problems)} problem(s)")
            for problem in report.problems:
                print(f"  {problem}")
    return 0 if report.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
