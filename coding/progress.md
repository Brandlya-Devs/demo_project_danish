# YouTube Transcript Analyzer — Build Progress

## Project
CLI tool (`analyzer.py`) that takes a YouTube URL, downloads a transcript, generates an extractive summary, and saves a structured markdown file.

**Stack:** Python 3.14.5 | `youtube-transcript-api==1.2.4` | `yt-dlp==2026.3.17` | stdlib only

---

## Files Produced

| File | Purpose |
|------|---------|
| `analyzer.py` | Main CLI script |
| `requirements.txt` | Pinned direct + transitive dependencies |
| `.gitignore` | Excludes `output/`, `__pycache__/`, venvs, IDE/OS files |
| `output/rick-astley-never-gonna-give-you-up-official-video-4k-remast.md` | End-to-end test artifact |

---

## Functions Built

### 1. `parse_args()`
Wires up `argparse` with four arguments:
- `url` — positional, required YouTube URL
- `--bullets` — int, default 10, controls summary length
- `--output-dir` — str, default `"output"`, destination folder
- `--no-title` — flag, skips yt-dlp title fetch, uses video ID instead

### 2. `extract_video_id(url)`
Parses all supported YouTube URL formats:
- `https://www.youtube.com/watch?v=VIDEO_ID`
- `https://youtu.be/VIDEO_ID`
- `/embed/VIDEO_ID`, `/shorts/VIDEO_ID`, `/live/VIDEO_ID`, `/v/VIDEO_ID`
- `m.youtube.com` mobile URLs

Raises `ValueError` on unrecognised URLs.

### 3. `get_video_title(url, video_id)`
Uses `yt_dlp.YoutubeDL` with `quiet=True, skip_download=True` to fetch video metadata only. Returns `info["title"]`. Falls back silently to `video_id` on any exception.

### 4. `get_transcript(video_id)`
Calls `YouTubeTranscriptApi().fetch(video_id, languages=["en"])`. Handles three specific error cases with clean `stderr` messages and `sys.exit(1)`:
- `TranscriptsDisabled`
- `NoTranscriptFound`
- `VideoUnavailable`

Generic exceptions also caught and exited cleanly.

### 5. `join_transcript(transcript)`
Joins all `snippet.text` values from the transcript object into a single space-separated string.

### 6. `extractive_summary(text, num_sentences)`
Pure Python frequency-based extractive summarizer:
1. Splits on sentence-ending punctuation (`[.!?]`)
2. **Fallback:** if fewer than `max(3, num_sentences)` sentences found (e.g. auto-generated lyrics/speech with no punctuation), splits into 30-word chunks instead
3. Builds word frequency table, normalizes by max frequency, excludes 73 stop words
4. Scores each sentence by average word frequency
5. Returns top-N sentences via `heapq.nlargest`, preserving original order

### 7. `build_markdown(title, url, video_id, bullets, full_transcript)`
Produces a structured markdown string:
```
# Title
**URL:** ...
**Video ID:** ...
---
## Summary
- bullet 1
- bullet 2
...
---
## Full Transcript
...
```

### 8. `make_filename(title, video_id)`
Slugifies the title: lowercases, strips non-word characters, collapses spaces/underscores to hyphens, truncates to 60 chars, appends `.md`. Falls back to `video_id.md` if slug is empty.

### 9. `save_markdown(content, filename, output_dir)`
Creates `output_dir` if missing (`mkdir(exist_ok=True)`), writes file as UTF-8, prints `Saved: <path>`.

### 10. `main()`
Orchestrates the full pipeline: parse args → extract video ID → fetch title → fetch transcript → join → summarize → build markdown → make filename → save.

---

## Module-Level Constant

**`STOP_WORDS`** — set of 73 common English words filtered out during frequency scoring (articles, pronouns, prepositions, filler words like "uh", "um", "yeah").

---

## Tested and Verified

| Test | Command / Method | Result |
|------|-----------------|--------|
| Full end-to-end run | `python analyzer.py "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --bullets 5` | `Saved: output\rick-astley-never-gonna-give-you-up-official-video-4k-remast.md` ✓ |
| `--help` output | `python analyzer.py --help` | All 4 args shown correctly ✓ |
| Markdown structure | Read generated file | H1 title, URL/ID fields, `---` dividers, 5 bullet summary, full transcript block ✓ |
| Punctuation-free fallback | Rick Astley lyrics transcript | Word-chunk fallback triggered, 5 bullets returned (was 1 before fix) ✓ |
| UTF-8 file output | `filepath.write_text(encoding="utf-8")` | Musical note characters (♪) written correctly ✓ |

---

## Known Behaviours

- **yt-dlp warnings** about JS runtime and ffmpeg are harmless — only metadata is fetched, no download occurs.
- **Windows PowerShell stdout** cannot print Unicode from transcripts directly (cp1252 encoding). The file output is unaffected; only terminal `print()` of raw transcript text fails.
- The tool always fetches English transcripts only (`languages=["en"]`).

---

## Remaining Formal Tests (from original plan)

- [ ] Task 31: Short URL format `https://youtu.be/dQw4w9WgXcQ`
- [ ] Task 33: `--no-title` flag — filename and H1 should use video ID
- [ ] Task 34: `--output-dir custom_out` — file should appear in `custom_out/`
- [ ] Task 35: Invalid URL — clean error message, exit code 1
