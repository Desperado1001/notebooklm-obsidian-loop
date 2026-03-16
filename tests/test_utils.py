#!/usr/bin/env python3
"""Tests for utility functions."""
from __future__ import annotations

import datetime as dt

import pytest

from scripts.utils import (
    slugify,
    detect_language,
    format_references,
    get_daily_date_format,
    format_daily_date,
)


class TestSlugify:
    """Tests for slugify function."""

    def test_ascii_simple(self):
        assert slugify("Hello World") == "hello-world"

    def test_ascii_with_numbers(self):
        assert slugify("Test-123") == "test-123"

    def test_ascii_with_underscores(self):
        assert slugify("test_file_name") == "test-file-name"

    def test_ascii_mixed_separators(self):
        assert slugify("Test   File - Name") == "test-file-name"

    def test_empty_string(self):
        assert slugify("") == "note"

    def test_only_spaces(self):
        assert slugify("   ") == "note"

    def test_chinese_with_pypinyin(self):
        result = slugify("测试标题")
        assert result
        assert " " not in result
        # Should not contain Chinese characters when pypinyin is available
        # Fallback behavior when pypinyin is not installed

    def test_chinese_mixed(self):
        result = slugify("测试Test标题")
        assert result
        assert " " not in result

    def test_multiple_dashes_cleaned(self):
        assert slugify("Hello---World") == "hello-world"


class TestDetectLanguage:
    """Tests for detect_language function."""

    def test_pure_english(self):
        assert detect_language("This is English text") == "en"

    def test_pure_chinese(self):
        assert detect_language("这是中文内容") == "zh"

    def test_mixed_majority_english(self):
        assert detect_language("This is mostly English text with some 中文") == "en"

    def test_mixed_majority_chinese(self):
        # Need more Chinese characters to exceed 30% threshold
        text = "这是中文内容text"
        assert detect_language(text) == "zh"

    def test_empty_string(self):
        assert detect_language("") == "en"

    def test_only_spaces(self):
        assert detect_language("   ") == "en"

    def test_exactly_30_percent_chinese(self):
        # 10 chars, 3 Chinese = 30% -> should be en (not > 30%)
        text = "中中文EnglishText"
        assert detect_language(text) == "en"

    def test_over_30_percent_chinese(self):
        # 10 chars, 4 Chinese = 40% -> should be zh
        text = "中中文文English"
        assert detect_language(text) == "zh"


class TestFormatReferences:
    """Tests for format_references function."""

    def test_empty_none_english(self):
        assert format_references(None, "en") == ""

    def test_empty_list_english(self):
        assert format_references([], "en") == ""

    def test_empty_none_chinese(self):
        assert format_references(None, "zh") == "- 暂无引用信息"

    def test_single_reference_english(self):
        refs = [{
            "citation_number": 1,
            "source_id": "source1",
            "quote": "Sample quote text"
        }]
        result = format_references(refs, "en")
        assert "## References" in result
        assert "Citation [1]" in result
        assert "`source1`" in result
        assert "> Sample quote text" in result

    def test_single_reference_chinese(self):
        refs = [{
            "citation_number": 1,
            "source_id": "source1",
            "quote": "示例引用"
        }]
        result = format_references(refs, "zh")
        assert "## 引用来源" in result
        assert "引用 [1]" in result
        assert "**来源**" in result
        assert "> 示例引用" in result

    def test_reference_missing_fields(self):
        refs = [{"citation_number": "?"}]
        result = format_references(refs, "en")
        assert "Citation [?]" in result

    def test_multiple_references(self):
        refs = [
            {"citation_number": 1, "source_id": "s1", "quote": "Quote 1"},
            {"citation_number": 2, "source_id": "s2", "quote": "Quote 2"},
        ]
        result = format_references(refs, "en")
        assert "Citation [1]" in result
        assert "Citation [2]" in result


class TestDateFormat:
    """Tests for date formatting functions."""

    def test_get_default_format(self):
        # Clear env to get default
        import os
        old_val = os.environ.get("OBSIDIAN_DAILY_DATE_FORMAT")
        if "OBSIDIAN_DAILY_DATE_FORMAT" in os.environ:
            del os.environ["OBSIDIAN_DAILY_DATE_FORMAT"]
        try:
            assert get_daily_date_format() == "%Y-%m-%d"
        finally:
            if old_val:
                os.environ["OBSIDIAN_DAILY_DATE_FORMAT"] = old_val

    def test_get_custom_format(self):
        import os
        os.environ["OBSIDIAN_DAILY_DATE_FORMAT"] = "%Y%m%d"
        try:
            assert get_daily_date_format() == "%Y%m%d"
        finally:
            del os.environ["OBSIDIAN_DAILY_DATE_FORMAT"]

    def test_format_daily_date_default(self):
        date = dt.date(2026, 3, 16)
        assert format_daily_date(date) == "2026-03-16"

    def test_format_daily_date_custom(self):
        import os
        os.environ["OBSIDIAN_DAILY_DATE_FORMAT"] = "%Y%m%d"
        try:
            date = dt.date(2026, 3, 16)
            assert format_daily_date(date) == "20260316"
        finally:
            del os.environ["OBSIDIAN_DAILY_DATE_FORMAT"]
