#!/usr/bin/env python3
"""Zero-OpenClaw, zero-dependency native WeChat ClawBot client (Tencent iLink Bot API).

Directly speaks to Tencent's official iLink Bot API (`https://ilinkai.weixin.qq.com`)
with Python standard library only — designed for Antigravity, Claude Code, Codex,
or standalone local/server use without OpenClaw.

Usage:
  1. Scan QR to bind your personal WeChat once:
       python scripts/wechat_clawbot.py --login
  2. Check binding status:
       python scripts/wechat_clawbot.py --status
  3. Wait for your first "hi" in WeChat and reply with today's fun AI cards:
       python scripts/wechat_clawbot.py --wait-hello
  4. Send a direct text message or today's AI Daily Pulse issue:
       python scripts/wechat_clawbot.py --send "你好！微信 ClawBot 已连通"
       python scripts/wechat_clawbot.py --send-issue data/issues/latest.json
  5. Run two-way interactive bot listener in personal WeChat:
       python scripts/wechat_clawbot.py --listen
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from pathlib import Path
from typing import Any

from profile_utils import load_dotenv
from wechat_bot_bridge import format_daily_quiz, handle_chat_message, load_json

load_dotenv()

DEFAULT_BASE_URL = "https://ilinkai.weixin.qq.com"
CHANNEL_VERSION = "0.1.0"
REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_STATE_FILE = REPO_ROOT / ".weixin_clawbot.json"


def random_wechat_uin() -> str:
    val = str(random.randint(100000, 4294967295))
    return base64.b64encode(val.encode("utf-8")).decode("ascii")


def build_headers(token: str = "", extra: dict[str, str] | None = None) -> dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "X-WECHAT-UIN": random_wechat_uin(),
        "User-Agent": "AI-Daily-Pulse/2.0",
    }
    if token:
        headers["AuthorizationType"] = "ilink_bot_token"
        headers["Authorization"] = f"Bearer {token}"
    if extra:
        headers.update(extra)
    return headers


def api_get(url: str, headers: dict[str, str], timeout: int = 40) -> dict[str, Any]:
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def api_post(url: str, payload: dict[str, Any], token: str, timeout: int = 45) -> dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = build_headers(token=token, extra={"Content-Length": str(len(body))})
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def load_state(state_file: Path = DEFAULT_STATE_FILE) -> dict[str, Any]:
    state: dict[str, Any] = {}
    if state_file.is_file():
        try:
            state = json.loads(state_file.read_text(encoding="utf-8"))
        except Exception:
            state = {}
    # Allow env overrides (useful in headless / CI setups)
    if os.environ.get("WECHAT_CLAWBOT_TOKEN", "").strip():
        state["bot_token"] = os.environ["WECHAT_CLAWBOT_TOKEN"].strip()
    if os.environ.get("WECHAT_CLAWBOT_USER_ID", "").strip():
        state["ilink_user_id"] = os.environ["WECHAT_CLAWBOT_USER_ID"].strip()
    if os.environ.get("WECHAT_CLAWBOT_BASEURL", "").strip():
        state["baseurl"] = os.environ["WECHAT_CLAWBOT_BASEURL"].strip()
    if os.environ.get("WECHAT_CLAWBOT_CONTEXT_TOKEN", "").strip():
        state["context_token"] = os.environ["WECHAT_CLAWBOT_CONTEXT_TOKEN"].strip()
    return state


def save_state(state: dict[str, Any], state_file: Path = DEFAULT_STATE_FILE) -> None:
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_qr_preview_html(qr_content: str, out_html: Path) -> Path:
    """Create a clean local HTML page showing the official WeChat ClawBot QR code."""
    encoded = urllib.parse.quote(qr_content, safe="")
    # If qr_content is already an image or web URL, show both direct QR image and fallback link
    html_text = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>微信 ClawBot 扫码绑定 · AI Daily Pulse</title>
  <style>
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif;
      background: #0f172a; color: #f8fafc; min-height: 100vh; margin: 0;
      display: flex; align-items: center; justify-content: center; padding: 24px;
    }}
    .card {{
      background: #1e293b; border: 1px solid rgba(255,255,255,0.12);
      border-radius: 20px; padding: 32px 28px; max-width: 440px; width: 100%;
      text-align: center; box-shadow: 0 24px 60px rgba(0,0,0,0.45);
    }}
    h1 {{ font-size: 20px; margin: 0 0 8px; }}
    p {{ color: #94a3b8; font-size: 14px; line-height: 1.6; margin: 0 0 20px; }}
    .qr-box {{
      background: #ffffff; border-radius: 16px; padding: 18px; display: inline-block;
      margin-bottom: 16px;
    }}
    .qr-box img {{ width: 240px; height: 240px; display: block; }}
    .link {{
      display: block; word-break: break-all; font-size: 12px; color: #38bdf8;
      margin-top: 8px; text-decoration: none;
    }}
    .tip {{
      margin-top: 16px; padding: 10px 14px; border-radius: 10px;
      background: rgba(16, 185, 129, 0.14); color: #6ee7b7; font-size: 13px;
    }}
  </style>
</head>
<body>
  <div class="card">
    <h1>📱 微信扫码绑定 ClawBot</h1>
    <p>打开手机微信扫一扫下方官方二维码，确认后即可直连你的个人微信（无需 OpenClaw）。</p>
    <div class="qr-box">
      <img src="https://api.qrserver.com/v1/create-qr-code/?size=260x260&data={encoded}" alt="WeChat ClawBot QR Code" />
    </div>
    <a class="link" href="{qr_content}" target="_blank" rel="noopener">如果图片未加载，点此打开官方二维码链接 ↗</a>
    <div class="tip">✅ 扫码确认后，终端会自动保存加密凭据到本地 .weixin_clawbot.json（绝不上传 GitHub）</div>
  </div>
</body>
</html>
"""
    out_html.write_text(html_text, encoding="utf-8")
    return out_html


def cmd_login(state_file: Path, open_browser: bool = True, timeout_sec: int = 180) -> dict[str, Any]:
    url = f"{DEFAULT_BASE_URL}/ilink/bot/get_bot_qrcode?bot_type=3"
    resp = api_get(url, headers=build_headers(), timeout=15)
    qrcode = (resp.get("qrcode") or "").strip()
    qr_content = (resp.get("qrcode_img_content") or "").strip()
    if not qrcode or not qr_content:
        raise RuntimeError(f"Unexpected get_bot_qrcode response: {resp}")

    qr_html = write_qr_preview_html(qr_content, REPO_ROOT / ".weixin_qr.html")
    print(f"[wechat_clawbot] QR link: {qr_content}")
    print(f"[wechat_clawbot] Local QR page: {qr_html}")
    sys.stdout.flush()

    if open_browser:
        try:
            webbrowser.open(qr_html.as_uri())
        except Exception:
            pass

    deadline = time.time() + timeout_sec
    last_status = ""
    while time.time() < deadline:
        status_url = (
            f"{DEFAULT_BASE_URL}/ilink/bot/get_qrcode_status?"
            + urllib.parse.urlencode({"qrcode": qrcode})
        )
        try:
            st = api_get(
                status_url,
                headers=build_headers(extra={"iLink-App-ClientVersion": "1"}),
                timeout=35,
            )
        except Exception as exc:
            print(f"[wechat_clawbot] poll retry: {exc}", file=sys.stderr)
            time.sleep(2)
            continue

        cur = st.get("status", "")
        if cur != last_status:
            print(f"[wechat_clawbot] status -> {cur}")
            sys.stdout.flush()
            last_status = cur

        if cur == "confirmed":
            state = load_state(state_file)
            state.update({
                "bot_token": st.get("bot_token", ""),
                "ilink_bot_id": st.get("ilink_bot_id", ""),
                "ilink_user_id": st.get("ilink_user_id", ""),
                "baseurl": (st.get("baseurl") or DEFAULT_BASE_URL).rstrip("/"),
                "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            })
            save_state(state, state_file)
            print(
                f"[wechat_clawbot] LOGIN CONFIRMED! bot_id={state['ilink_bot_id']} "
                f"user_id={state['ilink_user_id']} saved -> {state_file}"
            )
            return state
        if cur == "expired":
            raise RuntimeError("QR code expired. Please run --login again.")
        time.sleep(2)

    raise TimeoutError(f"QR login timed out after {timeout_sec}s.")


def send_text_message(
    text: str,
    state_file: Path = DEFAULT_STATE_FILE,
    to_user_id: str = "",
    context_token: str = "",
) -> dict[str, Any]:
    state = load_state(state_file)
    token = state.get("bot_token", "")
    if not token:
        raise RuntimeError("Not logged in to WeChat ClawBot. Run `python scripts/wechat_clawbot.py --login` first.")

    base_url = (state.get("baseurl") or DEFAULT_BASE_URL).rstrip("/")
    target_user = to_user_id or state.get("ilink_user_id", "")
    ctx = context_token or state.get("context_token", "")
    if not target_user:
        raise RuntimeError("Missing ilink_user_id in .weixin_clawbot.json.")

    msg_obj: dict[str, Any] = {
        "to_user_id": target_user,
        "from_user_id": "",
        "client_id": f"adp-{uuid.uuid4().hex[:16]}",
        "message_type": 2,
        "message_state": 2,
        "item_list": [{"type": 1, "text_item": {"text": text}}],
    }
    if ctx:
        msg_obj["context_token"] = ctx

    payload = {
        "msg": msg_obj,
        "base_info": {"channel_version": CHANNEL_VERSION},
    }
    return api_post(f"{base_url}/ilink/bot/sendmessage", payload, token=token, timeout=20)


def extract_text_from_msg(msg: dict[str, Any]) -> str:
    parts: list[str] = []
    for item in msg.get("item_list") or []:
        if item.get("type") == 1 and isinstance(item.get("text_item"), dict):
            t = (item["text_item"].get("text") or "").strip()
            if t:
                parts.append(t)
    return "\n".join(parts).strip()


def poll_once(state: dict[str, Any], timeout: int = 40) -> tuple[list[dict[str, Any]], str]:
    base_url = (state.get("baseurl") or DEFAULT_BASE_URL).rstrip("/")
    token = state.get("bot_token", "")
    buf = state.get("get_updates_buf", "")
    payload = {
        "get_updates_buf": buf,
        "base_info": {"channel_version": CHANNEL_VERSION},
    }
    resp = api_post(f"{base_url}/ilink/bot/getupdates", payload, token=token, timeout=timeout)
    if resp.get("errcode") == -14:
        raise RuntimeError("WeChat ClawBot session expired (errcode=-14). Please run --login again.")
    new_buf = resp.get("get_updates_buf") or buf
    msgs = resp.get("msgs") or []
    return msgs, new_buf


def cmd_listen(
    state_file: Path,
    data_dir: Path,
    site_url: str,
    once_hello: bool = False,
) -> None:
    state = load_state(state_file)
    if not state.get("bot_token"):
        raise RuntimeError("Not logged in. Run `python scripts/wechat_clawbot.py --login` first.")

    mode_desc = "waiting for 1 greeting message" if once_hello else "listening continuously"
    print(f"[wechat_clawbot] {mode_desc} via {state.get('baseurl', DEFAULT_BASE_URL)} ...")
    sys.stdout.flush()

    while True:
        try:
            msgs, new_buf = poll_once(state, timeout=45)
            if new_buf != state.get("get_updates_buf"):
                state["get_updates_buf"] = new_buf
                save_state(state, state_file)

            for msg in msgs:
                if msg.get("message_type") != 1:
                    continue
                sender = msg.get("from_user_id") or state.get("ilink_user_id", "")
                ctx = msg.get("context_token") or ""
                text = extract_text_from_msg(msg)
                if sender:
                    state["ilink_user_id"] = sender
                if ctx:
                    state["context_token"] = ctx
                save_state(state, state_file)

                print(f"[wechat_clawbot] recv from {sender}: {text!r}")
                sys.stdout.flush()

                if once_hello:
                    issue = load_json(data_dir / "issues" / "latest.json")
                    reply = format_daily_quiz(issue, site_url)
                    res = send_text_message(reply, state_file=state_file, to_user_id=sender, context_token=ctx)
                    print(f"[wechat_clawbot] replied with today's digest! resp={res}")
                    return

                reply = handle_chat_message(text, data_dir=data_dir, site_url=site_url)
                res = send_text_message(reply, state_file=state_file, to_user_id=sender, context_token=ctx)
                print(f"[wechat_clawbot] sent reply -> resp={res}")
                sys.stdout.flush()
        except KeyboardInterrupt:
            print("\n[wechat_clawbot] stopped.")
            return
        except Exception as exc:
            print(f"[wechat_clawbot] warn: {exc}", file=sys.stderr)
            time.sleep(3)


def main() -> None:
    ap = argparse.ArgumentParser(description="Zero-OpenClaw native WeChat ClawBot (Tencent iLink Bot API)")
    ap.add_argument("--state-file", default=str(DEFAULT_STATE_FILE), help="Local credentials file (git-ignored)")
    ap.add_argument("--data-dir", default=str(REPO_ROOT / "data"), help="Data directory")
    ap.add_argument("--site-url", default=os.environ.get("SITE_URL", "https://scalesky.cc"))
    ap.add_argument("--login", action="store_true", help="Show official WeChat ClawBot QR code and bind personal WeChat")
    ap.add_argument("--no-browser", action="store_true", help="Do not auto-open QR HTML page in browser")
    ap.add_argument("--status", action="store_true", help="Print current binding status (token masked)")
    ap.add_argument("--send", default="", help="Send a plain text message to your bound WeChat")
    ap.add_argument("--send-issue", default="", help="Send formatted daily digest from an issue JSON path")
    ap.add_argument("--wait-hello", action="store_true", help="Wait for 1 incoming WeChat message, save context_token, and reply with today's digest")
    ap.add_argument("--listen", action="store_true", help="Run continuous two-way interactive WeChat bot listener")
    args = ap.parse_args()

    state_file = Path(args.state_file)
    data_dir = Path(args.data_dir)

    if args.login:
        cmd_login(state_file, open_browser=not args.no_browser)
        return

    if args.status:
        st = load_state(state_file)
        tok = st.get("bot_token", "")
        masked = (tok[:8] + "…" + tok[-4:]) if len(tok) > 14 else ("(set)" if tok else "(not set)")
        print(json.dumps({
            "logged_in": bool(tok),
            "bot_token": masked,
            "ilink_bot_id": st.get("ilink_bot_id", ""),
            "ilink_user_id": st.get("ilink_user_id", ""),
            "baseurl": st.get("baseurl", DEFAULT_BASE_URL),
            "has_context_token": bool(st.get("context_token")),
            "state_file": str(state_file),
        }, ensure_ascii=False, indent=2))
        return

    if args.send:
        res = send_text_message(args.send, state_file=state_file)
        print(f"[wechat_clawbot] send resp: {res}")
        return

    if args.send_issue:
        issue = load_json(Path(args.send_issue))
        text = format_daily_quiz(issue, args.site_url)
        res = send_text_message(text, state_file=state_file)
        print(f"[wechat_clawbot] send_issue resp: {res}")
        return

    if args.wait_hello:
        cmd_listen(state_file, data_dir, args.site_url, once_hello=True)
        return

    if args.listen:
        cmd_listen(state_file, data_dir, args.site_url, once_hello=False)
        return

    ap.print_help()


if __name__ == "__main__":
    main()
