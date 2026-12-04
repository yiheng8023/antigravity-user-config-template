#!/usr/bin/env python3
"""Sync Antigravity progressive-disclosure global memory (~/.gemini/config/skills/global-memory/references/ <-> repo/memory/).

Usage:
  python -B scripts/memory.py --backup            # copy live references/*.md -> repo/memory/
  python -B scripts/memory.py --restore           # migrate legacy memory or restore repo snapshot; repair SKILL.md
  python -B scripts/memory.py --status            # compare live vs repo memory files
  python -B scripts/memory.py --backup --dry-run  # preview without writing
  python -B scripts/memory.py --restore --prune   # 显式删除目标中源快照未包含的记忆
"""
from __future__ import annotations

import filecmp
import re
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


def ensure_memory_skill(live_mem: Path, dry: bool = False) -> None:
    """为已有或本次将写入的索引补建技能入口。"""
    skill_dir = live_mem.parent
    skill_file = skill_dir / "SKILL.md"
    require_contained(skill_file, skill_dir)
    if skill_file.is_file():
        return
    if skill_file.exists() or skill_file.is_symlink():
        raise ValueError("Expected a file at global-memory/SKILL.md")
    if dry:
        print(f"  [dry-run] would write: {skill_file}")
        return
    skill_dir.mkdir(parents=True, exist_ok=True)
    with skill_file.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(GLOBAL_MEMORY_SKILL_MD)
    print(f"  ensured skill wrapper: {skill_file}")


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


def linked_topics(index: str) -> set[str]:
    return set(re.findall(
        r"\]\((?:[^)\s#]*/)?([A-Za-z0-9._\-]+\.md)(?:#[^)\s]*)?\)",
        index,
    ))


def pending_legacy(legacy: dict[str, Path], live: dict[str, Path]) -> list[str]:
    return [
        name for name, source in legacy.items()
        if name not in live or not filecmp.cmp(source, live[name], shallow=False)
    ]


def populate_live_memory(repo_mem: Path, live_mem: Path, legacy_mem: Path, dry: bool) -> bool:
    """补齐新目录，按新目录、旧目录、仓库快照的优先级保留内容。"""
    require_contained(repo_mem, repo_mem.parent)
    require_contained(live_mem, legacy_mem.parent)
    require_contained(legacy_mem, legacy_mem.parent)
    existing = _md_files(live_mem, ignore_readme=True)
    legacy = _md_files(legacy_mem, ignore_readme=True)
    sources = _md_files(repo_mem, ignore_readme=True) | legacy
    for name in pending_legacy(legacy, existing):
        if name in existing:
            print(f"  legacy memory conflict: {name}; kept both versions, reconcile before backup")
    for name in sources.keys() - existing.keys():
        require_contained(live_mem / name, live_mem)
    for name, source in sources.items():
        if name in existing:
            continue
        if dry:
            print(f"  [dry-run] would install memory: {name}")
            continue
        target = live_mem / name
        live_mem.mkdir(parents=True, exist_ok=True)
        with source.open("rb") as source_stream:
            target_stream = target.open("xb")
            try:
                with target_stream:
                    shutil.copyfileobj(source_stream, target_stream)
            except OSError:
                target.unlink(missing_ok=True)
                raise
        print(f"  installed memory: {name}")
    index = existing.get("MEMORY.md") or sources.get("MEMORY.md")
    has_index = index is not None and bool(index.read_text(encoding="utf-8-sig").strip())
    if has_index:
        ensure_memory_skill(live_mem, dry=dry)
    elif existing or sources:
        print("  missing or empty global-memory index MEMORY.md; add it before using the skill")
    return has_index


def live_memory_notes(live_mem: Path, legacy_mem: Path) -> list[str]:
    require_contained(live_mem, legacy_mem.parent)
    require_contained(legacy_mem, legacy_mem.parent)
    live = _md_files(live_mem, ignore_readme=True)
    legacy = _md_files(legacy_mem, ignore_readme=True)
    notes = []
    index = live.get("MEMORY.md")
    if live and (index is None or not index.read_text(encoding="utf-8-sig").strip()):
        notes.append("global-memory references have a missing or empty MEMORY.md.")
    elif live and not (live_mem.parent / "SKILL.md").is_file():
        notes.append("global-memory references exist without SKILL.md; run memory.py --restore to restore the skill wrapper.")
    if legacy:
        pending = pending_legacy(legacy, live)
        notes.append(
            f"Legacy ~/.gemini/config/memory/ still holds {len(legacy)} file(s); "
            f"{len(pending)} missing or different in the new directory. "
            "Run install.py to migrate, then reconcile differences before backing up."
        )
    return notes


def status() -> None:
    print(f"Live memory dir: {LIVE_MEM}")
    print(f"Repo memory dir: {REPO_MEM}")
    notes = live_memory_notes(LIVE_MEM, LEGACY_LIVE_MEM)
    for note in notes:
        print(f"Note: {note}")
    live = _md_files(LIVE_MEM, ignore_readme=True)
    repo = _md_files(REPO_MEM, ignore_readme=True)
    all_names = sorted(set(live) | set(repo))
    if not all_names:
        if not notes:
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


def sync(src: Path, dst: Path, direction: str, ignore_readme: bool = False) -> None:
    tag = "[dry-run] " if DRY else ""
    src_files = _md_files(src, ignore_readme=ignore_readme)
    if direction == "backup":
        if src == LIVE_MEM:
            legacy = _md_files(LEGACY_LIVE_MEM, ignore_readme=True)
            pending = pending_legacy(legacy, src_files)
            if pending:
                raise ValueError(
                    "Unresolved legacy memory; run install.py and reconcile before backup: "
                    + ", ".join(pending)
                )
        hits = scan_files(src_files)
        if hits:
            print("ABORT — potential secrets detected in live memory files:")
            for h in hits:
                print(f"  ! {h}")
            sys.exit(1)

    if not src_files:
        print(f"  (no memory files in {src} — nothing to {direction})")
        return

    if PRUNE and src in (LIVE_MEM, REPO_MEM):
        index = src_files.get("MEMORY.md")
        index_text = index.read_text(encoding="utf-8-sig") if index is not None else ""
        if not index_text.strip():
            raise ValueError("Prune requires a nonempty source MEMORY.md index")
        missing = linked_topics(index_text) - src_files.keys()
        if missing:
            raise ValueError("Prune source is missing indexed topics: " + ", ".join(sorted(missing)))
    dst_files = _md_files(dst, ignore_readme=True)
    for name in src_files:
        require_contained(dst / name, dst)

    if not DRY:
        dst.mkdir(parents=True, exist_ok=True)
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
    require_contained(REPO_MEM, REPO)
    require_contained(LIVE_MEM, LEGACY_LIVE_MEM.parent)
    require_contained(LEGACY_LIVE_MEM, LEGACY_LIVE_MEM.parent)
    if cmd == "--status":
        status()
    elif cmd == "--backup":
        if _is_template_repo():
            print("ABORT: Cannot run --backup in a template repository (public-safe boundary).")
            print("Real memory files must be backed up to your private repository only.")
            sys.exit(1)
        sync(LIVE_MEM, REPO_MEM, "backup", ignore_readme=True)
    elif cmd == "--restore":
        legacy = _md_files(LEGACY_LIVE_MEM, ignore_readme=True)
        snapshot = _md_files(REPO_MEM, ignore_readme=True)
        if legacy or not snapshot:
            if PRUNE and legacy:
                raise ValueError("Restore with --prune requires archiving legacy memory after reconciliation")
            populate_live_memory(REPO_MEM, LIVE_MEM, LEGACY_LIVE_MEM, DRY)
        else:
            index = snapshot.get("MEMORY.md")
            if index is None or not index.read_text(encoding="utf-8-sig").strip():
                raise ValueError("Memory snapshot is missing a nonempty MEMORY.md index")
            sync(REPO_MEM, LIVE_MEM, "restore", ignore_readme=True)
            ensure_memory_skill(LIVE_MEM, dry=DRY)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError) as exc:
        sys.exit(f"Sync stopped: {exc}")
