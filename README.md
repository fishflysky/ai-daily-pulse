<h1 align="center">🍿 AI Daily Pulse · 装在你自己 Agent 里的微信 AI 吃瓜智囊</h1>

<p align="center">
  <a href="./README.md"><b>简体中文</b></a> · <a href="./README_EN.md">English</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-v2.0-10B981?style=for-the-badge" alt="Version">
  <img src="https://img.shields.io/badge/WeChat-Native_ClawBot_(iLink)-07C160?style=for-the-badge" alt="WeChat ClawBot">
  <img src="https://img.shields.io/badge/Agents-Antigravity_%7C_Claude_Code_%7C_Codex-7C3AED?style=for-the-badge" alt="Multi-Agent">
  <img src="https://img.shields.io/badge/Brain-Built--in_%7C_GitHub_Models_%7C_DeepSeek-2563EB?style=for-the-badge" alt="3 Brain Modes">
  <img src="https://img.shields.io/badge/Deps-Zero_Pip-F59E0B?style=for-the-badge" alt="Zero Pip">
  <img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="MIT License">
</p>

<p align="center">
  <b>脱离 OpenClaw · 原生直连个人微信 ClawBot · 结合你真实工作上下文 · 难度直降 90% 的 5 张轻松趣味卡</b><br/>
  为 <b>Antigravity</b>、<b>Claude Code</b>、<b>Codex</b> 等现代 AI Agent 打造：每天 2 分钟，不考背书不焦虑，在微信里轻松吃瓜长谈资
</p>

<p align="center">
  🌐 在线体验：<a href="https://scalesky.cc"><b>scalesky.cc</b></a> · 📖 <a href="./docs/wechat-setup.md"><b>微信 ClawBot 扫码直连指南</b></a> · 🧩 <a href="./SKILL.md"><b>Agent Skill</b></a>
</p>

---

## ✨ 为什么从 v1.0 颠覆重构到 `ai-daily-pulse` v2.0？

| 维度 | 旧版 v1.0 (`openclaw-ai-daily`) | 全新 v2.0 (`ai-daily-pulse`) |
|---|---|---|
| **微信直连方式** | 仅支持 Telegram，依赖 OpenClaw | **零龙虾原生直连微信官方 ClawBot**（纯 Python 直连腾讯 `ilinkai.weixin.qq.com` 协议，扫码即进个人微信列表，支持双向聊天互动；同时兼容企业微信 / WxPusher / Server酱 / 飞书 / 钉钉） |
| **适配 Agent** | 强绑定 OpenClaw | **原生面向 Antigravity / Claude Code / Codex / Cursor**（标准 `SKILL.md` + AI 一键代部署） |
| **内容与难度** | 10 道硬核四选一，答错标红叉 | **难度直降 90%**：5 张 2 分钟趣味卡（⚡真假吃瓜 / 🎯直觉猜猜 / 🔮生活类比 / 💬压轴无对错站队），答错变成温暖的「💡冷知识反转」+ 今日冲浪称号 + 概念图鉴 |
| **个性化价值** | 千人一面通用新闻 | **结合你的真实情况推送**：读取你本机私密画像（永不上传），每条新闻和每张卡都给出一句直击痛点的 **「🎯 和你有关」** |
| **大模型选择** | 写死特定 API | **3 种大脑自由切换**：① 复用你自己的 Agent 内置大脑（**0 Key**）② GitHub Actions 免费 **GitHub Models**（**免申请第三方 Key**）③ 自定义 **DeepSeek / 通义 / OpenAI API** |
| **资讯与依赖** | 依赖限额 SerpAPI | **免 Key 并发一手源**（HuggingFace Daily Papers / HN 定向搜索 / OpenAI & Verge & TechCrunch & Google AI RSS）+ **0 第三方 `pip` 依赖** |

---

## 🏗️ 系统架构

```mermaid
flowchart TD
    P["👤 个人实况画像 (仅存本机 .local.yaml)<br/>身份 · 在做项目 · 关注词 · 屏蔽噪音"] --> B
    P --> C
    A["🆓 免费一手资讯源<br/>HF Daily Papers · HN 定向检索 · OpenAI/Verge/TC/Google RSS"] --> B["scripts/fetch_news.py<br/>并发抓取 + 画像加权 + 14天去重"]
    B --> C{"scripts/generate_daily.py<br/>3 种大脑模式自由切换"}
    C -->|"--brain agent (0 Key)"| C1["🤖 复用 Antigravity / Claude Code / Codex 内置大脑"]
    C -->|"--brain github (免申请Key)"| C2["☁️ GitHub Models (GITHUB_TOKEN)"]
    C -->|"--brain api"| C3["🔑 自定义 DeepSeek / 通义 / OpenAI"]

    C1 --> D["📦 结构化数据底座<br/>data/issues/YYYY-MM-DD.json + glossary.json"]
    C2 --> D
    C3 --> D

    D --> E1["💚 原生微信 ClawBot (scripts/wechat_clawbot.py)<br/>脱离 OpenClaw · 扫码直连个人微信 · 双向聊天互动"]
    D --> E2["💬 9 通道多端推送 (scripts/notify.py)<br/>企业微信 / WxPusher / Server酱 / 飞书 / 钉钉 / Bark / TG"]
    D --> E3["🧠 Obsidian 双链日报 + AI 概念图鉴"]
    D --> E4["🌐 scalesky.cc (GitHub Pages 交互活站)"]
```

---

## 🚀 3 分钟实战上手

### 方式 1：脱离 OpenClaw，扫码直连个人微信 ClawBot（⭐ 最丝滑）

全程 **0 第三方 `pip install`**，纯 Python 标准库即可运行：

```bash
git clone https://github.com/fishflysky/ai-daily-pulse.git
cd ai-daily-pulse

# 1. 弹出微信官方 ClawBot 绑定二维码，手机微信扫一下确认（凭据仅存本机，绝不上传）
python3 scripts/wechat_clawbot.py --login

# 2. 抓取今日一手新闻并生成 5 张轻松趣味卡（--mock 可先 0 Key 体验）
python3 scripts/run_daily.py --mock --skip-notify

# 3. 开启个人微信双向互动（在微信给 ClawBot 发“你好”或“今日吃瓜”立即收到卡片！）
python3 scripts/wechat_clawbot.py --listen
```

在个人微信里直接和 ClawBot 聊天：
- 发 **`今日吃瓜`** → 收到今天 3 条 30 秒大白话趣闻（附「🎯和你有关」）+ 5 张零压力趣味卡
- 发 **`1对 2A 3A 4假 5B`** → 秒解温暖「💡冷知识反转」+ 今日冲浪人格称号 + 点亮 AI 概念图鉴
- 发 **`图鉴`** 或 **`概念 MCP`** → 随时查大白话概念收集册

### 方式 2：一句话让你的 Agent 替你全自动部署（Antigravity / Claude Code / Codex）

把仓库链接直接丢给你的 Agent：

> **“帮我读取 `https://github.com/fishflysky/ai-daily-pulse` 的 `SKILL.md`，结合我平时的工作情况，帮我部署好个人专属微信 AI 吃瓜机器人。”**

Agent 会自动调用 `scripts/auto_deploy.py`：探测环境 → 自动结合你的上下文写私密画像 `config/user-profile.local.yaml` → 让你自由选择 **Agent 内置大脑（0 Key）/ GitHub Models / DeepSeek API** → 弹出微信 ClawBot 二维码扫码即通！

### 方式 3：零服务器云端每晚 20:00 自动推送（GitHub Actions）

1. Fork 本仓库 → **Settings → Secrets and variables → Actions**。
2. 添加任意推送渠道 Secret（支持微信 ClawBot、企业微信机器人、WxPusher、Server酱³、PushPlus、飞书、钉钉、Telegram，详见 [docs/wechat-setup.md](./docs/wechat-setup.md)）。
   - *大模型默认自动免费使用 **GitHub Models**（已声明 `permissions: models: read`，无需填任何 LLM Key）；想切 DeepSeek 再填 `LLM_API_KEY` 即可。*
3. 点开 **Actions → Daily AI Pulse → Run workflow** 立即试跑，之后每晚 20:00 电脑关机照常送达！

---

## 📂 项目结构

```text
ai-daily-pulse/
├── SKILL.md                             # 多 Agent 标准 Skill（Antigravity / Claude Code / Codex）
├── .github/workflows/daily-ai-pulse.yml # GitHub Actions 零服务器定时调度（内置 GitHub Models 免 Key 兜底）
├── .env.example                         # 3 种大脑模式 + 多通道推送环境变量模板
├── config/
│   ├── user-profile.example.yaml        # 个人实况画像模板（本地 .local.yaml 绝不上传）
│   └── agent-prompt.md                  # v2.0 轻松趣味交互规范
├── scripts/
│   ├── wechat_clawbot.py                # 零龙虾原生微信 ClawBot 客户端（官方 iLink API 扫码 + 双向收发）
│   ├── wechat_bot_bridge.py             # 轻松问答解析 + 概念图鉴查询 + 轻量 HTTP Webhook 桥
│   ├── notify.py                        # 10 通道统一推送（ClawBot / 企业微信 / WxPusher / Server酱 / 飞书 / 钉钉等）
│   ├── fetch_news.py                    # 免 Key 并发一手资讯采集 + 个人画像加权 + 14 天去重
│   ├── generate_daily.py                # 3 模式大脑引擎（agent / github / api）+ 5 张轻松趣味卡
│   ├── obsidian_export.py               # Obsidian 双链日报 + AI 概念图鉴导出器
│   ├── auto_deploy.py                   # AI 专用一键环境探测 / 画像生成 / 托管部署脚本
│   ├── profile_utils.py                 # 零依赖 .env 与个人画像解析器
│   └── run_daily.py                     # 一键串联全流程总控脚本
├── data/
│   ├── issues/                          # 每日结构化 JSON & latest.json
│   ├── glossary.json                    # 累计点亮的 AI 概念图鉴
│   └── index.json                       # 往期归档索引
└── docs/
    └── wechat-setup.md                  # 微信 ClawBot 直连 + 国内 IM 接入 + AI 代部署保姆指南
```

## 🤝 相关项目

- [video-to-kb](https://github.com/fishflysky/video-to-kb) — 抖音 / B 站 / YouTube 多模态视频精读入库 Agent Skill

## 📄 License

[MIT](./LICENSE) © 2026 [fishflysky](https://github.com/fishflysky)
