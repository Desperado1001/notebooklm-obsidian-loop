# NotebookLM-Obsidian-Loop 冷启动验证清单

> 执行日期：____________
> 执行人：____________

## 前置准备

### 1. 备份当前环境 (可选但推荐)

```powershell
# 导出当前环境变量
$env:OBSIDIAN_VAULT_PATH | Out-File -Append "$HOME\env_backup.txt"
$env:NOTEBOOKLM_DEFAULT_NOTEBOOK | Out-File -Append "$HOME\env_backup.txt"
$env:NOTEBOOKLM_ASK_CMD | Out-File -Append "$HOME\env_backup.txt"
$env:NOTEBOOKLM_IMPORT_CMD | Out-File -Append "$HOME\env_backup.txt"
```

### 2. 记录当前技能目录

```powershell
$SKILL_DIR = "$HOME\.claude\skills\notebooklm-obsidian-loop"
Write-Host "当前技能目录: $SKILL_DIR"
Get-ChildItem $SKILL_DIR -Recurse | Select-Object FullName | Out-File -Append "$HOME\skill_files_backup.txt"
```

---

## 验证步骤

### 步骤 1：清理旧环境

```powershell
# 删除用户级环境变量（如果存在）
[Environment]::SetEnvironmentVariable("OBSIDIAN_VAULT_PATH", $null, "User")
[Environment]::SetEnvironmentVariable("NOTEBOOKLM_DEFAULT_NOTEBOOK", $null, "User")
[Environment]::SetEnvironmentVariable("NOTEBOOKLM_ASK_CMD", $null, "User")
[Environment]::SetEnvironmentVariable("NOTEBOOKLM_IMPORT_CMD", $null, "User")
[Environment]::SetEnvironmentVariable("OBSIDIAN_DAILY_FOLDER", $null, "User")
[Environment]::SetEnvironmentVariable("OBSIDIAN_CONCEPTS_FOLDER", $null, "User")
[Environment]::SetEnvironmentVariable("OBSIDIAN_PROJECTS_FOLDER", $null, "User")
```

**结果**：□ 环境变量已清理

### 步骤 2：重新运行安装脚本

```powershell
cd C:\Users\Administrator\.claude\skills\notebooklm-obsidian-loop
.\install.ps1 -VaultPath "D:\ob_lib_rep\obsidian_rep" -DefaultNotebook "My Research" -InstallDeps
```

**预期输出**：
- □ 安装技能文件
- □ 配置环境变量
- □ 写入 .env.example

**结果**：□ 安装成功  □ 失败（原因：____________）

### 步骤 3：验证环境变量

```powershell
Write-Host "=== 环境变量检查 ==="
Write-Host "OBSIDIAN_VAULT_PATH: $([Environment]::GetEnvironmentVariable('OBSIDIAN_VAULT_PATH', 'User'))"
Write-Host "NOTEBOOKLM_DEFAULT_NOTEBOOK: $([Environment]::GetEnvironmentVariable('NOTEBOOKLM_DEFAULT_NOTEBOOK', 'User'))"
Write-Host "NOTEBOOKLM_ASK_CMD: $([Environment]::GetEnvironmentVariable('NOTEBOOKLM_ASK_CMD', 'User'))"
Write-Host "NOTEBOOKLM_IMPORT_CMD: $([Environment]::GetEnvironmentVariable('NOTEBOOKLM_IMPORT_CMD', 'User'))"
Write-Host "OBSIDIAN_DAILY_FOLDER: $([Environment]::GetEnvironmentVariable('OBSIDIAN_DAILY_FOLDER', 'User'))"
Write-Host "OBSIDIAN_CONCEPTS_FOLDER: $([Environment]::GetEnvironmentVariable('OBSIDIAN_CONCEPTS_FOLDER', 'User'))"
Write-Host "OBSIDIAN_PROJECTS_FOLDER: $([Environment]::GetEnvironmentVariable('OBSIDIAN_PROJECTS_FOLDER', 'User'))"
```

**结果**：
- □ OBSIDIAN_VAULT_PATH 已设置
- □ NOTEBOOKLM_DEFAULT_NOTEBOOK 已设置
- □ 其他环境变量已设置

### 步骤 4：验证依赖安装

```powershell
Write-Host "=== 依赖检查 ==="
python --version
python -m pip show notebooklm-py
python -m pip show pypinyin
python -m playwright --version
```

**结果**：
- □ Python 3.10+ 已安装
- □ notebooklm-py 已安装
- □ pypinyin 已安装
- □ Playwright 已安装

### 步骤 5：测试 Bridge 命令

```powershell
$bridgePath = "$HOME\.claude\skills\notebooklm-obsidian-loop\scripts\bridge.py"

# 测试 list-notebooks
python "$bridgePath" list-notebooks
```

**预期输出**：notebook 列表或提示需要登录

**结果**：□ list-notebooks 成功  □ 失败（原因：____________）

### 步骤 6：测试 Obsidian Loop 命令

```powershell
$loopPath = "$HOME\.claude\skills\notebooklm-obsidian-loop\scripts\obsidian_loop.py"

# 测试 preflight
python "$loopPath" preflight
```

**预期输出**：
```
Obsidian vault: D:\ob_lib_rep\obsidian_rep
NOTEBOOKLM_DEFAULT_NOTEBOOK: My Research
notebooklm CLI available: True/False
```

**结果**：□ preflight 成功  □ 失败（原因：____________）

### 步骤 7：运行单元测试

```powershell
cd C:\Users\Administrator\.claude\skills\notebooklm-obsidian-loop
python -m pytest tests/ -v
```

**预期输出**：28 passed

**结果**：□ 所有测试通过  □ 有失败（数量：____）

---

## 验证报告

### 成功的项目

- □ 环境清理成功
- □ 安装脚本执行成功
- □ 环境变量配置正确
- □ Python 依赖安装正确
- □ Bridge 命令可用
- □ Obsidian Loop 命令可用
- □ 单元测试全部通过

### 失败的项目

1. ______________
2. ______________
3. ______________

### 需要手动修复的问题

1. ______________
2. ______________

### 总体评估

- □ 验证完全成功，项目可以正常使用
- □ 验证部分成功，存在小问题但不影响核心功能
- □ 验证失败，需要修复后才能使用

### 下一步行动

- 如果验证成功：可以正常使用技能
- 如果验证失败：参考 README.md 的 Troubleshooting 部分或提交 Issue

---

## 附录：快速回滚命令

如果需要恢复之前的环境：

```powershell
# 恢复环境变量（如果备份了）
# 恢复技能目录（如果备份了）
```
