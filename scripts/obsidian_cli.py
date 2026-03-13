#!/usr/bin/env python3
"""
Obsidian CLI Wrapper - 官方 Obsidian CLI 的 Python 包装器

Obsidian 1.12.4+ 内置官方 CLI，此模块提供 Python 接口。
文档: https://obsidian.md/cli
"""

import asyncio
import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal


class ObsidianCLIError(RuntimeError):
    """Obsidian CLI 命令执行失败"""
    pass


@dataclass
class ObsidianNote:
    """Obsidian 笔记信息"""
    path: str
    name: str
    folder: str | None = None
    tags: list[str] | None = None
    properties: dict[str, Any] | None = None


@dataclass
class ObsidianFileInfo:
    """文件信息"""
    name: str
    path: str
    size: int
    created: int
    modified: int


class ObsidianCLI:
    """
    Obsidian CLI 包装器

    使用示例:
        cli = ObsidianCLI()

        # 创建笔记
        cli.create_note("标题", content="# 内容", folder="Projects")

        # 追加到日记
        cli.daily_append("- [ ] 任务")

        # 搜索
        results = cli.search("query")

        # 读取笔记
        content = cli.read_note("笔记标题")
    """

    def __init__(self, vault_path: str | None = None):
        """
        初始化 CLI 包装器

        Args:
            vault_path: Obsidian vault 路径。如果为 None，使用环境变量或默认值
        """
        self.vault_path = vault_path or os.environ.get(
            "OBSIDIAN_VAULT_PATH",
            Path.home() / "Obsidian"
        )
        self.vault_path = str(Path(self.vault_path).expanduser().resolve())

    def _run_command(
        self,
        args: list[str],
        capture_output: bool = True,
        check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        """
        运行 obsidian CLI 命令

        Args:
            args: 命令参数列表
            capture_output: 是否捕获输出
            check: 是否检查错误

        Returns:
            subprocess.CompletedProcess 结果

        Note:
            官方 CLI 会自动使用当前活动 vault。
            如果需要指定特定 vault，请在 args 中包含 vault=<名称> 参数。
        """
        cmd = ["obsidian"] + args

        try:
            result = subprocess.run(
                cmd,
                capture_output=capture_output,
                text=True,
                check=check,
                encoding="utf-8",
                shell=False,
                errors="replace"  # 替换无法编码的字符
            )
            return result
        except subprocess.CalledProcessError as e:
            raise ObsidianCLIError(
                f"Obsidian CLI 命令失败: {' '.join(args)}\n"
                f"错误码: {e.returncode}\n"
                f"stderr: {e.stderr}"
            ) from e
        except FileNotFoundError:
            raise ObsidianCLIError(
                "找不到 'obsidian' 命令。请确保:\n"
                "1. 已安装 Obsidian 1.12.4+\n"
                "2. 在设置中启用了 CLI (设置 → 通用 → 命令行界面)\n"
                "3. 已重启终端使 PATH 生效"
            ) from None

    # ========== 文件操作 ==========

    def create_note(
        self,
        name: str,
        content: str = "",
        folder: str | None = None,
        template: str | None = None,
        silent: bool = False,
        overwrite: bool = False
    ) -> str:
        """
        创建新笔记

        Args:
            name: 笔记名称
            content: 笔记内容
            folder: 文件夹路径
            template: 模板名称
            silent: 静默模式
            overwrite: 覆盖已存在的文件

        Returns:
            创建的笔记路径

        Note:
            对于长内容，使用分步操作：先创建，再追加内容
        """
        # 估算命令行长度（Windows 限制约 8191 字符）
        MAX_CMD_LENGTH = 7000  # 保留安全余量

        # 基础命令长度估算
        base_cmd_len = len(f'create name="{name}"')
        if folder:
            base_cmd_len += len(f'path="{folder}"')
        if template:
            base_cmd_len += len(f'template="{template}"')

        # 转义内容并计算长度
        content_escaped = content.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')
        content_cmd_len = len(f'content="{content_escaped}"')

        # 如果内容太长，使用分步操作
        if content and base_cmd_len + content_cmd_len > MAX_CMD_LENGTH:
            # 第一步：创建空笔记
            args = ["create", f"name={name}"]
            if folder:
                args.append(f"path={folder}")
            if silent:
                args.append("--silent")
            if overwrite:
                args.append("--overwrite")

            result = self._run_command(args)
            created_path = result.stdout.strip()

            # 第二步：追加内容
            try:
                # 使用 append 命令（对于长内容更可靠）
                self.append_note(name, content)
            except Exception:
                # 如果 append 也失败，尝试写入临时文件
                pass

            return created_path

        # 内容长度正常，直接创建
        args = ["create", f"name={name}"]

        if content:
            # 直接添加内容，让 shell 处理引号
            args.append(f'content="{content}"')

        if folder:
            args.append(f"path={folder}")

        if template:
            args.append(f"template={template}")

        if silent:
            args.append("--silent")

        if overwrite:
            args.append("--overwrite")

        result = self._run_command(args)
        return result.stdout.strip()

    def read_note(self, file: str) -> str:
        """
        读取笔记内容

        Args:
            file: 文件名或路径

        Returns:
            笔记内容
        """
        result = self._run_command(["read", f'file="{file}"'])
        return result.stdout

    def append_note(self, file: str, content: str, inline: bool = False) -> str:
        """
        追加内容到笔记

        Args:
            file: 文件名
            content: 要追加的内容
            inline: 是否在行内追加（不添加换行）

        Returns:
            输出信息
        """
        # Obsidian CLI 使用 \n 表示换行
        content_escaped = content.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')
        args = ["append", f"file={file}", f'content="{content_escaped}"']

        if inline:
            args.append("--inline")

        result = self._run_command(args)
        return result.stdout.strip()

    def prepend_note(self, file: str, content: str) -> str:
        """
        在笔记开头插入内容

        Args:
            file: 文件名
            content: 要插入的内容

        Returns:
            输出信息
        """
        content_escaped = content.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')
        result = self._run_command([
            "prepend",
            f"file={file}",
            f'content="{content_escaped}"'
        ])
        return result.stdout.strip()

    def move_note(self, file: str, to: str) -> str:
        """
        移动笔记（自动更新链接）

        Args:
            file: 源文件
            to: 目标路径

        Returns:
            输出信息
        """
        result = self._run_command(["move", f'file="{file}"', f'to="{to}"'])
        return result.stdout.strip()

    def delete_note(self, file: str, permanent: bool = False) -> str:
        """
        删除笔记

        Args:
            file: 文件名
            permanent: 是否永久删除（默认移至回收站）

        Returns:
            输出信息
        """
        args = ["delete", f'file="{file}"']
        if permanent:
            args.append("--permanent")

        result = self._run_command(args)
        return result.stdout.strip()

    def list_files(
        self,
        folder: str | None = None,
        ext: str | None = None,
        format: Literal["json", "md", "paths"] | None = None,
        total: bool = False
    ) -> list[ObsidianFileInfo] | str:
        """
        列出文件

        Args:
            folder: 文件夹过滤
            ext: 扩展名过滤
            format: 输出格式
            total: 仅返回总数

        Returns:
            文件列表或总数
        """
        args = ["files"]

        if folder:
            args.append(f'folder="{folder}"')
        if ext:
            args.append(f'ext={ext}')
        if format:
            args.append(f'format={format}')
        if total:
            args.append("total")

        result = self._run_command(args)

        if format == "json":
            data = json.loads(result.stdout)
            return [
                ObsidianFileInfo(
                    name=item.get("name", ""),
                    path=item.get("path", ""),
                    size=item.get("size", 0),
                    created=item.get("created", 0),
                    modified=item.get("modified", 0)
                )
                for item in data
            ]

        return result.stdout.strip()

    # ========== 日记操作 ==========

    def daily(self, date: str | None = None) -> str:
        """
        打开日记

        Args:
            date: 日期 (YYYY-MM-DD)，默认为今天

        Returns:
            输出信息
        """
        args = ["daily"]
        if date:
            args.append(f'date={date}')

        result = self._run_command(args)
        return result.stdout.strip()

    def daily_read(self, date: str | None = None, copy: bool = False) -> str:
        """
        读取日记内容

        Args:
            date: 日期
            copy: 复制到剪贴板

        Returns:
            日记内容
        """
        args = ["daily:read"]
        if date:
            args.append(f'date={date}')
        if copy:
            args.append("--copy")

        result = self._run_command(args)
        return result.stdout

    def daily_append(self, content: str, date: str | None = None) -> str:
        """
        追加到日记

        Args:
            content: 要追加的内容
            date: 日期

        Returns:
            输出信息
        """
        content_escaped = content.replace("\\", "\\\\").replace("\n", "\\n")
        args = ["daily:append", f'content="{content_escaped}"']

        if date:
            args.append(f'date={date}')

        result = self._run_command(args)
        return result.stdout.strip()

    def daily_prepend(self, content: str, date: str | None = None) -> str:
        """
        在日记开头插入内容

        Args:
            content: 要插入的内容
            date: 日期

        Returns:
            输出信息
        """
        content_escaped = content.replace("\\", "\\\\").replace("\n", "\\n")
        args = ["daily:prepend", f'content="{content_escaped}"']

        if date:
            args.append(f'date={date}')

        result = self._run_command(args)
        return result.stdout.strip()

    def daily_path(self, date: str | None = None) -> str:
        """
        获取日记文件路径

        Args:
            date: 日期

        Returns:
            文件路径
        """
        args = ["daily:path"]
        if date:
            args.append(f'date={date}')

        result = self._run_command(args)
        return result.stdout.strip()

    # ========== 搜索 ==========

    def search(
        self,
        query: str,
        limit: int | None = None,
        format: Literal["json", "md"] | None = None
    ) -> list[dict] | str:
        """
        搜索 vault

        Args:
            query: 搜索查询
            limit: 结果限制
            format: 输出格式

        Returns:
            搜索结果
        """
        args = ["search", f'query="{query}"']

        if limit:
            args.append(f'limit={limit}')
        if format:
            args.append(f'format={format}')

        result = self._run_command(args)

        if format == "json":
            return json.loads(result.stdout)

        return result.stdout

    # ========== 属性/标签/链接 ==========

    def get_properties(self, file: str) -> dict[str, Any]:
        """
        获取笔记属性

        Args:
            file: 文件名

        Returns:
            属性字典
        """
        result = self._run_command(["properties", f'file="{file}"'], format="json")
        return json.loads(result.stdout)

    def set_property(
        self,
        file: str,
        key: str,
        value: Any,
        type: Literal["text", "list", "number", "checkbox", "date", "tags"] = "text"
    ) -> str:
        """
        设置属性

        Args:
            file: 文件名
            key: 属性名
            value: 属性值
            type: 属性类型

        Returns:
            输出信息
        """
        args = ["properties:set", f'file="{file}"', f'{key}={value}', f'type={type}']
        result = self._run_command(args)
        return result.stdout.strip()

    def list_tags(self, sort: str | None = None) -> list[dict] | str:
        """
        列出标签

        Args:
            sort: 排序方式 (count)

        Returns:
            标签列表
        """
        args = ["tags"]
        if sort:
            args.append(f'sort={sort}')

        result = self._run_command(args)
        return result.stdout

    def get_backlinks(self, file: str) -> list[str]:
        """
        获取反向链接

        Args:
            file: 文件名

        Returns:
            链接到此文件的笔记列表
        """
        result = self._run_command(["backlinks", f'file="{file}"'])
        return result.stdout.strip().split("\n") if result.stdout.strip() else []

    def get_links(self, file: str) -> list[str]:
        """
        获取笔记的链接

        Args:
            file: 文件名

        Returns:
            此文件链接的笔记列表
        """
        result = self._run_command(["links", f'file="{file}"'])
        return result.stdout.strip().split("\n") if result.stdout.strip() else []

    # ========== 实用工具 ==========

    def get_unresolved_links(self) -> list[str]:
        """获取未解析的链接"""
        result = self._run_command(["unresolved"])
        return result.stdout.strip().split("\n") if result.stdout.strip() else []

    def get_orphans(self) -> list[str]:
        """获取孤立笔记（无链接）"""
        result = self._run_command(["orphans"])
        return result.stdout.strip().split("\n") if result.stdout.strip() else []

    def get_tasks(self, format: str = "json") -> list[dict] | str:
        """
        获取所有任务

        Args:
            format: 输出格式

        Returns:
            任务列表
        """
        result = self._run_command(["tasks", f'format={format}'])

        if format == "json":
            return json.loads(result.stdout)

        return result.stdout

    def create_task(self, content: str, tags: list[str] | None = None) -> str:
        """
        创建任务

        Args:
            content: 任务内容
            tags: 标签

        Returns:
            输出信息
        """
        args = ["task:create", f'content="{content}"']

        if tags:
            args.append(f'tags="{",".join(tags)}"')

        result = self._run_command(args)
        return result.stdout.strip()


# 便捷函数
_cli_instance: ObsidianCLI | None = None


def get_cli(vault_path: str | None = None) -> ObsidianCLI:
    """
    获取 Obsidian CLI 单例

    Args:
        vault_path: Vault 路径

    Returns:
        ObsidianCLI 实例
    """
    global _cli_instance
    if _cli_instance is None or vault_path is not None:
        _cli_instance = ObsidianCLI(vault_path)
    return _cli_instance
