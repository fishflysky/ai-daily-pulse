#!/usr/bin/env python3
"""One-command daily pipeline runner: fetch -> generate -> (optional) obsidian -> notify."""

from __future__ import annotations

import argparse
import datetime as dt
import os
import subprocess
import sys
from pathlib import Path

from profile_utils import load_dotenv

load_dotenv()

SCRIPTS_DIR = Path(__file__).resolve().parent


def run_step(cmd: list[str]) -> None:
    print(f"\n>>> {' '.join(cmd)}")
    subprocess.run(cmd, check=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Run full AI Daily Pulse v2.0 pipeline")
    ap.add_argument("--date", default=dt.date.today().isoformat(), help="Issue date YYYY-MM-DD")
    ap.add_argument("--data-dir", default="data", help="Data root directory")
    ap.add_argument("--site-url", default=os.environ.get("SITE_URL", "https://scalesky.cc"))
    ap.add_argument("--channels", default="all", help="Notifier channels (comma-separated or 'all')")
    ap.add_argument("--obsidian-dir", default=os.environ.get("OBSIDIAN_DAILY_DIR", ""), help="Optional Obsidian export folder")
    ap.add_argument("--profile", default="", help="Optional path to config/user-profile.local.yaml")
    ap.add_argument(
        "--brain",
        choices=["auto", "agent", "api", "github"],
        default=os.environ.get("BRAIN_MODE", "auto"),
        help="Brain mode: agent (built-in Agent LLM), github (GitHub Models), api (DeepSeek/OpenAI), or auto",
    )
    ap.add_argument("--skip-fetch", action="store_true", help="Skip news fetching")
    ap.add_argument("--skip-notify", action="store_true", help="Skip chat notification")
    ap.add_argument("--mock", action="store_true", help="Generate offline demo issue without LLM API key")
    ap.add_argument("--dry-run", action="store_true", help="Preview notifications without sending")
    args = ap.parse_args()

    py = sys.executable

    if not args.skip_fetch:
        fetch_cmd = [
            py, str(SCRIPTS_DIR / "fetch_news.py"),
            "--date", args.date,
            "--out", str(Path(args.data_dir) / "raw" / f"{args.date}-news.json"),
            "--seen-file", str(Path(args.data_dir) / "seen_urls.json"),
        ]
        if args.profile:
            fetch_cmd += ["--profile", args.profile]
        if args.dry_run:
            fetch_cmd.append("--no-mark-seen")
        run_step(fetch_cmd)

    gen_cmd = [
        py, str(SCRIPTS_DIR / "generate_daily.py"),
        "--date", args.date,
        "--data-dir", args.data_dir,
        "--brain", args.brain,
    ]
    if args.profile:
        gen_cmd += ["--profile", args.profile]
    if args.mock:
        gen_cmd.append("--mock")
    run_step(gen_cmd)

    if args.brain == "agent" and not args.mock:
        print("\n[run_daily] brain=agent paused after prompt export. Have your Agent author the JSON, then run --ingest & notify.py.")
        return

    issue_file = str(Path(args.data_dir) / "issues" / f"{args.date}.json")

    if args.obsidian_dir:
        run_step([
            py, str(SCRIPTS_DIR / "obsidian_export.py"),
            "--issue", issue_file,
            "--vault-dir", args.obsidian_dir,
            "--site-url", args.site_url,
        ])

    if not args.skip_notify:
        notify_cmd = [
            py, str(SCRIPTS_DIR / "notify.py"),
            "--issue", issue_file,
            "--site-url", args.site_url,
            "--channels", args.channels,
        ]
        if args.dry_run:
            notify_cmd.append("--dry-run")
        run_step(notify_cmd)

    print(f"\n[run_daily] done! Issue ready at {issue_file}")


if __name__ == "__main__":
    main()
