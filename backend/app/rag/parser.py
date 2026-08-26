"""Parse Lenny transcript markdown files and topic index."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

import yaml

EPISODE_LINK_PATTERN = re.compile(
    r"\]\(\.\./episodes/([^/)]+)/transcript\.md\)",
    re.IGNORECASE,
)


@dataclass
class ParsedEpisode:
    slug: str
    guest: str
    title: str
    description: str | None
    publish_date: date | None
    youtube_url: str | None
    video_id: str | None
    duration_seconds: int | None
    duration: str | None
    view_count: int | None
    channel: str | None
    source_path: str
    transcript: str
    topics: list[str] = field(default_factory=list)


def parse_frontmatter_and_body(content: str) -> tuple[dict, str]:
    parts = content.split("---")
    if len(parts) >= 3:
        metadata = yaml.safe_load(parts[1]) or {}
        body = "---".join(parts[2:]).strip()
        return metadata, body
    return {}, content.strip()


def _parse_date(value: object) -> date | None:
    if value is None:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, str):
        return date.fromisoformat(value[:10])
    return None


def parse_transcript_file(path: Path, slug: str) -> ParsedEpisode:
    content = path.read_text(encoding="utf-8")
    metadata, body = parse_frontmatter_and_body(content)

    guest = str(metadata.get("guest") or slug.replace("-", " ").title())
    title = str(metadata.get("title") or guest)

    return ParsedEpisode(
        slug=slug,
        guest=guest,
        title=title,
        description=metadata.get("description"),
        publish_date=_parse_date(metadata.get("publish_date")),
        youtube_url=metadata.get("youtube_url"),
        video_id=metadata.get("video_id"),
        duration_seconds=metadata.get("duration_seconds"),
        duration=metadata.get("duration"),
        view_count=metadata.get("view_count"),
        channel=metadata.get("channel"),
        source_path=str(path.as_posix()),
        transcript=body,
    )


def parse_topic_index_file(path: Path) -> tuple[str, list[str]]:
    topic_slug = path.stem
    content = path.read_text(encoding="utf-8")
    slugs = EPISODE_LINK_PATTERN.findall(content)
    return topic_slug, slugs


def load_corpus(episodes_dir: Path, index_dir: Path) -> list[ParsedEpisode]:
    topic_map: dict[str, list[str]] = {}
    if index_dir.exists():
        for index_file in sorted(index_dir.glob("*.md")):
            if index_file.name.lower() == "readme.md":
                continue
            topic_slug, slugs = parse_topic_index_file(index_file)
            topic_map[topic_slug] = slugs

    slug_to_topics: dict[str, list[str]] = {}
    for topic_slug, slugs in topic_map.items():
        for slug in slugs:
            slug_to_topics.setdefault(slug, [])
            if topic_slug not in slug_to_topics[slug]:
                slug_to_topics[slug].append(topic_slug)

    parsed: list[ParsedEpisode] = []
    for episode_dir in sorted(episodes_dir.iterdir()):
        if not episode_dir.is_dir():
            continue
        transcript_path = episode_dir / "transcript.md"
        if not transcript_path.exists():
            continue
        slug = episode_dir.name
        episode = parse_transcript_file(transcript_path, slug)
        episode.topics = sorted(slug_to_topics.get(slug, []))
        parsed.append(episode)

    return parsed
