---
name: ai-daily-pulse
description: >-
  Personal AI Daily Pulse inside YOUR OWN Agent: auto-learns your real role,
  active projects, and interests into a private local profile, fetches free
  first-hand AI news ranked for you, turns them into a 2-minute low-stress
  5-card interactive digest (90% lower difficulty + "For You" personal relevance),
  lets you freely choose your Brain Mode (built-in Agent LLM with 0 extra API key,
  free GitHub Models, or DeepSeek/OpenAI API), delivers via your Agent's native
  channel or WeChat/WeCom/Feishu/DingTalk/Telegram, and exports collectible
  Obsidian concept cards. Includes an AI Auto-Deploy protocol for near-zero
  manual setup.
---

# AI Daily Pulse v2.0 (`ai-daily-pulse`)

> **Built for modern AI Agents (Antigravity / Claude Code / Codex) — zero OpenClaw required**: reads your real local context, filters free first-hand AI news for what matters to your active work, and delivers 5 breezy, 90%-easier interactive cards straight into your personal WeChat via native **WeChat ClawBot** (`ilinkai.weixin.qq.com`) or 9 other IM channels.

---

## 3 Selectable Brain Modes (Zero Lock-In)

Users can freely choose how the daily digest is generated:

| Mode | Flag / Env | Extra LLM API Key? | Best For |
|---|---|---|---|
| **1. Agent 内置大脑** ⭐ | `--brain agent` | **0 Key（完全免费复用当前 Agent）** | 装在自己的 Antigravity / Claude Code / OpenClaw / Codex 里，直接用自身大模型与自身推送通道 |
| **2. GitHub Models 云端** ⭐ | `--brain github` | **0 第三方 Key（复用 `GITHUB_TOKEN`）** | 零服务器 GitHub Actions 每天 20:00 自动跑，免申请外部 API Key |
| **3. 自定义 API** | `--brain api` | 填 `LLM_API_KEY` | 自由接入 DeepSeek / 通义千问 / 智谱 / Kimi / OpenRouter / OpenAI |

---

## Workflow 1 — Zero-Effort AI Auto-Deploy (When a User Says "帮我部署")

When a user pastes this repo and asks their Agent to deploy it for them, execute these steps automatically (never ask the user to edit files or run commands manually):

1. **Inspect Local Environment**:
   ```bash
   python scripts/auto_deploy.py --inspect
   ```
2. **Auto-Build Personal Context Profile (Cold-Start Without Long Forms)**:
   - Quietly inspect the user's existing Agent context (e.g., workspace folders, `USER.md` / `MEMORY.md` / Obsidian profile note if available).
   - Infer their `role`, 2–3 `current_projects`, `interests`, `search_keywords`, and `avoid_topics`.
   - Confirm in **one concise sentence** with the user, then save privately (git-ignored, never pushed):
     ```bash
     python scripts/auto_deploy.py --write-profile \
       --role "<inferred role>" \
       --projects "<proj1>;<proj2>" \
       --interests "<interest1>,<interest2>" \
       --keywords "<kw1>,<kw2>,<kw3>"
     ```
3. **Ask Only 2 Minimal Choices**:
   - **Brain Mode**: Use this Agent's built-in brain (`agent`, 0 API key), GitHub Models cloud (`github`, 0 external key), or custom DeepSeek/OpenAI API (`api`)?
   - **Delivery Channel**: Connect personal WeChat directly via zero-OpenClaw native **WeChat ClawBot** (`python scripts/wechat_clawbot.py --login` → scan official QR once), deliver directly in this Agent's chat, OR use cloud webhooks (`wecom_webhook` / `wxpusher` / `serverchan` / `pushplus` / `feishu` / `dingtalk`).
4. **Auto-Install & Verify**:
   - Install skill locally: `python scripts/auto_deploy.py --install-skill ~/.agents/skills`
   - If using native WeChat ClawBot: run `python scripts/wechat_clawbot.py --login` so the user scans once, then `python scripts/wechat_clawbot.py --wait-hello` (or `--listen`).
   - If using GitHub Actions cloud mode: `python scripts/auto_deploy.py --setup-github --run-now`
   - If using Antigravity `/schedule` or local cron: register a daily `0 20 * * *` run.

---

## Workflow 2 — Daily Personalized Run (Using Agent's Built-In Brain, 0 External API Key)

1. **Fetch Profile-Ranked Free AI News**:
   ```bash
   python scripts/fetch_news.py --profile config/user-profile.local.yaml
   ```
2. **Export Prompt Context for This Agent's Built-In Brain**:
   ```bash
   python scripts/generate_daily.py --brain agent --profile config/user-profile.local.yaml
   ```
3. **Author Today's Personalized Fun 5-Card JSON Directly (No External LLM Call!)**:
   - Read `data/raw/<YYYY-MM-DD>-agent-prompt.md`.
   - Generate the JSON strictly matching the schema (5 breezy cards: `true_or_myth`, `intuition`, `analogy`, `true_or_myth`, `hot_take` with `answer: null`, plus `why_it_matters_to_you` tailored to the user's real projects!).
   - Write the JSON to `data/issues/<YYYY-MM-DD>.json`.
4. **Validate, Update Glossary & Deliver**:
   ```bash
   python scripts/generate_daily.py --ingest data/issues/<YYYY-MM-DD>.json
   ```
   - Optional Obsidian export: `python scripts/obsidian_export.py --issue data/issues/latest.json --vault-dir "<VAULT_DIR>"`
   - Deliver via Agent's own reply/channel **OR** push to WeChat/IM:
     ```bash
     python scripts/notify.py --issue data/issues/latest.json
     ```

## Workflow 3 — Daily Run via Custom API or GitHub Models

```bash
# Custom API (DeepSeek / Qwen / OpenAI)
python scripts/run_daily.py --brain api --profile config/user-profile.local.yaml

# Zero-key GitHub Models (inside GitHub Actions or with GITHUB_TOKEN)
python scripts/run_daily.py --brain github --profile config/user-profile.local.yaml
```
