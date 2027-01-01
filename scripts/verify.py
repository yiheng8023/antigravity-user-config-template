#!/usr/bin/env python3
"""Verify repo structure, JSON validity, memory completeness, and scan committed text for accidental secrets."""
from __future__ import annotations

import json
import os
import argparse
import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

from safety import SECRET_PATTERNS, is_template_repo as template_repository

from install import RETIRED_RULES, read_object, report_retired_rules, validate_sections, validate_hooks, validate_cli_settings
from memory import linked_topics, live_memory_notes

REPO = Path(__file__).resolve().parent.parent


def is_template_repo() -> bool:
    return template_repository(REPO)


EXPECTED_BASE = [
    "AGENTS.md",
    "rules/verification-and-hygiene.md",
    "rules/windows-shell-safety.md",
    "rules/git-collaboration-hygiene.md",
    "agents/fast-scout.md",
    "agents/strict-reviewer.md",
    "agents/test-verifier.md",
    "cli/statusline.js",
    "cli/title.js",
    "cli/README.md",
    "hooks.json",
    "hooks/git-guard.js",
    "hooks/README.md",
    "knowledge/README.md",
    "config/config.example.json",
    "config/mcp_config.example.json",
    "config/cli-settings.example.json",
    "config/config.auto.example.json",
    "config/cli-settings.auto.example.json",
    "config/config.turbo.example.json",
    "config/cli-settings.turbo.example.json",
    "config/README.md",
    "config/meta-guidance.json",
    ".gitignore",
    ".gitattributes",
    ".editorconfig",
    ".github/workflows/validate.yml",
    "README.md",
    "README.zh-CN.md",
    "scripts/install.py",
    "scripts/safety.py",
    "tests/test_regressions.py",
    "scripts/verify.py",
    "scripts/memory.py",
    "scripts/knowledge.py",
    "scripts/clean.py",
]

EXPECTED_TEMPLATE = [
    "LICENSE",
    "NOTICE",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "memory/README.md",
    "docs/public-private-boundary.md",
    "docs/private-repo-setup.md",
    "docs/relationship-map.md",
]

FORBIDDEN_TEMPLATE_PARTS = {
    "projects",
    "conversations",
    "brain",
    "crashes",
    "cache",
    "backups",
}

FORBIDDEN_TEMPLATE_SUFFIXES = {
    ".db",
    ".sqlite",
    ".pem",
    ".key",
    ".p12",
    ".pfx",
    ".log",
    ".pb",
    ".pbtxt",
}

JSON_FILES = [
    "hooks.json",
    "config/config.example.json",
    "config/mcp_config.example.json",
    "config/cli-settings.example.json",
    "config/config.auto.example.json",
    "config/cli-settings.auto.example.json",
    "config/config.turbo.example.json",
    "config/cli-settings.turbo.example.json",
]

JSON_SECTIONS = {
    "config/config.example.json": {"plugins": dict, "userSettings": dict},
    "config/mcp_config.example.json": {"mcpServers": dict},
    "config/cli-settings.example.json": {"trustedWorkspaces": list},
    "config/config.auto.example.json": {"plugins": dict, "userSettings": dict},
    "config/cli-settings.auto.example.json": {"trustedWorkspaces": list},
    "config/config.turbo.example.json": {"plugins": dict, "userSettings": dict},
    "config/cli-settings.turbo.example.json": {"trustedWorkspaces": list},
}


SKIP_SUFFIX = {".png", ".jpg", ".jpeg", ".ico", ".pdf", ".db", ".sqlite", ".pb"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--guidance-source", type=Path, help="只读核验 YIYUAN-CALIBRATION 中的 AI 中文原文")
    args = parser.parse_args()
    errs: list[str] = []
    template_mode = is_template_repo()
    errs.extend(verify_guidance(REPO, args.guidance_source))

    for rel in EXPECTED_BASE:
        if not (REPO / rel).exists():
            errs.append(f"missing: {rel}")

    if template_mode:
        for rel in EXPECTED_TEMPLATE:
            if not (REPO / rel).exists():
                errs.append(f"missing template file: {rel}")

        # Required README phrasing checks
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        zh = (REPO / "README.zh-CN.md").read_text(encoding="utf-8")
        for phrase in [
            "Public-safe template",
            "private antigravity-user-config",
            "python -B scripts/verify.py",
            "Independent Template Context",
        ]:
            if phrase not in readme:
                errs.append(f"Template README.md missing phrase: {phrase}")
        for phrase in [
            "公开安全模板",
            "private antigravity-user-config",
            "python -B scripts/verify.py",
            "独立模板定位",
        ]:
            if phrase not in zh:
                errs.append(f"Template README.zh-CN.md missing phrase: {phrase}")

        # Ensure no personal memory files leaked into template
        mem_dir = REPO / "memory"
        if mem_dir.exists():
            for f in mem_dir.rglob("*"):
                if f.is_file() and f != mem_dir / "README.md":
                    errs.append(f"Template repository must NOT contain personal memory file: {f.name}")

        # Ensure no personal knowledge items leaked into template
        k_dir = REPO / "knowledge"
        if k_dir.exists():
            for p in k_dir.iterdir():
                if p.is_dir() or (p.is_file() and p.name != "README.md"):
                    errs.append(f"Template repository must NOT contain personal knowledge item: {p.name}")

        # Ensure no forbidden runtime paths or sensitive file types exist in template
        for path in REPO.rglob("*"):
            if ".git" in path.parts or "__pycache__" in path.parts or path.is_dir():
                continue
            rel = path.relative_to(REPO)
            if any(part in FORBIDDEN_TEMPLATE_PARTS for part in rel.parts):
                errs.append(f"Template contains forbidden runtime path: {rel.as_posix()}")
            if path.suffix.lower() in FORBIDDEN_TEMPLATE_SUFFIXES:
                errs.append(f"Template contains forbidden file type: {rel.as_posix()}")

        # Ensure no personal identity or paths in ANY file in template (excluding verify.py where checked)
        for path in REPO.rglob("*"):
            if ".git" in path.parts or "__pycache__" in path.parts or path.is_dir():
                continue
            rel = path.relative_to(REPO)
            if rel.as_posix() == "scripts/verify.py":
                continue
            try:
                content = path.read_text(encoding="utf-8", errors="ignore")
                if "宋华" in content:
                    errs.append(f"Template file {rel.as_posix()} contains personal identity [宋华]")
                if "15521" in content:
                    errs.append(f"Template file {rel.as_posix()} contains private user path [15521]")
                if rel.as_posix() == "AGENTS.md" and "yiheng8023" in content:
                    errs.append(f"Template AGENTS.md contains personal handle [yiheng8023]")
            except Exception:
                pass
    else:
        # Private repo checks
        if not (REPO / "memory" / "MEMORY.md").exists():
            errs.append("missing: memory/MEMORY.md")
        else:
            # Cross-check that every memory/*.md is registered in MEMORY.md
            memory_md_text = (REPO / "memory" / "MEMORY.md").read_text(encoding="utf-8")
            for f in (REPO / "memory").glob("*.md"):
                if f.name in ("MEMORY.md", "README.md"):
                    continue
                if f.name not in memory_md_text:
                    errs.append(f"memory file {f.name} is not indexed in memory/MEMORY.md")
            # Cross-check that every link in MEMORY.md resolves to an existing file (robust against anchors & path prefixes)
            for linked in sorted(linked_topics(memory_md_text)):
                if not (REPO / "memory" / linked).exists():
                    errs.append(f"memory/MEMORY.md references non-existent stale file: {linked}")
            # Cross-check that every memory link in AGENTS.md resolves to an existing file
            agents_text = (REPO / "AGENTS.md").read_text(encoding="utf-8")
            mem_index_match = re.search(r"<!-- GLOBAL_MEMORY_START -->(.*?)<!-- GLOBAL_MEMORY_END -->", agents_text, re.DOTALL)
            if mem_index_match:
                mem_index_text = mem_index_match.group(1)
                for linked in re.findall(r"\]\((?:[^)\s#]*/)?([A-Za-z0-9._\-]+\.md)(?:#[^)\s]*)?\)", mem_index_text):
                    if not (REPO / "memory" / linked).exists():
                        errs.append(f"AGENTS.md Global Memory Index references non-existent stale file: {linked}")
            for linked in re.findall(r"\.gemini/config/(?:skills/global-memory/references|memory)/([A-Za-z0-9._\-]+\.md)", agents_text):
                if not (REPO / "memory" / linked).exists():
                    errs.append(f"AGENTS.md references non-existent stale memory file: {linked}")

    # Zero-leftover temporary artifact check across the repository
    temp_suffixes = {".tmp", ".temp", ".bak", ".swp", ".swo", ".pyc", ".pyo", ".orig", ".rej"}
    for path in REPO.rglob("*"):
        if ".git" in path.parts or "__pycache__" in path.parts or path.is_dir():
            continue
        if (
            path.name in (".DS_Store", "Thumbs.db")
            or path.suffix.lower() in temp_suffixes
            or ".bak-" in path.name
            or path.name.endswith("~")
            or (path.name.startswith("#") and path.name.endswith("#"))
        ):
            errs.append(f"leftover temporary artifact found: {path.relative_to(REPO).as_posix()} (run scripts/clean.py)")

    # JSON syntax validation
    for jrel in JSON_FILES:
        jpath = REPO / jrel
        if jpath.exists():
            try:
                data, _ = read_object(jpath)
                if jrel == "hooks.json":
                    validate_hooks(data)
                else:
                    validate_sections(data, jrel, JSON_SECTIONS[jrel])
                    if jrel.startswith("config/cli-settings."):
                        validate_cli_settings(data, jrel)
            except Exception as exc:
                errs.append(f"invalid JSON in {jrel}: {exc}")

    # Knowledge items metadata validation
    for meta in (REPO / "knowledge").glob("*/metadata.json"):
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
            if not isinstance(data.get("title"), str) or not isinstance(data.get("summary"), str):
                errs.append(f"missing title/summary in {meta.relative_to(REPO)}")
        except Exception as exc:
            errs.append(f"invalid JSON in {meta.relative_to(REPO)}: {exc}")

    # Check git-guard.js syntax via node --check
    guard_js = REPO / "hooks" / "git-guard.js"
    if guard_js.exists():
        try:
            res = subprocess.run(["node", "--check", str(guard_js)], capture_output=True, text=True)
            if res.returncode != 0:
                errs.append(f"JavaScript syntax error in hooks/git-guard.js: {res.stderr.strip()}")
        except FileNotFoundError:
            errs.append("Node.js is required to validate hooks/git-guard.js")

    if (REPO / "rules").is_dir():
        errs.extend(validate_rules_dir(REPO / "rules", "rules"))
        for name in RETIRED_RULES:
            if (REPO / "rules" / name).exists():
                errs.append(f"Retired rule must not be bundled: rules/{name}")
    if (REPO / "agents").is_dir():
        errs.extend(validate_agents_dir(REPO / "agents", "agents"))
    errs.extend(validate_cli_scripts(REPO))

    # Secret scanning
    for f in REPO.rglob("*"):
        if f.is_dir() or ".git" in f.parts or "__pycache__" in f.parts or f.suffix.lower() in SKIP_SUFFIX:
            continue
        try:
            text = f.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for pat, label in SECRET_PATTERNS:
            m = pat.search(text)
            if m:
                errs.append(f"possible secret [{label}] in {f.relative_to(REPO)}")

    if args.live:
        errs.extend(verify_live())

    if errs:
        print("Validation FAILED:")
        for e in errs:
            print("  - " + e)
        sys.exit(1)
    print(f"Validation passed ({'template' if template_mode else 'private'} mode).")


def parse_frontmatter(text: str) -> dict[str, str] | None:
    """解析 Markdown 文件开头的 YAML frontmatter 顶层键值。"""
    normalized = text.lstrip("\ufeff").replace("\r\n", "\n")
    if not normalized.startswith("---\n"):
        return None
    end = normalized.find("\n---\n", 4)
    if end < 0:
        if normalized.rstrip().endswith("\n---"):
            end = normalized.rstrip().rfind("\n---")
        else:
            return None
    fields: dict[str, str] = {}
    for line in normalized[4:end].splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or ":" not in stripped:
            continue
        key, value = stripped.split(":", 1)
        val = value.strip()
        if len(val) >= 2 and ((val[0] == '"' and val[-1] == '"') or (val[0] == "'" and val[-1] == "'")):
            val = val[1:-1]
        fields[key.strip()] = val
    return fields


def validate_rules_dir(rules_dir: Path, label: str = "rules") -> list[str]:
    errs = []
    valid_triggers = {"always_on", "model_decision", "glob", "manual"}
    for path in sorted(rules_dir.glob("*.md")):
        if path.name == "README.md":
            continue
        raw = path.read_bytes()
        if len(raw) > 24000:
            errs.append(f"{label}/{path.name}: exceeds 24,000 byte per-file limit")
        fm = parse_frontmatter(raw.decode("utf-8", errors="replace"))
        if not fm:
            errs.append(f"{label}/{path.name}: missing YAML frontmatter")
            continue
        trigger = fm.get("trigger", "")
        if trigger not in valid_triggers:
            errs.append(f"{label}/{path.name}: invalid trigger '{trigger}'")
            continue
        if trigger == "model_decision" and not fm.get("description"):
            errs.append(f"{label}/{path.name}: model_decision trigger requires non-empty description")
        if trigger == "glob" and not (fm.get("globs") or fm.get("glob")):
            errs.append(f"{label}/{path.name}: glob trigger requires globs/glob pattern")
    return errs


def validate_agents_dir(agents_dir: Path, label: str = "agents") -> list[str]:
    errs = []
    for entry in sorted(agents_dir.iterdir()):
        if entry.is_file() and entry.suffix == ".md" and entry.name != "README.md":
            target = entry
            name = entry.name
        elif entry.is_dir() and (entry / "agent.md").is_file():
            target = entry / "agent.md"
            name = f"{entry.name}/agent.md"
        else:
            continue
        fm = parse_frontmatter(target.read_text(encoding="utf-8", errors="replace"))
        if not fm or not fm.get("name") or not fm.get("description"):
            errs.append(f"{label}/{name}: requires YAML frontmatter with non-empty name and description")
    return errs


def validate_cli_scripts(repo: Path) -> list[str]:
    errs = []
    sample = json.dumps({
        "agent_state": "working",
        "model": {"display_name": "Gemini 4 Neon", "effort": "high"},
        "context_window": {"used_percentage": 42.5},
        "exceeds_200k_tokens": False,
        "workspace": {"current_dir": "/tmp/测试项目"},
        "vcs": {"type": "git"},
        "cycle_mode": "auto",
        "subagents": [{"name": "fast-scout", "status": "running"}],
        "task_count": 1,
        "terminal_width": 120,
    }, ensure_ascii=False)
    pending_sample = json.dumps({
        "agent_state": "tool_use",
        "tool_confirmation_pending": True,
        "model": {"display_name": "Gemini 4 Neon", "effort": "high"},
        "workspace": {"current_dir": "/tmp/测试项目"},
        "terminal_width": 120,
    }, ensure_ascii=False)
    for rel in ("cli/statusline.js", "cli/title.js"):
        script = repo / rel
        if not script.exists():
            continue
        try:
            chk = subprocess.run(["node", "--check", str(script)], capture_output=True, text=True)
            if chk.returncode != 0:
                errs.append(f"JavaScript syntax error in {rel}: {chk.stderr.strip()}")
                continue
            for case_name, payload in (("sample", sample), ("pending", pending_sample), ("empty", ""), ("invalid", "{broken")):
                res = subprocess.run(["node", str(script)], input=payload, capture_output=True, text=True, encoding="utf-8", timeout=5)
                if res.returncode != 0 or not res.stdout.strip():
                    errs.append(f"{rel} ({case_name}) must exit 0 with non-empty output")
                if rel == "cli/title.js" and case_name in ("sample", "pending"):
                    out = res.stdout.rstrip("\r\n")
                    if "\x1b" in out or "\n" in out or len(out) > 80:
                        errs.append(f"{rel} output must be single-line plain text <= 80 chars without ANSI escapes")
                    if case_name == "pending" and "[APPROVE]" not in out:
                        errs.append(f"{rel} must surface [APPROVE] when tool_confirmation_pending is true")
                if rel == "cli/statusline.js" and case_name == "pending" and "APPROVE" not in res.stdout:
                    errs.append(f"{rel} must surface APPROVE badge when tool_confirmation_pending is true")
        except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
            errs.append(f"Failed validating {rel}: {exc}")
    return errs


def verify_guidance(repo: Path, source_root: Path | None = None, rules_path: Path | None = None) -> list[str]:
    """核验固定来源与嵌入原文；只有显式提供源目录时才检查上游是否漂移。"""
    try:
        manifest, _ = read_object(repo / "config/meta-guidance.json")
        expected = {"sourceRepository": "YIYUAN-CALIBRATION", "sourcePath": "common/meta-guidance/ai-prompt.zh-CN.md", "edition": "ai-prompt", "language": "zh-CN"}
        if any(manifest.get(key) != value for key, value in expected.items()):
            raise ValueError("expected the AI prompt edition and its canonical Chinese source")
        if not isinstance(manifest.get("sourceRevision"), str) or not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", manifest["sourceRevision"]):
            raise ValueError("invalid source revision")
        digest = manifest.get("sha256Lf")
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("invalid source digest")
        rules = (rules_path if rules_path is not None else repo / "AGENTS.md").read_text(encoding="utf-8-sig")
        has_start = "<!-- META_GUIDANCE_START -->" in rules
        has_end = "<!-- META_GUIDANCE_END -->" in rules
        def text_digest(text: str) -> str:
            normalized = text.replace("\r\n", "\n").strip() + "\n"
            return hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        if has_start or has_end:
            blocks = re.findall(r"<!-- META_GUIDANCE_START -->(.*?)<!-- META_GUIDANCE_END -->", rules, re.DOTALL)
            if len(blocks) != 1 or rules.count("<!-- META_GUIDANCE_START -->") != 1 or rules.count("<!-- META_GUIDANCE_END -->") != 1:
                raise ValueError("expected exactly one bounded meta-guidance block")
            if text_digest(blocks[0]) != digest:
                raise ValueError("embedded AI guidance differs from the pinned source")
        if source_root is not None:
            source = source_root / expected["sourcePath"]
            if text_digest(source.read_text(encoding="utf-8-sig")) != digest:
                raise ValueError("upstream AI guidance changed; review and update the pinned text and provenance together")
    except (ValueError, OSError, UnicodeError) as exc:
        return [f"Meta-guidance: {exc}"]
    return []


def configuration_notes(config: dict, cli: dict, home: Path) -> list[str]:
    """仅提示配置取舍，不修改用户选择，也不输出本机路径或权限规则内容。"""
    notes = []
    settings = config.get("userSettings", {})
    if settings.get("permissionPreset") == "AGENT_PERMISSION_PRESET_AUTO" and "agentMode" not in cli:
        notes.append("CLI agentMode is unset. Auto depends on host support. Verify the active session separately.")
    status = cli.get("statusLine")
    if (isinstance(status, dict) and status.get("command") and status.get("enabled", True)
            and not status.get("stack_with_default") and {"quota", "reset"}.intersection(cli.get("usageIndicators", []))):
        notes.append("Custom statusLine hides built-in quota/reset indicators. Set statusLine.stack_with_default to true to show both.")
    if settings.get("permissionPreset") == "AGENT_PERMISSION_PRESET_TURBO" or cli.get("toolPermission") == "always-proceed":
        notes.append("Turbo / always-proceed is configured; the Git guard does not isolate other commands.")
    if settings.get("allowAgentAccessNonWorkspaceFiles") is True or cli.get("allowNonWorkspaceAccess") is True:
        notes.append("Non-workspace file access is enabled.")
    # 仅做词法归一化，避免审计信任目录时访问不可用的网络盘或联接。
    def trust_key(path: str | Path) -> str:
        return os.path.normcase(os.path.abspath(os.path.expanduser(str(path))))
    broad_roots = {trust_key(home), trust_key(home.anchor)}
    if any(trust_key(w) in broad_roots for w in cli.get("trustedWorkspaces", [])):
        notes.append("The user home or filesystem root is trusted; narrower project trust is available.")
    if settings.get("remoteControlEnabled") is True:
        notes.append("Remote Control is enabled in settings; connection / daemon state was not checked.")
    if any(k in settings for k in ("permissionGrantsV2Migrated", "sandboxEnabledAtV2Migration")):
        notes.append("Host migration state exists locally; keep it out of portable templates.")
    return notes


def desktop_cli_comparison(settings: dict, cli: dict) -> tuple[list[str], list[str]]:
    """比较可映射的全局偏好。项目覆盖、会话执行模式和账户策略另外生效。"""
    pairs = []
    for desktop_key, cli_key in (
        ("enableNotificationsForSpecialEvents", "notifications"),
        ("useAiCredits", "useG1Credits"),
    ):
        value = settings.get(desktop_key)
        if isinstance(value, bool):
            pairs.append((cli_key, value, cli.get(cli_key, False)))

    preset = settings.get("permissionPreset")
    if preset in (
        "AGENT_PERMISSION_PRESET_TURBO", "AGENT_PERMISSION_PRESET_DEFAULT",
        "AGENT_PERMISSION_PRESET_AUTO", "AGENT_PERMISSION_PRESET_REQUEST_REVIEW",
    ):
        if preset == "AGENT_PERMISSION_PRESET_AUTO":
            incompatible = cli.get("toolPermission") in ("always-proceed", "strict")
            if "agentMode" in cli or incompatible:
                pairs.append(("agentMode (Auto)", True, cli.get("agentMode") == "auto" and not incompatible))
        else:
            pairs.append(("toolPermission (Turbo)", preset == "AGENT_PERMISSION_PRESET_TURBO",
                          cli.get("toolPermission") == "always-proceed"))

    workspace_policy = settings.get("nonWorkspaceFileAccessPolicy")
    access = settings.get("allowAgentAccessNonWorkspaceFiles")
    # 只比较明确的允许或禁止。Ask 和相互冲突的旧字段没有可靠的布尔映射。
    if workspace_policy in ("AGENT_SETTING_POLICY_ALLOW", "AGENT_SETTING_POLICY_DENY"):
        allowed = workspace_policy == "AGENT_SETTING_POLICY_ALLOW"
        if "allowAgentAccessNonWorkspaceFiles" not in settings or access is allowed:
            pairs.append(("allowNonWorkspaceAccess", allowed, cli.get("allowNonWorkspaceAccess", False)))

    review_mode = settings.get("artifactReviewMode")
    if review_mode in ("ARTIFACT_REVIEW_MODE_ALWAYS", "ARTIFACT_REVIEW_MODE_TURBO"):
        # CLI 的 agent-decides 当前也等待审阅。两端显式 /plan 行为仍由各自宿主决定。
        pairs.append(("artifactReviewPolicy", review_mode == "ARTIFACT_REVIEW_MODE_TURBO",
                      cli.get("artifactReviewPolicy") == "always-proceed"))

    if settings.get("queuedMessageDeliveryStrategy") == "MESSAGE_DELIVERY_STRATEGY_WHEN_IDLE":
        pairs.append(("queuedMessages", "queue", cli.get("queuedMessages", "queue")))

    matched = [name for name, desktop, terminal in pairs if desktop == terminal]
    different = [name for name, desktop, terminal in pairs if desktop != terminal]
    return matched, different


def verify_live() -> list[str]:
    """仅读取必要状态；MCP 内容、会话与认证信息不会进入输出。"""
    errs = []
    live = {}
    root = Path.home() / ".gemini"
    guidance_errors = verify_guidance(REPO, rules_path=root / "AGENTS.md")
    errs.extend(guidance_errors)
    if not guidance_errors:
        live_rules_text = (root / "AGENTS.md").read_text(encoding="utf-8-sig")
        if "<!-- META_GUIDANCE_START -->" in live_rules_text:
            print("Live meta-guidance matches the pinned AI source. Check for duplication if a plugin also provides guidance.")
        else:
            print("No embedded meta-guidance in live AGENTS.md. Host or plugin delivery has not been verified.")
    for rel, sections in [
        ("config/config.json", {"plugins": dict, "userSettings": dict}),
        ("config/mcp_config.json", {"mcpServers": dict}),
        ("antigravity-cli/settings.json", {"trustedWorkspaces": list}),
    ]:
        target = root / rel
        try:
            if not target.exists():
                raise ValueError(f"Missing live file: {rel}")
            data, _ = read_object(target)
            validate_sections(data, rel, sections)
            if rel == "antigravity-cli/settings.json":
                validate_cli_settings(data, "CLI settings.json", existing=True)
            live[rel] = data
            print(f"Live JSON valid: {rel}")
        except (ValueError, OSError) as exc:
            errs.append(str(exc))
    if "config/config.json" in live and "antigravity-cli/settings.json" in live:
        desktop = live["config/config.json"]
        cli = live["antigravity-cli/settings.json"]
        for note in configuration_notes(desktop, cli, Path.home()):
            print("Configuration note: " + note)
        matched, different = desktop_cli_comparison(desktop.get("userSettings", {}), cli)
        if matched:
            print("Desktop/CLI matching global preferences: " + ", ".join(matched))
        if different:
            print("Desktop/CLI differing global preferences: " + ", ".join(different))
        for key, filename in (("statusLine", "statusline.js"), ("title", "title.js")):
            block = cli.get(key)
            if isinstance(block, dict) and block.get("enabled", True) is not False:
                cmd = block.get("command", "")
                if filename in cmd and not (root / "antigravity-cli" / filename).is_file():
                    errs.append(f"Live {key} references missing script: antigravity-cli/{filename}")
    if (root / "config/rules").is_dir():
        report_retired_rules(root / "config/rules")
        errs.extend(validate_rules_dir(root / "config/rules", "live rules"))
    if (root / "config/agents").is_dir():
        errs.extend(validate_agents_dir(root / "config/agents", "live agents"))
    try:
        for note in live_memory_notes(root / "config/skills/global-memory/references", root / "config/memory"):
            print("Configuration note: " + note)
    except (ValueError, OSError) as exc:
        errs.append(f"Live memory: {exc}")
    try:
        hooks, _ = read_object(root / "config/hooks.json")
        validate_hooks(hooks)
        guard = hooks.get("git-guard", {})
        if not guard:
            raise ValueError("Live git-guard is missing")
        if guard.get("enabled") is False:
            print("Live git-guard: disabled by user; preserved")
        else:
            expected = f'node "{(root / "config/hooks/git-guard.js").as_posix()}"'
            handlers = [h for group in guard.get("PreToolUse", []) for h in group.get("hooks", []) if group.get("matcher") == "run_command"]
            if not any(h.get("command") == expected for h in handlers):
                raise ValueError("Live git-guard does not use the installed absolute path")
            for command, decision in [("git status --short", "allow"), ("git -C repo reset --hard", "force_ask")]:
                result = subprocess.run(["node", str(root / "config/hooks/git-guard.js")], input=json.dumps({"toolCall": {"args": {"CommandLine": command}}}), capture_output=True, text=True, encoding="utf-8", timeout=10, cwd=Path.home())
                if result.returncode or json.loads(result.stdout).get("decision") != decision:
                    raise ValueError("Installed git-guard behavior check failed")
            print("Live git-guard: ordinary command allowed; destructive command requires review")
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        errs.append(str(exc))
    selected = shutil.which("agy")
    preferred = root / "bin" / ("agy.exe" if sys.platform == "win32" else "agy")
    try:
        if selected is None:
            raise ValueError("agy is not on PATH")
        def version(path):
            result = subprocess.run([str(path), "--version"], capture_output=True, text=True, timeout=10)
            match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)\s*", result.stdout.strip())
            if result.returncode or not match:
                raise ValueError("Cannot determine agy version")
            return tuple(map(int, match.groups()))
        current = version(selected)
        print("Live agy: " + ".".join(map(str, current)))
        if preferred.exists() and version(preferred) > current:
            errs.append("PATH selects an older agy than ~/.gemini/bin; update the selected installation without adding another PATH entry")
    except (ValueError, OSError, subprocess.TimeoutExpired) as exc:
        errs.append(str(exc))
    return errs


if __name__ == "__main__":
    main()
