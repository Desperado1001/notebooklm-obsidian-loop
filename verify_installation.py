#!/usr/bin/env python3
"""Automated verification script for notebooklm-obsidian-loop installation."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from dataclasses import dataclass
from typing import List


@dataclass
class TestResult:
    name: str
    passed: bool
    message: str
    details: str = ""


class Colors:
    """ANSI color codes for terminal output."""
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    RESET = "\033[0m"
    BOLD = "\033[1m"


def print_header(text: str) -> None:
    print(f"\n{Colors.BLUE}{Colors.BOLD}=== {text} ==={Colors.RESET}\n")


def print_success(text: str) -> None:
    print(f"{Colors.GREEN}[OK]{Colors.RESET} {text}")


def print_error(text: str) -> None:
    print(f"{Colors.RED}[FAIL]{Colors.RESET} {text}")


def print_warning(text: str) -> None:
    print(f"{Colors.YELLOW}[WARN]{Colors.RESET} {text}")


def run_command(cmd: List[str], check: bool = True) -> subprocess.CompletedProcess:
    """Run a command and return the result."""
    try:
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=check,
            shell=os.name == "nt"
        )
    except subprocess.CalledProcessError as e:
        return e
    except FileNotFoundError as e:
        return subprocess.CompletedProcess(
            args=cmd,
            returncode=1,
            stdout="",
            stderr=str(e)
        )


def check_python_version() -> TestResult:
    """Check if Python version is 3.10+."""
    result = run_command([sys.executable, "--version"], check=False)
    version_str = result.stdout.strip()
    try:
        version = tuple(map(int, version_str.split()[1].split(".")[:2]))
        passed = version >= (3, 10)
        return TestResult(
            "Python 版本检查",
            passed,
            f"Python {version_str}" if passed else f"需要 Python 3.10+，当前 {version_str}",
            version_str
        )
    except Exception:
        return TestResult("Python 版本检查", False, "无法解析 Python 版本", version_str)


def check_env_var(name: str) -> TestResult:
    """Check if an environment variable is set."""
    value = os.environ.get(name)
    passed = value is not None and value != ""
    return TestResult(
        f"环境变量 {name}",
        passed,
        f"{name}={value}" if passed else f"{name} 未设置",
        value or "未设置"
    )


def check_pip_package(package: str) -> TestResult:
    """Check if a pip package is installed."""
    result = run_command([
        sys.executable, "-m", "pip", "show", package
    ], check=False)
    passed = result.returncode == 0
    return TestResult(
        f"包 {package}",
        passed,
        f"{package} 已安装" if passed else f"{package} 未安装",
        result.stdout[:200] if passed else result.stderr[:200]
    )


def check_bridge_command() -> TestResult:
    """Check if bridge.py list-notebooks works."""
    skill_dir = Path.home() / ".claude" / "skills" / "notebooklm-obsidian-loop"
    bridge_path = skill_dir / "scripts" / "bridge.py"

    if not bridge_path.exists():
        return TestResult(
            "Bridge 命令",
            False,
            "bridge.py 文件不存在",
            str(bridge_path)
        )

    result = run_command([
        sys.executable, str(bridge_path), "list-notebooks"
    ], check=False)

    passed = result.returncode == 0
    return TestResult(
        "Bridge list-notebooks",
        passed,
        "命令可执行" if passed else "命令执行失败",
        result.stdout or result.stderr
    )


def check_preflight() -> TestResult:
    """Check if obsidian_loop.py preflight works."""
    skill_dir = Path.home() / ".claude" / "skills" / "notebooklm-obsidian-loop"
    loop_path = skill_dir / "scripts" / "obsidian_loop.py"

    if not loop_path.exists():
        return TestResult(
            "Obsidian Loop 命令",
            False,
            "obsidian_loop.py 文件不存在",
            str(loop_path)
        )

    result = run_command([
        sys.executable, str(loop_path), "preflight"
    ], check=False)

    passed = result.returncode == 0
    return TestResult(
        "Obsidian Loop preflight",
        passed,
        "命令可执行" if passed else "命令执行失败",
        result.stdout or result.stderr
    )


def run_unit_tests() -> TestResult:
    """Run unit tests and return result."""
    skill_dir = Path.home() / ".claude" / "skills" / "notebooklm-obsidian-loop"
    tests_dir = skill_dir / "tests"

    result = run_command([
        sys.executable, "-m", "pytest", str(tests_dir), "-v"
    ], check=False)

    # Parse output to check if all tests passed
    output = result.stdout + result.stderr
    passed = "passed" in output and "failed" not in output.split("=")[-1]

    # Extract test count from output
    try:
        summary_line = [line for line in output.split("\n") if "passed" in line][0]
        count = summary_line.split()[0]
    except:
        count = "N/A"

    return TestResult(
        "单元测试",
        passed,
        f"所有测试通过 ({count})" if passed else f"有测试失败",
        result.stdout[-500:] if len(result.stdout) > 500 else result.stdout
    )


def print_summary(results: List[TestResult]) -> None:
    """Print summary of all test results."""
    print_header("验证结果汇总")

    passed = sum(1 for r in results if r.passed)
    total = len(results)

    for result in results:
        if result.passed:
            print_success(result.name)
        else:
            print_error(result.name)
            if result.details:
                print(f"  详情: {result.details[:200]}")

    print_header(f"通过率: {passed}/{total}")

    if passed == total:
        print_success("\n[*] 所有验证项通过！项目可以正常使用。")
    elif passed >= total * 0.7:
        print_warning(f"\n[!] {total - passed} 项验证失败，但核心功能可用。")
    else:
        print_error(f"\n[x] {total - passed} 项验证失败，请修复后再使用。")


def main() -> int:
    """Main verification function."""
    print_header("NotebookLM-Obsidian-Loop 冷启动验证")
    print("此脚本将验证项目安装是否正确...\n")

    results: List[TestResult] = []

    # Environment checks
    print_header("1. 环境检查")
    results.append(check_python_version())
    results.append(check_env_var("OBSIDIAN_VAULT_PATH"))
    results.append(check_env_var("NOTEBOOKLM_DEFAULT_NOTEBOOK"))

    # Dependency checks
    print_header("2. 依赖检查")
    results.append(check_pip_package("notebooklm-py"))
    results.append(check_pip_package("pypinyin"))

    # Functionality checks
    print_header("3. 功能检查")
    results.append(check_bridge_command())
    results.append(check_preflight())

    # Unit tests
    print_header("4. 单元测试")
    results.append(run_unit_tests())

    # Print summary
    print_summary(results)

    return 0 if all(r.passed for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
