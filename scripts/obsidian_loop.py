#!/usr/bin/env python3
"""
NotebookLM ↔ Obsidian Loop (使用官方 Obsidian CLI)

整合 NotebookLM 作为研究引擎，Obsidian 作为长期记忆。
现在使用 Obsidian 1.12.4+ 内置的官方 CLI。
"""

from __future__ import annotations

import argparse
import asyncio
import datetime as dt
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from string import Template
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
TEMPLATES = SKILL_ROOT / "templates"

sys.path.insert(0, str(SCRIPT_DIR))

# 导入 Obsidian CLI 包装器
from obsidian_cli import ObsidianCLI, get_cli
# 导入 NotebookLM bridge
from bridge import ask_question as bridge_ask_question, AskOutput


@dataclass
class NoteContext:
    """笔记生成上下文"""
    title: str
    created: str
    notebook: str
    question: str
    answer: str
    references: list[dict[str, Any]] | None = None
    note_type: str = "concept"  # concept or project
    language: str = "zh"  # en or zh


# ========== 辅助函数 ==========

def slugify(text: str) -> str:
    """生成安全的文件名，支持中文"""
    text = text.strip()
    has_chinese = bool(re.search(r'[\u4e00-\u9fff]', text))

    if has_chinese:
        try:
            from pypinyin import lazy_pinyin
            safe = []
            for ch in text.lower():
                if ch.isalnum():
                    safe.append(ch)
                elif ch in (" ", "-", "_"):
                    safe.append("-")
                elif re.search(r'[\u4e00-\u9fff]', ch):
                    py = lazy_pinyin(ch)
                    safe.append("".join(py))
            slug = "".join(safe).strip("-")
        except ImportError:
            safe = []
            for ch in text:
                if ch.isalnum() or re.search(r'[\u4e00-\u9fff]', ch):
                    safe.append(ch)
                elif ch in (" ", "-", "_"):
                    safe.append("-")
            slug = "".join(safe).strip("-")
    else:
        safe = []
        for ch in text.strip().lower():
            if ch.isalnum():
                safe.append(ch)
            elif ch in (" ", "-", "_"):
                safe.append("-")
        slug = "".join(safe).strip("-")

    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug or "note"


def detect_language(text: str) -> str:
    """检测文本主要语言"""
    chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
    total_chars = len(re.findall(r'[^\s]', text))
    if total_chars > 0 and chinese_chars / total_chars > 0.3:
        return "zh"
    return "en"


def load_template(name: str) -> Template:
    """加载模板文件，支持中文回退"""
    template_path = TEMPLATES / name
    if not template_path.exists():
        name_zh = name.replace(".md", "_zh.md")
        template_path = TEMPLATES / name_zh
    return Template(template_path.read_text(encoding="utf-8"))


def format_references(references: list[dict[str, Any]] | None, language: str = "en", max_refs: int = 10) -> str:
    """格式化 NotebookLM 引用

    Args:
        references: 引用列表
        language: 语言 ("en" 或 "zh")
        max_refs: 最大引用数量（默认 10，避免命令行过长）
    """
    if not references:
        return "" if language == "en" else "- 暂无引用信息"

    # 限制引用数量
    refs = references[:max_refs]

    if language == "zh":
        lines = ["## 引用来源\n"]
        for ref in refs:
            citation = ref.get("citation_number", "?")
            quote = ref.get("quote", "")
            source_id = ref.get("source_id", "")
            lines.append(f"\n### 引用 [{citation}]")
            if source_id:
                lines.append(f"**来源**: `{source_id}`")
            if quote:
                lines.append(f"\n> {quote}")
        if len(references) > max_refs:
            lines.append(f"\n\n*... 还有 {len(references) - max_refs} 个引用未显示*")
        return "\n".join(lines)
    else:
        lines = ["## References\n"]
        for ref in refs:
            citation = ref.get("citation_number", "?")
            quote = ref.get("quote", "")
            source_id = ref.get("source_id", "")
            lines.append(f"\n### Citation [{citation}]")
            if source_id:
                lines.append(f"**Source**: `{source_id}`")
            if quote:
                lines.append(f"\n> {quote}")
        if len(references) > max_refs:
            lines.append(f"\n\n*... {len(references) - max_refs} more citations not shown*")
        return "\n".join(lines)


def render_note(ctx: NoteContext) -> str:
    """渲染笔记"""
    lang_suffix = "_zh" if ctx.language == "zh" else ""
    template_name = f"{ctx.note_type}_note{lang_suffix}.md"

    refs_section = format_references(ctx.references, ctx.language)

    template = load_template(template_name)
    return template.safe_substitute(
        title=ctx.title,
        created=ctx.created,
        notebook=ctx.notebook,
        question=ctx.question,
        answer=ctx.answer,
        references=refs_section,
    )


# ========== 主要命令 ==========

def preflight() -> None:
    """预检查：验证 CLI 和环境配置"""
    vault = os.environ.get("OBSIDIAN_VAULT_PATH", "")
    default_notebook = os.environ.get("NOTEBOOKLM_DEFAULT_NOTEBOOK", "")

    print(f"Obsidian vault: {vault or '未设置'}")
    print(f"默认 NotebookLM 笔记本: {default_notebook or '未设置'}")

    # 测试 Obsidian CLI
    try:
        cli = get_cli(vault if vault else None)
        # 尝试获取文件总数
        result = cli.list_files(total=True)
        print(f"[OK] Obsidian CLI 可用: {result} 笔记")
    except Exception as e:
        print(f"[ERROR] Obsidian CLI 错误: {e}")
        print("\n请确保:")
        print("1. 已安装 Obsidian 1.12.4+")
        print("2. 在设置中启用 CLI (设置 → 通用 → 命令行界面)")
        print("3. 已重启终端使 PATH 生效")


def cmd_ask_and_save(args: argparse.Namespace) -> None:
    """向 NotebookLM 提问并保存笔记"""
    vault_path = os.environ.get("OBSIDIAN_VAULT_PATH")
    if not vault_path:
        raise SystemExit("错误: OBSIDIAN_VAULT_PATH 环境变量未设置")

    concepts_folder = os.environ.get("OBSIDIAN_CONCEPTS_FOLDER", "Concepts")
    projects_folder = os.environ.get("OBSIDIAN_PROJECTS_FOLDER", "Projects")
    folder = concepts_folder if args.note_type == "concept" else projects_folder

    created = dt.datetime.now().isoformat(timespec="seconds")

    # 使用 NotebookLM bridge 提问
    ask_result = asyncio.run(bridge_ask_question(args.notebook, args.question))

    # 检测语言
    language = detect_language(args.question + " " + ask_result.answer)

    # 创建笔记上下文
    ctx = NoteContext(
        title=args.title,
        created=created,
        notebook=ask_result.notebook_title,
        question=args.question,
        answer=ask_result.answer,
        references=ask_result.references,
        note_type=args.note_type,
        language=language,
    )

    # 渲染笔记内容
    body = render_note(ctx)

    # 使用 Obsidian CLI 创建笔记
    cli = get_cli(vault_path)

    # 分步操作：先创建空笔记，再追加内容（避免命令行过长）
    # 准备 frontmatter（标题在模板中）
    frontmatter = f"""---
type: {args.note_type}
title: {args.title}
created: {created}
notebook: {ask_result.notebook_title}
question: {args.question}
source: notebooklm
status: distilled
language: {language}
---

"""

    # 创建空笔记（只有 frontmatter）
    result = cli.create_note(
        name=args.title,
        content=frontmatter,
        folder=folder
    )

    # 追加主要内容
    try:
        cli.append_note(args.title, body)
    except Exception as e:
        print(f"警告：追加内容失败: {e}")
        print("笔记已创建但内容可能不完整")

    # 输出创建的笔记路径
    print(f"[OK] 笔记已创建: {folder}/{args.title}.md")

    # 同时在日记中记录
    try:
        cli.daily_append(f"\n**研究笔记**: 已创建 [[{args.title}]] - 来自 {ask_result.notebook_title}")
    except Exception:
        pass  # 日记记录失败不影响主流程


def cmd_export_note(args: argparse.Namespace) -> None:
    """导出 Obsidian 笔记到 NotebookLM"""
    vault_path = os.environ.get("OBSIDIAN_VAULT_PATH")
    if not vault_path:
        raise SystemExit("错误: OBSIDIAN_VAULT_PATH 环境变量未设置")

    cli = get_cli(vault_path)

    # 读取笔记内容
    note_path = args.note
    try:
        content = cli.read_note(note_path)
    except Exception as e:
        raise SystemExit(f"错误: 无法读取笔记 {note_path}: {e}")

    # TODO: 使用 NotebookLM bridge 导入
    # 目前需要通过 bridge.py 实现
    print(f"[OK] 笔记内容已读取 ({len(content)} 字符)")
    print("  (导入功能待实现 - 需要配置 NotebookLM 导入命令)")


def cmd_append_daily(args: argparse.Namespace) -> None:
    """追加内容到日记"""
    vault_path = os.environ.get("OBSIDIAN_VAULT_PATH")
    if not vault_path:
        raise SystemExit("错误: OBSIDIAN_VAULT_PATH 环境变量未设置")

    cli = get_cli(vault_path)

    heading = f"\n## {args.heading}\n\n" if args.heading else ""
    content = heading + args.text.strip()

    cli.daily_append(content)
    print(f"[OK] 已追加到日记")


def cmd_daily_report(args: argparse.Namespace) -> None:
    """生成每日报告（新增功能）"""
    vault_path = os.environ.get("OBSIDIAN_VAULT_PATH")
    if not vault_path:
        raise SystemExit("错误: OBSIDIAN_VAULT_PATH 环境变量未设置")

    cli = get_cli(vault_path)

    # 获取 vault 统计
    total = cli.list_files(total=True)

    # 获取所有任务
    try:
        tasks_data = cli.get_tasks(format="json")
        if isinstance(tasks_data, list):
            tasks = [t for t in tasks_data if t.get("status") != "done"]
            task_count = len(tasks)
        else:
            task_count = 0
    except:
        task_count = 0

    # 获取标签统计
    try:
        tags_info = cli.list_tags(sort="count")
        top_tags = tags_info.split("\n")[:5] if tags_info else []
    except:
        top_tags = []

    # 生成报告
    report = f"\n## 📊 每日报告\n\n"
    report += f"**总笔记数**: {total}\n"
    report += f"**未完成任务**: {task_count}\n"
    report += f"\n### 热门标签\n\n"

    for tag in top_tags:
        if tag.strip():
            report += f"- {tag}\n"

    # 追加到日记
    cli.daily_append(report)
    print(f"[OK] 每日报告已生成")


def cmd_search(args: argparse.Namespace) -> None:
    """搜索 vault（新增功能）"""
    vault_path = os.environ.get("OBSIDIAN_VAULT_PATH")
    if not vault_path:
        raise SystemExit("错误: OBSIDIAN_VAULT_PATH 环境变量未设置")

    cli = get_cli(vault_path)

    format_type = args.format or "md"

    results = cli.search(args.query, format=format_type)

    if format_type == "json":
        # JSON 输出
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        # Markdown 输出
        print(results)


# ========== CLI 解析 ==========

def build_parser() -> argparse.ArgumentParser:
    """构建命令行解析器"""
    parser = argparse.ArgumentParser(
        description="NotebookLM ↔ Obsidian Loop (官方 CLI 版本)",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    sub = parser.add_subparsers(dest="cmd", required=True)

    # preflight 命令
    sub.add_parser("preflight", help="验证环境配置")

    # ask-and-save 命令
    ask = sub.add_parser("ask-and-save", help="提问并创建笔记")
    ask.add_argument("--notebook", help="NotebookLM 笔记本名称")
    ask.add_argument("--question", required=True, help="问题")
    ask.add_argument("--note-type", choices=["concept", "project"], required=True)
    ask.add_argument("--title", required=True, help="笔记标题")

    # export-note 命令
    exp = sub.add_parser("export-note", help="导出笔记到 NotebookLM")
    exp.add_argument("--note", required=True, help="笔记路径")
    exp.add_argument("--notebook", help="目标笔记本")

    # append-daily 命令
    app = sub.add_parser("append-daily", help="追加到日记")
    app.add_argument("--heading", help="标题")
    app.add_argument("--text", required=True, help="内容")

    # daily-report 命令（新增）
    report = sub.add_parser("daily-report", help="生成每日报告")
    report.add_argument("--note", help="可选：保存报告到笔记")

    # search 命令（新增）
    search = sub.add_parser("search", help="搜索 vault")
    search.add_argument("query", help="搜索查询")
    search.add_argument("--format", choices=["json", "md"], help="输出格式")

    return parser


def main() -> None:
    """主入口"""
    parser = build_parser()
    args = parser.parse_args()

    if args.cmd == "preflight":
        preflight()
    elif args.cmd == "ask-and-save":
        cmd_ask_and_save(args)
    elif args.cmd == "export-note":
        cmd_export_note(args)
    elif args.cmd == "append-daily":
        cmd_append_daily(args)
    elif args.cmd == "daily-report":
        cmd_daily_report(args)
    elif args.cmd == "search":
        cmd_search(args)
    else:
        parser.error("未知命令")


if __name__ == "__main__":
    main()
