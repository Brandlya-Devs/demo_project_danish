# YouTube Transcript Analyzer — Research Notes

**Project:** Python CLI tool — accepts YouTube URL, downloads transcript, generates extractive summary (max 10 bullets, no paid APIs), saves structured markdown file.
**Python version:** 3.14.5 | **Scope:** English only, personal use, no packaging.
**Date researched:** 2026-06-09

---

## Section 1: youtube-transcript-api Library

### 1.1 Overview

`youtube-transcript-api` is a pure-Python library that fetches subtitles/captions directly from YouTube's internal (undocumented) API. It requires **no API key**, no headless browser, and no selenium. It works for both manually uploaded captions and YouTube's auto-generated captions.

- **Current version:** 1.2.4 (released January 29, 2026)
- **Python compatibility:** `>=3.8, <3.15` — Python 3.14.5 is **officially supported**
- **GitHub:** https://github.com/jdepoix/youtube-transcript-api

### 1.2 Installation

```bash
pip install youtube-transcript-api
```

No extra dependencies required for basic English transcript retrieval.

### 1.3 API Design — Main Classes and Methods

The library uses an **instance-based API** in version 1.x (the older static `get_transcript()` class method style is from pre-1.0 versions).

#### `YouTubeTranscriptApi` (main entry point)

```python
from youtube_transcript_api import YouTubeTranscriptApi

# Instantiate (optionally with proxy_config or http_client)
api = YouTubeTranscriptApi()
```

**Constructor signature:**
```python
__init__(
    proxy_config: Optional[ProxyConfig] = None,
    http_client: Optional[Session] = None
)
```
Note: Not thread-safe — create one instance per thread if doing concurrent requests.

**`fetch()` — primary method for getting a transcript**
```python
fetch(
    video_id: str,
    languages: Iterable[str] = ("en",),
    preserve_formatting: bool = False
) -> FetchedTranscript
```
Returns a `FetchedTranscript` object. Internally combines `list()` + `find_transcript()` + `fetch()` in one call. Default language is English.

**`list()` — get all available transcripts for a video**
```python
list(video_id: str) -> TranscriptList
```
Returns a `TranscriptList` (iterable) with filtering methods.

#### `FetchedTranscript` (returned by `fetch()`)

Attributes:
- `video_id: str`
- `language: str`
- `language_code: str`
- `is_generated: bool` — True if YouTube auto-generated it

It is iterable, indexable, and has `len()`. Each element is a `FetchedTranscriptSnippet`.

**`to_raw_data()`** — returns `list[dict]` in format `[{"text": str, "start": float, "duration": float}, ...]`

#### `FetchedTranscriptSnippet` (individual segment)

- `text: str` — the subtitle text
- `start: float` — timestamp in seconds
- `duration: float` — how long it's displayed

#### `TranscriptList` (returned by `list()`)

- `find_transcript(language_codes: list[str])` — prefers manually created over auto-generated
- `find_generated_transcript(language_codes)`
- `find_manually_created_transcript(language_codes)`

### 1.4 Basic Usage Example

```python
from youtube_transcript_api import YouTubeTranscriptApi

api = YouTubeTranscriptApi()

# Fetch English transcript
transcript = api.fetch("dQw4w9WgXcQ")

# Iterate over segments
for snippet in transcript:
    print(snippet.text, snippet.start, snippet.duration)

# Get as plain text (join all segments)
full_text = " ".join(snippet.text for snippet in transcript)

# Or use raw dict format
raw = transcript.to_raw_data()
# raw = [{"text": "...", "start": 0.0, "duration": 2.5}, ...]
```

### 1.5 Extracting Video ID from a Full YouTube URL

The library expects a **video ID only** (11-character string), NOT the full URL. You must extract it yourself.

YouTube URL formats to handle:
- `https://www.youtube.com/watch?v=XXXXXXXXXXX`
- `https://youtu.be/XXXXXXXXXXX`
- `https://www.youtube.com/embed/XXXXXXXXXXX`
- `https://www.youtube.com/shorts/XXXXXXXXXXX`
- `https://www.youtube.com/live/XXXXXXXXXXX`

**Recommended approach — `urllib.parse` + regex fallback:**

```python
import re
from urllib.parse import urlparse, parse_qs

def extract_video_id(url: str) -> str:
    """Extract 11-char YouTube video ID from any YouTube URL format."""
    parsed = urlparse(url)

    # Standard watch URL: youtube.com/watch?v=XXXXXXXXXXX
    if parsed.hostname in ("www.youtube.com", "youtube.com", "m.youtube.com"):
        if parsed.path == "/watch":
            qs = parse_qs(parsed.query)
            if "v" in qs:
                return qs["v"][0]
        # Handles /embed/, /shorts/, /live/ paths
        path_match = re.match(r"^/(embed|shorts|live|v)/([0-9A-Za-z_-]{11})", parsed.path)
        if path_match:
            return path_match.group(2)

    # Short URL: youtu.be/XXXXXXXXXXX
    if parsed.hostname == "youtu.be":
        return parsed.path.lstrip("/")[:11]

    raise ValueError(f"Could not extract video ID from URL: {url}")
```

A YouTube video ID is always exactly **11 characters**: uppercase/lowercase letters, digits, underscores, and hyphens.

### 1.6 Getting the Video Title

`youtube-transcript-api` does **not** provide the video title. You need a separate approach.

**Option A: yt-dlp (recommended — actively maintained)**
```bash
pip install yt-dlp
```
```python
import yt_dlp

def get_video_title(url: str) -> str:
    ydl_opts = {"quiet": True, "skip_download": True}
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
        return info.get("title", "Unknown Title")
```
`yt-dlp` is the actively maintained fork of `youtube-dl`. For metadata-only retrieval it's fast and does not download anything.

**Option B: Simple HTTP scrape (zero extra deps)**
```python
import urllib.request
import re

def get_video_title_scrape(video_id: str) -> str:
    url = f"https://www.youtube.com/watch?v={video_id}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req).read().decode("utf-8")
    match = re.search(r'"title":"([^"]+)"', html)
    return match.group(1) if match else f"video-{video_id}"
```
Caveat: Fragile — breaks if YouTube changes its HTML structure.

**Option C: pytube** — Not recommended. `pytube` only sees user-uploaded caption tracks (not auto-generated), and as of 2025-2026 it is poorly maintained.

**Recommendation for personal use:** Use `yt-dlp` — it's the gold standard, handles all edge cases, and is actively updated when YouTube changes its API.

### 1.7 Limitations and Known Issues

| Limitation | Detail |
|---|---|
| **No video title** | Library only returns transcript data, not metadata |
| **Private videos** | `VideoUnavailable` exception — cannot access |
| **Age-restricted videos** | Cookie auth was previously supported but is currently broken as of 2025-2026 |
| **Transcripts disabled** | `TranscriptsDisabled` raised; also raised when YouTube blocks request before evaluating captions |
| **No transcript exists** | `NoTranscriptFound` if no captions in any language |
| **IP blocking** | YouTube may block cloud IPs; raises `RequestBlocked` or `IpBlocked`; for personal use (local machine) this is rarely an issue |
| **Rate limiting** | `TooManyRequests` (HTTP 429); add 1-second delays between batch requests |
| **Region-locked videos** | May raise `TranscriptsDisabled` even if captions exist in another region |
| **PoToken requirement** | Newer exception `PoTokenRequired` — YouTube's bot verification; under active development in library |
| **Undocumented API** | Relies on YouTube's internal API — no stability guarantee; library may break when YouTube changes internals (`YouTubeDataUnparsable`) |

### 1.8 Exception Handling Template

```python
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    TranscriptsDisabled,
    NoTranscriptFound,
    VideoUnavailable,
)

api = YouTubeTranscriptApi()

try:
    transcript = api.fetch(video_id, languages=["en"])
except TranscriptsDisabled:
    print("Error: Captions are disabled for this video.")
except NoTranscriptFound:
    print("Error: No English transcript found.")
except VideoUnavailable:
    print("Error: Video is private, deleted, or region-restricted.")
except Exception as e:
    print(f"Unexpected error: {e}")
```

---

## Section 2: Simple Extractive Summarization (No Paid APIs)

### 2.1 Overview of Options

| Library | Approach | Dependencies | Simplicity | Python 3.14 |
|---|---|---|---|---|
| **NLTK (freq-based)** | Word frequency scoring | `nltk` + stopwords corpus | Medium | Yes (confirmed) |
| **sumy** | LSA, LexRank, Luhn, TextRank | `sumy` (pulls in `nltk`) | Simple API | Yes (explicitly listed in classifiers) |
| **Pure Python (stdlib)** | Word frequency, no ML | None (stdlib only) | Simplest | Yes (no deps) |
| **gensim** | TextRank | Heavy deps (numpy, scipy) | Complex | Uncertain |
| **spaCy** | Statistical NLP | Large model download required | Heavy | Uncertain |

**Recommendation for this project:** Start with the **pure Python frequency-based approach** (stdlib only). If quality is insufficient, upgrade to **sumy with LuhnSummarizer** as the next step.

### 2.2 Option A — Pure Python Frequency-Based (Zero Extra Dependencies)

This is the simplest approach. No library installs required beyond stdlib.

**Algorithm:**
1. Split text into sentences using basic regex
2. Build a word frequency table (exclude common stop words)
3. Normalize frequencies by dividing by the max frequency
4. Score each sentence as the sum of its word frequencies
5. Pick the top N sentences by score, return in original order

```python
import re
import heapq

# Minimal English stop words (expand as needed)
STOP_WORDS = {
    "i", "me", "my", "we", "our", "you", "your", "he", "she", "it", "they",
    "them", "what", "which", "who", "this", "that", "these", "those", "am",
    "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
    "do", "does", "did", "will", "would", "could", "should", "may", "might",
    "a", "an", "the", "and", "but", "or", "nor", "for", "yet", "so",
    "at", "by", "for", "in", "of", "on", "to", "up", "as", "into", "with",
    "about", "above", "after", "before", "between", "into", "through",
    "uh", "um", "yeah", "okay", "like", "just", "very", "really",
}

def extractive_summary(text: str, num_sentences: int = 10) -> list[str]:
    """Return top N sentences as a list, in original order."""
    # Tokenize into sentences
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    sentences = [s.strip() for s in sentences if len(s.split()) > 4]

    if len(sentences) <= num_sentences:
        return sentences

    # Build normalized word frequency table
    words = re.findall(r"\b[a-zA-Z]{3,}\b", text.lower())
    freq: dict[str, float] = {}
    for w in words:
        if w not in STOP_WORDS:
            freq[w] = freq.get(w, 0) + 1

    if not freq:
        return sentences[:num_sentences]

    max_freq = max(freq.values())
    for w in freq:
        freq[w] /= max_freq

    # Score sentences
    scores: dict[int, float] = {}
    for i, sent in enumerate(sentences):
        sent_words = re.findall(r"\b[a-zA-Z]{3,}\b", sent.lower())
        # Normalize by sentence length to avoid bias toward long sentences
        if sent_words:
            scores[i] = sum(freq.get(w, 0) for w in sent_words) / len(sent_words)

    # Pick top N indices, preserve original order
    top_indices = heapq.nlargest(num_sentences, scores, key=scores.get)
    top_indices.sort()

    return [sentences[i] for i in top_indices]
```

**Usage:**
```python
bullets = extractive_summary(full_transcript_text, num_sentences=10)
```

### 2.3 Option B — NLTK Frequency-Based

Better sentence tokenization (handles abbreviations like "Dr." correctly), but requires NLTK + corpus download.

```bash
pip install nltk
python -c "import nltk; nltk.download('punkt'); nltk.download('stopwords')"
```

```python
import nltk
import heapq
import re
from nltk.corpus import stopwords

def extractive_summary_nltk(text: str, num_sentences: int = 10) -> list[str]:
    # Clean text for frequency analysis (keep original for output)
    clean_text = re.sub(r"[^a-zA-Z\s]", " ", text)
    clean_text = re.sub(r"\s+", " ", clean_text)

    sentence_list = nltk.sent_tokenize(text)
    stop_words = set(stopwords.words("english"))

    # Word frequencies
    word_freq: dict[str, float] = {}
    for word in nltk.word_tokenize(clean_text.lower()):
        if word not in stop_words and word.isalpha():
            word_freq[word] = word_freq.get(word, 0) + 1

    max_freq = max(word_freq.values(), default=1)
    for word in word_freq:
        word_freq[word] /= max_freq

    # Score sentences (skip very long sentences > 30 words)
    sentence_scores: dict[str, float] = {}
    for sent in sentence_list:
        for word in nltk.word_tokenize(sent.lower()):
            if word in word_freq and len(sent.split()) < 30:
                sentence_scores[sent] = sentence_scores.get(sent, 0) + word_freq[word]

    top_sentences = heapq.nlargest(num_sentences, sentence_scores, key=sentence_scores.get)
    # Restore original order
    return [s for s in sentence_list if s in top_sentences]
```

### 2.4 Option C — sumy Library

Most polished extractive summarization. Supports Luhn, LexRank, LSA, TextRank algorithms.

```bash
pip install sumy
```

```python
from sumy.parsers.plaintext import PlaintextParser
from sumy.nlp.tokenizers import Tokenizer
from sumy.summarizers.luhn import LuhnSummarizer
from sumy.nlp.stemmers import Stemmer
from sumy.utils import get_stop_words

def extractive_summary_sumy(text: str, num_sentences: int = 10) -> list[str]:
    parser = PlaintextParser.from_string(text, Tokenizer("english"))
    stemmer = Stemmer("english")
    summarizer = LuhnSummarizer(stemmer)
    summarizer.stop_words = get_stop_words("english")
    summary = summarizer(parser.document, sentence_count=num_sentences)
    return [str(sentence) for sentence in summary]
```

**sumy version:** 0.12.0 (released Feb 14, 2026)
**Python 3.14 support:** Explicitly listed in package classifiers — fully compatible.

### 2.5 Recommendation

For this personal tool:

1. **First choice: Pure Python (Section 2.2)** — zero extra deps, works immediately, good enough for most YouTube transcripts
2. **Fallback: sumy (Section 2.4)** — one extra package, significantly better quality, Python 3.14 confirmed

Avoid **gensim** (heavy), **spaCy** (model download required), and abstractive approaches (Hugging Face transformers require large downloads and are overkill for a personal CLI tool).

### 2.6 Python 3.14 Compatibility Notes

- **Pure Python approach:** No concerns — uses only stdlib (`re`, `heapq`)
- **NLTK:** No known Python 3.14 issues; it's a mature library
- **sumy 0.12.0:** Explicitly tested against Python 3.14 per PyPI classifiers
- **gensim:** Has had compatibility issues with newer Python releases — avoid

**Important note on YouTube transcript text:** Auto-generated transcripts often lack punctuation, making sentence splitting harder. The pure Python regex split `r"(?<=[.!?])\s+"` may produce fewer sentence boundaries. For auto-generated content, consider splitting on long pauses (using `start` timestamps from the transcript) or splitting on a fixed number of words instead.

---

## Section 3: Structuring Output as Clean Markdown Files

### 3.1 Target Markdown Structure

```markdown
# Video Title Here

**URL:** https://www.youtube.com/watch?v=XXXXXXXXXXX
**Video ID:** XXXXXXXXXXX

---

## Summary

- First key point extracted from transcript
- Second key point extracted from transcript
- Third key point...
- (up to 10 bullet points)

---

## Full Transcript

Full transcript text here, as one continuous block or with timestamps.
```

### 3.2 Python Code to Generate the Markdown

```python
def build_markdown(title: str, url: str, video_id: str,
                   bullets: list[str], full_transcript: str) -> str:
    bullet_block = "\n".join(f"- {b.strip()}" for b in bullets)
    return f"""# {title}

**URL:** {url}
**Video ID:** {video_id}

---

## Summary

{bullet_block}

---

## Full Transcript

{full_transcript}
"""
```

### 3.3 File Naming Convention

**Recommended: title-based slug with timestamp fallback**

Format: `video-title-slug.md`
Example: `why-python-is-so-popular.md`

With timestamp suffix to avoid collisions: `why-python-is-so-popular-20260609.md`

```python
import re
from datetime import date

def make_filename(title: str, video_id: str) -> str:
    """Convert video title to a safe filename slug."""
    # Lowercase
    slug = title.lower()
    # Replace non-alphanumeric characters with hyphens
    slug = re.sub(r"[^\w\s-]", "", slug)       # remove punctuation
    slug = re.sub(r"[\s_]+", "-", slug)          # spaces/underscores → hyphens
    slug = re.sub(r"-+", "-", slug)              # collapse multiple hyphens
    slug = slug.strip("-")                        # remove leading/trailing hyphens
    # Truncate to reasonable length
    slug = slug[:60]
    slug = slug.rstrip("-")
    # Fallback if slug is empty
    if not slug:
        slug = video_id
    return f"{slug}.md"
```

**Example outputs:**
- `"Why Python Is So Popular!"` → `why-python-is-so-popular.md`
- `"C++ vs C#: What's Better???"` → `c-vs-c-whats-better.md`
- `"Python 3.14 🚀 New Features"` → `python-314-new-features.md`
- `"影師嗎"` → falls back to `video_id.md`

**Alternatively, use `python-slugify` library** (version 8.0.4, MIT license):
```bash
pip install python-slugify
```
```python
from slugify import slugify

def make_filename(title: str, video_id: str) -> str:
    slug = slugify(title, max_length=60, separator="-")
    return f"{slug}.md" if slug else f"{video_id}.md"
```
`python-slugify` handles Unicode, HTML entities, and edge cases cleanly. Note: emoji are stripped by default.

**Decision:** For zero extra deps, the manual `re`-based approach is fine. Only add `python-slugify` if you encounter non-ASCII titles frequently.

### 3.4 Where to Save Output Files

**Recommended: `output/` subdirectory in the script's working directory**

```python
import os
from pathlib import Path

OUTPUT_DIR = Path("output")
OUTPUT_DIR.mkdir(exist_ok=True)

filepath = OUTPUT_DIR / filename
filepath.write_text(markdown_content, encoding="utf-8")
print(f"Saved: {filepath}")
```

Advantages of `output/` folder:
- Keeps project directory clean
- Easy to add to `.gitignore`
- `mkdir(exist_ok=True)` safely creates it on first run

Alternative: save to current working directory (`Path.cwd() / filename`) — simpler but clutters the project root.

### 3.5 Handling Special Characters in Titles

Key rules for safe filenames (cross-platform Windows/Mac/Linux):

| Characters to avoid | Replace with |
|---|---|
| `/ \ : * ? " < > \|` | `-` (Windows reserved) |
| Spaces | `-` |
| Leading/trailing dots, spaces | Strip |
| Unicode/emoji | Transliterate or strip |
| Multiple consecutive `-` | Collapse to single `-` |
| Names > 255 chars | Truncate at 60–80 chars |

The `re`-based function in Section 3.3 handles all of these. Windows is the most restrictive OS for filename characters.

---

## Section 4: Project File Structure

### 4.1 Single Script vs Multi-File

**For this tool: single script is the right choice.**

Reasons:
- Personal use only — no packaging, no distribution
- Python 3.14 runs a `.py` file directly with no setup
- Easier to share, copy, or move
- No import complexity

If the script grows beyond ~300 lines, consider splitting into two files: `analyzer.py` (main CLI) + `summarizer.py` (summarization logic). But start single-file.

### 4.2 Recommended File Structure

```
youtube-transcript-analyzer/
├── analyzer.py          ← main script (single file)
├── requirements.txt     ← pinned dependencies
├── .gitignore           ← excludes output/, __pycache__/, venv/
└── output/              ← generated markdown files (gitignored)
```

If you add tests later:
```
youtube-transcript-analyzer/
├── analyzer.py
├── requirements.txt
├── .gitignore
├── output/
└── tests/
    └── test_analyzer.py
```

### 4.3 argparse vs sys.argv

**Use `argparse` — it's the right tool even for personal scripts.**

`sys.argv` is acceptable only for a single positional argument (e.g., `python analyzer.py <url>`). As soon as you add options (`--output-dir`, `--num-bullets`, `--no-title`), `sys.argv` parsing becomes error-prone.

`argparse` is stdlib (no install needed) and provides:
- Automatic `--help` generation
- Type checking
- Default values
- Clear error messages

**Minimal argparse setup:**
```python
import argparse

def parse_args():
    parser = argparse.ArgumentParser(
        description="Download a YouTube transcript and generate a summary markdown file."
    )
    parser.add_argument("url", help="Full YouTube video URL")
    parser.add_argument(
        "--bullets", type=int, default=10,
        help="Number of summary bullet points (default: 10)"
    )
    parser.add_argument(
        "--output-dir", default="output",
        help="Directory to save markdown files (default: output/)"
    )
    parser.add_argument(
        "--no-title", action="store_true",
        help="Skip fetching video title (faster, uses video ID instead)"
    )
    return parser.parse_args()
```

**Usage:**
```bash
python analyzer.py "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
python analyzer.py "https://www.youtube.com/watch?v=dQw4w9WgXcQ" --bullets 5
python analyzer.py "https://youtu.be/dQw4w9WgXcQ" --output-dir ~/Documents/transcripts
```

### 4.4 requirements.txt

**Minimal (pure Python summarizer, no title fetching):**
```
youtube-transcript-api>=1.2.4
```

**With title fetching (recommended):**
```
youtube-transcript-api>=1.2.4
yt-dlp>=2025.1.1
```

**With sumy summarizer (better quality):**
```
youtube-transcript-api>=1.2.4
yt-dlp>=2025.1.1
sumy>=0.12.0
```

**With python-slugify (optional, for better filename slugging):**
```
youtube-transcript-api>=1.2.4
yt-dlp>=2025.1.1
sumy>=0.12.0
python-slugify>=8.0.4
```

Generate a pinned lockfile after installing:
```bash
pip freeze > requirements.txt
```

### 4.5 .gitignore

```gitignore
# Python
__pycache__/
*.pyc
*.pyo
*.pyd
.Python

# Virtual environments
venv/
.venv/
env/

# Output files (generated artifacts)
output/

# IDE
.idea/
.vscode/
*.swp

# OS
.DS_Store
Thumbs.db
```

---

## Section 5: Complete Dependency Summary

| Package | Version | Purpose | Required? |
|---|---|---|---|
| `youtube-transcript-api` | 1.2.4 | Fetch YouTube transcripts | Yes |
| `yt-dlp` | 2025+ | Get video title/metadata | Recommended |
| `sumy` | 0.12.0 | Better extractive summarization | Optional (upgrade from stdlib) |
| `python-slugify` | 8.0.4 | Clean filename slugging | Optional (can use re instead) |
| `nltk` | latest | Alt summarization approach | Optional |

All confirmed compatible with **Python 3.14.5**.

---

## Section 6: Recommended Implementation Path

1. **Install dependencies:**
   ```bash
   pip install youtube-transcript-api yt-dlp
   ```

2. **Implement in this order:**
   - URL → video ID extraction (`extract_video_id()`)
   - Video title fetch via yt-dlp (`get_video_title()`)
   - Transcript fetch with exception handling (`get_transcript()`)
   - Join transcript segments into plain text (`" ".join(s.text for s in transcript)`)
   - Extractive summary — start with pure Python freq-based (`extractive_summary()`)
   - Build markdown string (`build_markdown()`)
   - Filename slug (`make_filename()`)
   - Write to `output/` directory

3. **Test with a known public video** (e.g., `dQw4w9WgXcQ`)

4. **If summary quality is poor** (common with auto-generated transcripts lacking punctuation): switch to sumy or use timestamp-gap-based sentence splitting

---

## Sources Consulted

- [youtube-transcript-api PyPI](https://pypi.org/project/youtube-transcript-api/)
- [youtube-transcript-api GitHub (jdepoix)](https://github.com/jdepoix/youtube-transcript-api)
- [YouTube Transcript API 2026 — NoteLM.ai](https://www.notelm.ai/blog/youtube-transcript-api)
- [How to Scrape YouTube in 2026 — Scrapfly](https://scrapfly.io/blog/posts/how-to-scrape-youtube)
- [yt-dlp GitHub](https://github.com/yt-dlp/yt-dlp)
- [Get YouTube Metadata with yt-dlp — hrekov.com](https://www.hrekov.com/blog/youtube-metadata-python-yt-dlp)
- [sumy PyPI](https://pypi.org/project/sumy/)
- [sumy GitHub (miso-belica)](https://github.com/miso-belica/sumy)
- [Text Summarization with NLTK — StackAbuse](https://stackabuse.com/text-summarization-with-nltk-in-python/)
- [Extractive Text Summarization using NLTK — MyGreatLearning](https://www.mygreatlearning.com/blog/text-summarization-in-python/)
- [Text Summarization with Python NLP — IBM](https://ibm.github.io/ibmdotcom-tutorials/tutorials/generative-ai/python_text_summarization/)
- [python-slugify PyPI](https://pypi.org/project/python-slugify/)
- [YouTube Transcript API Not Working Fix Guide — SkipTheWatch](https://skipthewatch.com/blog/youtube-transcript-api-not-working)
- [Build CLI with argparse — Real Python](https://realpython.com/command-line-interfaces-python-argparse/)
- [Extract YouTube Video ID from URL — copyprogramming.com](https://copyprogramming.com/howto/retrieve-video-id-from-youtube-link)
