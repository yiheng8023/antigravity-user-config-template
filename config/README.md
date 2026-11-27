# Configuration choices / 配置取舍

Configuration reference checked on 2026-11-19 with local Desktop 2.33.0 and
CLI 1.5.12. Compatibility depends on the installed client and account.

于 2026-11-19 对照官方文档检查本机 Desktop 2.33.0 和 CLI 1.5.12。
具体功能取决于已安装客户端和账号。

| Choice / 选项 | Default install / 默认安装 | `--profile auto` (Recommended / 推荐) | `--profile turbo` |
| --- | --- | --- | --- |
| Permissions / 权限 | Leave unset; use host defaults / 不写入，沿用宿主默认值 | `AGENT_PERMISSION_PRESET_AUTO` + sandbox (`enableTerminalSandbox: true`) + `.env` `permissions.deny` | Fill missing unrestricted settings / 为缺失设置补充宽权限 |
| CLI edits / CLI 文件编辑 | Host default / 宿主默认 | `agentMode: "auto"` + `editor: "code --wait"` | `accept-edits` |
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
its services. Keep account configuration and MCP credentials local.

插件通过官方 Marketplace 或 `agy plugin` 按需安装。`enabled` 标记不等于已安装、
已配置变量或已获得服务授权。账号配置与 MCP 凭证保留在本机。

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
checks validate files and exercise the installed hook directly; they do not prove
that a running client has reloaded, that a sandbox is available, or that MCP and
Remote Control services work. Choose trust per project instead of pre-trusting a
whole home directory. Keep private rules and historical memory out of the public
template, and recheck version claims against the actual installed host.

`verify.py --live` 只提示配置取舍，不自动改动。它校验文件并直接测试已安装护栏，
不证明运行中的客户端已重载、沙箱可用，或 MCP、Remote Control 服务正常。
目录信任按具体项目选择，避免预先信任整个用户目录。私人规则、历史记忆不进入
公开模板；历史版本记录应以实际安装状态重新核对。

Sources / 依据：

- [Agent settings](https://antigravity.google/docs/agent-settings)
- [CLI configuration reference](https://antigravity.google/docs/cli/reference#configuration-keys-settingsjson)
- [CLI JSON schema](https://antigravity.google/schemas/v1/settings.json)
- [Plugins](https://antigravity.google/docs/plugins)
- [Hooks](https://antigravity.google/docs/hooks)

## Meta-guidance source / 元指导来源

The bounded block in `AGENTS.md` uses the **AI prompt edition** from
`YIYUAN-CALIBRATION/common/meta-guidance/ai-prompt.zh-CN.md`.
`config/meta-guidance.json` pins the source revision and the SHA-256 of the text
normalized to LF, with outer whitespace removed and one final newline.
The regular verifier checks the embedded block against that digest; to check the
current local source as well, run:

```sh
python -B scripts/verify.py --guidance-source ../YIYUAN-CALIBRATION
```

`AGENTS.md` 的标记块使用 **AI 提示词版**中文原文。来源提交和规范化文本摘要记录
在 `config/meta-guidance.json`。普通校验只证明嵌入文本与固定来源一致；显式提供
原文仓目录才会检查当前上游是否变化。更新时一起审查原文、标记块和来源记录，
个人规则放在标记块之外。通用版不用于这个标记块。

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

## Desktop and CLI preferences / 桌面与终端体验

CLI `verbosity: medium` groups activity into summaries, similar to the Desktop
activity view. It controls presentation. Model selection and reasoning effort
depend on the active client and account catalog.

CLI 的 `verbosity: medium` 会像 Desktop 的活动视图一样分组显示，命令和回应仍可见。
模型选择与推理强度以当前客户端及账号提供的选项为准。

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
的本地配置视图中读回实际设置。

## Modular rules, custom subagents & CLI scripts / 模块化规则、子智能体与 CLI 脚本

- **Modular rules (`rules/*.md`)**: Uses YAML `trigger: model_decision` for progressive loading instead of inflating always-on `AGENTS.md` context. Includes `workflow-routing.md` for slash-command-free orchestration, with an explicit retirement notice once a host-level capability coordinator takes over.
- **Custom subagents (`agents/*.md`)**: Defines focused `fast-scout`, `strict-reviewer`, and `test-verifier` roles following official frontmatter defaults without brittle tool-name allowlists.
- **CLI status line & title (`cli/statusline.js`, `cli/title.js`)**: Zero-dependency Node.js scripts enabled in `cli-settings.example.json` alongside `"pickerGrouping": "grouped"`, `"historySize": 5000`, and `"clearScrollbackOnResize": false`. Existing user settings always take precedence during merge.
- **Context-budget hygiene for extensions**: Keep only complementary, actively used plugins and lazy-loaded MCP servers enabled permanently; avoid installing duplicate marketplace plugins for services already configured as MCP servers or redundant browser drivers alongside built-in browser tools.

- **模块化规则 (`rules/*.md`)**：通过 YAML `trigger: model_decision` 实现按需渐进加载，避免将细则全部塞进常驻 `AGENTS.md` 占用上下文预算。其中 `workflow-routing.md` 提供免手敲 `/` 自动调度，并声明了在宿主动态编排插件接管后的明确退役条件。
- **全局自定义子智能体 (`agents/*.md`)**：预置只读侦察、独立审查与回归验收三类专精角色，遵循官方 frontmatter 规范。
- **CLI 状态栏与动态标题 (`cli/statusline.js`, `cli/title.js`)**：零依赖跨平台 Node.js 脚本，在 `cli-settings.example.json` 中配合 `"pickerGrouping": "grouped"`、`"historySize": 5000` 与 `"clearScrollbackOnResize": false`；合并时用户本机已有配置始终优先。
- **扩展生态与上下文预算原则**：常驻仅保留职责互补、低开销的插件与懒加载 MCP 服务，避免在已有 MCP（如文档/浏览器服务）的同时重复安装同功能市场插件，从而控制每轮上下文开销。
- **No synchronous `Stop` git-push Hook**: Antigravity executes `command` Hooks synchronously on the agent loop (30s timeout). Running network `git push` inside `Stop` would stall or fail turns offline, so memory/knowledge backups remain explicit via `scripts/memory.py --backup` and `scripts/knowledge.py --backup`.

- **模块化规则 (`rules/*.md`)**：通过 YAML `trigger: model_decision` 实现按需渐进加载，避免将细则全部塞进常驻 `AGENTS.md` 占用上下文预算。
- **全局自定义子智能体 (`agents/*.md`)**：预置只读侦察、独立审查与回归验收三类专精角色，遵循官方 frontmatter 规范。
- **CLI 状态栏与动态标题 (`cli/statusline.js`, `cli/title.js`)**：零依赖跨平台 Node.js 脚本，配合 `"pickerGrouping": "grouped"` 提升多工作区终端体验；合并时用户本机已有配置始终优先。
- **刻意不在同步 `Stop` Hook 中自动联网 `git push`**：Antigravity 的命令型 Hook 同步阻塞主循环，网络波动会直接卡住每轮收尾，因此记忆与知识库同步继续走显式 `memory.py --backup` 与密钥扫描校验。

- [Desktop and CLI release notes / 版本记录](https://antigravity.google/docs/changelog)
- [CLI settings / CLI 设置](https://antigravity.google/docs/settings?tab=cli)
- [Status line / 状态栏脚本](https://antigravity.google/docs/cli/statusline)
- [Modular rules / 模块化规则](https://antigravity.google/docs/rules)
- [Custom subagents / 自定义子智能体](https://antigravity.google/docs/subagents)
- [Permission policies / 权限策略](https://antigravity.google/docs/permissions)
