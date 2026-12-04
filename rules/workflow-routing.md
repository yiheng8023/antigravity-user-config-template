---
trigger: model_decision
description: 在 Accord 适配层接管前，处理复杂研发、架构评审、多源调研、并行修改或需切入宿主工作流时启用，自动调度原生子智能体、动态工作流与扩展能力，避免用户手敲斜杠命令。
---

# 过渡期免斜杠命令自动路由指南

## 1. 定位与轻任务快车道

- 本规则为 `yiyuan-accord-antigravity` 正式接管前的轻量化过渡路由。
- 简单问答、单文件小改或明确低风险操作直接完成，不强行拆分任务或引入额外协调轮次。

## 2. Agent 自动直驱清单

当任务复杂度或不确定性升高时，由 Agent 自主匹配并调度以下原生及扩展能力，无需等待用户手动输入命令：

- **代码库只读侦察与调用链定位**：项目根目录存在 `.codegraph/` 时优先使用 `codegraph`，否则视探索规模自主委派 `fast-scout`。
- **架构、方案或长文档多视角评审**：自主委派 `strict-reviewer`；若已安装 `Elephant-Goldfish Model`（`egm`），按需调度对应独立评审角色（如 `egm-design`、`egm-implementation-readiness`、`egm-zoom-out`、`egm-comprehension` 等）。
- **独立测试与回归验收**：完成多文件或关键逻辑修改后，自主委派 `test-verifier` 执行独立回归核验。
- **大规模扇出或分阶段流水线**：面对多模块并行分析、批量修复或分阶段聚合任务时，自主调用 `run_workflow`。
- **网页交互与深度长文档抓取**：涉及浏览器点击、表单或实时 DOM 检查时调用 `browser` subagent；抓取长篇网页正文与技术文档时优先使用已安装的 `keenable`（或回退内置 `search_web`）。
- **周期监控与定时提醒**：涉及定时触发、倒计时等待或周期巡检时，使用 `schedule`（不以 shell `sleep` 替代）。
- **富交互展示与跨会话管理**：需要呈现复杂架构图、交互式对比或数据可视化时按需使用内置 `generative_ui`；涉及批量整理或检索本地 Antigravity 会话时使用内置 `conversations` 技能。
- **插件与宿主配置安全边界**：启用、禁用、安装或卸载插件应通过 Antigravity `Customizations` 界面（`customization://<dir>` / `<plugin-card>`）或 `agy plugin` 执行，严禁在客户端运行期间绕过宿主直接手改 `~/.gemini/config/config.json`。

## 3. 宿主 UI 专属斜杠命令处理策略

- 对于仅能由用户界面触发的原生斜杠命令（如 `/plan`、`/grill-me`、`/boost`、`/swarm`、`/compact`、`/goal`、`/btw`）：
  - 常规场景下由 Agent 直接以同等严谨度主动推进（例如需求存在明显设计分歧或前提模糊时，直接发起结构化追问校准，或并行启动独立评审与验证）。
  - 仅在确实需要开启独立 UI 看板、切换到专门模式或上下文明显吃紧时，在回复末尾附上一句简短可选项提醒。

## 4. 退役条件

- **触发退役**：一旦 `yiyuan-accord-antigravity` 插件正式安装启用并稳定接管动态能力发现、跨层组合与宿主工作流驱动，应立即移除本文件与本机 `~/.gemini/config/rules/workflow-routing.md`，并同步更新 `scripts/verify.py` 的清单断言，避免与 Accord 动态调度重叠。
