---
trigger: model_decision
description: "在 Windows PowerShell 或跨平台脚本环境中读写路径、搜索符号链接或执行 CLI 命令时启用。"
---

# Windows 与跨 Shell 执行安全

1. **路径与引号**：Windows 下包含空格或特殊字符的路径必须加引号；避免在批处理或不同 shell 间硬编码单平台环境变量语法。
2. **符号链接与目录联接排查**：`rg` 默认不跟随符号链接，遍历项目或技能投影目录时按需使用 `-L`；删除或清理目录前先确认是否存在 ReparsePoint / Junction，防止误伤链接指向的真实源目录。
3. **跨平台脚本优先**：自动化脚本、Hook 与状态栏工具优先采用标准库 Python 或零依赖 Node.js，避免绑定单一 shell（如纯 Bash 或纯 PowerShell）导致跨端失效。
4. **编码与输出**：读写配置文件显式使用 UTF-8（并兼容读取可能带 UTF-8 BOM 的 JSON 文件），命令行工具避免输出未处理的 ANSI 控制符污染纯文本管道。
