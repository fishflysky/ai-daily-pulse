#!/usr/bin/env python3
"""Zero-dependency multi-channel WeChat & Chinese IM notifier for AI Daily Pulse v2.0.

Supported channels (configure via environment variables; multiple channels can run together):
  1. wecom_webhook : WECOM_WEBHOOK_URL             (企业微信群机器人 · 支持微信插件直收)
  2. wecom_app     : WECOM_CORP_ID + WECOM_CORP_SECRET + WECOM_AGENT_ID (+ optional WECOM_TO_USER)
  3. wxpusher      : WXPUSHER_APP_TOKEN + WXPUSHER_UIDS (个人微信服务号直达，零封号风险)
  4. serverchan    : SERVERCHAN_SENDKEY            (Server酱³ / Turbo 个人微信直达)
  5. pushplus      : PUSHPLUS_TOKEN                (PushPlus 个人微信直达)
  6. feishu        : FEISHU_WEBHOOK_URL (+ optional FEISHU_SECRET)
  7. dingtalk      : DINGTALK_WEBHOOK_URL (+ optional DINGTALK_SECRET)
  8. bark          : BARK_URL                      (iOS 原生推送)
  9. telegram      : TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import html
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from profile_utils import load_dotenv
from wechat_bot_bridge import format_daily_quiz
from wechat_clawbot import load_state as load_clawbot_state, send_text_message as send_clawbot_text

load_dotenv()


def http_post_json(url: str, payload: dict[str, Any], timeout: int = 15) -> dict[str, Any]:
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "AI-Daily-Pulse/2.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read().decode("utf-8", errors="replace")
        try:
            return json.loads(body)
        except Exception:
            return {"raw": body, "status": resp.status}


def http_get_json(url: str, timeout: int = 15) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "AI-Daily-Pulse/2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def build_markdown_digest(issue: dict[str, Any], site_url: str, include_teaser_card: bool = True) -> str:
    """Build a light, breezy, zero-pressure Markdown card for WeCom / ServerChan / DingTalk."""
    date_str = issue["date"]
    headline = issue["headline"]
    mood = issue.get("mood_tag", "🍿 AI 轻松吃瓜")
    tldr = issue.get("tldr", [])[:3]
    cards = issue.get("cards", [])
    share_quote = issue.get("share_quote", "")

    lines = [
        f"### {headline}",
        f"> {mood} · {date_str} · 约 {issue.get('read_minutes', 2)} 分钟轻松刷完",
        "",
        "**📰 30 秒看今天 3 个大瓜：**",
    ]
    for item in tldr:
        lines.append(f"- {item.get('emoji', '✨')} **{item.get('title', '')}**：{item.get('blurb', '')}")
        if item.get("why_it_matters_to_you"):
            lines.append(f"  > 🎯 **和你有关**：{item['why_it_matters_to_you']}")

    if include_teaser_card and cards:
        c1 = cards[0]
        opts = "  /  ".join(f"**{o['key']}**. {o['label']}" for o in c1.get("options", []))
        lines += [
            "",
            f"**🎮 今日开胃小彩蛋（{c1.get('badge', '⚡ 真假吃瓜')}）：**",
            f"> {c1.get('question', '')}",
            f"> {opts}",
        ]

    if share_quote:
        lines += ["", f"💬 **今日吹牛谈资**：{share_quote}"]

    lines += ["", f"👉 [点我 2 分钟玩完今日全部 {len(cards)} 张趣味卡]({site_url})"]
    return "\n".join(lines)


def build_html_digest(issue: dict[str, Any], site_url: str) -> str:
    """Build a clean, mobile-friendly HTML card for WxPusher / PushPlus in WeChat."""
    date_str = html.escape(issue["date"])
    headline = html.escape(issue["headline"])
    mood = html.escape(issue.get("mood_tag", "🍿 轻松吃瓜"))
    share_quote = html.escape(issue.get("share_quote", ""))
    cards = issue.get("cards", [])

    tldr_html = []
    for item in issue.get("tldr", [])[:3]:
        for_you = ""
        if item.get("why_it_matters_to_you"):
            for_you = (
                f"<div style='color:#047857;font-size:12.5px;margin-top:5px;font-weight:600;'>"
                f"🎯 和你有关：{html.escape(item['why_it_matters_to_you'])}</div>"
            )
        tldr_html.append(
            f"<div style='margin:10px 0;padding:10px 12px;background:#f8fafc;border-radius:10px;border-left:3px solid #10b981;'>"
            f"<div style='font-weight:700;color:#0f172a;font-size:14px;'>{html.escape(item.get('emoji', '✨'))} {html.escape(item.get('title', ''))}</div>"
            f"<div style='color:#475569;font-size:13px;margin-top:4px;line-height:1.6;'>{html.escape(item.get('blurb', ''))}</div>"
            f"{for_you}"
            f"</div>"
        )

    teaser_html = ""
    if cards:
        c1 = cards[0]
        opts_html = "".join(
            f"<div style='margin-top:6px;padding:7px 10px;background:#fff;border:1px solid #e2e8f0;border-radius:8px;font-size:13px;color:#334155;'>"
            f"<b>{html.escape(o['key'])}.</b> {html.escape(o['label'])}</div>"
            for o in c1.get("options", [])
        )
        teaser_html = (
            f"<div style='margin:14px 0;padding:12px 14px;background:#fffbeb;border-radius:12px;border:1px solid #fde68a;'>"
            f"<div style='font-size:12px;font-weight:700;color:#b45309;'>{html.escape(c1.get('badge', '⚡ 今日开胃彩蛋'))}</div>"
            f"<div style='font-size:14px;font-weight:600;color:#1e293b;margin-top:6px;line-height:1.55;'>{html.escape(c1.get('question', ''))}</div>"
            f"{opts_html}"
            f"</div>"
        )

    return (
        "<div style='font-family:-apple-system,BlinkMacSystemFont,PingFang SC,Microsoft YaHei,sans-serif;max-width:600px;margin:0 auto;color:#1e293b;'>"
        f"<div style='font-size:12px;color:#059669;font-weight:700;'>{mood} · {date_str}</div>"
        f"<h2 style='font-size:18px;margin:6px 0 12px;line-height:1.4;color:#0f172a;'>{headline}</h2>"
        f"{''.join(tldr_html)}"
        f"{teaser_html}"
        f"<div style='margin:12px 0;padding:10px 12px;background:#f1f5f9;border-radius:10px;font-size:13px;color:#334155;'>"
        f"💬 <b>今日谈资</b>：{share_quote}</div>"
        f"<div style='text-align:center;margin-top:16px;'>"
        f"<a href='{html.escape(site_url)}' style='display:inline-block;padding:11px 24px;background:#059669;color:#ffffff;text-decoration:none;border-radius:999px;font-weight:700;font-size:14px;'>"
        f"🎮 2 分钟玩完今日 {len(cards)} 张趣味卡 →</a></div>"
        "</div>"
    )


def send_wecom_webhook(issue: dict[str, Any], site_url: str, dry_run: bool) -> dict[str, Any]:
    url = os.environ.get("WECOM_WEBHOOK_URL", "").strip()
    if not url:
        return {"skipped": "WECOM_WEBHOOK_URL not set"}

    # Mode: "markdown" (default, rich preview) or "news" (clickable card with cover)
    msg_type = os.environ.get("WECOM_MSG_TYPE", "markdown").strip().lower()
    if msg_type == "news":
        desc_parts = [f"{i.get('emoji', '•')} {i.get('title', '')}" for i in issue.get("tldr", [])[:3]]
        payload: dict[str, Any] = {
            "msgtype": "news",
            "news": {
                "articles": [{
                    "title": f"{issue['headline']} ({issue['date']})",
                    "description": "\n".join(desc_parts) + f"\n\n👉 点开 2 分钟刷完今日 {len(issue.get('cards', []))} 张趣味卡",
                    "url": site_url,
                    "picurl": os.environ.get("WECOM_COVER_URL", f"{site_url.rstrip('/')}/social-preview.png"),
                }]
            },
        }
    else:
        payload = {
            "msgtype": "markdown",
            "markdown": {"content": build_markdown_digest(issue, site_url)},
        }

    if dry_run:
        return {"dry_run": True, "channel": "wecom_webhook", "payload": payload}
    return http_post_json(url, payload)


def send_wecom_app(issue: dict[str, Any], site_url: str, dry_run: bool) -> dict[str, Any]:
    corp_id = os.environ.get("WECOM_CORP_ID", "").strip()
    secret = os.environ.get("WECOM_CORP_SECRET", "").strip()
    agent_id = os.environ.get("WECOM_AGENT_ID", "").strip()
    to_user = os.environ.get("WECOM_TO_USER", "@all").strip() or "@all"
    if not (corp_id and secret and agent_id):
        return {"skipped": "WECOM_CORP_ID / WECOM_CORP_SECRET / WECOM_AGENT_ID not set"}

    lines = [f"<div class='gray'>{issue.get('mood_tag', '🍿 AI 趣闻')} · {issue['date']}</div>"]
    for item in issue.get("tldr", [])[:3]:
        lines.append(f"<div class='normal'>{item.get('emoji', '✨')} {item.get('title', '')}</div>")
    if issue.get("share_quote"):
        lines.append(f"<div class='highlight'>💬 {issue['share_quote']}</div>")

    payload = {
        "touser": to_user,
        "msgtype": "textcard",
        "agentid": int(agent_id),
        "textcard": {
            "title": issue["headline"],
            "description": "\n".join(lines),
            "url": site_url,
            "btntxt": f"2 分钟玩今日 {len(issue.get('cards', []))} 题",
        },
    }
    if dry_run:
        return {"dry_run": True, "channel": "wecom_app", "payload": payload}

    token_url = (
        "https://qyapi.weixin.qq.com/cgi-bin/gettoken?"
        + urllib.parse.urlencode({"corpid": corp_id, "corpsecret": secret})
    )
    token_resp = http_get_json(token_url)
    access_token = token_resp.get("access_token")
    if not access_token:
        raise RuntimeError(f"WeCom gettoken failed: {token_resp}")
    send_url = f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={urllib.parse.quote(access_token)}"
    return http_post_json(send_url, payload)


def send_wxpusher(issue: dict[str, Any], site_url: str, dry_run: bool) -> dict[str, Any]:
    token = os.environ.get("WXPUSHER_APP_TOKEN", "").strip()
    uids = [u.strip() for u in os.environ.get("WXPUSHER_UIDS", "").split(",") if u.strip()]
    topic_ids = [int(t.strip()) for t in os.environ.get("WXPUSHER_TOPIC_IDS", "").split(",") if t.strip().isdigit()]
    if not token or (not uids and not topic_ids):
        return {"skipped": "WXPUSHER_APP_TOKEN + WXPUSHER_UIDS/WXPUSHER_TOPIC_IDS not set"}

    payload: dict[str, Any] = {
        "appToken": token,
        "content": build_html_digest(issue, site_url),
        "summary": f"{issue['headline']} | 点开 2 分钟轻松刷完",
        "contentType": 2,  # HTML
        "url": site_url,
    }
    if uids:
        payload["uids"] = uids
    if topic_ids:
        payload["topicIds"] = topic_ids

    if dry_run:
        return {"dry_run": True, "channel": "wxpusher", "summary": payload["summary"], "uids_count": len(uids)}
    return http_post_json("https://wxpusher.zjiecode.com/api/send/message", payload)


def send_serverchan(issue: dict[str, Any], site_url: str, dry_run: bool) -> dict[str, Any]:
    sendkey = os.environ.get("SERVERCHAN_SENDKEY", "").strip()
    if not sendkey:
        return {"skipped": "SERVERCHAN_SENDKEY not set"}

    # Support both ServerChan Turbo (SCT...) and ServerChan³ (sctp...)
    if sendkey.startswith("sctp"):
        match_uid = sendkey.split("t", 1)[0].replace("sctp", "")
        url = f"https://{match_uid}.push.ft07.com/send/{sendkey}.send"
    else:
        url = f"https://sctapi.ftqq.com/{sendkey}.send"

    payload = {
        "title": issue["headline"][:32],
        "desp": build_markdown_digest(issue, site_url),
    }
    if dry_run:
        return {"dry_run": True, "channel": "serverchan", "title": payload["title"], "preview": payload["desp"][:240]}
    return http_post_json(url, payload)


def send_pushplus(issue: dict[str, Any], site_url: str, dry_run: bool) -> dict[str, Any]:
    token = os.environ.get("PUSHPLUS_TOKEN", "").strip()
    if not token:
        return {"skipped": "PUSHPLUS_TOKEN not set"}

    payload = {
        "token": token,
        "title": issue["headline"],
        "content": build_html_digest(issue, site_url),
        "template": "html",
    }
    topic = os.environ.get("PUSHPLUS_TOPIC", "").strip()
    if topic:
        payload["topic"] = topic

    if dry_run:
        return {"dry_run": True, "channel": "pushplus", "title": payload["title"]}
    return http_post_json("https://www.pushplus.plus/send", payload)


def send_feishu(issue: dict[str, Any], site_url: str, dry_run: bool) -> dict[str, Any]:
    url = os.environ.get("FEISHU_WEBHOOK_URL", "").strip()
    if not url:
        return {"skipped": "FEISHU_WEBHOOK_URL not set"}

    elements: list[dict[str, Any]] = [
        {
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": f"**{issue.get('mood_tag', '🍿 轻松吃瓜')}** · {issue['date']} · 约 {issue.get('read_minutes', 2)} 分钟",
            },
        },
        {"tag": "hr"},
    ]
    tldr_lines = [
        f"{it.get('emoji', '✨')} **{it.get('title', '')}**\n{it.get('blurb', '')}"
        for it in issue.get("tldr", [])[:3]
    ]
    elements.append({"tag": "div", "text": {"tag": "lark_md", "content": "\n\n".join(tldr_lines)}})

    cards = issue.get("cards", [])
    if cards:
        c1 = cards[0]
        opts = "\n".join(f"- **{o['key']}**. {o['label']}" for o in c1.get("options", []))
        elements += [
            {"tag": "hr"},
            {
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": f"**{c1.get('badge', '⚡ 今日开胃题')}**\n{c1.get('question', '')}\n{opts}",
                },
            },
        ]

    if issue.get("share_quote"):
        elements.append({
            "tag": "note",
            "elements": [{"tag": "plain_text", "content": f"💬 今日谈资：{issue['share_quote']}"}],
        })

    elements.append({
        "tag": "action",
        "actions": [{
            "tag": "button",
            "text": {"tag": "plain_text", "content": f"🎮 2 分钟玩完今日 {len(cards)} 张趣味卡"},
            "type": "primary",
            "url": site_url,
        }],
    })

    payload: dict[str, Any] = {
        "msg_type": "interactive",
        "card": {
            "header": {
                "title": {"tag": "plain_text", "content": issue["headline"]},
                "template": "turquoise",
            },
            "elements": elements,
        },
    }

    secret = os.environ.get("FEISHU_SECRET", "").strip()
    if secret:
        ts = str(int(time.time()))
        string_to_sign = f"{ts}\n{secret}"
        hmac_code = hmac.new(string_to_sign.encode("utf-8"), digestmod=hashlib.sha256).digest()
        payload["timestamp"] = ts
        payload["sign"] = base64.b64encode(hmac_code).decode("utf-8")

    if dry_run:
        return {"dry_run": True, "channel": "feishu", "payload": payload}
    return http_post_json(url, payload)


def send_dingtalk(issue: dict[str, Any], site_url: str, dry_run: bool) -> dict[str, Any]:
    url = os.environ.get("DINGTALK_WEBHOOK_URL", "").strip()
    if not url:
        return {"skipped": "DINGTALK_WEBHOOK_URL not set"}

    secret = os.environ.get("DINGTALK_SECRET", "").strip()
    if secret:
        ts = str(round(time.time() * 1000))
        sign_str = f"{ts}\n{secret}".encode("utf-8")
        sign = urllib.parse.quote_plus(
            base64.b64encode(hmac.new(secret.encode("utf-8"), sign_str, digestmod=hashlib.sha256).digest())
        )
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}timestamp={ts}&sign={sign}"

    payload = {
        "msgtype": "actionCard",
        "actionCard": {
            "title": issue["headline"],
            "text": build_markdown_digest(issue, site_url),
            "singleTitle": f"🎮 2 分钟玩完今日 {len(issue.get('cards', []))} 张趣味卡",
            "singleURL": site_url,
        },
    }
    if dry_run:
        return {"dry_run": True, "channel": "dingtalk", "payload": payload}
    return http_post_json(url, payload)


def send_bark(issue: dict[str, Any], site_url: str, dry_run: bool) -> dict[str, Any]:
    base = os.environ.get("BARK_URL", "").strip().rstrip("/")
    if not base:
        return {"skipped": "BARK_URL not set"}

    payload = {
        "title": issue["headline"],
        "body": issue.get("share_quote") or "今天 5 张 AI 轻松趣味卡已就绪，2 分钟刷完！",
        "url": site_url,
        "group": "AI Daily Pulse",
    }
    if dry_run:
        return {"dry_run": True, "channel": "bark", "payload": payload}
    return http_post_json(base, payload)


def send_telegram(issue: dict[str, Any], site_url: str, dry_run: bool) -> dict[str, Any]:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not (token and chat_id):
        return {"skipped": "TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set"}

    lines = [
        f"<b>{html.escape(issue['headline'])}</b>",
        f"<i>{html.escape(issue.get('mood_tag', '🍿 AI 趣闻'))} · {html.escape(issue['date'])}</i>",
        "",
    ]
    for it in issue.get("tldr", [])[:3]:
        lines.append(
            f"{html.escape(it.get('emoji', '✨'))} <b>{html.escape(it.get('title', ''))}</b>\n"
            f"{html.escape(it.get('blurb', ''))}"
        )
    if issue.get("share_quote"):
        lines += ["", f"💬 <b>今日谈资</b>：{html.escape(issue['share_quote'])}"]
    lines += ["", f"👉 <a href='{html.escape(site_url)}'>2 分钟玩完今日 {len(issue.get('cards', []))} 张趣味卡</a>"]

    payload = {
        "chat_id": chat_id,
        "text": "\n".join(lines),
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    if dry_run:
        return {"dry_run": True, "channel": "telegram", "payload": payload}
    return http_post_json(f"https://api.telegram.org/bot{token}/sendMessage", payload)


def send_wechat_clawbot(issue: dict[str, Any], site_url: str, dry_run: bool) -> dict[str, Any]:
    state = load_clawbot_state()
    if not state.get("bot_token") or not state.get("ilink_user_id"):
        return {"skipped": "WeChat ClawBot not logged in (run `python scripts/wechat_clawbot.py --login`)"}

    text = format_daily_quiz(issue, site_url)
    if dry_run:
        return {"dry_run": True, "channel": "wechat_clawbot", "to": state["ilink_user_id"], "preview": text[:280]}
    return send_clawbot_text(text)


CHANNELS = {
    "wechat_clawbot": send_wechat_clawbot,
    "wecom_webhook": send_wecom_webhook,
    "wecom_app": send_wecom_app,
    "wxpusher": send_wxpusher,
    "serverchan": send_serverchan,
    "pushplus": send_pushplus,
    "feishu": send_feishu,
    "dingtalk": send_dingtalk,
    "bark": send_bark,
    "telegram": send_telegram,
}


def build_test_issue() -> dict[str, Any]:
    return {
        "date": time.strftime("%Y-%m-%d"),
        "headline": "🎉 微信 AI 趣味机器人连通测试成功！",
        "mood_tag": "✅ 通道检测",
        "read_minutes": 1,
        "tldr": [
            {
                "emoji": "🤖",
                "title": "你的 AI Daily Pulse v2.0 已就绪",
                "blurb": "之后每晚准点会给你送来 3 条大白话 AI 趣闻 + 5 张零压力趣味互动卡。",
                "source": "AI Daily Pulse",
                "url": "https://scalesky.cc",
            }
        ],
        "cards": [
            {
                "id": 1,
                "badge": "⚡ 测试彩蛋",
                "question": "真的假的？收到这条消息说明你的推送配置一次就打通了！",
                "options": [
                    {"key": "A", "label": "真的！丝滑起飞"},
                    {"key": "B", "label": "必须的！"},
                ],
            }
        ],
        "share_quote": "不考背书、不焦虑，每天 2 分钟轻松收获最新 AI 谈资。",
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Multi-channel WeChat & Chinese IM notifier")
    ap.add_argument("--issue", default="data/issues/latest.json", help="Path to issue JSON")
    ap.add_argument("--site-url", default=os.environ.get("SITE_URL", "https://scalesky.cc"), help="Interactive web URL")
    ap.add_argument("--channels", default="all", help="Comma-separated channels or 'all'")
    ap.add_argument("--dry-run", action="store_true", help="Render preview without sending HTTP requests")
    ap.add_argument("--test", action="store_true", help="Send a connectivity test card instead of reading issue JSON")
    args = ap.parse_args()

    issue = build_test_issue() if args.test else json.loads(Path(args.issue).read_text(encoding="utf-8"))

    if args.channels == "all":
        selected = list(CHANNELS.keys())
    else:
        selected = [c.strip() for c in args.channels.split(",") if c.strip()]

    sent_count = 0
    for ch in selected:
        fn = CHANNELS.get(ch)
        if not fn:
            print(f"[notify] unknown channel: {ch}", file=sys.stderr)
            continue
        try:
            res = fn(issue, args.site_url, dry_run=args.dry_run)
            if "skipped" in res:
                print(f"[notify] skip {ch}: {res['skipped']}")
            else:
                sent_count += 1
                print(f"[notify] ok   {ch}: {json.dumps(res, ensure_ascii=False)[:320]}")
        except Exception as exc:
            print(f"[notify] fail {ch}: {exc}", file=sys.stderr)

    if args.dry_run and sent_count == 0:
        print("\n=== DRY-RUN MARKDOWN PREVIEW (WeCom / ServerChan / DingTalk) ===\n")
        print(build_markdown_digest(issue, args.site_url))


if __name__ == "__main__":
    main()
