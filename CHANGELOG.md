# Changelog

## v1.3.0 — 2027-01-01

- 升级保留原生标题、用量指标、旧布尔开关与自定义命令。CLI 1.6.5 起，自定义状态栏可显示当前模型剩余额度，缺少有效数据时省略。
- 安装和实时校验提示残留的退役规则，保留用户修改。未嵌入元指导、CLI 未指定启动模式时，校验器明确说明尚未确认的运行状态。
- 使用 Python 3.14 在 Windows、macOS 和 Linux 上验证。复核 Desktop 2.43.1、CLI 1.6.7 与 VS Code 扩展 1.14.0。
- 退役并移除过渡规则 `rules/workflow-routing.md`，并同步从 `AGENTS.md` 移除重复嵌入的元指导标记块（模板不绑定特定插件；宿主或插件提供共享指导时无需重复，独立嵌入仍支持校验）。
- 将 `scripts/verify.py` 的 `verify_guidance()` 升级为条件校验：含成对 `META_GUIDANCE_START`/`META_GUIDANCE_END` 时严格校验固定摘要，双标记同时省略时直接放行，孤立标记报错，`--guidance-source` 继续核验上游漂移。
- 修复 `scripts/install.py` 中 `colorScheme` 固定枚举误拒 `adaptive` 与自定义 `/theme` 名称的问题；补齐 CLI `1.5.23–1.6.4` 字段校验（`lightColorScheme`、`darkColorScheme`、`modelProvider`、`agentViewOnStart`、`sharedServer`、`usageIndicators`）与 `validate_hooks()` 对 `UserPromptSubmit` / `PreToolTrust` 事件的支持，并补充回归测试。
- 明确 `verify.py --live` 需在宿主普通终端且不在禁止访问 `config.json` 的受限插件会话内运行。

## v1.2.0 — 2026-12-04

- 补齐旧版全局记忆迁移、规则路径更新和技能入口修复。备份会拦截未核对的旧记忆，清理前检查源索引及其主题。CLI 状态栏在窄窗口优先保留审批提示。
- 适配 Antigravity Desktop 2.38.0、CLI 1.5.23 与 VS Code 扩展 1.14.0：将渐进式全局记忆同步目标由受 2.36+ 硬编码保护的 `~/.gemini/config/memory/` 迁至官方放行的 `~/.gemini/config/skills/global-memory/references/`（私仓含真实记忆时自动生成 `SKILL.md` 入口，公开模板不生成空壳 Skill）。
- 同步元指导至 `YIYUAN-CALIBRATION` 最新定稿（提交 `31cb607`，2026-12-01 `AI 协作与机器原生编译版`），更新 `AGENTS.md` 与 `config/meta-guidance.json`。
- 基础桌面模板新增 `contextUsageIndicatorEnabled: true`。CLI Auto 首装沿用宿主的跨工作区访问默认值，升级保留已有权限设置。`install.py` 补录 CLI 1.5.14+ 的 `showThinking` 布尔校验，状态栏和窗口标题增加待审批提示。
- 刷新 `rules/workflow-routing.md`（补充 `generative_ui`、`conversations`、`/btw` 与插件不手改 `config.json` 红线），并修复 `config/README.md` 重复段落与更新 2026-12-04 核对基线。
- 新增 `--profile auto` 配置档（`config/config.auto.example.json` 与 `config/cli-settings.auto.example.json`），支持智能沙箱、`agentMode: "auto"`、`editor: "code --wait"` 与 `.env` 拒绝规则，并在基础 CLI 模板补充 `clearScrollbackOnResize: false` 与 `historySize: 5000`。
- 新增过渡期按需规则 `rules/workflow-routing.md`（免手敲 `/` 自动编排并声明退役条件），并更新 `verify.py` 强制禁止私有桥接规则流入公开模板。
- 扩展 `install.py`、`verify.py` 与回归测试覆盖 `historySize`、`editor`、`permissions` 校验及 Desktop/CLI `Auto` 模式对照，同时在 `config/README.md` 补充扩展上下文预算原则。
- 新增模块化按需规则 `rules/`（`verification-and-hygiene.md`、`windows-shell-safety.md`、`git-collaboration-hygiene.md`）与全局自定义子智能体 `agents/`（`fast-scout.md`、`strict-reviewer.md`、`test-verifier.md`）。
- 新增零依赖跨平台 CLI 脚本 `cli/statusline.js` 与 `cli/title.js`，并在基础 CLI 模板中补充 `pickerGrouping: "grouped"`、`statusLine` 与 `title` 默认入口（用户已有配置仍优先）。
- 扩展 `scripts/install.py` 与 `scripts/verify.py` 对 `rules/`、`agents/`、`cli/` 及更多官方 CLI 字段（`statusLine`、`title`、`pickerGrouping`、`colorScheme`、`altScreenMode` 等）的安装校验与回归测试覆盖。
- 根据 Desktop 2.33.0 和 CLI 1.5.12 核对日常配置，记录活动分组、自动启动模式及宿主差异。
- 本机校验增加两端可比全局偏好的只读对照，并在安装前校验 CLI 的消息排队选项。
- 基础模板沿用 CLI 自带的显示详细度，避免重装时补回宿主已省略的默认值。

## v1.1.0 — 2026-11-14

### 调整

- 首次安装沿用宿主权限默认值，不再批量启用插件、信任整个用户目录或写入远程控制及宿主迁移状态。
- 新增显式 `--profile turbo`，仅为缺失设置补充宽权限；已有权限、插件和信任选择仍优先。
- CLI 默认显示详细度改为 `medium`，加入官方 JSON schema；已有 `high` 保留。
- 省略宿主本会省略的默认额度标记，避免运行 CLI 后重装时反复补写并生成备份。
- CLI 已知字段的类型和选项在写入前统一校验，非法配置零写入；未知字段保留。
- `verify.py --live` 提示本机宽权限、目录信任与远程控制配置，不修改用户选择；旧 CLI 的提示改为更新当前入口，避免新增重复 PATH。
- 增加中英文配置取舍说明与隔离回归验证。
- 元指导更新为 YIYUAN-CALIBRATION 的 AI 中文原文，记录来源提交与摘要，并支持显式核验上游原文。
- 全局规则安装至 App、CLI 与 IDE 扩展共有的 `~/.gemini/AGENTS.md`；显式替换时备份并迁移旧入口，避免重复注入。

## v1.0.0 — 2026-10-31

### 修复

- 安装器保留已有权限、插件选择、自定义 hooks、MCP、CLI 偏好和信任目录。
- 统一预检 JSON 和字段类型，拒绝将损坏配置当作空对象覆盖；JSON 先备份再原子替换。
- 已有规则和记忆默认保留；通过 `--replace-rules` 或同步脚本 `--restore` 显式恢复。
- Git 护栏识别全局选项、可执行文件路径和复合 restore 命令，修复 `branch -d` 误拦截；检查重定向前后的危险参数，正确区分 clean 排除模式与 dry-run。
- 安装时渲染绝对护栏路径；异常输入要求确认，诊断不回显完整命令或凭证片段。
- 记忆和知识同步默认保留目标额外文件；删除需显式 `--prune`，空知识源保留全部目标。
- 知识备份增加凭证扫描，同步拒绝逃逸根目录的链接。
- 运行时清理保留备份、scratch、会话和媒体，仅清理七天前的崩溃日志。

### 验证

- 增加隔离临时用户目录的安装、同步、清理和 Git 命令回归测试。
- CI 在 Windows、macOS 和 Linux 上运行完整性校验与回归测试。
- `verify.py --live` 检查本地配置、安装后的护栏行为及旧版 CLI 的 PATH 遮蔽。

### 使用边界

首次安装保留现有模板的 Turbo 默认值；新机器应先查看 JSON 模板。
Git 护栏属于命令检查，不覆盖任意脚本、别名或 shell 编码。
已有客户端需重开以加载更新后的 hooks。
