# 💬 微信 ClawBot 直连 & 国内聊天机器人接入指南（脱离 OpenClaw · 零第三方依赖）

本指南教你 2 分钟把 **AI Daily Pulse v2.0** 接入你的**个人微信**（或企业微信 / 飞书 / 钉钉），完全不需要 OpenClaw，也无需安装任何第三方 Python 包。

---

## ⭐ 首选方案：原生微信 ClawBot 直连（脱离 OpenClaw · 个人微信双向互动）

直接基于腾讯官方 **iLink Bot API（`https://ilinkai.weixin.qq.com`）**，通过本项目内置的纯 Python 脚本 `scripts/wechat_clawbot.py` 实现：

1. **扫码绑定（只需扫一次）**：
   ```bash
   python3 scripts/wechat_clawbot.py --login
   ```
   浏览器会自动打开微信官方二维码页面，手机微信扫一扫点确认，**ClawBot 会直接出现在你的个人微信聊天列表里**（凭据仅存本地 `.weixin_clawbot.json`，已被 `.gitignore` 屏蔽，绝不上传 GitHub）。
2. **发一句招呼，立刻收到第一期 5 张趣味卡**：
   ```bash
   python3 scripts/wechat_clawbot.py --wait-hello
   ```
   打开手机微信给刚绑定的 ClawBot 发一句 `你好` 或 `今日吃瓜`，系统会自动捕获会话 `context_token` 并立即把今日轻松吃瓜卡发给你！
3. **开启双向互动聊天**：
   ```bash
   python3 scripts/wechat_clawbot.py --listen
   ```
   之后在微信里直接发：
   - `今日吃瓜` → 获取今日 3 条大白话速览（含「🎯和你有关」）+ 5 张轻松趣味卡
   - `1对 2A 3A 4假 5B` → 立即解锁「💡冷知识反转」+ 今日冲浪称号 + AI 概念图鉴
   - `图鉴` / `概念 MCP` → 随时查大白话 AI 概念收集册

---

## 备选方案：其他零服务器微信 / 国内 IM 推送通道

如果你希望完全托管在 **GitHub Actions 云端**、电脑关机也每晚 20:00 推送，可任选以下 1 个或多个免登录 Webhook 通道（填入本地 `.env` 或 GitHub Repository Secrets 即可自动启用）：

| 通道 | 接收位置 | 所需环境变量 |
|---|---|---|
| **企业微信群机器人** | 个人微信（开启微信插件）或企业微信 | `WECOM_WEBHOOK_URL`（可选 `WECOM_MSG_TYPE=news`） |
| **企业微信自建应用** | 个人微信（微信插件图文卡片） | `WECOM_CORP_ID`、`WECOM_CORP_SECRET`、`WECOM_AGENT_ID` |
| **WxPusher** | 个人微信服务号彩色 HTML 卡片 | `WXPUSHER_APP_TOKEN`、`WXPUSHER_UIDS` |
| **Server酱³ / Turbo** | 个人微信 Markdown 卡片 | `SERVERCHAN_SENDKEY` |
| **PushPlus** | 个人微信 HTML 卡片 | `PUSHPLUS_TOKEN` |
| **飞书群机器人** | 飞书交互卡片（带跳转按钮） | `FEISHU_WEBHOOK_URL`（可选 `FEISHU_SECRET`） |
| **钉钉群机器人** | 钉钉 ActionCard | `DINGTALK_WEBHOOK_URL`（可选 `DINGTALK_SECRET`） |
| **Bark / Telegram** | iOS 锁屏弹窗 / Telegram | `BARK_URL` / `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` |

连通性一键测试：
```bash
python3 scripts/notify.py --test --channels wecom_webhook
```

---

## ☁️ GitHub Actions 零服务器每晚 20:00 自动跑（免 LLM Key！）

1. Fork 本仓库 → **Settings → Secrets and variables → Actions → New repository secret**。
2. **大脑模式二选一**：
   - **免 Key 默认模式**：Workflow 已开启 `permissions: models: read`，自动使用仓库自带 `GITHUB_TOKEN` 免费调用 **GitHub Models（`openai/gpt-4o-mini`）**，**不用申请任何外部大模型 API Key**！
   - **自定义 API 模式**：按需添加 `LLM_BASE_URL`（如 `https://api.deepseek.com/v1`）、`LLM_API_KEY`、`LLM_MODEL` 即可自动优先使用你的大模型。
3. 添加任意 1 个微信/IM 推送 Secret，在 **Actions → Daily AI Pulse → Run workflow** 点一次立即验证。

---

## 🤖 懒人终极方式：让你的 Antigravity / Claude Code / Codex 替你部署

直接把仓库链接发给你的 Agent 说：
> *“按 `SKILL.md` 结合我平时的工作，帮我装好这套专属微信 AI 吃瓜机器人。”*

AI 会自动探测环境、生成仅存本机的 `config/user-profile.local.yaml`、让你选大脑模式（**Agent 内置大脑 0 Key / GitHub Models / DeepSeek**），最后弹出微信 ClawBot 二维码让你扫一下即可完成！
