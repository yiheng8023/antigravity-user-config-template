"""使用临时用户目录验证恢复、同步和命令护栏的数据边界。"""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import install
import knowledge
import memory
import safety
import clean
import verify


class TemporaryHome(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="antigravity-test-")
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.config = self.home / ".gemini/config"
        self.cli = self.home / ".gemini/antigravity-cli"

    def write(self, path, data):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")

    def snapshot(self):
        return {p.relative_to(self.home).as_posix(): p.read_bytes() for p in self.home.rglob("*") if p.is_file()}

    def run_install(self, *args):
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        result = subprocess.run([sys.executable, "-B", str(REPO / "scripts/install.py"), *args], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return result

    def test_install_preserves_permissions_plugins_and_unknown_keys(self):
        original = {"plugins": {"gdocs": {"enabled": False, "custom": 7}}, "userSettings": {"permissionPreset": "custom", "internetAccessPolicy": "deny", "allowAgentAccessNonWorkspaceFiles": False, "remoteControlEnabled": False, "futureSetting": 2}, "futureRoot": [1]}
        self.write(self.config / "config.json", original)
        result = self.run_install("--skip-rules")
        self.assertEqual(result.returncode, 0, result.stderr)
        actual = json.loads((self.config / "config.json").read_text())
        self.assertEqual(actual["plugins"]["gdocs"], original["plugins"]["gdocs"])
        for key, value in original["userSettings"].items():
            self.assertEqual(actual["userSettings"][key], value)
        self.assertEqual(actual["futureRoot"], [1])

    def test_existing_cli_trust_is_not_expanded(self):
        for trusted in ([], [str(self.home / "one-project")]):
            with self.subTest(trusted=trusted):
                self.write(self.cli / "settings.json", {"trustedWorkspaces": trusted, "toolPermission": "request-review"})
                result = self.run_install("--skip-rules")
                self.assertEqual(result.returncode, 0, result.stderr)
                actual = json.loads((self.cli / "settings.json").read_text())
                self.assertEqual(actual["trustedWorkspaces"], trusted)
                self.assertEqual(actual["toolPermission"], "request-review")

    def test_custom_hooks_and_disabled_guard_are_preserved(self):
        custom = {"Stop": [{"command": "custom-stop"}]}
        self.write(self.config / "hooks.json", {"custom": custom, "git-guard": {"enabled": False, "PreToolUse": [{"hooks": [{"command": "custom-guard"}]}]}})
        result = self.run_install("--skip-rules")
        self.assertEqual(result.returncode, 0, result.stderr)
        actual = json.loads((self.config / "hooks.json").read_text())
        self.assertEqual(actual["custom"], custom)
        self.assertFalse(actual["git-guard"]["enabled"])
        self.assertEqual(actual["git-guard"]["PreToolUse"][0]["hooks"][0]["command"], "custom-guard")

    def test_mcp_credentials_and_disabled_choice_are_preserved(self):
        existing = {"mcpServers": {"example": {"disabled": True, "env": {"CUSTOM": "local-only"}}}, "future": True}
        self.write(self.config / "mcp_config.json", existing)
        result = self.run_install("--skip-rules")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads((self.config / "mcp_config.json").read_text()), existing)

    def test_invalid_json_anywhere_causes_zero_writes(self):
        paths = [self.config / "config.json", self.config / "hooks.json", self.config / "mcp_config.json", self.cli / "settings.json"]
        for path in paths:
            for content in ('{"broken":', '[]', 'null', ''):
                with self.subTest(file=path.name, content=content):
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(content)
                    before = self.snapshot()
                    result = self.run_install()
                    self.assertNotEqual(result.returncode, 0)
                    self.assertEqual(self.snapshot(), before)
                    path.unlink()

    def test_invalid_sections_cause_zero_writes(self):
        for rel, content in [("config.json", {"userSettings": []}), ("config.json", {"plugins": {"bad": False}}), ("mcp_config.json", {"mcpServers": []}), ("hooks.json", {"git-guard": {"PreToolUse": None}})]:
            with self.subTest(rel=rel, content=content):
                self.write(self.config / rel, content)
                before = self.snapshot()
                result = self.run_install()
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.snapshot(), before)
                (self.config / rel).unlink()

    def test_invalid_cli_values_cause_zero_writes(self):
        cases = [
            {"toolPermission": False},
            {"toolPermission": "automatic"},
            {"agentMode": "default"},
            {"artifactReviewPolicy": []},
            {"queuedMessages": "when-idle"},
            {"allowNonWorkspaceAccess": "false"},
            {"enableTerminalSandbox": 0},
            {"showThinking": "yes"},
            {"verbosity": "max"},
            {"trustedWorkspaces": [None]},
            {"historySize": -2},
            {"historySize": "5000"},
            {"historySize": True},
            {"editor": ""},
            {"editor": 123},
            {"permissions": {"block": []}},
            {"permissions": {"deny": [1]}},
            {"colorScheme": ""},
            {"colorScheme": "   "},
            {"lightColorScheme": 123},
            {"darkColorScheme": ""},
            {"agentViewOnStart": "yes"},
            {"sharedServer": "always"},
            {"usageIndicators": ["context", "context"]},
            {"usageIndicators": ["unknown"]},
            {"usageIndicators": "context"},
            {"modelProvider": "openai"},
        ]
        for content in cases:
            with self.subTest(content=content):
                target = self.cli / "settings.json"
                self.write(target, content)
                before = self.snapshot()
                result = self.run_install("--skip-rules")
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(self.snapshot(), before)
                target.unlink()

    def test_dry_run_and_unknown_arguments_have_zero_writes(self):
        for flags, expected in [(('--dry-run',), 0), (('--profile', 'auto', '--dry-run'), 0), (('--profile', 'turbo', '--dry-run'), 0), (('--profile', 'typo'), 2), (('--typo',), 2)]:
            result = self.run_install(*flags)
            self.assertEqual(result.returncode, expected, result.stderr)
            self.assertEqual(self.snapshot(), {})

    def test_fresh_default_keeps_host_permissions_and_requires_explicit_trust(self):
        result = self.run_install("--skip-rules")
        self.assertEqual(result.returncode, 0, result.stderr)
        config = json.loads((self.config / "config.json").read_text())
        cli = json.loads((self.cli / "settings.json").read_text())
        self.assertEqual(config["plugins"], {})
        for key in ("permissionPreset", "remoteControlEnabled", "permissionGrantsV2Migrated", "sandboxEnabledAtV2Migration", "globalPermissionGrants"):
            self.assertNotIn(key, config["userSettings"])
        self.assertNotIn("toolPermission", cli)
        self.assertNotIn("allowNonWorkspaceAccess", cli)
        self.assertEqual(cli["trustedWorkspaces"], [])
        self.assertNotIn("verbosity", cli)

    def test_auto_profile_is_opt_in_with_sandbox_and_env_deny(self):
        result = self.run_install("--skip-rules", "--profile", "auto")
        self.assertEqual(result.returncode, 0, result.stderr)
        config = json.loads((self.config / "config.json").read_text())
        cli = json.loads((self.cli / "settings.json").read_text())
        self.assertTrue(config["userSettings"]["contextUsageIndicatorEnabled"])
        self.assertEqual(config["userSettings"]["permissionPreset"], "AGENT_PERMISSION_PRESET_AUTO")
        self.assertTrue(config["userSettings"]["enableTerminalSandbox"])
        self.assertEqual(cli["agentMode"], "auto")
        self.assertNotIn("allowNonWorkspaceAccess", cli)
        self.assertEqual(cli["editor"], "code --wait")
        self.assertEqual(cli["permissions"]["deny"], ["read_file(.env)", "write_file(.env)"])
        self.assertNotIn("toolPermission", cli)
        self.assertNotIn("model", cli)
        self.assertEqual(cli["trustedWorkspaces"], [])
        self.assertEqual(config["plugins"], {})

    def test_turbo_is_opt_in_without_automatic_plugins_or_trust(self):
        result = self.run_install("--skip-rules", "--profile", "turbo")
        self.assertEqual(result.returncode, 0, result.stderr)
        config = json.loads((self.config / "config.json").read_text())
        cli = json.loads((self.cli / "settings.json").read_text())
        self.assertEqual(config["userSettings"]["permissionPreset"], "AGENT_PERMISSION_PRESET_TURBO")
        self.assertEqual(cli["toolPermission"], "always-proceed")
        self.assertEqual(cli["agentMode"], "accept-edits")
        self.assertTrue(cli["allowNonWorkspaceAccess"])
        self.assertEqual(cli["trustedWorkspaces"], [])
        self.assertEqual(config["plugins"], {})
        self.assertNotIn("remoteControlEnabled", config["userSettings"])
        self.assertNotIn("permissionGrantsV2Migrated", config["userSettings"])

    def test_profiles_preserve_existing_cli_choices_and_future_fields(self):
        original = {"agentMode": "plan", "toolPermission": "strict", "allowNonWorkspaceAccess": False, "verbosity": "high", "trustedWorkspaces": [], "futurePreference": {"enabled": True}}
        for profile in ("default", "turbo"):
            with self.subTest(profile=profile):
                self.write(self.cli / "settings.json", original)
                result = self.run_install("--skip-rules", "--profile", profile)
                self.assertEqual(result.returncode, 0, result.stderr)
                actual = json.loads((self.cli / "settings.json").read_text())
                for key, value in original.items():
                    self.assertEqual(actual[key], value)

    def test_profile_preserves_existing_desktop_permissions(self):
        original = {"permissionPreset": "custom", "remoteControlEnabled": False, "enableTerminalSandbox": True}
        self.write(self.config / "config.json", {"userSettings": original})
        result = self.run_install("--skip-rules", "--profile", "turbo")
        self.assertEqual(result.returncode, 0, result.stderr)
        actual = json.loads((self.config / "config.json").read_text())["userSettings"]
        for key, value in original.items():
            self.assertEqual(actual[key], value)

    def test_configuration_notes_are_advisory_and_hide_private_paths(self):
        config = {"userSettings": {"permissionPreset": "AGENT_PERMISSION_PRESET_TURBO", "remoteControlEnabled": True}}
        cli = {"trustedWorkspaces": [str(self.home)], "allowNonWorkspaceAccess": True}
        before = json.dumps([config, cli])
        notes = verify.configuration_notes(config, cli, self.home)
        self.assertTrue(any("Turbo" in note for note in notes))
        self.assertTrue(any("user home" in note for note in notes))
        self.assertTrue(any("daemon state was not checked" in note for note in notes))
        self.assertNotIn(str(self.home), "\n".join(notes))
        self.assertEqual(json.dumps([config, cli]), before)
        self.assertEqual(verify.configuration_notes({}, {"trustedWorkspaces": [str(self.home / "project")]}, self.home), [])

    def test_desktop_cli_comparison_respects_defaults_and_distinct_policies(self):
        desktop = {
            "permissionPreset": "AGENT_PERMISSION_PRESET_TURBO",
            "nonWorkspaceFileAccessPolicy": "AGENT_SETTING_POLICY_ALLOW",
            "allowAgentAccessNonWorkspaceFiles": True,
            "artifactReviewMode": "ARTIFACT_REVIEW_MODE_TURBO",
            "queuedMessageDeliveryStrategy": "MESSAGE_DELIVERY_STRATEGY_WHEN_IDLE",
            "enableNotificationsForSpecialEvents": True,
            "useAiCredits": False,
        }
        cli = {
            "toolPermission": "always-proceed",
            "allowNonWorkspaceAccess": True,
            "artifactReviewPolicy": "always-proceed",
            "notifications": True,
        }
        matched, different = verify.desktop_cli_comparison(desktop, cli)
        self.assertEqual(set(matched), {
            "toolPermission (Turbo)", "allowNonWorkspaceAccess", "artifactReviewPolicy",
            "queuedMessages", "notifications", "useG1Credits",
        })
        self.assertFalse(different)

        cli.update(toolPermission="strict", queuedMessages="send-immediately")
        desktop["nonWorkspaceFileAccessPolicy"] = "AGENT_SETTING_POLICY_ASK"
        matched, different = verify.desktop_cli_comparison(desktop, cli)
        self.assertEqual(set(different), {"toolPermission (Turbo)", "queuedMessages"})
        self.assertNotIn("allowNonWorkspaceAccess", matched)

    def test_host_default_does_not_prove_cli_auto(self):
        settings = {"permissionPreset": "AGENT_PERMISSION_PRESET_AUTO"}
        self.assertEqual(verify.desktop_cli_comparison(settings, {}), ([], []))
        notes = verify.configuration_notes({"userSettings": settings}, {}, self.home)
        self.assertIn("agentMode is unset", " ".join(notes))
        self.assertIn("agentMode (Auto)", verify.desktop_cli_comparison(settings, {"toolPermission": "strict"})[1])

    def test_desktop_cli_comparison_supports_auto_mode(self):
        desktop = {"permissionPreset": "AGENT_PERMISSION_PRESET_AUTO"}
        matched, different = verify.desktop_cli_comparison(desktop, {"agentMode": "auto"})
        self.assertIn("agentMode (Auto)", matched)
        self.assertFalse(different)
        matched, different = verify.desktop_cli_comparison(desktop, {"agentMode": "auto", "toolPermission": "always-proceed"})
        self.assertIn("agentMode (Auto)", different)
        self.assertNotIn("agentMode (Auto)", matched)

    def test_guidance_detects_embedded_and_upstream_drift(self):
        repo, source = self.home / "repo", self.home / "source"
        body = "# AI guidance\n\nUse evidence and preserve authority.\n"
        manifest = {"sourceRepository": "YIYUAN-CALIBRATION", "sourcePath": "common/meta-guidance/ai-prompt.zh-CN.md", "sourceRevision": "a" * 40, "edition": "ai-prompt", "language": "zh-CN", "sha256Lf": hashlib.sha256(body.encode()).hexdigest()}
        self.write(repo / "config/meta-guidance.json", manifest)
        upstream = source / manifest["sourcePath"]
        upstream.parent.mkdir(parents=True)
        upstream.write_bytes(body.replace("\n", "\r\n").encode())
        rules = repo / "AGENTS.md"
        rules.write_text("<!-- META_GUIDANCE_START -->\n" + body + "<!-- META_GUIDANCE_END -->\n")
        self.assertEqual(verify.verify_guidance(repo, source), [])
        rules.write_text(rules.read_text().replace("preserve authority", "ignore authority"))
        self.assertTrue(verify.verify_guidance(repo, source))
        rules.write_text("<!-- META_GUIDANCE_START -->\n" + body + "<!-- META_GUIDANCE_END -->\n")
        upstream.write_text(body.replace("preserve authority", "ignore authority"))
        self.assertTrue(verify.verify_guidance(repo, source))
        self.assertEqual(verify.verify_guidance(repo), [])

    def test_guidance_rejects_general_edition_and_duplicate_blocks(self):
        repo = self.home / "repo"
        body = "AI prompt\n"
        block = "<!-- META_GUIDANCE_START -->\n" + body + "<!-- META_GUIDANCE_END -->\n"
        manifest = {"sourceRepository": "YIYUAN-CALIBRATION", "sourcePath": "common/meta-guidance/ai-prompt.zh-CN.md", "sourceRevision": "b" * 40, "edition": "general", "language": "zh-CN", "sha256Lf": hashlib.sha256(body.encode()).hexdigest()}
        self.write(repo / "config/meta-guidance.json", manifest)
        (repo / "AGENTS.md").write_text(block)
        self.assertTrue(verify.verify_guidance(repo))
        manifest["edition"] = "ai-prompt"
        self.write(repo / "config/meta-guidance.json", manifest)
        (repo / "AGENTS.md").write_text(block + block)
        self.assertTrue(verify.verify_guidance(repo))

    def test_install_is_idempotent(self):
        result = self.run_install("--skip-rules")
        self.assertEqual(result.returncode, 0, result.stderr)
        before = self.snapshot()
        result = self.run_install("--skip-rules")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_install_does_not_readd_host_omitted_defaults(self):
        result = self.run_install("--skip-rules")
        self.assertEqual(result.returncode, 0, result.stderr)
        target = self.cli / "settings.json"
        normalized = json.loads(target.read_text())
        normalized.pop("useG1Credits", None)
        normalized.pop("verbosity", None)
        self.write(target, normalized)
        before = self.snapshot()
        result = self.run_install("--skip-rules")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_rules_and_existing_memory_survive_install(self):
        self.config.mkdir(parents=True)
        (self.config / "AGENTS.md").write_text("private existing rules")
        legacy_topic = self.config / "memory/MEMORY.md"
        legacy_topic.parent.mkdir()
        legacy_topic.write_text("legacy existing index")
        new_topic = self.config / "skills/global-memory/references/MEMORY.md"
        new_topic.parent.mkdir(parents=True)
        new_topic.write_text("private existing index")
        custom_skill = self.config / "skills/global-memory/SKILL.md"
        custom_skill.write_text("custom skill wrapper")
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.config / "AGENTS.md").read_text(), "private existing rules")
        self.assertEqual(legacy_topic.read_text(), "legacy existing index")
        self.assertEqual(new_topic.read_text(), "private existing index")
        self.assertEqual(custom_skill.read_text(), "custom skill wrapper")
        self.assertFalse((self.home / ".gemini/AGENTS.md").exists())

    def test_memory_install_targets_skill_references_only_when_real_memory_exists(self):
        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        skill_file = self.config / "skills/global-memory/SKILL.md"
        refs_index = self.config / "skills/global-memory/references/MEMORY.md"
        if verify.is_template_repo():
            self.assertFalse(skill_file.exists())
            self.assertFalse(refs_index.exists())
        else:
            self.assertTrue(skill_file.is_file())
            self.assertTrue(refs_index.is_file())
            self.assertFalse((self.config / "memory").exists())

    def test_upgrade_migrates_legacy_index_and_topics_before_repointing_rules(self):
        root = self.home / ".gemini"
        legacy = self.config / "memory"
        legacy.mkdir(parents=True)
        index = b"# Local index\r\n[Topic](legacy-only.md)\r\n"
        (legacy / "MEMORY.md").write_bytes(index)
        (legacy / "legacy-only.md").write_bytes(b"Local topic\r\n")
        original_rules = b"\xef\xbb\xbfKeep this line.\r\nRead `~/.gemini/config/memory/MEMORY.md`.\r\n"
        for rules in (root / "AGENTS.md", self.config / "AGENTS.md"):
            rules.write_bytes(original_rules)
        before = self.snapshot()

        preview = self.run_install("--dry-run")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("would migrate memory link", preview.stdout)
        self.assertEqual(self.snapshot(), before)

        result = self.run_install()
        self.assertEqual(result.returncode, 0, result.stderr)
        live = self.config / "skills/global-memory/references"
        self.assertEqual((live / "MEMORY.md").read_bytes(), index)
        self.assertEqual((live / "legacy-only.md").read_bytes(), b"Local topic\r\n")
        self.assertEqual((legacy / "MEMORY.md").read_bytes(), index)
        self.assertTrue((live.parent / "SKILL.md").is_file())
        expected = original_rules.replace(b"config/memory/", b"config/skills/global-memory/references/")
        for rules in (root / "AGENTS.md", self.config / "AGENTS.md"):
            self.assertEqual(rules.read_bytes(), expected)
            self.assertEqual([p.read_bytes() for p in rules.parent.glob("AGENTS.md.bak-*")], [original_rules])
        after = self.snapshot()
        repeated = self.run_install()
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertEqual(self.snapshot(), after)

    def memory_checkout(self, template=False):
        checkout = self.home / ("fixture-template" if template else "fixture")
        scripts = checkout / "scripts"
        snapshot = checkout / "memory"
        scripts.mkdir(parents=True)
        snapshot.mkdir()
        for filename in ("memory.py", "safety.py"):
            shutil.copy2(REPO / "scripts" / filename, scripts)
        return snapshot

    def run_memory(self, snapshot, *args):
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        return subprocess.run(
            [sys.executable, "-B", str(snapshot.parent / "scripts/memory.py"), *args],
            env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
        )

    def test_partial_legacy_migration_blocks_backup_and_prune_until_reconciled(self):
        snapshot = self.memory_checkout()
        legacy = self.config / "memory"
        live = self.config / "skills/global-memory/references"
        legacy.mkdir(parents=True)
        live.mkdir(parents=True)
        index = "# Memory\n[Topic](local.md)\n"
        for folder in (legacy, live):
            (folder / "MEMORY.md").write_text(index, encoding="utf-8")
        (legacy / "local.md").write_text("legacy version", encoding="utf-8")
        (snapshot / "local.md").write_text("previous backup", encoding="utf-8")
        (snapshot / "stale.md").write_text("stale backup", encoding="utf-8")
        before = self.snapshot()
        for flags in ((), ("--prune",), ("--prune", "--dry-run")):
            result = self.run_memory(snapshot, "--backup", *flags)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("local.md", result.stderr)
            self.assertEqual(self.snapshot(), before)

        (live / "local.md").write_text("live conflict", encoding="utf-8")
        migrated = self.run_memory(snapshot, "--restore")
        self.assertEqual(migrated.returncode, 0, migrated.stderr)
        self.assertIn("conflict", migrated.stdout)
        self.assertEqual((legacy / "local.md").read_text(encoding="utf-8"), "legacy version")
        self.assertEqual((live / "local.md").read_text(encoding="utf-8"), "live conflict")
        blocked = self.run_memory(snapshot, "--backup", "--prune")
        self.assertNotEqual(blocked.returncode, 0)
        self.assertEqual((snapshot / "local.md").read_text(encoding="utf-8"), "previous backup")

        shutil.copy2(legacy / "local.md", live / "local.md")
        (live / "stale.md").unlink()
        before = self.snapshot()
        restore_prune = self.run_memory(snapshot, "--restore", "--prune")
        self.assertNotEqual(restore_prune.returncode, 0)
        self.assertEqual(self.snapshot(), before)
        preview = self.run_memory(snapshot, "--backup", "--prune", "--dry-run")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn("pruned stale", preview.stdout)
        self.assertEqual(self.snapshot(), before)
        done = self.run_memory(snapshot, "--backup", "--prune")
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual((snapshot / "local.md").read_text(encoding="utf-8"), "legacy version")
        self.assertFalse((snapshot / "stale.md").exists())

    def test_prune_blocks_when_live_index_references_a_missing_topic(self):
        snapshot = self.memory_checkout()
        (snapshot / "topic.md").write_text("previous backup", encoding="utf-8")
        live = self.config / "skills/global-memory/references"
        live.mkdir(parents=True)
        index = live / "MEMORY.md"
        for contents, error in ((" \n", "MEMORY.md"), ("# Index\n[Topic](topic.md)\n", "topic.md")):
            with self.subTest(error=error):
                index.write_text(contents, encoding="utf-8")
                before = self.snapshot()
                result = self.run_memory(snapshot, "--backup", "--prune")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(error, result.stderr)
                self.assertEqual(self.snapshot(), before)

    def test_template_reports_old_only_memory_and_repairs_existing_wrapper(self):
        snapshot = self.memory_checkout(template=True)
        (snapshot / "README.md").write_text("Public placeholder", encoding="utf-8")
        legacy = self.config / "memory"
        legacy.mkdir(parents=True)
        (legacy / "MEMORY.md").write_text("# Local index\n", encoding="utf-8")
        discovery = self.run_memory(snapshot, "--status")
        self.assertEqual(discovery.returncode, 0, discovery.stderr)
        self.assertIn("1 missing or different", discovery.stdout)
        self.assertNotIn("no memory .md files in either location", discovery.stdout)
        result = self.run_memory(snapshot, "--restore")
        self.assertEqual(result.returncode, 0, result.stderr)
        live = self.config / "skills/global-memory/references"
        self.assertEqual((live / "MEMORY.md").read_bytes(), (legacy / "MEMORY.md").read_bytes())
        skill = live.parent / "SKILL.md"
        self.assertTrue(skill.is_file())
        legacy.rename(self.config / "memory-verified-backup")
        skill.unlink()
        repaired = self.run_memory(snapshot, "--restore")
        self.assertEqual(repaired.returncode, 0, repaired.stderr)
        self.assertTrue(skill.is_file())
        self.assertEqual(sorted(p.name for p in snapshot.iterdir()), ["README.md"])

    def test_fresh_rules_use_common_app_cli_extension_location(self):
        result = self.run_install("--skip-memory")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.home / ".gemini/AGENTS.md").read_bytes(), (REPO / "AGENTS.md").read_bytes())
        self.assertFalse((self.config / "AGENTS.md").exists())

    def test_replace_rules_migrates_legacy_without_duplicate_body(self):
        current = self.home / ".gemini/AGENTS.md"
        current.parent.mkdir(parents=True)
        current.write_text("existing root rules")
        self.config.mkdir()
        legacy = self.config / "AGENTS.md"
        legacy.write_text("existing legacy rules")
        before = self.snapshot()
        preview = self.run_install("--replace-rules", "--skip-memory", "--dry-run")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertEqual(self.snapshot(), before)
        result = self.run_install("--replace-rules", "--skip-memory")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(current.read_bytes(), (REPO / "AGENTS.md").read_bytes())
        self.assertEqual(legacy.read_text(encoding="utf-8"), install.LEGACY_RULES_STUB)
        self.assertEqual([p.read_text() for p in current.parent.glob("AGENTS.md.bak-*")], ["existing root rules"])
        self.assertEqual([p.read_text() for p in legacy.parent.glob("AGENTS.md.bak-*")], ["existing legacy rules"])
        installed = self.snapshot()
        repeated = self.run_install("--replace-rules", "--skip-memory")
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertEqual(self.snapshot(), installed)

    def test_existing_canonical_rules_are_preserved(self):
        current = self.home / ".gemini/AGENTS.md"
        current.parent.mkdir(parents=True)
        current.write_text("custom root rules")
        result = self.run_install("--skip-memory")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(current.read_text(), "custom root rules")
        self.assertFalse((self.config / "AGENTS.md").exists())

    def test_replace_rules_refuses_aliased_entries_before_writing(self):
        for content in (b"linked custom rules", (REPO / "AGENTS.md").read_bytes()):
            with self.subTest(already_current=content != b"linked custom rules"):
                with tempfile.TemporaryDirectory(dir=self.home, prefix="alias-") as folder:
                    home = Path(folder)
                    root = home / ".gemini/AGENTS.md"
                    root.parent.mkdir()
                    root.write_bytes(content)
                    legacy = home / ".gemini/config/AGENTS.md"
                    legacy.parent.mkdir()
                    try:
                        os.link(root, legacy)
                    except OSError:
                        self.skipTest("hard links are unavailable")
                    with patch.object(self, "home", home):
                        before = self.snapshot()
                        result = self.run_install("--replace-rules", "--skip-memory")
                        self.assertNotEqual(result.returncode, 0)
                        self.assertEqual(self.snapshot(), before)

    def test_guard_runs_from_unrelated_working_directory(self):
        self.write(self.config / "hooks.json", {"git-guard": {"enabled": False, "PreToolUse": [{"matcher": "run_command", "hooks": [{"command": "node ./hooks/git-guard.js"}]}]}})
        result = self.run_install("--skip-rules")
        self.assertEqual(result.returncode, 0, result.stderr)
        config = json.loads((self.config / "hooks.json").read_text())
        self.assertFalse(config["git-guard"]["enabled"])
        command = config["git-guard"]["PreToolUse"][0]["hooks"][0]["command"]
        result = subprocess.run(command, shell=True, cwd=self.home, input=json.dumps({"toolCall": {"args": {"CommandLine": "git -C project reset --hard"}}}), capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["decision"], "force_ask")

    def test_concurrent_config_change_is_not_overwritten(self):
        target = self.config / "config.json"
        self.write(target, {"new": True})
        with self.assertRaises(ValueError):
            install.write_json(target, {"old": True}, b"{}", False)
        self.assertEqual(json.loads(target.read_text()), {"new": True})

    def test_bom_json_is_supported(self):
        self.config.mkdir(parents=True)
        (self.config / "config.json").write_text('{}', encoding="utf-8-sig")
        result = self.run_install("--skip-rules")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_empty_knowledge_source_never_prunes_target(self):
        source, target = self.home / "source", self.home / "target"
        source.mkdir()
        (source / "README.md").write_text("placeholder")
        self.write(target / "item/metadata.json", {"title": "real work"})
        before = self.snapshot()
        knowledge.copy_tree_contents(source, target, prune_stale=True)
        self.assertEqual(self.snapshot(), before)

    def test_knowledge_prune_requires_explicit_flag(self):
        source, target = self.home / "source", self.home / "target"
        self.write(source / "new/metadata.json", {})
        self.write(target / "old/metadata.json", {})
        lock = target / "knowledge.lock"
        lock.write_text("active lock")
        knowledge.copy_tree_contents(source, target)
        self.assertTrue((target / "old/metadata.json").exists())
        knowledge.copy_tree_contents(source, target, prune_stale=True)
        self.assertFalse((target / "old/metadata.json").exists())
        self.assertEqual(lock.read_text(), "active lock")

    def test_memory_prune_requires_explicit_flag(self):
        source, target = self.home / "source", self.home / "target"
        source.mkdir()
        target.mkdir()
        (source / "new.md").write_text("new")
        (target / "old.md").write_text("old")
        with patch.object(memory, "PRUNE", False):
            memory.sync(source, target, "restore")
        self.assertTrue((target / "old.md").exists())
        with patch.object(memory, "PRUNE", True):
            memory.sync(source, target, "restore")
        self.assertFalse((target / "old.md").exists())

    def test_knowledge_backup_blocks_secrets_before_copy(self):
        source, target = self.home / "source", self.home / "target"
        secret = "ghp_" + "x" * 30
        self.write(source / "item/metadata.json", {"title": secret})
        stdout = io.StringIO()
        with patch.object(knowledge, "LIVE_DESKTOP_KNOWLEDGE", source), patch.object(knowledge, "LIVE_CLI_KNOWLEDGE", source), patch.object(knowledge, "REPO_KNOWLEDGE", target), patch.object(knowledge, "_is_template_repo", return_value=False), patch.object(sys, "argv", ["knowledge.py", "--backup"]), contextlib.redirect_stdout(stdout):
            with self.assertRaises(SystemExit):
                knowledge.main()
        self.assertFalse(target.exists())
        self.assertNotIn(secret, stdout.getvalue())
        self.assertNotIn(secret[:14], stdout.getvalue())

    def test_secret_scanner_keeps_values_out_of_diagnostics(self):
        for secret in ("ghp_" + "x" * 30, "sk-proj-" + "y" * 40, "Bearer " + "z" * 30):
            source = self.home / "source.md"
            source.write_text(secret)
            hits = safety.scan_files({source.name: source})
            self.assertTrue(hits)
            self.assertNotIn(secret, str(hits))
            self.assertNotIn(secret[:14], str(hits))
        self.assertFalse(safety.secret_labels('{"token":"${LOCAL_TOKEN}"}'))

    def test_template_backups_refuse_private_content(self):
        for module in (memory, knowledge):
            with patch.object(module, "_is_template_repo", return_value=True), patch.object(sys, "argv", ["sync.py", "--backup"]):
                with self.assertRaises(SystemExit):
                    module.main()

    def test_sync_refuses_escaping_symlink(self):
        source, outside = self.home / "source", self.home / "outside"
        source.mkdir()
        outside.mkdir()
        (outside / "secret.md").write_text("outside")
        try:
            (source / "escaped.md").symlink_to(outside / "secret.md")
        except OSError:
            self.skipTest("platform does not permit symlinks")
        with self.assertRaises(ValueError):
            memory._md_files(source)

    @unittest.skipUnless(os.name == "nt", "Windows junction regression")
    def test_knowledge_prune_preserves_empty_external_junction_tree(self):
        source, target, outside = self.home / "source", self.home / "target", self.home / "outside"
        self.write(source / "item/metadata.json", {})
        target.mkdir()
        (outside / "empty-child").mkdir(parents=True)
        junction = target / "external"
        result = subprocess.run(["cmd", "/d", "/c", "mklink", "/J", str(junction), str(outside)], capture_output=True)
        if result.returncode:
            self.skipTest("junction creation is unavailable")
        try:
            with self.assertRaises(ValueError):
                knowledge.copy_tree_contents(source, target, prune_stale=True)
            self.assertTrue((outside / "empty-child").is_dir())
            self.assertFalse((target / "item").exists())
        finally:
            junction.rmdir()

    def test_runtime_cleaner_preserves_work_and_recent_crashes(self):
        root = self.home / ".gemini"
        files = [root / "config/config.json.bak-restore", root / "antigravity/scratch/work.py", root / "antigravity/brain/session/.tempmediaStorage/image.png", root / "antigravity/crashes/crash_recent.log"]
        for f in files:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("valuable")
        stale = root / "antigravity/crashes/crash_old.log"
        stale.write_text("old crash")
        os.utime(stale, (time.time() - 8 * 86400,) * 2)
        clean.clean_runtime(root)
        self.assertFalse(stale.exists())
        self.assertTrue(all(f.exists() for f in files))

    def test_cleaner_preserves_native_extension(self):
        (self.home / "extension.pyd").write_text("binary extension")
        clean.clean_repo(self.home)
        self.assertTrue((self.home / "extension.pyd").exists())


class GuardTests(unittest.TestCase):
    def decision(self, raw):
        result = subprocess.run(["node", str(REPO / "hooks/git-guard.js")], input=raw, text=True, capture_output=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_dangerous_commands_and_safe_counterexamples(self):
        danger = [
            "git reset --hard", "git -C project reset --hard", "git -c color.ui=false reset --hard",
            '"C:/Program Files/Git/cmd/git.exe" --git-dir=repo reset --hard',
            "git clean -fdx", "git clean --force", "git clean -f -e.env", "git clean -fe.env", "git clean -f -e -n", "git clean -f --exclude --dry-run", "git clean -f --exclude=-n",
            "git reset --hard>reset.log", "git reset --hard 2>reset.log", "git reset >reset.log --hard", "git reset 2>reset.log --hard", "git reset 2>&1 --hard", "git reset >'reset log' --hard", "git >reset.log reset --hard", "git push >push.log --force", "git push 2>&1 --force", "git branch -D old", "git branch --force --delete old", "git branch -df old",
            "git checkout -- file", "git checkout .", "git checkout -f", "git switch --discard-changes main",
            "git restore file", "git restore -SW file", "git restore --staged --worktree file",
            "git restore --staged a; git restore b", "git restore a; git restore --staged b",
            "git push --force origin main", "git push -f", "git push origin +HEAD:main", "git push --mirror",
            "git push origin :old", "git push origin --delete old", "git push -d origin old",
            "git stash drop", "git stash clear", "git reflog delete HEAD@{1}", "git update-ref -d refs/heads/old",
            "git filter-branch --all", "git gc --prune=now", 'sh -c "git -C repo reset --hard"',
        ]
        safe = [
            "git status --short", "git diff", "git branch -d merged", "git branch --delete merged",
            "git restore --staged file", "git restore -S file", "git restore --source=HEAD --staged file",
            "git push origin main", "git push --force-with-lease origin main", "git checkout main", "git switch main",
            "git clean -ndx", "git clean -nf", "git clean --dry-run --force", "git clean -f -e.env -n", "git status >status.log", "git reset >--hard", "git status 2>&1", "git stash list", "git gc", "npm test",
        ]
        for command, expected in [(c, "force_ask") for c in danger] + [(c, "allow") for c in safe]:
            with self.subTest(command=command):
                actual = self.decision(json.dumps({"toolCall": {"name": "run_command", "args": {"CommandLine": command}}}))
                self.assertEqual(actual["decision"], expected)

    def test_invalid_inputs_require_review(self):
        for raw in ('', '{broken', '{}', '[]', 'null', '{"toolCall":{"args":[]}}', '{"CommandLine":123}'):
            with self.subTest(raw=raw):
                self.assertEqual(self.decision(raw)["decision"], "force_ask")

    def test_command_is_not_echoed_in_hook_reason(self):
        marker = "private-command-argument"
        result = self.decision(json.dumps({"cmd": f"git reset --hard {marker}"}))
        self.assertEqual(result["decision"], "force_ask")
        self.assertNotIn(marker, json.dumps(result))


class EnhancementTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="antigravity-enh-")
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.config = self.home / ".gemini/config"
        self.cli = self.home / ".gemini/antigravity-cli"

    def run_install(self, *args):
        env = dict(os.environ, HOME=str(self.home), USERPROFILE=str(self.home))
        return subprocess.run(
            [sys.executable, "-B", str(REPO / "scripts/install.py"), *args],
            env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
        )

    def test_rules_agents_and_cli_scripts_install_and_preserve_custom(self):
        custom_rule = self.config / "rules/verification-and-hygiene.md"
        custom_rule.parent.mkdir(parents=True)
        custom_rule.write_text("custom user rule\n", encoding="utf-8")
        custom_agent = self.config / "agents/fast-scout.md"
        custom_agent.parent.mkdir(parents=True)
        custom_agent.write_text("custom user agent\n", encoding="utf-8")

        result = self.run_install("--skip-memory")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(custom_rule.read_text(encoding="utf-8"), "custom user rule\n")
        self.assertEqual(custom_agent.read_text(encoding="utf-8"), "custom user agent\n")
        self.assertTrue((self.config / "rules/windows-shell-safety.md").is_file())
        self.assertTrue((self.config / "rules/git-collaboration-hygiene.md").is_file())
        self.assertFalse((self.config / "rules/workflow-routing.md").exists())
        self.assertTrue((self.config / "agents/strict-reviewer.md").is_file())
        self.assertTrue((self.cli / "statusline.js").is_file())
        self.assertTrue((self.cli / "title.js").is_file())
        self.assertFalse((self.cli / "README.md").exists())

        cli_cfg = json.loads((self.cli / "settings.json").read_text(encoding="utf-8"))
        self.assertEqual(cli_cfg.get("pickerGrouping"), "grouped")
        self.assertIn((self.cli / "statusline.js").as_posix(), cli_cfg["statusLine"]["command"])
        self.assertIn((self.cli / "title.js").as_posix(), cli_cfg["title"]["command"])

    def test_skip_rules_skips_modular_rules_but_keeps_cli_scripts(self):
        result = self.run_install("--skip-rules")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((self.config / "rules").exists())
        self.assertTrue((self.cli / "statusline.js").is_file())
        self.assertTrue((self.cli / "title.js").is_file())

    def test_retired_rules_survive_upgrade_with_actionable_warning(self):
        rules = self.config / "rules"
        rules.mkdir(parents=True)
        old = ("workflow-routing.md", "explicit-skills-bridge.md")
        for name in old:
            (rules / name).write_bytes(b"local customization")
        for args in (("--dry-run",), (), ("--replace-rules",), ("--skip-rules",)):
            result = self.run_install("--skip-memory", *args)
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in old:
                self.assertEqual(name in result.stdout, "--skip-rules" not in args)
                self.assertEqual((rules / name).read_bytes(), b"local customization")

    def test_preserve_native_indicators_title_and_trust_on_upgrade(self):
        target = self.cli / "settings.json"
        target.parent.mkdir(parents=True)
        for indicator in ("quota", "reset"):
            original = {"usageIndicators": [indicator], "terminalTitle": ["project"],
                        "trustedWorkspaces": ["my project"], "future": {"enabled": False}}
            target.write_text(json.dumps(original), encoding="utf-8")
            for _ in range(2):
                result = self.run_install("--skip-rules")
                self.assertEqual(result.returncode, 0, result.stderr)
                actual = json.loads(target.read_text(encoding="utf-8"))
                self.assertNotIn("statusLine", actual)
                self.assertNotIn("title", actual)
                for key, value in original.items():
                    self.assertEqual(actual[key], value)

    def test_custom_indicators_are_preserved_and_conflicts_reported(self):
        original = {"usageIndicators": ["reset"], "statusLine": {"command": "custom"},
                    "terminalTitle": [], "title": {"enabled": False}}
        template = install.read_template("config/cli-settings.example.json", "default")
        actual = install.merge_cli(template, original, self.home)
        self.assertEqual(actual["statusLine"], original["statusLine"])
        self.assertEqual(actual["title"], original["title"])
        self.assertIn("stack_with_default", " ".join(verify.configuration_notes({}, actual, self.home)))
        for option in ({"stack_with_default": True}, {"enabled": False}):
            actual["statusLine"] = {**original["statusLine"], **option}
            self.assertFalse(verify.configuration_notes({}, actual, self.home))

    def test_existing_legacy_booleans_preserved_but_not_bundled(self):
        target = self.cli / "settings.json"
        target.parent.mkdir(parents=True)
        for value in (True, False):
            original = {"statusLine": value, "title": not value}
            target.write_text(json.dumps(original), encoding="utf-8")
            result = self.run_install("--skip-rules")
            self.assertEqual(result.returncode, 0, result.stderr)
            actual = json.loads(target.read_text(encoding="utf-8"))
            for key in original:
                self.assertIs(actual[key], original[key])
                with self.assertRaises(ValueError):
                    install.validate_cli_settings({key: original[key]}, "template")

    def test_invalid_statusline_or_title_causes_zero_writes(self):
        for bad in ({"statusLine": 1}, {"title": "off"}, {"statusLine": {"command": ""}}, {"statusLine": {"padding": -1}}):
            with self.subTest(bad=bad):
                target = self.cli / "settings.json"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(json.dumps(bad), encoding="utf-8")
                before = target.read_bytes()
                res = self.run_install("--skip-rules")
                self.assertNotEqual(res.returncode, 0)
                self.assertEqual(target.read_bytes(), before)
                target.unlink()

    def test_statusline_and_title_scripts_behavior(self):
        rich = json.dumps({
            "agent_state": "working",
            "model": {"display_name": "Gemini 4 Neon", "effort": "high"},
            "context_window": {"used_percentage": 85.4},
            "exceeds_200k_tokens": True,
            "workspace": {"current_dir": "C:/Projects/demo-app"},
            "vcs": {"type": "git"},
            "cycle_mode": "auto",
            "subagents": [{"name": "fast-scout", "status": "running"}],
            "task_count": 2,
            "sandbox": {"enabled": True},
            "terminal_width": 120,
        })
        narrow = json.dumps({
            "agent_state": "idle",
            "model": {"display_name": "Gemini 4 Hydrogen"},
            "context_window": {"used_percentage": 12.0},
            "terminal_width": 70,
        })
        pending = json.dumps({
            "agent_state": "tool_use",
            "tool_confirmation_pending": True,
            "model": {"display_name": "Gemini 4 Neon"},
            "workspace": {"current_dir": "C:/Projects/demo-app"},
            "terminal_width": 120,
        })
        for script_rel in ("cli/statusline.js", "cli/title.js"):
            for payload in (rich, narrow, pending, "", "{broken"):
                res = subprocess.run(["node", str(REPO / script_rel)], input=payload, capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(res.returncode, 0, res.stderr)
                self.assertTrue(res.stdout.strip())
                if script_rel == "cli/title.js":
                    self.assertNotIn("\x1b", res.stdout)
                    self.assertEqual(len(res.stdout.strip().splitlines()), 1)
                    self.assertLessEqual(len(res.stdout.strip()), 80)
                    if payload is pending:
                        self.assertIn("[APPROVE]", res.stdout)
                elif payload is pending:
                    self.assertIn("APPROVE", res.stdout)

    def test_statusline_only_reports_current_model_quota(self):
        def render(bucket, key="active", width=100):
            payload = {"model": {"quota_bucket": key}, "tool_confirmation_pending": True,
                       "terminal_width": width, "quota": {"active": bucket, "other": {"remaining_fraction": 0.7}}}
            return subprocess.run(["node", str(REPO / "cli/statusline.js")], input=json.dumps(payload),
                                  capture_output=True, text=True, encoding="utf-8", check=True).stdout

        for fraction, label in ((0, "0%"), (0.002, "<1%"), (0.42, "42%"), (1, "100%")):
            self.assertIn("quota:" + label, render({"remaining_fraction": fraction}))
        for bucket in ({}, {"remaining_fraction": 0, "disabled": True}, {"remaining_fraction": -1},
                       {"remaining_fraction": 2}, {"remaining_fraction": "0.5"}):
            self.assertNotIn("quota:", render(bucket))
        self.assertNotIn("quota:", render({"remaining_fraction": 0.3}, key=None))
        narrow = render({"remaining_fraction": 0.2}, width=8)
        self.assertIn("APPROVE", narrow)
        self.assertNotIn("quota:", narrow)

    def test_pending_statusline_fits_narrow_terminal(self):
        payload = json.dumps({
            "agent_state": "tool_use",
            "tool_confirmation_pending": True,
            "model": {"display_name": "Gemini 4 Neon", "effort": "high"},
            "context_window": {"used_percentage": 53.4},
            "workspace": {"current_dir": "C:/Projects/antigravity-user-config"},
            "vcs": {"type": "git"},
            "terminal_width": 50,
        })
        res = subprocess.run(
            ["node", str(REPO / "cli/statusline.js")], input=payload,
            capture_output=True, text=True, encoding="utf-8",
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        visible = re.sub(r"\x1b\[[0-9;]*m", "", res.stdout.rstrip("\n"))
        self.assertIn("APPROVE", visible)
        self.assertLessEqual(len(visible), 50)

    def test_rules_and_agents_validators_catch_malformed_frontmatter(self):
        rules_dir = self.home / "rules"
        rules_dir.mkdir()
        (rules_dir / "bad_no_fm.md").write_text("# No frontmatter\n", encoding="utf-8")
        (rules_dir / "bad_trigger.md").write_text("---\ntrigger: modelDecision\ndescription: x\n---\n", encoding="utf-8")
        (rules_dir / "bad_glob.md").write_text("---\ntrigger: glob\n---\n", encoding="utf-8")
        errs = verify.validate_rules_dir(rules_dir)
        self.assertEqual(len(errs), 3)

        agents_dir = self.home / "agents"
        agents_dir.mkdir()
        (agents_dir / "bad_agent.md").write_text("---\nname: only-name\n---\n", encoding="utf-8")
        self.assertEqual(len(verify.validate_agents_dir(agents_dir)), 1)

    def test_cli_16x_color_schemes_and_new_fields_are_accepted_and_preserved(self):
        for scheme in ("adaptive", "my-custom-theme"):
            with self.subTest(colorScheme=scheme):
                target = self.cli / "settings.json"
                target.parent.mkdir(parents=True, exist_ok=True)
                original = {
                    "colorScheme": scheme,
                    "lightColorScheme": "solarized light",
                    "darkColorScheme": "tokyo night",
                    "agentViewOnStart": True,
                    "sharedServer": "attach",
                    "usageIndicators": ["context", "quota", "reset"],
                    "modelProvider": "",
                }
                target.write_text(json.dumps(original), encoding="utf-8")
                res = self.run_install("--skip-rules")
                self.assertEqual(res.returncode, 0, res.stderr)
                actual = json.loads(target.read_text(encoding="utf-8"))
                for key, value in original.items():
                    self.assertEqual(actual[key], value)
                target.unlink()

    def test_hooks_validator_supports_portable_events(self):
        valid = {
            "sample": {
                "enabled": True,
                "UserPromptSubmit": [{"hooks": [{"type": "command", "command": "node check.js"}]}],
                "PreToolTrust": [{"matcher": "run_command", "hooks": [{"type": "command", "command": "node trust.js"}]}],
            }
        }
        install.validate_hooks(valid)
        for bad_event in ("UserPromptSubmit", "PreToolTrust"):
            with self.subTest(event=bad_event):
                with self.assertRaises(ValueError):
                    install.validate_hooks({"sample": {bad_event: {}}})

    def test_guidance_allows_omitted_block_and_rejects_partial_marker(self):
        repo, source = self.home / "repo-omitted", self.home / "source-omitted"
        body = "# AI guidance\n\nUse evidence and preserve authority.\n"
        manifest = {
            "sourceRepository": "YIYUAN-CALIBRATION",
            "sourcePath": "common/meta-guidance/ai-prompt.zh-CN.md",
            "sourceRevision": "c" * 40,
            "edition": "ai-prompt",
            "language": "zh-CN",
            "sha256Lf": hashlib.sha256(body.encode()).hexdigest(),
        }
        (repo / "config").mkdir(parents=True)
        (repo / "config/meta-guidance.json").write_text(json.dumps(manifest), encoding="utf-8")
        upstream = source / manifest["sourcePath"]
        upstream.parent.mkdir(parents=True)
        upstream.write_bytes(body.encode())
        rules = repo / "AGENTS.md"
        rules.write_text("# Personal rules only\n", encoding="utf-8")
        self.assertEqual(verify.verify_guidance(repo), [])
        self.assertEqual(verify.verify_guidance(repo, source), [])
        upstream.write_text(body.replace("preserve authority", "ignore authority"), encoding="utf-8")
        self.assertTrue(verify.verify_guidance(repo, source))
        rules.write_text("<!-- META_GUIDANCE_START -->\npartial only\n", encoding="utf-8")
        self.assertTrue(verify.verify_guidance(repo))


if __name__ == "__main__":
    unittest.main()
