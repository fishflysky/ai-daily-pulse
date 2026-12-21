#!/usr/bin/env python3
"""Export an AI Daily Pulse JSON issue into Obsidian Markdown + collectible Concept Cards.

Compatible with Obsidian wikilinks and Basic Memory (Observations / Relations).
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


def safe_filename(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]+', "-", name).strip() or "未命名概念"


def render_daily_markdown(issue: dict[str, Any], site_url: str) -> str:
    date_str = issue["date"]
    headline = issue["headline"]
    mood = issue.get("mood_tag", "🍿 AI 趣闻")
    share_quote = issue.get("share_quote", "")
    concepts = [
        c["concept"]["name"]
        for c in issue.get("cards", [])
        if isinstance(c.get("concept"), dict) and c["concept"].get("name")
    ]

    lines = [
        "---",
        f'title: "AI 每日吃瓜局 · {date_str}"',
        "type: ai_daily_pulse",
        f"date: {date_str}",
        f"issue_no: {issue.get('issue_no', 1)}",
        f"tags: [AI日报, 轻松吃瓜, 知识图鉴]",
        "---",
        "",
        f"# {headline}",
        "",
        f"> {mood} · 约 {issue.get('read_minutes', 2)} 分钟轻松刷完 · [在线互动版]({site_url})",
        "",
        "## 📰 30 秒速览今日大瓜",
        "",
    ]

    for item in issue.get("tldr", []):
        lines.append(
            f"- {item.get('emoji', '✨')} **{item.get('title', '')}**：{item.get('blurb', '')} "
            f"([来源: {item.get('source', '原文')}]({item.get('url', '')}))"
        )
        if item.get("why_it_matters_to_you"):
            lines.append(f"  - 🎯 **和你有关**：{item['why_it_matters_to_you']}")

    lines += ["", "## 🎮 今日 5 张趣味互动卡", ""]

    for card in issue.get("cards", []):
        cid = card.get("id", "")
        badge = card.get("badge", "🎯 趣味卡")
        topic = card.get("topic", "AI")
        concept = card.get("concept") or {}
        cname = concept.get("name", "")
        lines.append(f"### {cid}. {badge} · {topic}")
        lines.append("")
        lines.append(f"**{card.get('question', '')}**")
        lines.append("")
        for opt in card.get("options", []):
            lines.append(f"- **{opt['key']}**. {opt['label']}")
        lines.append("")
        ans = card.get("answer")
        if ans:
            lines.append(f"- **参考直觉**：`{ans}` — {card.get('right_reply', '')}")
            if card.get("twist_reply"):
                lines.append(f"- **冷知识反转**：{card['twist_reply']}")
        else:
            lines.append("- **开放站队（无标准答案）**：")
            for k, v in (card.get("option_replies") or {}).items():
                lines.append(f"  - 选 `{k}`：{v}")
        if card.get("why_it_matters_to_you"):
            lines.append(f"- **🎯 和你有关**：{card['why_it_matters_to_you']}")
        if card.get("geek_note"):
            lines.append(f"- **🔬 极客彩蛋**：{card['geek_note']} ([原文]({card.get('source_url', '')}))")
        if cname:
            lines.append(f"- **✨ 点亮概念图鉴**：[[{safe_filename(cname)}]] — {concept.get('one_liner', '')}")
        lines.append("")

    lines += [
        "## 💬 今日吹牛谈资",
        "",
        f"> {share_quote}",
        "",
        "## Observations",
        f"- [headline] {headline} #AI日报",
        f"- [share_quote] {share_quote} #AI谈资",
    ]
    for card in issue.get("cards", []):
        concept = card.get("concept") or {}
        if concept.get("name"):
            lines.append(f"- [concept] {concept['name']}：{concept.get('one_liner', '')} #AI图鉴")

    lines += ["", "## Relations"]
    for cname in concepts:
        lines.append(f"- introduces [[{safe_filename(cname)}]]")
    lines.append("")
    return "\n".join(lines)


def write_concept_card(concept_dir: Path, card: dict[str, Any], date_str: str) -> Path | None:
    concept = card.get("concept") or {}
    cname = (concept.get("name") or "").strip()
    if not cname:
        return None
    filename = safe_filename(cname) + ".md"
    path = concept_dir / filename
    entry_line = (
        f"- **{date_str}**：出自 [[{date_str}-AI吃瓜日报]] — {card.get('geek_note') or card.get('right_reply', '')} "
        f"([原文]({card.get('source_url', '')}))"
    )
    if path.exists():
        content = path.read_text(encoding="utf-8")
        if date_str not in content:
            content = content.rstrip() + "\n" + entry_line + "\n"
            path.write_text(content, encoding="utf-8")
        return path

    md = "\n".join([
        "---",
        f'title: "{cname}"',
        "type: ai_concept_card",
        f"first_seen: {date_str}",
        f"topic: {card.get('topic', 'AI前沿')}",
        "tags: [AI概念图鉴]",
        "---",
        "",
        f"# {concept.get('emoji', '✨')} {cname}",
        "",
        f"> **一句话说人话**：{concept.get('one_liner', '')}",
        "",
        "## 🗂️ 出现记录",
        "",
        entry_line,
        "",
        "## Observations",
        f"- [analogy] {concept.get('one_liner', '')} #AI概念图鉴",
        "",
        "## Relations",
        f"- mentioned_in [[{date_str}-AI吃瓜日报]]",
        "",
    ])
    path.write_text(md, encoding="utf-8")
    return path


def export_issue_to_obsidian(issue: dict[str, Any], vault_dir: Path, site_url: str) -> tuple[Path, list[Path]]:
    daily_dir = vault_dir / "每日吃瓜"
    concept_dir = vault_dir / "概念图鉴"
    daily_dir.mkdir(parents=True, exist_ok=True)
    concept_dir.mkdir(parents=True, exist_ok=True)

    daily_path = daily_dir / f"{issue['date']}-AI吃瓜日报.md"
    daily_path.write_text(render_daily_markdown(issue, site_url), encoding="utf-8")

    concept_paths: list[Path] = []
    for card in issue.get("cards", []):
        p = write_concept_card(concept_dir, card, issue["date"])
        if p:
            concept_paths.append(p)
    return daily_path, concept_paths


def main() -> None:
    ap = argparse.ArgumentParser(description="Export AI Daily Pulse JSON to Obsidian Markdown")
    ap.add_argument("--issue", default="data/issues/latest.json", help="Path to issue JSON")
    ap.add_argument("--vault-dir", required=True, help="Target Obsidian subfolder path")
    ap.add_argument("--site-url", default="https://scalesky.cc", help="Interactive web URL")
    args = ap.parse_args()

    issue = json.loads(Path(args.issue).read_text(encoding="utf-8"))
    daily_path, concept_paths = export_issue_to_obsidian(issue, Path(args.vault_dir), args.site_url)
    print(f"[obsidian_export] wrote daily note -> {daily_path} (+{len(concept_paths)} concept cards)")


if __name__ == "__main__":
    main()
