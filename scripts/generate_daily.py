#!/usr/bin/env python3
"""Generate v2.0 fun, low-stress AI Daily Pulse JSON from fetched news.

Design philosophy (v2.0):
  - 90% lower difficulty than academic exams: intuitive, funny, plain-language insights.
  - 5 breezy interactive cards (~2 minutes):
      1) true_or_myth  (真假吃瓜)
      2) intuition     (说人话直觉题)
      3) analogy       (生活类比猜猜看)
      4) true_or_myth / intuition
      5) hot_take      (压轴暴论站队 — no wrong answer!)
  - Positive emotional feedback: no harsh red-X grading, warm "💡 冷知识反转" twists,
    fun surfer personas, shareable dinner-table quote, and collectible AI Glossary cards.
  - Zero third-party Python dependencies; works with any OpenAI-compatible LLM API.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from profile_utils import load_dotenv, load_user_profile

load_dotenv()

SYSTEM_PROMPT = """你是「AI 每日吃瓜局（AI Daily Pulse）」的私人 AI 智囊主编。
你的读者是下班后已经很累、但想花 2 分钟轻松跟上 AI 前沿、并且一眼看懂「这和我正在做的事有什么关系」的真实个体。

核心创作铁律（非常重要）：
1. **绝对不要像考试！难度降低 90%**：禁止考参数量、禁止考论文指标、禁止咬文嚼字。只考“常识直觉、吃瓜反转、生活化理解”。普通人凭直觉也能答对 85% 以上。
2. **结合读者真实背景（For You）**：如果提供了读者画像（身份、正在做的项目、关注方向），每条速览和每张趣味卡都必须写一句极其贴地的 `why_it_matters_to_you`（如“对你正在做的 XX 项目有什么启发/能直接用在哪”），杜绝泛泛而谈！
3. **全程说人话、有网感、幽默但不油腻**：把高冷技术名词翻译成一听就懂的生活比喻（例如把 MCP 比喻成“AI 界的 Type-C 通用接口”）。
4. **只给正向情绪价值**：答对要热情夸赞，答错绝对不要批评，要写成温暖有趣的「冷知识反转」。
5. **必须紧扣我给你的真实新闻素材**，每张卡都要挂上真实来源链接（source_url），不编造假新闻。
6. **只输出合法 JSON**，不要包裹任何额外说明文字。"""

USER_PROMPT_TEMPLATE = """请基于今天（{date}）采集到的真实 AI 新闻素材，以及下面的读者个人画像，生成一期为其量身定制的《AI 每日吃瓜局》JSON。

【读者个人画像（请务必把内容和他正在做的事情关联起来）】：
{profile_block}

【今日真实新闻素材】：
{news_json}

请严格按以下 JSON Schema 输出：
{{
  "date": "{date}",
  "issue_no": {issue_no},
  "personalized_for": "用一句极简标签概括本期适配视角（如：AI Agent 工作流与效率玩家专享，不暴露隐私）",
  "headline": "一句超有意思、让人想点进来的今日总标题（22字以内，可带1个emoji）",
  "mood_tag": "今日气氛标签，如：🍿 吃瓜大日 / ⚡ 开源狂欢 / 🤖 打工人减负日",
  "read_minutes": 2,
  "tldr": [
    {{
      "emoji": "🚀",
      "title": "大白话新闻标题（18字以内）",
      "blurb": "1-2句说人话速览 + 一句轻松吐槽/看点",
      "why_it_matters_to_you": "1句极其贴合读者实际情况的启发（如：跟你手头正在做的XX有什么关系）",
      "source": "来源名",
      "url": "真实原文链接"
    }}
  ],
  "cards": [
    {{
      "id": 1,
      "type": "true_or_myth",
      "badge": "⚡ 真假吃瓜",
      "topic": "所属轻松标签（如：AI神器 / 开源界 / 打工人 / 未来生活 / 大厂整活）",
      "question": "真的假的？用轻松聊天口吻提出一个有趣的判断",
      "options": [
        {{"key": "A", "label": "真的！离谱但合理"}},
        {{"key": "B", "label": "假的！纯属瞎编"}}
      ],
      "answer": "A",
      "right_reply": "答对时的夸奖+有梗补充（2句以内）",
      "twist_reply": "没猜中时的温暖「冷知识反转」揭秘（2句以内，绝不打击用户）",
      "why_it_matters_to_you": "1句结合读者当前项目/兴趣的实用落地启发",
      "geek_note": "折叠抽屉里的硬核技术背景（2-3句，满足想深挖的极客）",
      "source_name": "来源名称",
      "source_url": "真实原文链接",
      "concept": {{
        "name": "今日可收集的AI概念名（简短好记，如 MCP协议 / 端侧小模型）",
        "one_liner": "一句话生活化大白话解释（25字以内）",
        "emoji": "🔌"
      }}
    }}
  ],
  "share_quote": "一句今天最适合拿去跟朋友/同事聊天吹牛的 AI 谈资（40字以内）",
  "personas": [
    {{"min_hits": 4, "title": "今日称号1（如：前沿吃瓜雷达 📡）", "desc": "一句好玩夸奖"}},
    {{"min_hits": 2, "title": "今日称号2（如：松弛冲浪玩家 🏄）", "desc": "一句好玩夸奖"}},
    {{"min_hits": 0, "title": "今日称号3（如：冷知识宝藏猎人 💎）", "desc": "一句暖心鼓励"}}
  ]
}}

要求细节：
- `tldr` 严格 3 条，优先挑与读者当前项目/关注方向最相关且最有趣的 3 个大瓜。
- `cards` 严格 5 张，题型顺序必须为：
  - 第 1 题：`true_or_myth`（⚡ 真假吃瓜，2 个选项 A/B）
  - 第 2 题：`intuition`（🎯 直觉猜猜看，3 个轻松选项 A/B/C，明显有生活直觉可循）
  - 第 3 题：`analogy`（🔮 生活类比题，3 个形象比喻选项 A/B/C）
  - 第 4 题：`true_or_myth`（⚡ 真假吃瓜，2 个选项 A/B）
  - 第 5 题：`hot_take`（💬 压轴站队投票，结合读者日常工作场景出题，3 个有趣立场选项 A/B/C，`"answer": null`，并且增加 `"option_replies": {{"A": "选A的趣味锐评", "B": "选B的趣味锐评", "C": "选C的趣味锐评"}}`，无对错！）
"""


def extract_json_object(raw: str) -> dict[str, Any]:
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
    if fence:
        text = fence.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end > start:
            text = text[start : end + 1]
    return json.loads(text)


def call_openai_compatible(
    base_url: str,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    timeout: int = 120,
) -> str:
    endpoint = base_url.rstrip("/")
    if not endpoint.endswith("/chat/completions"):
        endpoint = f"{endpoint}/chat/completions"

    body = json.dumps({
        "model": model,
        "temperature": 0.8,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }).encode("utf-8")

    req = urllib.request.Request(
        endpoint,
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "User-Agent": "AI-Daily-Pulse/2.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"]


def call_llm_with_fallbacks(system_prompt: str, user_prompt: str, brain: str = "auto") -> dict[str, Any]:
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    github_token = os.environ.get("GITHUB_TOKEN", "").strip()
    mode = (brain or os.environ.get("BRAIN_MODE", "auto")).strip().lower()

    if mode == "api" or (mode == "auto" and api_key):
        if not api_key:
            raise RuntimeError("brain='api' selected, but LLM_API_KEY is not set.")
        base_url = os.environ.get("LLM_BASE_URL", "https://api.deepseek.com/v1").strip()
        primary_model = os.environ.get("LLM_MODEL", "deepseek-chat").strip()
        fallback_models = [
            m.strip()
            for m in os.environ.get("LLM_FALLBACK_MODELS", "").split(",")
            if m.strip()
        ]
    elif mode == "github" or (mode == "auto" and github_token):
        if not github_token:
            raise RuntimeError("brain='github' selected, but GITHUB_TOKEN is not set.")
        api_key = github_token
        base_url = "https://models.github.ai/inference"
        primary_model = os.environ.get("GITHUB_MODELS_MODEL", "openai/gpt-4o-mini").strip()
        fallback_models = ["openai/gpt-4o"]
        print("[generate_daily] using zero-key GitHub Models (models.github.ai)!")
    else:
        raise RuntimeError(
            "No external LLM API configured. Choose one of 3 modes:\n"
            "  1) Agent built-in brain (0 extra API key): run `--brain agent` to export prompt for your Agent, then `--ingest <json>`\n"
            "  2) GitHub Models (0 external key in Actions): set GITHUB_TOKEN + `--brain github`\n"
            "  3) Custom API (DeepSeek/Qwen/OpenAI): set LLM_API_KEY + `--brain api`\n"
            "  (Or pass `--mock` for an instant offline demo.)"
        )

    models = [primary_model] + [m for m in fallback_models if m != primary_model]
    last_err: Exception | None = None
    for model in models:
        try:
            print(f"[generate_daily] calling {model} @ {base_url} ...")
            raw = call_openai_compatible(base_url, api_key, model, system_prompt, user_prompt)
            return extract_json_object(raw)
        except Exception as exc:
            print(f"[generate_daily] warn: model '{model}' failed: {exc}", file=sys.stderr)
            last_err = exc
    raise RuntimeError(f"All LLM models failed: {last_err}")


def format_profile_block(profile: dict[str, Any]) -> str:
    if not profile:
        return "（未提供个人画像：按通用大众轻松视角生成，依然保持幽默大白话）"
    lines = []
    if profile.get("role"):
        lines.append(f"- 身份：{profile['role']}")
    if profile.get("current_projects"):
        lines.append("- 正在做的事情：" + "；".join(profile["current_projects"]))
    if profile.get("interests"):
        lines.append("- 重点关注：" + "、".join(profile["interests"]))
    if profile.get("avoid_topics"):
        lines.append("- 尽量避开：" + "、".join(profile["avoid_topics"]))
    if profile.get("tone"):
        lines.append(f"- 偏好语气：{profile['tone']}")
    return "\n".join(lines)


def build_mock_issue(
    date_str: str,
    issue_no: int,
    news_items: list[dict[str, Any]],
    profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate a ready-to-use, fun personalized demo issue."""
    profile = profile or {}
    role = profile.get("role") or "AI 效率与工作流玩家"
    projects = profile.get("current_projects") or ["把 AI Agent 接入日常工作与知识库"]
    p0 = projects[0]

    def pick(idx: int, fallback_title: str, fallback_url: str, fallback_src: str) -> tuple[str, str, str]:
        if idx < len(news_items):
            it = news_items[idx]
            return it.get("title", fallback_title), it.get("url", fallback_url), it.get("source", fallback_src)
        return fallback_title, fallback_url, fallback_src

    t1, u1, s1 = pick(0, "AI Agent 开始学会自己分工协作写代码了", "https://huggingface.co/papers", "HuggingFace Daily Papers")
    t2, u2, s2 = pick(1, "手机本地就能跑流畅多模态小模型", "https://news.ycombinator.com/", "Hacker News")
    t3, u3, s3 = pick(2, "开源社区卷出新一代超快推理框架", "https://openai.com/news/", "AI News")

    return {
        "date": date_str,
        "issue_no": issue_no,
        "personalized_for": role,
        "headline": "🍿 今天的 AI 圈有点热闹：小模型上手机，Agent 学会组队干活了",
        "mood_tag": "🍿 轻松吃瓜日",
        "read_minutes": 2,
        "tldr": [
            {
                "emoji": "🤖",
                "title": "AI 开始“拉群开会”自动干活",
                "blurb": f"今日热门：{t1[:36]}——简单说就是以前一个 AI 闷头干，现在它们学会拆任务互相查错，返工率直线下降。",
                "why_it_matters_to_you": f"直接对应你手头的「{p0}」：复杂任务拆成“主控 + 审校”两个角色，稳定性立马翻倍。",
                "source": s1,
                "url": u1,
            },
            {
                "emoji": "📱",
                "title": "端侧小模型越来越像“随身小助理”",
                "blurb": f"热议话题：{t2[:36]}——断网也能在手机/笔记本本地秒回，隐私安全又省流量费。",
                "why_it_matters_to_you": "平时处理不便上传云端的个人文档或笔记时，本地小模型就是零泄密的绝佳备胎。",
                "source": s2,
                "url": u2,
            },
            {
                "emoji": "⚡",
                "title": "开源社区继续把推理成本往下卷",
                "blurb": f"最新动态：{t3[:36]}——受益最大的是普通开发者和打工人，免费好用的工具越来越多。",
                "why_it_matters_to_you": "以后搭自己的自动化 Agent 工作流，API 账单会越来越接近免费。",
                "source": s3,
                "url": u3,
            },
        ],
        "cards": [
            {
                "id": 1,
                "type": "true_or_myth",
                "badge": "⚡ 真假吃瓜",
                "topic": "打工人外挂",
                "question": "真的假的？多项实战观察发现，用 AI 干活最拉开差距的往往不是“会不会写复杂代码”，而是“你能不能说清楚自己到底想要什么”？",
                "options": [
                    {"key": "A", "label": "真的！需求说清楚，AI 瞬间变神仙"},
                    {"key": "B", "label": "假的！全看咒语背得多不多"},
                ],
                "answer": "A",
                "right_reply": "太懂了！说白了 AI 像个手速极快的新人，你目标清晰、能挑出它胡说的地方，效率直接起飞。",
                "twist_reply": "💡 冷知识反转：其实是真的！花里胡哨的“神秘咒语”早就过时了，清晰的业务判断力才是当下最强外挂。",
                "why_it_matters_to_you": f"做「{p0}」时，给 AI 喂一份 5 行清晰的背景说明，比搜 100 条网红 Prompt 模板管用十倍。",
                "geek_note": "在真实 Agent 评测与代码协作研究中，明确验收标准、边界条件与上下文反馈对任务完成率的提升远高于单纯堆砌 Prompt 模板。",
                "source_name": s1,
                "source_url": u1,
                "concept": {
                    "name": "上下文工程",
                    "one_liner": "别只给 AI 喊口号，把背景和参考资料递到它手边",
                    "emoji": "🎒",
                },
            },
            {
                "id": 2,
                "type": "intuition",
                "badge": "🎯 直觉猜猜看",
                "topic": "随身科技",
                "question": "现在大家都在卷“端侧小模型”（直接装在手机或电脑本地的 AI），对普通人来说最直观的好处是啥？",
                "options": [
                    {"key": "A", "label": "飞机上断网也能用，且数据不用上传云端"},
                    {"key": "B", "label": "能让手机电池电量自动翻倍"},
                    {"key": "C", "label": "以后再也不用给手机充电了"},
                ],
                "answer": "A",
                "right_reply": "稳稳拿捏！隐私不离身 + 没网也能秒回，这就是本地小模型最大的杀手锏。",
                "twist_reply": "💡 冷知识反转：选 A 哦！小模型虽然还帮不了手机发电，但断网可用 + 隐私留在本地，已经让很多离线笔记和语音工具爽到飞起。",
                "why_it_matters_to_you": "像个人笔记摘要、本地音视频转写这类高频小任务，完全可以让本地模型免费扛下来。",
                "geek_note": "通过 4-bit 量化与知识蒸馏，3B–8B 参数量级模型已可在消费级手机 NPU 与轻薄本上流畅运行日常摘要、转写与检索任务。",
                "source_name": s2,
                "source_url": u2,
                "concept": {
                    "name": "端侧小模型",
                    "one_liner": "住进你手机里的迷你学霸，断网也能干活还不泄密",
                    "emoji": "📱",
                },
            },
            {
                "id": 3,
                "type": "analogy",
                "badge": "🔮 生活类比题",
                "topic": "概念秒懂",
                "question": "最近 AI 圈天天挂在嘴边的「MCP 协议」，如果用日常数码配件来打个比方，它最像什么？",
                "options": [
                    {"key": "A", "label": "AI 界的 Type-C 通用接口，一根线连遍所有软件"},
                    {"key": "B", "label": "一台专门给电脑降温的电风扇"},
                    {"key": "C", "label": "用来防摔的加厚手机壳"},
                ],
                "answer": "A",
                "right_reply": "一秒抓到精髓！以前每个软件都要单独写一套对接代码，有了 MCP 就像统一换上 Type-C，即插即用。",
                "twist_reply": "💡 冷知识反转：它最像 Type-C 接口！以前连微信、连 Obsidian、连表格各写各的胶水代码，MCP 把接口统一了，Agent 插上就能用。",
                "why_it_matters_to_you": "以后挑效率工具时，优先看它支不支持 MCP——支持就意味着你的 Agent 能直接帮你自动操作它。",
                "geek_note": "Model Context Protocol（MCP）定义了 LLM 客户端与外部工具/数据源之间的标准 JSON-RPC 通信契约，大幅降低了多工具集成成本。",
                "source_name": s3,
                "source_url": u3,
                "concept": {
                    "name": "MCP 协议",
                    "one_liner": "AI 界的 Type-C 通用接口，插上就能操控各类软件",
                    "emoji": "🔌",
                },
            },
            {
                "id": 4,
                "type": "true_or_myth",
                "badge": "⚡ 真假吃瓜",
                "topic": "开源生态",
                "question": "真的假的？现在哪怕你完全不买云主机，也能让自己的 Agent 或 GitHub Actions 每天准点抓新闻、结合你的工作背景整理好再推送到微信？",
                "options": [
                    {"key": "A", "label": "真的！零服务器照样每天准点送达"},
                    {"key": "B", "label": "假的！必须自己买一台 24 小时开机的服务器"},
                ],
                "answer": "A",
                "right_reply": "Bingo！你正在用的这套系统就是活例子——连 LLM Key 都能白嫖免费额度，零服务器成本。",
                "twist_reply": "💡 冷知识反转：完全是真的！利用个人 Agent 定时任务或 GitHub Actions + 微信推送通道，根本不用花钱租服务器。",
                "why_it_matters_to_you": "可以把同样这套思路复用在你其他需要定时监控、自动汇报的日常事务上。",
                "geek_note": "结合本地 Agent 定时调度或 GitHub Actions + GitHub Models（models: read），个人级轻量自动化工作流可以做到近乎零运维成本。",
                "source_name": "AI Daily Pulse",
                "source_url": "https://github.com/fishflysky/ai-daily-pulse",
                "concept": {
                    "name": "Serverless 定时流",
                    "one_liner": "不用自己买电脑开机，借云端流水线准点替你干活",
                    "emoji": "☁️",
                },
            },
            {
                "id": 5,
                "type": "hot_take",
                "badge": "💬 压轴站队（无对错）",
                "topic": "摸鱼哲学",
                "question": "如果明天微信出了个官方 AI 替身，能模仿你的语气帮你自动回工作群消息，你敢开吗？",
                "options": [
                    {"key": "A", "label": "敢！直接解放双手，早点下班"},
                    {"key": "B", "label": "只敢让它帮我回“收到，马上看”"},
                    {"key": "C", "label": "不敢，怕它帮我答应了周末加班"},
                ],
                "answer": None,
                "option_replies": {
                    "A": "🚀 赛博先驱认证！记得给它加一条铁律：涉及“周末/加班/预算”一律先转人工。",
                    "B": "🧠 人间清醒！把 80% 的礼貌寒暄外包给 AI，关键拍板自己来，这才是最高段位的“人机协同”。",
                    "C": "😂 太真实了！万一 AI 过于积极主动替你接了三个需求，那可真是“人工智障”现场。",
                },
                "right_reply": "这道题没有标准答案，每个选项都是当代打工人的真实写照！",
                "twist_reply": "",
                "why_it_matters_to_you": "设计自己的 Agent 工作流时记住一条黄金边界：读和整理全自动，对外发消息或改关键文件留个确认键。",
                "geek_note": "Agent 落地中这叫 Human-in-the-Loop（人在回路）：低风险高频动作全自动，高风险决策必须经过人类二次确认。",
                "source_name": s1,
                "source_url": u1,
                "concept": {
                    "name": "人在回路 HITL",
                    "one_liner": "小事放手让 AI 跑，大事拍板还得你点确认",
                    "emoji": "🛡️",
                },
            },
        ],
        "share_quote": "AI 时代真正拉开差距的，不是背了多少复杂咒语，而是你能不能像带新人一样把目标说清楚。",
        "personas": [
            {"min_hits": 4, "title": "前沿吃瓜雷达 📡", "desc": "直觉拉满！AI 圈刚冒头的新鲜事全在你的信号范围内。"},
            {"min_hits": 2, "title": "松弛冲浪玩家 🏄", "desc": "不卷不焦虑，2 分钟稳稳拿捏今天最值钱的聊天谈资。"},
            {"min_hits": 0, "title": "冷知识宝藏猎人 💎", "desc": "恭喜一口气收获满手反转冷知识，今天这波血赚！"},
        ],
    }


def validate_issue(issue: dict[str, Any]) -> None:
    for key in ("date", "headline", "tldr", "cards", "share_quote"):
        if key not in issue:
            raise ValueError(f"Generated issue missing required field: {key}")
    if not isinstance(issue["cards"], list) or len(issue["cards"]) < 3:
        raise ValueError("Generated issue must contain at least 3 interactive cards")


def update_indexes_and_glossary(data_dir: Path, issue: dict[str, Any]) -> None:
    index_path = data_dir / "index.json"
    glossary_path = data_dir / "glossary.json"

    # Update archive index
    archive: list[dict[str, Any]] = []
    if index_path.exists():
        try:
            archive = json.loads(index_path.read_text(encoding="utf-8")).get("issues", [])
        except Exception:
            archive = []

    summary_entry = {
        "date": issue["date"],
        "issue_no": issue.get("issue_no", len(archive) + 1),
        "headline": issue["headline"],
        "mood_tag": issue.get("mood_tag", "🍿 AI 趣闻"),
        "card_count": len(issue.get("cards", [])),
        "concepts": [
            c["concept"]["name"]
            for c in issue.get("cards", [])
            if isinstance(c.get("concept"), dict) and c["concept"].get("name")
        ],
        "file": f"data/issues/{issue['date']}.json",
    }
    archive = [a for a in archive if a.get("date") != issue["date"]]
    archive.insert(0, summary_entry)
    archive = archive[:90]
    index_path.write_text(
        json.dumps({"updated_at": dt.datetime.now(dt.timezone.utc).isoformat(), "issues": archive}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # Update collectible AI Glossary (概念图鉴)
    glossary: dict[str, dict[str, Any]] = {}
    if glossary_path.exists():
        try:
            for item in json.loads(glossary_path.read_text(encoding="utf-8")).get("concepts", []):
                glossary[item["name"]] = item
        except Exception:
            glossary = {}

    for card in issue.get("cards", []):
        concept = card.get("concept")
        if not isinstance(concept, dict) or not concept.get("name"):
            continue
        cname = concept["name"].strip()
        existing = glossary.get(cname)
        if existing:
            dates = sorted(set(existing.get("dates", []) + [issue["date"]]))
            existing["dates"] = dates
            existing["count"] = len(dates)
            existing["one_liner"] = concept.get("one_liner") or existing["one_liner"]
            existing["latest_url"] = card.get("source_url") or existing.get("latest_url", "")
        else:
            glossary[cname] = {
                "name": cname,
                "emoji": concept.get("emoji", "✨"),
                "one_liner": concept.get("one_liner", ""),
                "topic": card.get("topic", "AI 前沿"),
                "dates": [issue["date"]],
                "count": 1,
                "latest_url": card.get("source_url", ""),
            }

    concepts_list = sorted(glossary.values(), key=lambda x: (x["dates"][-1], x["count"]), reverse=True)
    glossary_path.write_text(
        json.dumps({"updated_at": dt.datetime.now(dt.timezone.utc).isoformat(), "total": len(concepts_list), "concepts": concepts_list}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate v2.0 fun personalized AI Daily Pulse issue JSON")
    ap.add_argument("--date", default=dt.date.today().isoformat(), help="Issue date YYYY-MM-DD")
    ap.add_argument("--news", default="", help="Input raw news JSON (default: data/raw/<date>-news.json)")
    ap.add_argument("--data-dir", default="data", help="Data root directory")
    ap.add_argument("--profile", default="", help="Optional path to config/user-profile.local.yaml")
    ap.add_argument(
        "--brain",
        choices=["auto", "agent", "api", "github"],
        default=os.environ.get("BRAIN_MODE", "auto"),
        help="LLM brain mode: 'agent' (built-in Agent brain, 0 key), 'api' (DeepSeek/OpenAI), 'github' (GitHub Models), or 'auto'",
    )
    ap.add_argument(
        "--ingest",
        default="",
        help="Validate and publish an issue JSON already authored by your built-in Agent brain",
    )
    ap.add_argument("--mock", action="store_true", help="Generate offline demo issue without calling LLM API")
    args = ap.parse_args()

    profile = load_user_profile(args.profile or None)
    data_dir = Path(args.data_dir)
    issues_dir = data_dir / "issues"
    issues_dir.mkdir(parents=True, exist_ok=True)

    news_path = Path(args.news or data_dir / "raw" / f"{args.date}-news.json")
    news_items: list[dict[str, Any]] = []
    if news_path.exists():
        news_items = json.loads(news_path.read_text(encoding="utf-8")).get("items", [])

    # Determine next issue number
    issue_no = 1
    index_path = data_dir / "index.json"
    if index_path.exists():
        try:
            existing = json.loads(index_path.read_text(encoding="utf-8")).get("issues", [])
            same_day = [i for i in existing if i.get("date") == args.date]
            if same_day:
                issue_no = int(same_day[0].get("issue_no", len(existing)))
            else:
                issue_no = max((int(i.get("issue_no", 0)) for i in existing), default=0) + 1
        except Exception:
            issue_no = 1

    if args.ingest:
        raw_text = Path(args.ingest).read_text(encoding="utf-8")
        issue = extract_json_object(raw_text)
        issue.setdefault("date", args.date)
        issue.setdefault("issue_no", issue_no)
    elif args.mock:
        issue = build_mock_issue(args.date, issue_no, news_items, profile=profile)
    else:
        if not news_items:
            raise RuntimeError(f"No news items found at {news_path}. Run scripts/fetch_news.py first or use --mock.")
        compact_news = [
            {
                "title": it.get("title", ""),
                "source": it.get("source", ""),
                "summary": it.get("summary", ""),
                "matched_interests": it.get("matched_interests", []),
                "url": it.get("url", ""),
            }
            for it in news_items[:12]
        ]
        user_prompt = USER_PROMPT_TEMPLATE.format(
            date=args.date,
            issue_no=issue_no,
            profile_block=format_profile_block(profile),
            news_json=json.dumps(compact_news, ensure_ascii=False, indent=2),
        )
        if args.brain == "agent":
            prompt_out = data_dir / "raw" / f"{args.date}-agent-prompt.md"
            prompt_out.parent.mkdir(parents=True, exist_ok=True)
            prompt_out.write_text(
                f"# System Instructions\n\n{SYSTEM_PROMPT}\n\n---\n\n# Task\n\n{user_prompt}\n",
                encoding="utf-8",
            )
            print(
                f"[generate_daily] brain=agent -> exported ready-to-run prompt to {prompt_out}\n"
                f"Next: have your built-in Agent author the JSON to {issues_dir / f'{args.date}.json'}, "
                f"then run: python scripts/generate_daily.py --ingest {issues_dir / f'{args.date}.json'}"
            )
            return
        issue = call_llm_with_fallbacks(SYSTEM_PROMPT, user_prompt, brain=args.brain)
        issue["date"] = args.date
        issue.setdefault("issue_no", issue_no)

    validate_issue(issue)

    issue_path = issues_dir / f"{args.date}.json"
    latest_path = issues_dir / "latest.json"
    serialized = json.dumps(issue, ensure_ascii=False, indent=2) + "\n"
    issue_path.write_text(serialized, encoding="utf-8")
    latest_path.write_text(serialized, encoding="utf-8")
    update_indexes_and_glossary(data_dir, issue)

    print(f"[generate_daily] generated Issue #{issue['issue_no']} ({args.date}) -> {issue_path}")


if __name__ == "__main__":
    main()
