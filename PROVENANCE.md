# Provenance and why there is no dataset here

This repository deliberately contains **no verse timings and no recitation audio**. That is a
licensing decision, not an oversight, and it is the first thing a user of this tool needs to know.

## What a timing file is made of

Two separate rights are involved in every entry:

1. **The recording.** The audio belongs to the reciter and to whoever published the recording. Its
   licence decides whether you may redistribute it, and most recitation recordings are published
   without a licence that allows redistribution.
2. **The timing data.** Word-level spans are derived from that recording. Derivative data carries
   the terms of the source it came from. A service that hands out timings may also have its own
   terms for what you do with them, and a service with no stated terms gives you no redistribution
   grant at all.

A timing file therefore cannot be published just because it is "only numbers". Check both, in
writing, before you publish anything.

## What this repository ships instead

- `schema/timing.schema.json` — the format, so any tool can read or write it.
- `validate_timings.py` — the checks that make a file trustworthy.
- `data/example-timing.json` — invented spans for a three-word verse. It describes no recording and
  is marked as illustrative in the file itself.

## Building your own dataset, safely

1. Pick recordings you have the right to use, and note the exact URL and licence of each.
2. Obtain or measure word-level timings for that recording. If a service provides them, read its
   terms first; if it publishes no terms, ask, and do not publish the result until you have an
   answer in writing.
3. Record the recording's SHA-256 in every verse entry, so a player can refuse mismatched audio.
4. Have a person listen to each verse and confirm the spans. Set `listeningReviewed` only after
   that. Timings that were never listened to are estimates, and estimates drift.
5. Run `python3 validate_timings.py your-file.json --audio your-recording.mp3 --strict` before you
   ship it, and keep the report.
6. Publish the licence of your own dataset alongside it, and honour the recording's licence in the
   same breath.

## What this tool will not do

It will not fetch timings for you, will not guess spans from audio, and will not fill in a
`provenance` field on your behalf. Those are the parts that carry the rights and the responsibility.
