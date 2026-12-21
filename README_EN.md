<h1 align="center">🍿 AI Daily Pulse</h1>

<p align="center">
  <a href="./README.md">简体中文</a> · <a href="./README_EN.md"><b>English</b></a>
</p>

<p align="center">
  <b>Your Personal, Low-Stress AI Daily Companion Inside Antigravity, Claude Code & Codex — With Native Zero-OpenClaw WeChat ClawBot Support</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/WeChat-Native_ClawBot_(iLink)-07C160?style=for-the-badge" alt="WeChat ClawBot">
  <img src="https://img.shields.io/badge/Agents-Antigravity_%7C_Claude_Code_%7C_Codex-7C3AED?style=for-the-badge" alt="Multi-Agent">
  <img src="https://img.shields.io/badge/Deps-Zero_Pip-F59E0B?style=for-the-badge" alt="Zero Pip">
  <img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="MIT License">
</p>

## ✨ Highlights

- **Native WeChat ClawBot Without OpenClaw (`scripts/wechat_clawbot.py`)**: Pure Python stdlib client speaking directly to Tencent's official iLink Bot API (`ilinkai.weixin.qq.com`). Scan one QR code to bind personal WeChat with full two-way interactive chat.
- **90% Easier, Zero Exam Stress**: 5 breezy 2-minute interactive cards per day (True-or-Myth, plain-language intuition, real-life analogy, and a no-wrong-answer Hot Take), positive surfer personas, warm plot-twist reveals, and collectible **AI Glossary** cards.
- **Context-Aware ("For You")**: Reads your private local profile (`config/user-profile.local.yaml`, git-ignored) so every story explains *why it matters to your active projects*.
- **3 Selectable Brain Modes**:
  1. `--brain agent`: Reuse your own Agent's built-in LLM (**0 external API key**).
  2. `--brain github`: Free **GitHub Models** inside GitHub Actions (`permissions: models: read`, **0 third-party key**).
  3. `--brain api`: Bring any OpenAI-compatible API (DeepSeek, Qwen, GLM, Kimi, OpenRouter, OpenAI).
- **10 Delivery Channels + Obsidian Export**: Native WeChat ClawBot, WeCom Webhook/App, WxPusher, ServerChan, PushPlus, Feishu, DingTalk, Bark, Telegram, plus Obsidian wikilink + Basic Memory Markdown export.

## 🚀 Quick Start

```bash
git clone https://github.com/fishflysky/ai-daily-pulse.git
cd ai-daily-pulse

# 1. Bind your personal WeChat directly via official ClawBot QR (no OpenClaw needed)
python3 scripts/wechat_clawbot.py --login

# 2. Fetch free first-hand AI news & generate a demo 5-card issue
python3 scripts/run_daily.py --mock --skip-notify

# 3. Start two-way WeChat chat listener (say "今日吃瓜" in WeChat!)
python3 scripts/wechat_clawbot.py --listen
```

Or simply hand this repository URL to **Antigravity / Claude Code / Codex** and ask it to follow [SKILL.md](./SKILL.md) to auto-deploy your personalized daily bot!

## 📄 License

[MIT](./LICENSE) © 2026 [fishflysky](https://github.com/fishflysky)
