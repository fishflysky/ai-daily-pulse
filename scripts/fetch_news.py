#!/usr/bin/env python3
"""Zero-dependency multi-source AI news fetcher with personal-profile relevance ranking.

Free, no-API-key-required sources:
  1. HuggingFace Daily Papers API
  2. Hacker News AI Frontpage + profile-targeted keyword search (Algolia API)
  3. Curated AI RSS / Atom feeds (OpenAI, The Verge AI, TechCrunch AI, Google AI Blog)
  4. Optional arXiv Atom API search when user profile specifies research/technical keywords
  5. Optional custom_rss (from user-profile.local.yaml or CUSTOM_RSS_URLS) & SERPAPI_KEY
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from profile_utils import load_dotenv, load_user_profile

load_dotenv()

USER_AGENT = "AI-Daily-Pulse/2.0 (+https://github.com/fishflysky/ai-daily-pulse)"

DEFAULT_RSS_FEEDS: list[tuple[str, str]] = [
    ("OpenAI News", "https://openai.com/news/rss.xml"),
    ("The Verge AI", "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"),
    ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/"),
    ("Google AI Blog", "https://blog.google/technology/ai/rss/"),
]

AI_KEYWORDS = (
    "ai", "llm", "gpt", "claude", "gemini", "deepseek", "qwen", "agent",
    "openai", "anthropic", "deepmind", "nvidia", "model", "robot", "mcp",
    "reasoning", "diffusion", "multimodal", "transformer", "open-source",
    "whisper", "copilot", "cursor", "人工智能", "大模型", "智能体",
)


def http_get_text(url: str, timeout: int = 10) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, application/rss+xml, application/xml, text/xml, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        encoding = resp.headers.get_content_charset() or "utf-8"
        return raw.decode(encoding, errors="replace")


def strip_html(text: str, max_len: int = 360) -> str:
    cleaned = re.sub(r"<[^>]+>", " ", text or "")
    cleaned = html.unescape(cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_len:
        cleaned = cleaned[: max_len - 1].rstrip() + "…"
    return cleaned


def fetch_hf_daily_papers(limit: int = 8) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    try:
        data = json.loads(http_get_text(f"https://huggingface.co/api/daily_papers?limit={limit}"))
        for entry in data[:limit]:
            paper = entry.get("paper") or {}
            pid = paper.get("id") or ""
            title = (entry.get("title") or paper.get("title") or "").strip()
            summary = strip_html(entry.get("summary") or paper.get("summary") or "")
            upvotes = paper.get("upvotes", 0)
            url = f"https://huggingface.co/papers/{pid}" if pid else ""
            if title and url:
                items.append({
                    "title": title,
                    "url": url,
                    "source": "HuggingFace Daily Papers",
                    "summary": summary,
                    "score": int(upvotes) if isinstance(upvotes, int) else 0,
                    "published": (entry.get("publishedAt") or "")[:10],
                })
    except Exception as exc:
        print(f"[fetch_news] warn: HuggingFace failed: {exc}", file=sys.stderr)
    return items


def fetch_hn_ai(limit: int = 10, extra_keywords: list[str] | None = None) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    since_ts = int((dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=4)).timestamp())

    # 1) General AI frontpage stories
    query = urllib.parse.urlencode({
        "tags": "story",
        "numericFilters": f"created_at_i>{since_ts},points>35",
        "hitsPerPage": 40,
    })
    try:
        data = json.loads(http_get_text(f"https://hn.algolia.com/api/v1/search?{query}"))
        for hit in data.get("hits", []):
            title = (hit.get("title") or "").strip()
            url = (hit.get("url") or "").strip()
            if not url:
                oid = hit.get("objectID")
                url = f"https://news.ycombinator.com/item?id={oid}" if oid else ""
            haystack = f"{title} {url}".lower()
            if title and url and any(k in haystack for k in AI_KEYWORDS):
                items.append({
                    "title": title,
                    "url": url,
                    "source": "Hacker News",
                    "summary": f"HN 热议 ({hit.get('points', 0)} pts, {hit.get('num_comments', 0)} comments)",
                    "score": int(hit.get("points") or 0),
                    "published": (hit.get("created_at") or "")[:10],
                })
            if len(items) >= limit:
                break
    except Exception as exc:
        print(f"[fetch_news] warn: Hacker News failed: {exc}", file=sys.stderr)

    # 2) Targeted profile keyword searches on HN (top 3 user keywords)
    for kw in (extra_keywords or [])[:3]:
        q2 = urllib.parse.urlencode({
            "query": kw,
            "tags": "story",
            "numericFilters": f"created_at_i>{since_ts},points>10",
            "hitsPerPage": 4,
        })
        try:
            d2 = json.loads(http_get_text(f"https://hn.algolia.com/api/v1/search?{q2}", timeout=8))
            for hit in d2.get("hits", []):
                title = (hit.get("title") or "").strip()
                url = (hit.get("url") or "").strip()
                if not url:
                    oid = hit.get("objectID")
                    url = f"https://news.ycombinator.com/item?id={oid}" if oid else ""
                if title and url:
                    items.append({
                        "title": title,
                        "url": url,
                        "source": f"HN · 定向({kw})",
                        "summary": f"命中你的关注词「{kw}」({hit.get('points', 0)} pts)",
                        "score": int(hit.get("points") or 0) + 40,
                        "published": (hit.get("created_at") or "")[:10],
                    })
        except Exception as exc:
            print(f"[fetch_news] warn: HN targeted '{kw}' skipped: {exc}", file=sys.stderr)
    return items


def parse_rss_items(xml_text: str, source_name: str, limit: int = 5) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    root = ET.fromstring(xml_text)

    channel = root.find("channel")
    if channel is not None:
        for node in channel.findall("item")[:limit]:
            title = strip_html(node.findtext("title") or "", max_len=200)
            link = (node.findtext("link") or "").strip()
            desc = strip_html(node.findtext("description") or "")
            pub = (node.findtext("pubDate") or "").strip()
            if title and link:
                items.append({
                    "title": title,
                    "url": link,
                    "source": source_name,
                    "summary": desc,
                    "score": 50,
                    "published": pub[:16],
                })
        return items

    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for entry in root.findall("atom:entry", ns)[:limit]:
        title = strip_html(entry.findtext("atom:title", default="", namespaces=ns), max_len=200)
        link_el = entry.find("atom:link", ns)
        link = (link_el.attrib.get("href") if link_el is not None else "") or ""
        summary = strip_html(
            entry.findtext("atom:summary", default="", namespaces=ns)
            or entry.findtext("atom:content", default="", namespaces=ns)
        )
        pub = (entry.findtext("atom:updated", default="", namespaces=ns) or "")[:10]
        if title and link:
            items.append({
                "title": title,
                "url": link.strip(),
                "source": source_name,
                "summary": summary,
                "score": 50,
                "published": pub,
            })
    return items


def fetch_rss_feeds(feeds: list[tuple[str, str]], per_feed: int = 4) -> list[dict[str, Any]]:
    def _one(name: str, url: str) -> list[dict[str, Any]]:
        try:
            xml_text = http_get_text(url, timeout=8)
            return parse_rss_items(xml_text, name, limit=per_feed)
        except Exception as exc:
            print(f"[fetch_news] warn: RSS '{name}' skipped: {exc}", file=sys.stderr)
            return []

    collected: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(8, max(1, len(feeds)))) as pool:
        futures = [pool.submit(_one, name, url) for name, url in feeds]
        for fut in concurrent.futures.as_completed(futures):
            collected.extend(fut.result())
    return collected


def fetch_serpapi_optional(limit: int = 6) -> list[dict[str, Any]]:
    api_key = os.environ.get("SERPAPI_KEY", "").strip()
    if not api_key:
        return []
    params = urllib.parse.urlencode({
        "engine": "google",
        "q": "AI artificial intelligence latest news breakthroughs release",
        "num": limit,
        "tbs": "qdr:w",
        "hl": "en",
        "api_key": api_key,
    })
    items: list[dict[str, Any]] = []
    try:
        data = json.loads(http_get_text(f"https://serpapi.com/search.json?{params}", timeout=10))
        for r in data.get("organic_results", [])[:limit]:
            title = (r.get("title") or "").strip()
            link = (r.get("link") or "").strip()
            snippet = strip_html(r.get("snippet") or "")
            if title and link:
                items.append({
                    "title": title,
                    "url": link,
                    "source": "SerpAPI Google",
                    "summary": snippet,
                    "score": 60,
                    "published": "",
                })
    except Exception as exc:
        print(f"[fetch_news] warn: SerpAPI failed: {exc}", file=sys.stderr)
    return items


def apply_profile_ranking(items: list[dict[str, Any]], profile: dict[str, Any]) -> list[dict[str, Any]]:
    """Boost items matching user interests/keywords and demote avoid_topics."""
    boost_terms = [
        t.lower()
        for t in (profile.get("search_keywords") or []) + (profile.get("interests") or [])
        if isinstance(t, str) and t.strip()
    ]
    avoid_terms = [
        t.lower()
        for t in (profile.get("avoid_topics") or [])
        if isinstance(t, str) and t.strip()
    ]

    for item in items:
        haystack = f"{item.get('title', '')} {item.get('summary', '')} {item.get('source', '')}".lower()
        matched = [t for t in boost_terms if t in haystack]
        penalized = [t for t in avoid_terms if t in haystack]
        base_score = int(item.get("score") or 0)
        item["matched_interests"] = matched
        item["score"] = base_score + len(matched) * 65 - len(penalized) * 120
    return items


def load_seen_urls(path: Path, keep_days: int = 14) -> dict[str, str]:
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        cutoff = (dt.date.today() - dt.timedelta(days=keep_days)).isoformat()
        return {u: d for u, d in raw.items() if isinstance(d, str) and d >= cutoff}
    except Exception:
        return {}


def save_seen_urls(path: Path, seen: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(seen, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def deduplicate(
    items: list[dict[str, Any]],
    seen: dict[str, str],
    max_items: int = 16,
) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    local_urls: set[str] = set()
    items_sorted = sorted(items, key=lambda x: x.get("score", 0), reverse=True)
    for item in items_sorted:
        url = item["url"].split("#")[0].rstrip("/")
        if url in seen or url in local_urls:
            continue
        local_urls.add(url)
        out.append(item)
        if len(out) >= max_items:
            break
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Fetch fresh AI news ranked by personal profile")
    ap.add_argument("--date", default=dt.date.today().isoformat(), help="Issue date YYYY-MM-DD")
    ap.add_argument("--out", default="", help="Output JSON path (default: data/raw/<date>-news.json)")
    ap.add_argument("--seen-file", default="data/seen_urls.json", help="Deduplication history file")
    ap.add_argument("--profile", default="", help="Optional path to user-profile.local.yaml")
    ap.add_argument("--max-items", type=int, default=16, help="Max news items to keep")
    ap.add_argument("--no-mark-seen", action="store_true", help="Do not update seen_urls.json")
    args = ap.parse_args()

    profile = load_user_profile(args.profile or None)
    profile_keywords = [k for k in (profile.get("search_keywords") or []) if isinstance(k, str) and k.strip()]

    feeds = list(DEFAULT_RSS_FEEDS)
    for idx, u in enumerate(profile.get("custom_rss") or [], 1):
        if isinstance(u, str) and u.strip():
            feeds.append((f"Profile RSS #{idx}", u.strip()))
    extra_rss = os.environ.get("CUSTOM_RSS_URLS", "").strip()
    if extra_rss:
        for idx, raw_url in enumerate(extra_rss.split(","), 1):
            u = raw_url.strip()
            if u:
                feeds.append((f"Custom RSS #{idx}", u))

    raw_items: list[dict[str, Any]] = []
    raw_items.extend(fetch_hf_daily_papers(limit=8))
    raw_items.extend(fetch_hn_ai(limit=10, extra_keywords=profile_keywords))
    raw_items.extend(fetch_rss_feeds(feeds, per_feed=4))
    raw_items.extend(fetch_serpapi_optional(limit=6))

    if profile:
        raw_items = apply_profile_ranking(raw_items, profile)

    seen_path = Path(args.seen_file)
    seen = load_seen_urls(seen_path)
    fresh = deduplicate(raw_items, seen, max_items=args.max_items)
    if not fresh and raw_items:
        fresh = raw_items[: args.max_items]

    if not args.no_mark_seen:
        for item in fresh:
            seen[item["url"].split("#")[0].rstrip("/")] = args.date
        save_seen_urls(seen_path, seen)

    out_path = Path(args.out or f"data/raw/{args.date}-news.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "date": args.date,
        "fetched_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "profile_applied": bool(profile),
        "total_candidates": len(raw_items),
        "count": len(fresh),
        "items": fresh,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"[fetch_news] saved {len(fresh)} fresh items (from {len(raw_items)} candidates, "
        f"profile={'on' if profile else 'off'}) -> {out_path}"
    )


if __name__ == "__main__":
    main()
