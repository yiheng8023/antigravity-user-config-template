# Antigravity CLI 扩展脚本

本目录放置零第三方依赖的跨平台 Node.js 脚本，供 `agy` CLI 的 `statusLine` 与 `title` 配置使用（安装器会自动复制 `.js` 脚本并跳过本 `README.md`）：

- `statusline.js`：读取标准输入的会话 JSON 载荷，渲染状态徽章、`tool_confirmation_pending` 审批提醒（`APPROVE`）、当前模型与思考档位、上下文占用进度条、工作区目录短名、VCS 标记与活跃子任务计数；支持按 `terminal_width` 自适应缩略。
- `title.js`：输出不含 ANSI 转义序列或控制字符的单行纯文本窗口标题（如 `[RUN] YIYUAN-Accord - Gemini 4 Neon`，等待工具审批时切换为 `[APPROVE]`）。

## 协议与容错

两个脚本均遵循 [Status line](https://antigravity.google/docs/cli/statusline) 与 [Terminal title](https://antigravity.google/docs/cli/title) 规范：遇到空输入、非法 JSON 或缺失字段时安全输出兜底文本并以退出码 `0` 结束，避免触发 CLI 连续失败自动禁用机制。

## 本地快速自测

```sh
echo '{"agent_state":"working","model":{"display_name":"Gemini 4 Neon","effort":"high"},"context_window":{"used_percentage":23.5},"cwd":"/tmp/demo-app","vcs":{"type":"git"}}' | node ./cli/statusline.js
```
