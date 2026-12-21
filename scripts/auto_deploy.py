#!/usr/bin/env python3
"""Zero-dependency AI Auto-Deployer for AI Daily Pulse v2.0.

Designed to be invoked by a user's own AI Agent (Antigravity / Claude Code / Codex /
OpenClaw / Cursor) so the human does near-zero manual setup:
  1. `--inspect`: Detect local tools, Agent skill directories, GitHub CLI auth, and active env channels.
  2. `--write-profile`: Persist AI-inferred personal profile to config/user-profile.local.yaml (git-ignored).
  3. `--install-skill`: Install SKILL.md + scripts into local Agent skill directories.
  4. `--setup-github`: Auto-fork (if needed), push secrets from current env via `gh secret set`,
     enable the daily GitHub Actions workflow, and optionally trigger a live test run.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from profile_utils import load_dotenv

load_dotenv()

REPO_ROOT = Path(__file__).resolve().parent.parent

SECRET_ENV_KEYS = [
    "LLM_BASE_URL",
    "LLM_API_KEY",
    "LLM_MODEL",
    "LLM_FALLBACK_MODELS",
    "BRAIN_MODE",
    "WECHAT_CLAWBOT_TOKEN",
    "WECHAT_CLAWBOT_USER_ID",
    "WECHAT_CLAWBOT_BASEURL",
    "WECHAT_CLAWBOT_CONTEXT_TOKEN",
    "WECOM_WEBHOOK_URL",
    "WECOM_CORP_ID",
    "WECOM_CORP_SECRET",
    "WECOM_AGENT_ID",
    "WXPUSHER_APP_TOKEN",
    "WXPUSHER_UIDS",
    "SERVERCHAN_SENDKEY",
    "PUSHPLUS_TOKEN",
    "FEISHU_WEBHOOK_URL",
    "FEISHU_SECRET",
    "DINGTALK_WEBHOOK_URL",
    "DINGTALK_SECRET",
    "BARK_URL",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "SERPAPI_KEY",
]


def cmd_exists(name: str) -> bool:
    return shutil.which(name) is not None


def gh_active_user() -> str | None:
    if not cmd_exists("gh"):
        return None
    try:
        res = subprocess.run(
            ["gh", "api", "user", "--jq", ".login"],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        return res.stdout.strip() or None
    except Exception:
        return None


def inspect_env() -> dict[str, Any]:
    home = Path.home()
    skill_roots = {
        "shared_agents": str(home / ".agents" / "skills"),
        "claude_code": str(home / ".claude" / "skills"),
        "openclaw": str(home / ".openclaw" / "skills"),
        "antigravity_config": str(home / ".gemini" / "config" / "skills"),
    }
    present_skill_roots = {k: v for k, v in skill_roots.items() if Path(v).parent.exists()}
    configured_secrets = [k for k in SECRET_ENV_KEYS if os.environ.get(k, "").strip()]

    return {
        "os": platform.system(),
        "python": sys.executable,
        "tools": {
            "git": cmd_exists("git"),
            "gh": cmd_exists("gh"),
            "openclaw": cmd_exists("openclaw"),
        },
        "gh_user": gh_active_user(),
        "has_local_profile": (REPO_ROOT / "config" / "user-profile.local.yaml").exists(),
        "detected_agent_roots": present_skill_roots,
        "configured_env_keys": configured_secrets,
        "recommended_brain_modes": [
            "agent (0 extra API key — uses your own Agent's built-in LLM)",
            "github (0 external API key — uses GitHub Models via GITHUB_TOKEN in Actions)",
            "api (bring your own DeepSeek / Qwen / GLM / Kimi / OpenAI API key)",
        ],
    }


def write_profile_yaml(
    role: str,
    projects: list[str],
    interests: list[str],
    keywords: list[str],
    avoid: list[str],
    custom_rss: list[str],
    tone: str,
) -> Path:
    out = REPO_ROOT / "config" / "user-profile.local.yaml"
    out.parent.mkdir(parents=True, exist_ok=True)

    def fmt_list(key: str, items: list[str]) -> list[str]:
        clean = [i.strip() for i in items if i.strip()]
        if not clean:
            return [f"{key}: []"]
        return [f"{key}:"] + [f'  - "{i.replace(chr(34), chr(39))}"' for i in clean]

    lines = [
        "# Auto-generated local personal profile (git-ignored, never pushed)",
        f'role: "{role.replace(chr(34), chr(39))}"',
        *fmt_list("current_projects", projects),
        *fmt_list("interests", interests),
        *fmt_list("search_keywords", keywords),
        *fmt_list("avoid_topics", avoid),
        *fmt_list("custom_rss", custom_rss),
        f'tone: "{tone.replace(chr(34), chr(39))}"',
        'language: "zh-CN"',
        "",
    ]
    out.write_text("\n".join(lines), encoding="utf-8")
    return out


def install_skill(target_dir: Path) -> Path:
    dest = target_dir / "ai-daily-pulse"
    dest.mkdir(parents=True, exist_ok=True)
    for rel in ("SKILL.md", "README.md", ".env.example"):
        src = REPO_ROOT / rel
        if src.exists():
            shutil.copy2(src, dest / rel)
    for subdir in ("scripts", "config", "docs"):
        src_dir = REPO_ROOT / subdir
        if src_dir.exists():
            dst_dir = dest / subdir
            dst_dir.mkdir(parents=True, exist_ok=True)
            for item in src_dir.iterdir():
                if item.is_file() and item.name not in ("cron-job.json", "user-profile.local.yaml"):
                    shutil.copy2(item, dst_dir / item.name)
    return dest


def setup_github(repo: str, run_now: bool, mock: bool) -> dict[str, Any]:
    if not cmd_exists("gh"):
        raise RuntimeError("GitHub CLI (`gh`) is required for --setup-github.")

    user = gh_active_user()
    if not user:
        raise RuntimeError("GitHub CLI is not authenticated. Run `gh auth login` first.")

    target_repo = repo or f"{user}/ai-daily-pulse"

    # Upload any set secret env vars securely via stdin (never printed in args or logs)
    synced: list[str] = []
    for key in SECRET_ENV_KEYS:
        val = os.environ.get(key, "").strip()
        if not val:
            continue
        subprocess.run(
            ["gh", "secret", "set", key, "--repo", target_repo],
            input=val,
            text=True,
            check=True,
        )
        synced.append(key)

    result: dict[str, Any] = {
        "repo": target_repo,
        "synced_secrets": synced,
        "workflow_triggered": False,
    }

    if run_now:
        cmd = [
            "gh", "workflow", "run", "daily-ai-pulse.yml",
            "--repo", target_repo,
            "-f", f"mock={'true' if mock else 'false'}",
            "-f", "dry_run=false",
        ]
        subprocess.run(cmd, check=True)
        result["workflow_triggered"] = True
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description="AI Auto-Deployer for AI Daily Pulse v2.0")
    ap.add_argument("--inspect", action="store_true", help="Inspect local environment and print JSON")
    ap.add_argument("--write-profile", action="store_true", help="Write config/user-profile.local.yaml")
    ap.add_argument("--role", default="AI 效率与工作流玩家")
    ap.add_argument("--projects", default="", help="Semicolon-separated active projects")
    ap.add_argument("--interests", default="", help="Comma-separated interests")
    ap.add_argument("--keywords", default="", help="Comma-separated English/CN search keywords")
    ap.add_argument("--avoid", default="纯融资八卦,币圈炒作", help="Comma-separated topics to demote")
    ap.add_argument("--custom-rss", default="", help="Comma-separated extra RSS URLs")
    ap.add_argument("--tone", default="像懂你的聪明朋友在微信聊天，大白话、有梗、零考试压迫感")
    ap.add_argument("--install-skill", default="", help="Install skill into target skills directory (e.g. ~/.agents/skills)")
    ap.add_argument("--setup-github", action="store_true", help="Sync env secrets to GitHub Actions and optionally trigger run")
    ap.add_argument("--repo", default="", help="Target GitHub repo owner/name")
    ap.add_argument("--run-now", action="store_true", help="Trigger GitHub Actions workflow immediately after syncing secrets")
    ap.add_argument("--mock", action="store_true", help="Use mock mode when triggering workflow")
    args = ap.parse_args()

    if args.inspect:
        print(json.dumps(inspect_env(), ensure_ascii=False, indent=2))
        return

    if args.write_profile:
        path = write_profile_yaml(
            role=args.role,
            projects=[p for p in args.projects.split(";") if p.strip()],
            interests=[i for i in args.interests.split(",") if i.strip()],
            keywords=[k for k in args.keywords.split(",") if k.strip()],
            avoid=[a for a in args.avoid.split(",") if a.strip()],
            custom_rss=[r for r in args.custom_rss.split(",") if r.strip()],
            tone=args.tone,
        )
        print(f"[auto_deploy] saved personal profile -> {path}")
        return

    if args.install_skill:
        dest = install_skill(Path(args.install_skill).expanduser())
        print(f"[auto_deploy] installed ai-daily-pulse skill -> {dest}")
        return

    if args.setup_github:
        res = setup_github(args.repo, run_now=args.run_now, mock=args.mock)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return

    ap.print_help()


if __name__ == "__main__":
    main()
