# Configuration choices / 配置取舍

Configuration reference checked on 2027-01-01 against Desktop 2.43.1,
CLI 1.6.7, and VS Code extension 1.14.0. Compatibility depends on the installed
client and account.

于 2027-01-01 对照官方文档核对 Desktop 2.43.1、CLI 1.6.7 与 VS Code 扩展 1.14.0。
具体功能取决于已安装客户端和账号。

| Choice / 选项 | Default install / 默认安装 | `--profile auto` (Recommended / 推荐) | `--profile turbo` |
| --- | --- | --- | --- |
| Permissions / 权限 | Leave unset; use host defaults / 不写入，沿用宿主默认值 | Desktop / 桌面 `AGENT_PERMISSION_PRESET_AUTO` + `enableTerminalSandbox: true` · CLI `auto` + `.env` deny when `permissions` is unset / 无已有 `permissions` 时补入 `.env` 拒绝规则 | Fill missing unrestricted settings / 为缺失设置补充宽权限 |
| CLI edits / CLI 文件编辑 | Host default / 宿主默认 | `agentMode: "auto"` + `editor: "code --wait"` (outside-workspace writes stay gated by native Auto) | `accept-edits` + `allowNonWorkspaceAccess: true` |
| Workspace trust / 目录信任 | Empty on a fresh install / 首装为空 | Empty on a fresh install / 首装为空 | Empty on a fresh install / 首装为空 |
| Plugins / 插件 | No bundled enablement / 不批量启用 | No bundled enablement / 不批量启用 | No bundled enablement / 不批量启用 |
| Remote Control / 远程控制 | Leave to host and user / 由宿主和用户管理 | Leave to host and user / 由宿主和用户管理 | Leave to host and user / 由宿主和用户管理 |
| Existing values / 已有设置 | Preserve / 保留 | Preserve / 保留 | Preserve / 保留 |

```sh
python -B scripts/install.py --dry-run
python -B scripts/install.py --skip-rules
python -B scripts/install.py --profile auto --dry-run
python -B scripts/install.py --profile turbo --dry-run
```

Profiles supply **missing defaults**, not a forced mode switch. Reinstalling with
the default profile does not revoke an existing Turbo choice, and selecting Turbo
does not override an existing restrictive choice. Change active permissions with
the client's permission controls. Turbo removes normal isolation; the Git guard
only reviews recognized Git commands and cannot replace that isolation.

配置档只补缺失默认值，不强制切换模式。用默认档重装不会撤销已有 Turbo，
选择 Turbo 也不会覆盖已有的限制设置。调整生效权限应使用客户端权限界面。
Turbo 不提供普通模式的隔离；Git 护栏只检查已识别的 Git 命令，无法替代隔离。

Install plugins through the official Marketplace or `agy plugin` as needed.
An `enabled` flag does not install a plugin, satisfy its variables, or authorize
its services. Never hand-edit `~/.gemini/config/config.json` while Antigravity
is running; quit active clients before running `install.py` when `config.json`
needs updates, and manage plugin lifecycle through Customizations UI or
`agy plugin`. Keep account configuration and MCP credentials local.

插件通过官方 Marketplace 或 `agy plugin` 按需安装。`enabled` 标记不等于已安装、
已配置变量或已获得服务授权。切勿在 Antigravity 运行期间绕过宿主手改
`~/.gemini/config/config.json`；需通过 `install.py` 更新 `config.json` 前请先退出
客户端，日常启停插件请使用 Customizations 界面或 `agy plugin`。账号配置与 MCP 凭证
保留在本机。

Host migration flags, empty permission-grant snapshots and machine hostnames are
not portable preferences. Bundled templates omit them; the installer preserves
existing host-owned state. CLI `verbosity` controls display detail, not reasoning
effort; the default is `medium`, and an existing `high` remains unchanged.
The CLI can omit default-valued settings when it saves the file. The installer
also leaves verbosity unset when there is no saved preference.

宿主迁移标记、空权限授权快照和机器主机名不是可移植偏好，模板不再携带；
安装器保留本机已有状态。CLI `verbosity` 控制显示细节，不是推理强度；默认
使用 `medium`，已有的 `high` 保留。
CLI 保存配置时会省略默认值，安装器也沿用宿主的默认显示详细度。

`verify.py --live` reports configuration tradeoffs without changing them. Its
checks validate files and exercise the installed hook directly; run it from a
regular host terminal (not inside an agent sandbox where `~/.gemini/config/` and
`agy` are restricted). It does not prove that a running client has reloaded,
that a sandbox is available, or that MCP and Remote Control services work.
Choose trust per project instead of pre-trusting a whole home directory. Keep
private rules and historical memory out of the public template, and recheck
version claims against the actual installed host.

`verify.py --live` 只提示配置取舍，不自动改动。它校验文件并直接测试已安装护栏，
需在本机普通终端中执行（Agent 沙箱默认隔离 `~/.gemini/config/` 与 `agy`）。它不证明
运行中的客户端已重载、沙箱可用，或 MCP、Remote Control 服务正常。
目录信任按具体项目选择，避免预先信任整个用户目录。私人规则、历史记忆不进入
公开模板；历史版本记录应以实际安装状态重新核对。

Sources / 依据：

- [Agent settings](https://antigravity.google/docs/agent-settings)
- [CLI configuration reference](https://antigravity.google/docs/cli/reference#configuration-keys-settingsjson)
- [CLI JSON schema](https://antigravity.google/schemas/v1/settings.json)
- [Plugins](https://antigravity.google/docs/plugins)
- [Hooks](https://antigravity.google/docs/hooks)

## Upgrading from v1.2 / 从 v1.2 升级

Run `python -B scripts/install.py --dry-run` before upgrading. The installer and
`verify.py --live` report retired rules such as `workflow-routing.md`
in `~/.gemini/config/rules/`. Review local edits and move redundant files outside
that directory after confirming your replacement works. Even `--replace-rules`
preserves modular rules. Check for duplicate guidance in `~/.gemini/AGENTS.md`.
An absent block alone cannot confirm delivery by a plugin or host.

升级前先执行 `python -B scripts/install.py --dry-run`。安装器和 `verify.py --live`
会提示 `~/.gemini/config/rules/` 中残留的 `workflow-routing.md`。
核对本地修改并确认替代方案生效后，再将多余文件移到规则目录外。`--replace-rules`
也会保留模块规则。请同时检查 `~/.gemini/AGENTS.md` 是否重复嵌入元指导。
缺少标记块时，校验器无法据此判定宿主或插件是否已提供元指导。

CLI 1.6.5+ supplies `model.quota_bucket` to the [custom status line](../cli/README.md).
The installer keeps native `terminalTitle` and built-in `quota` or `reset` displays
when configured. Existing command blocks and legacy boolean switches take priority.
For both status lines set `statusLine.stack_with_default` to `true`.

CLI 1.6.5 起，[自定义状态栏](../cli/README.md) 可按 `model.quota_bucket` 显示当前模型剩余额度。
已设置原生 `terminalTitle` 或启用原生 `quota`、`reset` 时，安装器不会为相应位置
新增自定义命令。原有命令块和旧布尔开关继续保留。可设 `statusLine.stack_with_default`
为 `true` 同时显示两栏。

## Meta-guidance source / 元指导来源

When a host or installed plugin (such as YIYUAN Accord) provides shared
meta-guidance, `AGENTS.md` omits the `META_GUIDANCE_START`/`META_GUIDANCE_END`
block to prevent duplicate injection; the template does not depend on any
specific plugin. `config/meta-guidance.json` remains pinned to the **AI prompt
edition** (`YIYUAN-CALIBRATION/common/meta-guidance/ai-prompt.zh-CN.md`, SHA-256
of LF-normalized text with outer whitespace removed and one final newline).
`verify.py` validates the embedded block only when those markers are present and
rejects partial markers. Pass `--guidance-source` to check the upstream source
for drift regardless of whether the block is embedded:

```sh
python -B scripts/verify.py --guidance-source ../YIYUAN-CALIBRATION
```

若宿主或已安装插件（如 YIYUAN Accord）提供共享元指导，`AGENTS.md` 省略
`META_GUIDANCE_START`/`META_GUIDANCE_END` 标记块以避免重复注入；本模板不依赖
特定插件。`config/meta-guidance.json` 继续固定 **AI 提示词版**中文原文，供独立嵌入
及来源追溯使用。`verify.py` 采用条件校验：含成对标记块时严格校验边界与摘要，双标记
同时省略时直接放行，显式提供 `--guidance-source` 时始终检查当前上游原文是否变化。
通用版不用于该标记块。

## Shared rules entry / 多端共享规则入口

The App, CLI, standalone IDE and IDE extensions support `~/.gemini/AGENTS.md`.
The installer uses that common entry. If either it or the old
`~/.gemini/config/AGENTS.md` already exists, a normal install keeps the rules.
`--replace-rules` backs up and replaces the common file, then replaces any old
config-level body with a migration notice. This avoids cumulatively loading two
full copies. Other `GEMINI.md` files and modular rules remain user-owned.

App、CLI、独立 IDE 与 IDE 扩展共同使用 `~/.gemini/AGENTS.md`。首次安装写入该入口；
任一新旧入口已有规则时，默认保留。明确使用 `--replace-rules` 后，安装器备份并
更新共有入口，将旧 `~/.gemini/config/AGENTS.md` 正文迁为兼容提示，避免重复注入。
其他 `GEMINI.md` 和模块规则仍由用户管理。规则共用入口不代表权限、服务核心、
账号状态或运行会话完全共享；扩展应在本机原生宿主中新会话验收。

[Official rules locations / 官方规则路径](https://antigravity.google/docs/rules)

## Upgrade global memory / 升级全局记忆

Run `python -B scripts/install.py --dry-run` to preview, then run the installer
to copy missing Markdown files from the legacy directory before filling gaps
from `memory/`. With a usable index and skill entry in place, it backs up
existing `AGENTS.md` files before changing the legacy memory link in them.
Both copies of a conflicting file stay in their current directories.
`memory.py --status` reports legacy files and unresolved differences.

Backups require reconciliation of legacy files that are missing or different
in the new directory. To keep edited versions in the new directory, review
both copies and archive the legacy directory under a different name. Preview
cleanup with `memory.py --backup --prune --dry-run` from the private repo.
Pruning requires `MEMORY.md` and all its linked Markdown topics in the source.

While legacy files are present, `memory.py --restore` fills gaps and keeps
existing contents. Archive the reconciled legacy directory to restore the
repository snapshot with replacement or `--prune`. A public checkout can
repair the local skill entry from an existing index; the index and topics
stay in the user directory.

先运行 `python -B scripts/install.py --dry-run` 预览。正式安装先从旧目录补齐缺少的
Markdown 文件，再用仓库快照补缺。有索引和技能入口后，安装器会备份已有的
`AGENTS.md`，再更新其中的旧记忆路径。同名冲突的两份文件都保留在原目录；
`memory.py --status` 会报告旧目录和待核对差异。

旧目录有文件在新目录中缺失或内容不同时，备份会暂停。确认保留新目录中的编辑后，
可以把旧目录改名归档。在私仓运行 `memory.py --backup --prune --dry-run`
预览清理。清理要求源目录有 `MEMORY.md` 及其链接指向的全部 Markdown 主题。

旧目录仍有文件时，`memory.py --restore` 只补缺并保留现有内容。核对并归档旧目录后，
可用该命令覆盖恢复仓库快照或使用 `--prune`。公仓可根据本机已有索引修复技能入口，
个人索引和主题留在用户目录中。

## Desktop and CLI preferences / 桌面与终端体验

Desktop 2.38.0–2.43.1 add `contextUsageIndicatorEnabled: true` (included in
`config.example.json`), account privacy masking (`Hide name and email`),
continuing scheduled automations in the same conversation, consolidation of
`Default` into `Request Review` (2.39.0), reorganized Settings sections (2.42.0),
custom `/theme` plugins, Auto mode auto-approval for read-only non-destructive
MCP tools on personal accounts, and gradual rollout of local Workspace Trust /
Restricted Mode (2.43.0, blocking repository-level MCP servers, hooks, custom
agents, workflows, and executable plugin components in untrusted folders).

CLI 1.5.14–1.6.4 add `showThinking` (`/thinking`), live step checklists,
`~/.agents/skills` discovery (with `~/.gemini` taking precedence on name
collisions), `agy usage`, `agy conversations list/clean/compact`, `adaptive` and
custom `colorScheme` values with `lightColorScheme`/`darkColorScheme` (1.5.23+),
`usageIndicators` (`context`, `quota`, `reset`; 1.5.28–1.5.30), built-in skills
excluded from the 20,000-token user customization budget and `used_percentage`
aligned to the auto-compaction ceiling (1.5.30), `agy agentview`,
`agentViewOnStart`, and `sharedServer` (1.6.0), Agent Plugins 1.1.0 portable
hooks including `UserPromptSubmit` (1.6.1), saved `ask` rules taking precedence
over `allow` rules (1.6.2), and native opt-in `terminalTitle` in `/config`
(1.6.4; custom `cli/title.js` remains valid and adds `[APPROVE]` alerts).

Desktop 2.38.0–2.43.1 新增上下文与配额指示器（`contextUsageIndicatorEnabled: true`，
已纳入基础模板）、账号隐私隐藏、定时自动化同会话续跑、`Default` 并入 `Request Review`
（2.39.0）、设置项分区重组（2.42.0）、自定义 `/theme` 插件、个人账号 Auto 模式下自动
放行只读无害 MCP，以及本地 Workspace Trust / Restricted Mode 渐进推出（2.43.0，未信任
文件夹会屏蔽仓级 MCP、Hook、自定义 Agent、工作流与可执行插件组件）。

CLI 1.5.14–1.6.4 新增 `showThinking`（`/thinking`）、实时步骤清单、`~/.agents/skills`
跨工具技能发现（同名时 `~/.gemini` 优先）、`agy usage`、`agy conversations` 管理命令、
`adaptive` 与自定义主题 `colorScheme`（配合 `lightColorScheme`/`darkColorScheme`，
1.5.23+）、`usageIndicators`（`context`/`quota`/`reset`，1.5.28–1.5.30）、内置技能不再
挤占 20,000-token 用户定制预算且 `used_percentage` 对齐自动压缩上限（1.5.30）、
`agy agentview` / `agentViewOnStart` / `sharedServer`（1.6.0）、Agent Plugins 1.1.0
可移植 Hook（含 `UserPromptSubmit`，1.6.1）、已保存 `ask` 规则优先于 `allow`（1.6.2），
以及 `/config` 原生 `terminalTitle` 选项（1.6.4；自研 `cli/title.js` 继续保留 `[APPROVE]`
审批高亮）。

Recent Desktop and CLI versions apply their own native Auto rules for
outside-workspace reads and selected writes. The CLI Auto template leaves
`allowNonWorkspaceAccess` unset on a fresh install. An upgrade preserves
existing values, including `allowNonWorkspaceAccess: true` from older installs.
Check CLI `/config` and Desktop **Settings → Permissions** separately to
confirm the effective settings.

The Auto profile fills CLI `permissions.deny` for workspace-root `.env` when
the CLI has no existing `permissions` object. Configure Desktop file rules
in Desktop **Settings → Permissions**. Desktop 2.38.0 and CLI 1.5.22 fix
sandbox startup with relative file rules. For sandboxed terminal access,
follow the absolute-path guidance in the
[official permissions reference](https://antigravity.google/docs/permissions).

新版 Desktop 和 CLI 各自通过原生 Auto 规则处理工作区外读取和部分写入。首装时，
CLI Auto 模板沿用宿主的 `allowNonWorkspaceAccess` 默认值；升级保留已有设置，
包括旧版写入的 `true`。请分别在 CLI 的 `/config` 和 Desktop 的「设置 → 权限」
核对实际设置。

CLI 尚无 `permissions` 对象时，Auto 配置档为工作区根目录的 `.env` 补写拒绝规则。
Desktop 文件规则在桌面端的「设置 → 权限」中单独配置。Desktop 2.38.0 和 CLI 1.5.22
修复了带相对路径规则时的沙箱启动故障；终端沙箱的文件权限按
[官方权限文档](https://antigravity.google/docs/permissions) 使用绝对路径。

CLI `verbosity: medium` groups activity into summaries, similar to the Desktop
activity view. It controls presentation. Model selection, Orchestrator planner/
executor pairing, and reasoning effort depend on the active client and account
catalog.

CLI 的 `verbosity: medium` 会像 Desktop 的活动视图一样分组显示，命令和回应仍可见。
模型选择、Orchestrator 规划/执行双模型搭配与推理强度以当前客户端及账号提供的选项为准。

`verify.py --live` compares the configured Turbo baseline, explicit allow or
deny for outside-workspace access, supported artifact review settings,
queue-while-busy behavior, notifications and AI credits. It reports the
settings that agree or differ. Terminal bell behavior, project overrides,
fine-grained permissions and account policies have their own host controls.
Since CLI 1.5.7, an unset startup mode can select Auto when supported. The
ordinary installer keeps the host's default and the explicit Turbo profile
uses `accept-edits`. Use the client's local configuration view to check effective
settings after an upgrade.

`verify.py --live` 比较可映射的 Turbo 基线、明确允许或禁止访问工作区外文件、
产物审阅、忙时排队、通知和 AI 额度偏好。终端铃声、项目覆盖、细粒度权限与账号
策略由各自宿主控制。CLI 从 1.5.7 起，在满足条件时可为未指定模式的会话选择 Auto。
普通安装沿用宿主默认值，显式 Turbo 档使用 `accept-edits`。升级后可通过客户端
的本地配置视图读回实际设置。

## Modular rules, custom subagents & CLI scripts / 模块化规则、子智能体与 CLI 脚本

- **Progressive global memory via Skill references (`~/.gemini/config/skills/global-memory/references/`)**: Antigravity 2.36+ enforces a hardcoded protection boundary over non-standard subfolders inside `~/.gemini/config/` (blocking `read_file` on `~/.gemini/config/memory/`). When a private derivative repo contains real memory files, `install.py` and `memory.py` install them under `skills/global-memory/references/` with a minimal `SKILL.md` wrapper; installing directly from this public template creates no empty skill shell.
- **Modular rules (`rules/*.md`)**: Uses YAML `trigger: model_decision` for progressive loading instead of inflating always-on `AGENTS.md` context. Retains engineering and platform hygiene rules (`git-collaboration-hygiene.md`, `verification-and-hygiene.md`, `windows-shell-safety.md`); the former transition rule `workflow-routing.md` has been retired now that host-level capability coordination plugins handle dynamic orchestration.
- **Custom subagents (`agents/*.md`)**: Defines focused `fast-scout`, `strict-reviewer`, and `test-verifier` roles following official frontmatter defaults without brittle tool-name allowlists.
- **CLI status line & title (`cli/statusline.js`, `cli/title.js`)**: Zero-dependency Node.js scripts enabled in `cli-settings.example.json` alongside `"pickerGrouping": "grouped"`, `"historySize": 5000`, and `"clearScrollbackOnResize": false`, surfacing `APPROVE` prompts when `tool_confirmation_pending` is true. Existing user settings always take precedence during merge.
- **Context-budget hygiene for extensions**: Active user skills, custom subagents, workflows, and MCP tools share a 20,000-token customization budget (since CLI 1.5.30, built-in skills no longer count against this budget). Keep complementary plugins and lazy-loaded MCP servers (tunable via `enabledTools`/`disabledTools`/`timeoutSeconds`), avoid duplicate marketplace plugins for services already configured as MCP servers, and use plugin UI toggles or `~/.gemini/config/skills.json` `exclude` entries to trim unused multi-host skills without altering shared sources.
- **No synchronous `Stop` git-push Hook**: Antigravity executes `command` Hooks synchronously on the agent loop (30s timeout). Running network `git push` inside `Stop` would stall or fail turns offline, so memory/knowledge backups remain explicit via `scripts/memory.py --backup` and `scripts/knowledge.py --backup`.

- **基于官方 Skill 目录的渐进式全局记忆 (`~/.gemini/config/skills/global-memory/references/`)**：Antigravity 2.36+ 对 `~/.gemini/config/` 下的非官方子目录实施硬编码系统保护（`read_file` 访问 `~/.gemini/config/memory/` 会被直接拒绝）。私有派生仓含真实记忆文件时，`install.py` 与 `memory.py` 会将其安装至 `skills/global-memory/references/` 并配极简 `SKILL.md` 入口；直接使用公开模板安装不会生成空壳 Skill。
- **模块化规则 (`rules/*.md`)**：通过 YAML `trigger: model_decision` 实现按需渐进加载，避免将细则全部塞进常驻 `AGENTS.md` 占用上下文预算。当前仅保留工程与平台规范（`git-collaboration-hygiene.md`、`verification-and-hygiene.md`、`windows-shell-safety.md`）；原过渡规则 `workflow-routing.md` 已在宿主级动态编排插件接管后退役。
- **全局自定义子智能体 (`agents/*.md`)**：预置只读侦察、独立审查与回归验收三类专精角色，遵循官方 frontmatter 规范。
- **CLI 状态栏与动态标题 (`cli/statusline.js`, `cli/title.js`)**：零依赖跨平台 Node.js 脚本，在 `cli-settings.example.json` 中配合 `"pickerGrouping": "grouped"`、`"historySize": 5000` 与 `"clearScrollbackOnResize": false`，并在 `tool_confirmation_pending` 为真时突出显示 `APPROVE` 审批提醒；合并时用户本机已有配置始终优先。
- **扩展生态与 20,000-token 上下文预算原则**：所有启用的用户技能、自定义子智能体、工作流与 MCP 工具共享 20,000-token 定制预算（CLI 1.5.30 起内置技能不再计入该预算）。建议保留职责互补的插件与懒加载 MCP（可按需使用 `enabledTools`/`disabledTools`/`timeoutSeconds`），避免与已有 MCP 重复安装同功能市场插件；需在 Antigravity 内单向裁剪多宿主共享技能时，优先使用 Customizations 开关或 `~/.gemini/config/skills.json` 的 `exclude` 过滤。
- **刻意不在同步 `Stop` Hook 中自动联网 `git push`**：Antigravity 的命令型 Hook 同步阻塞主循环，网络波动会直接卡住每轮收尾，因此记忆与知识库同步继续走显式 `memory.py --backup` 与密钥扫描校验。

- [Desktop and CLI release notes / 版本记录](https://antigravity.google/docs/changelog)
- [CLI settings / CLI 设置](https://antigravity.google/docs/settings?tab=cli)
- [Status line / 状态栏脚本](https://antigravity.google/docs/cli/statusline)
- [Modular rules / 模块化规则](https://antigravity.google/docs/rules)
- [Custom subagents / 自定义子智能体](https://antigravity.google/docs/subagents)
- [Permission policies / 权限策略](https://antigravity.google/docs/permissions)
