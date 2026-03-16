#!/usr/bin/env python3
"""Utility functions for NotebookLM-Obsidian loop."""
from __future__ import annotations

import datetime as dt
import os
import re
from typing import Any


def slugify(text: str) -> str:
    """Generate a safe filename from text, with Chinese support.

    Args:
        text: Input text to convert to filename-safe format

    Returns:
        A filename-safe string with Chinese converted to pinyin when possible
    """
    text = text.strip()
    # Check if text contains Chinese characters
    has_chinese = bool(re.search(r'[\u4e00-\u9fff]', text))

    if has_chinese:
        # For Chinese text, try to convert to pinyin first
        try:
            from pypinyin import lazy_pinyin
            safe = []
            for ch in text.lower():
                if ch.isalnum():
                    safe.append(ch)
                elif ch in (" ", "-", "_"):
                    safe.append("-")
                elif re.search(r'[\u4e00-\u9fff]', ch):
                    # Convert Chinese to pinyin
                    py = lazy_pinyin(ch)
                    safe.append("".join(py))
            slug = "".join(safe).strip("-")
        except ImportError:
            # Fallback: use original Chinese with safe separators
            safe = []
            for ch in text:
                if ch.isalnum() or re.search(r'[\u4e00-\u9fff]', ch):
                    safe.append(ch)
                elif ch in (" ", "-", "_"):
                    safe.append("-")
            slug = "".join(safe).strip("-")
    else:
        # Original ASCII-only logic
        safe = []
        for ch in text.strip().lower():
            if ch.isalnum():
                safe.append(ch)
            elif ch in (" ", "-", "_"):
                safe.append("-")
        slug = "".join(safe).strip("-")

    # Clean up multiple dashes
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug or "note"


def detect_language(text: str) -> str:
    """Detect if text is primarily Chinese or English.

    Args:
        text: Input text to analyze

    Returns:
        "zh" if Chinese characters exceed 30% of non-whitespace chars, else "en"
    """
    chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', text))
    total_chars = len(re.findall(r'[^\s]', text))
    if total_chars > 0 and chinese_chars / total_chars > 0.3:
        return "zh"
    return "en"


def format_references(references: list[dict[str, Any]] | None, language: str = "en") -> str:
    """Format NotebookLM references into markdown.

    Args:
        references: List of reference dictionaries from NotebookLM
        language: "en" or "zh" for output language

    Returns:
        Formatted markdown string of references
    """
    if not references:
        return "" if language == "en" else "- 暂无引用信息"

    if language == "zh":
        lines = ["## 引用来源\n"]
        for ref in references:
            citation = ref.get("citation_number", "?")
            quote = ref.get("quote", "")
            source_id = ref.get("source_id", "")
            lines.append(f"\n### 引用 [{citation}]")
            if source_id:
                lines.append(f"**来源**: `{source_id}`")
            if quote:
                lines.append(f"\n> {quote}")
        return "\n".join(lines)
    else:
        lines = ["## References\n"]
        for ref in references:
            citation = ref.get("citation_number", "?")
            quote = ref.get("quote", "")
            source_id = ref.get("source_id", "")
            lines.append(f"\n### Citation [{citation}]")
            if source_id:
                lines.append(f"**Source**: `{source_id}`")
            if quote:
                lines.append(f"\n> {quote}")
        return "\n".join(lines)


def get_daily_date_format() -> str:
    """Get date format from environment or use default.

    Returns:
        Date format string for strftime
    """
    return os.environ.get("OBSIDIAN_DAILY_DATE_FORMAT", "%Y-%m-%d")


def format_daily_date(date: dt.date) -> str:
    """Format date for daily note using configured format.

    Args:
        date: Date object to format

    Returns:
        Formatted date string
    """
    fmt = get_daily_date_format()
    return date.strftime(fmt)
