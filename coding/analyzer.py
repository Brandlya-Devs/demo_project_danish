import argparse
import heapq
import re
import sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs

import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
)

STOP_WORDS = {
    "i", "me", "my", "we", "our", "you", "your", "he", "she", "it", "they",
    "them", "what", "which", "who", "this", "that", "these", "those", "am",
    "is", "are", "was", "were", "be", "been", "being", "have", "has", "had",
    "do", "does", "did", "will", "would", "could", "should", "may", "might",
    "a", "an", "the", "and", "but", "or", "nor", "for", "yet", "so",
    "at", "by", "in", "of", "on", "to", "up", "as", "into", "with",
    "about", "above", "after", "before", "between", "through",
    "uh", "um", "yeah", "okay", "like", "just", "very", "really",
}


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
        help="Skip fetching video title (uses video ID instead)"
    )
    return parser.parse_args()


def extract_video_id(url: str) -> str:
    parsed = urlparse(url)

    if parsed.hostname in ("www.youtube.com", "youtube.com", "m.youtube.com"):
        if parsed.path == "/watch":
            qs = parse_qs(parsed.query)
            if "v" in qs:
                return qs["v"][0]
        path_match = re.match(r"^/(embed|shorts|live|v)/([0-9A-Za-z_-]{11})", parsed.path)
        if path_match:
            return path_match.group(2)

    if parsed.hostname == "youtu.be":
        vid = parsed.path.lstrip("/")[:11]
        if vid:
            return vid

    raise ValueError(f"Could not extract video ID from URL: {url}")


def get_video_title(url: str, video_id: str) -> str:
    try:
        ydl_opts = {"quiet": True, "skip_download": True}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            return info.get("title", video_id)
    except Exception:
        return video_id


def get_transcript(video_id: str):
    api = YouTubeTranscriptApi()
    try:
        return api.fetch(video_id, languages=["en"])
    except TranscriptsDisabled:
        print(f"Error: Captions are disabled for video '{video_id}'.", file=sys.stderr)
        sys.exit(1)
    except NoTranscriptFound:
        print(f"Error: No English transcript found for video '{video_id}'.", file=sys.stderr)
        sys.exit(1)
    except VideoUnavailable:
        print(f"Error: Video '{video_id}' is unavailable (private, deleted, or region-restricted).", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: Unexpected failure fetching transcript: {e}", file=sys.stderr)
        sys.exit(1)


def join_transcript(transcript) -> str:
    return " ".join(snippet.text for snippet in transcript)


def extractive_summary(text: str, num_sentences: int = 10) -> list:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    sentences = [s.strip() for s in sentences if len(s.split()) > 4]

    # Fallback for transcripts lacking punctuation (auto-generated, lyrics, speech)
    if len(sentences) < max(3, num_sentences):
        chunk_size = 30
        words = text.split()
        sentences = [
            " ".join(words[i:i + chunk_size])
            for i in range(0, len(words), chunk_size)
        ]
        sentences = [s for s in sentences if len(s.split()) > 4]

    if len(sentences) <= num_sentences:
        return sentences

    words = re.findall(r"\b[a-zA-Z]{3,}\b", text.lower())
    freq = {}
    for w in words:
        if w not in STOP_WORDS:
            freq[w] = freq.get(w, 0) + 1

    if not freq:
        return sentences[:num_sentences]

    max_freq = max(freq.values())
    for w in freq:
        freq[w] /= max_freq

    scores = {}
    for i, sent in enumerate(sentences):
        sent_words = re.findall(r"\b[a-zA-Z]{3,}\b", sent.lower())
        if sent_words:
            scores[i] = sum(freq.get(w, 0) for w in sent_words) / len(sent_words)

    top_indices = heapq.nlargest(num_sentences, scores, key=scores.get)
    top_indices.sort()
    return [sentences[i] for i in top_indices]


def build_markdown(title: str, url: str, video_id: str, bullets: list, full_transcript: str) -> str:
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


def make_filename(title: str, video_id: str) -> str:
    slug = title.lower()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug)
    slug = slug.strip("-")
    slug = slug[:60].rstrip("-")
    return f"{slug}.md" if slug else f"{video_id}.md"


def save_markdown(content: str, filename: str, output_dir: Path) -> Path:
    output_dir.mkdir(exist_ok=True)
    filepath = output_dir / filename
    filepath.write_text(content, encoding="utf-8")
    print(f"Saved: {filepath}")
    return filepath


def main():
    args = parse_args()

    try:
        video_id = extract_video_id(args.url)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

    title = video_id if args.no_title else get_video_title(args.url, video_id)

    transcript = get_transcript(video_id)
    text = join_transcript(transcript)
    bullets = extractive_summary(text, args.bullets)
    markdown = build_markdown(title, args.url, video_id, bullets, text)
    filename = make_filename(title, video_id)
    save_markdown(markdown, filename, Path(args.output_dir))


if __name__ == "__main__":
    main()
