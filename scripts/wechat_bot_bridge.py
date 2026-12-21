#!/usr/bin/env python3
"""Lightweight two-way chat handler & optional HTTP bridge for WeChat/WeCom/Feishu bots.

Zero third-party dependencies. Supports:
  1. Direct CLI interactive playtest (`python scripts/wechat_bot_bridge.py --cli`)
  2. Lightweight HTTP webhook server (`python scripts/wechat_bot_bridge.py --serve --port 8787`)
     for connecting WeCom / Feishu / Gewechat / OpenClaw / custom bot gateways.

Natural chat commands supported:
  - "今日吃瓜" / "日报" / "来一题" -> Returns today's 3 TL;DR + 5 fun cards
  - "1A 2A 3A 4A 5B" / "1对 2A 3A 4真 5B" / "AAABA" -> Fun, warm, zero-stress feedback
  - "图鉴" / "概念 MCP" -> Plain-language concept cards from data/glossary.json
  - "帮助" -> Friendly command list
"""

from __future__ import annotations

import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

CHOICE_SYNONYMS = {
    "A": "A", "1": "A", "①": "A", "对": "A", "真": "A", "真的": "A", "是": "A", "T": "A", "TRUE": "A",
    "B": "B", "2": "B", "②": "B", "错": "B", "假": "B", "假的": "B", "否": "B", "F": "B", "FALSE": "B",
    "C": "C", "3": "C", "③": "C",
    "D": "D", "4": "D", "④": "D",
}


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def parse_user_answers(text: str, total_cards: int) -> dict[int, str]:
    """Parse flexible answer formats: '1A 2B 3C', '1对 2A 3A 4假 5B', or bare 'AAABA'."""
    answers: dict[int, str] = {}
    cleaned = text.strip().upper()

    # Format 1: numbered pairs like "1A", "1对", "2②", "3.A"
    pairs = re.findall(r"(\d+)\s*[.、:：\s]*([ABCD1234①②③④对错真假是非TF])", cleaned)
    if pairs:
        for num_s, tok in pairs:
            idx = int(num_s)
            mapped = CHOICE_SYNONYMS.get(tok)
            if 1 <= idx <= total_cards and mapped:
                answers[idx] = mapped
        return answers

    # Format 2: compact letters/symbols like "AAABA" or "对 A A 真 B"
    tokens = re.findall(r"[ABCD①②③④对错真假]", cleaned)
    if len(tokens) >= 2:
        for idx, tok in enumerate(tokens[:total_cards], 1):
            mapped = CHOICE_SYNONYMS.get(tok)
            if mapped:
                answers[idx] = mapped
    return answers


def format_daily_quiz(issue: dict[str, Any], site_url: str) -> str:
    if not issue:
        return "今天的新鲜 AI 趣闻还在锅里煮着呢～稍后再试试「今日吃瓜」吧 🍿"

    lines = [
        f"{issue['headline']}",
        f"{issue.get('mood_tag', '🍿 轻松吃瓜')} · {issue['date']} · 2 分钟轻松刷完",
        "",
        "📰 30 秒速览今日大瓜：",
    ]
    for it in issue.get("tldr", [])[:3]:
        lines.append(f"• {it.get('emoji', '✨')} {it.get('title', '')}：{it.get('blurb', '')}")
        if it.get("why_it_matters_to_you"):
            lines.append(f"  🎯 和你有关：{it['why_it_matters_to_you']}")

    lines += ["", "🎮 5 张轻松趣味卡（随便猜，零压力！）："]
    for c in issue.get("cards", []):
        opts = "  ".join(f"{o['key']}.{o['label']}" for o in c.get("options", []))
        lines.append(f"\n【第{c['id']}张 · {c.get('badge', '🎯')}】{c['question']}\n{opts}")

    lines += [
        "",
        "💬 直接回复如「1A 2A 3A 4A 5B」或「对 A A 真 B」解锁彩蛋与今日称号！",
        f"🌐 或点开网页划卡体验：{site_url}",
    ]
    return "\n".join(lines)


def format_fun_feedback(issue: dict[str, Any], user_answers: dict[int, str]) -> str:
    cards = issue.get("cards", [])
    hits = 0
    scored_total = 0
    detail_lines: list[str] = []
    unlocked_concepts: list[str] = []

    for c in cards:
        cid = int(c["id"])
        u_choice = user_answers.get(cid)
        ans = c.get("answer")
        concept = c.get("concept") or {}
        if concept.get("name"):
            unlocked_concepts.append(f"{concept.get('emoji', '✨')} {concept['name']}（{concept.get('one_liner', '')}）")

        if ans is None:
            # Hot-take open vote (no wrong answer!)
            reply = (c.get("option_replies") or {}).get(u_choice or "", c.get("right_reply", "有态度！"))
            detail_lines.append(f"💬 第{cid}张站队（你选 {u_choice or '弃权'}）：{reply}")
            if c.get("why_it_matters_to_you"):
                detail_lines.append(f"   🎯 和你有关：{c['why_it_matters_to_you']}")
            continue

        scored_total += 1
        if u_choice == ans:
            hits += 1
            detail_lines.append(f"🎉 第{cid}张猜中（{ans}）：{c.get('right_reply', '直觉超准！')}")
        else:
            twist = c.get("twist_reply") or f"💡 冷知识反转：其实是 {ans}！{c.get('right_reply', '')}"
            detail_lines.append(f"✨ 第{cid}张（{ans}）：{twist}")
        if c.get("why_it_matters_to_you"):
            detail_lines.append(f"   🎯 和你有关：{c['why_it_matters_to_you']}")

    # Pick encouraging surfer persona
    personas = sorted(issue.get("personas", []), key=lambda p: p.get("min_hits", 0), reverse=True)
    persona_title = "松弛冲浪玩家 🏄"
    persona_desc = "2 分钟轻松拿捏今日 AI 谈资！"
    for p in personas:
        if hits >= int(p.get("min_hits", 0)):
            persona_title = p.get("title", persona_title)
            persona_desc = p.get("desc", persona_desc)
            break

    lines = [
        f"🏆 今日 AI 冲浪称号：【{persona_title}】",
        f"✨ {persona_desc}（直觉命中 {hits}/{scored_total}，外加 1 场灵魂站队！）",
        "",
        *detail_lines,
        "",
        f"🗣️ 今日吹牛谈资：{issue.get('share_quote', '')}",
        "",
        "📚 已为你点亮今日 AI 概念图鉴：",
        *[f"• {c}" for c in unlocked_concepts],
    ]
    return "\n".join(lines)


def format_glossary_lookup(glossary: dict[str, Any], keyword: str = "") -> str:
    concepts = glossary.get("concepts", [])
    if not concepts:
        return "图鉴还是空的，先发「今日吃瓜」点亮第一批 AI 概念吧 ✨"

    kw = keyword.strip().lower()
    matched = [
        c for c in concepts
        if not kw or kw in c.get("name", "").lower() or kw in c.get("one_liner", "").lower()
    ]
    if not matched:
        return f"图鉴里还没收录「{keyword}」呢～发「图鉴」看看目前点亮了哪些有趣概念！"

    lines = [f"✨ AI 概念图鉴（共收录 {len(concepts)} 个，当前展示 {min(8, len(matched))} 个）："]
    for c in matched[:8]:
        lines.append(f"• {c.get('emoji', '✨')} **{c['name']}** — {c.get('one_liner', '')}")
    return "\n".join(lines)


def handle_chat_message(text: str, data_dir: Path, site_url: str) -> str:
    msg = text.strip()
    issue = load_json(data_dir / "issues" / "latest.json")
    glossary = load_json(data_dir / "glossary.json")

    if not msg or msg in ("帮助", "help", "/help", "菜单"):
        return (
            "👋 欢迎来到 AI 每日吃瓜局！\n"
            "• 发「今日吃瓜」→ 获取今天 3 条大白话趣闻 + 5 张轻松趣味卡\n"
            "• 发「1A 2A 3A 4A 5B」或「对 A A 真 B」→ 秒解冷知识反转 & 今日称号\n"
            "• 发「图鉴」或「概念 MCP」→ 查大白话 AI 概念收集册\n"
            f"• 网页划卡版：{site_url}"
        )

    if any(k in msg for k in ("今日吃瓜", "今日日报", "吃瓜", "日报", "来一题", "quiz", "daily")):
        return format_daily_quiz(issue, site_url)

    if msg.startswith(("图鉴", "概念", "词典")):
        kw = re.sub(r"^(图鉴|概念|词典)\s*", "", msg).strip()
        return format_glossary_lookup(glossary, kw)

    total_cards = len(issue.get("cards", [])) or 5
    parsed = parse_user_answers(msg, total_cards)
    if parsed and issue:
        return format_fun_feedback(issue, parsed)

    return (
        "收到啦！发「今日吃瓜」看今天的轻松 AI 趣味卡，"
        "或者直接回复「1A 2A 3A 4A 5B」揭晓彩蛋 🍿"
    )


def run_http_server(host: str, port: int, data_dir: Path, site_url: str) -> None:
    class BotHandler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8", errors="replace")
            try:
                body = json.loads(raw) if raw else {}
            except Exception:
                body = {"text": raw}

            # Support generic JSON {"text": "..."} as well as Feishu/WeCom-style text fields
            text = (
                body.get("text")
                or body.get("content")
                or (body.get("event", {}).get("message", {}).get("content") if isinstance(body.get("event"), dict) else "")
                or ""
            )
            if isinstance(text, str) and text.startswith("{") and '"text"' in text:
                try:
                    text = json.loads(text).get("text", text)
                except Exception:
                    pass

            reply = handle_chat_message(str(text), data_dir, site_url)
            resp_bytes = json.dumps({"ok": True, "reply": reply}, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(resp_bytes)))
            self.end_headers()
            self.wfile.write(resp_bytes)

        def log_message(self, fmt: str, *args: Any) -> None:
            print(f"[wechat_bot_bridge] {self.address_string()} - {fmt % args}")

    server = HTTPServer((host, port), BotHandler)
    print(f"[wechat_bot_bridge] listening on http://{host}:{port}/webhook (POST {{\"text\": \"今日吃瓜\"}})")
    server.serve_forever()


def main() -> None:
    ap = argparse.ArgumentParser(description="Two-way fun chat handler for AI Daily Pulse")
    ap.add_argument("--data-dir", default="data", help="Data directory")
    ap.add_argument("--site-url", default="https://scalesky.cc", help="Interactive web URL")
    ap.add_argument("--message", default="", help="Simulate a single incoming chat message and print reply")
    ap.add_argument("--serve", action="store_true", help="Start lightweight HTTP webhook bridge server")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8787)
    args = ap.parse_args()

    data_dir = Path(args.data_dir)
    if args.message:
        print(handle_chat_message(args.message, data_dir, args.site_url))
        return
    if args.serve:
        run_http_server(args.host, args.port, data_dir, args.site_url)
        return

    ap.print_help()


if __name__ == "__main__":
    main()
