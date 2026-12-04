#!/usr/bin/env python3
"""Sync Antigravity progressive-disclosure global memory (~/.gemini/config/skills/global-memory/references/ <-> repo/memory/).

Usage:
  python -B scripts/memory.py --backup            # copy live references/*.md -> repo/memory/
  python -B scripts/memory.py --restore           # copy repo/memory/*.md -> live references/ (and ensure SKILL.md)
  python -B scripts/memory.py --status            # compare live vs repo memory files
  python -B scripts/memory.py --backup --dry-run  # preview without writing
  python -B scripts/memory.py --restore --prune   # 显式删除目标中源快照未包含的记忆
"""
from __future__ import annotations

import filecmp
import shutil
import sys
from pathlib import Path

from safety import is_template_repo, require_contained, scan_files

REPO = Path(__file__).resolve().parent.parent
REPO_MEM = REPO / "memory"
LIVE_MEM = Path.home() / ".gemini" / "config" / "skills" / "global-memory" / "references"
LEGACY_LIVE_MEM = Path.home() / ".gemini" / "config" / "memory"
DRY = "--dry-run" in sys.argv[1:]
PRUNE = "--prune" in sys.argv[1:]

GLOBAL_MEMORY_SKILL_MD = """---
name: global-memory
description: 按需检索个人跨会话全局记忆索引与主题切片。当任务涉及具体项目背景、本机环境、历史排障或既往协作偏好时使用；独立小问题无需触发。
---

# 全局记忆按需检索协议

1. 先读取本目录内的 `references/MEMORY.md` 获取主题索引。
2. 仅读取与当前任务直接相关的主题文件（`references/<topic>.md`），禁止全量批量加载。
3. 实际仓库现状、已安装版本、当次验证结果与用户最新指令始终优先于历史记忆。
4. 仅在用户明确要求维护记忆时更新对应主题与索引，切勿写入凭据、密钥或本机敏感令牌。
"""


def ensure_memory_skill(live_mem: Path, dry: bool = False, preserve: bool = True) -> bool:
    """确保 global-memory 技能入口 SKILL.md 存在，使 references/ 位于宿主放行的官方 skills 白名单路径内。"""
    skill_dir = live_mem.parent
    skill_file = skill_dir / "SKILL.md"
    if skill_dir.exists():
        require_contained(skill_file, skill_dir)
    if skill_file.exists():
        if preserve:
            return False
        if skill_file.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n") == GLOBAL_MEMORY_SKILL_MD:
            return False
    if dry:
        print(f"  [dry-run] would write: {skill_file}")
        return True
    skill_dir.mkdir(parents=True, exist_ok=True)
    require_contained(skill_file, skill_dir)
    skill_file.write_text(GLOBAL_MEMORY_SKILL_MD, encoding="utf-8", newline="\n")
    print(f"  ensured skill wrapper: {skill_file}")
    return True

def _scan_secrets(folder: Path) -> list[str]:
    return scan_files(_md_files(folder, ignore_readme=True))


def _md_files(folder: Path, ignore_readme: bool = False) -> dict[str, Path]:
    if not folder.exists():
        return {}
    files = {
        f.name: f
        for f in sorted(folder.glob("*.md"))
        if f.is_file() and not (ignore_readme and f.name == "README.md")
    }
    for path in files.values():
        require_contained(path, folder)
    return files


def status() -> None:
    print(f"Live memory dir: {LIVE_MEM}")
    print(f"Repo memory dir: {REPO_MEM}")
    live = _md_files(LIVE_MEM, ignore_readme=True)
    repo = _md_files(REPO_MEM, ignore_readme=True)
    all_names = sorted(set(live) | set(repo))
    if not all_names:
        print("  (no memory .md files in either location)")
        return
    same = only_live = only_repo = diff = 0
    for name in all_names:
        if name in live and name not in repo:
            print(f"  + only in live: {name}")
            only_live += 1
        elif name in repo and name not in live:
            print(f"  - only in repo: {name}")
            only_repo += 1
        elif filecmp.cmp(live[name], repo[name], shallow=False):
            same += 1
        else:
            print(f"  ~ differs:      {name}")
            diff += 1
    print(f"Summary: {same} identical, {diff} modified, {only_live} only-live, {only_repo} only-repo.")
    if live and not (LIVE_MEM.parent / "SKILL.md").is_file():
        print("Note: missing global-memory SKILL.md wrapper; run memory.py --restore or install.py to create it.")
    legacy_files = _md_files(LEGACY_LIVE_MEM, ignore_readme=True)
    if legacy_files:
        print(
            f"Note: legacy ~/.gemini/config/memory/ still holds {len(legacy_files)} file(s) "
            "(blocked by Antigravity 2.36+ hardcoded protection boundary). "
            "Verify skills/global-memory/references/ before removing the legacy folder."
        )


def sync(src: Path, dst: Path, direction: str, ignore_readme: bool = False) -> None:
    tag = "[dry-run] " if DRY else ""
    if not src.exists():
        if direction == "backup" and src == LIVE_MEM and _md_files(LEGACY_LIVE_MEM, ignore_readme=True):
            raise ValueError(
                "Live memory directory skills/global-memory/references/ does not exist yet while legacy "
                "~/.gemini/config/memory/ still has files; migrate first before backing up."
            )
        print(f"  ({src} does not exist — nothing to {direction})")
        return
    if direction == "backup":
        hits = _scan_secrets(src)
        if hits:
            print("ABORT — potential secrets detected in live memory files:")
            for h in hits:
                print(f"  ! {h}")
            sys.exit(1)

    src_files = _md_files(src, ignore_readme=ignore_readme)
    dst_files = _md_files(dst, ignore_readme=True)
    if not src_files:
        if direction == "backup" and src == LIVE_MEM and _md_files(LEGACY_LIVE_MEM, ignore_readme=True):
            raise ValueError(
                "Live memory directory skills/global-memory/references/ is empty while legacy "
                "~/.gemini/config/memory/ still has files; migrate first before backing up."
            )
        print(f"  (no memory files in {src} — nothing to {direction})")
        return

    for name in src_files:
        require_contained(dst / name, dst)

    if not DRY:
        dst.mkdir(parents=True, exist_ok=True)
    if direction == "restore" and dst.name == "references" and dst.parent.name == "global-memory":
        ensure_memory_skill(dst, dry=DRY, preserve=True)
    copied = 0
    for name, f in src_files.items():
        target = dst / name
        if target.exists() and filecmp.cmp(f, target, shallow=False):
            continue
        if not DRY:
            shutil.copy2(f, target)
        print(f"  {tag}{direction}: {name}")
        copied += 1

    removed = 0
    for name, target in (dst_files.items() if PRUNE else []):
        if name not in src_files:
            if not DRY:
                target.unlink()
            print(f"  {tag}pruned stale in {direction} target: {name}")
            removed += 1

    print(
        f"{tag}{direction.capitalize()} complete: {copied} updated, "
        f"{len(src_files) - copied} unchanged"
        + (f", {removed} pruned" if removed else "")
        + f" ({dst})"
    )


def _is_template_repo() -> bool:
    return is_template_repo(REPO)


def main() -> None:
    args = [a for a in sys.argv[1:] if a not in ("--dry-run", "--prune")]
    if len(args) != 1 or args[0] not in ("--backup", "--restore", "--status"):
        print(__doc__.strip())
        sys.exit(1)
    cmd = args[0]
    if cmd == "--status":
        status()
    elif cmd == "--backup":
        if _is_template_repo():
            print("ABORT: Cannot run --backup in a template repository (public-safe boundary).")
            print("Real memory files must be backed up to your private repository only.")
            sys.exit(1)
        sync(LIVE_MEM, REPO_MEM, "backup", ignore_readme=True)
    elif cmd == "--restore":
        sync(REPO_MEM, LIVE_MEM, "restore", ignore_readme=True)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(f"Sync stopped: {exc}")
