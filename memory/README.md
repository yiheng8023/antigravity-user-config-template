# Progressive-Disclosure Global Memory (`~/.gemini/config/skills/global-memory/references/`)

This directory holds your curated cross-session memory files (`MEMORY.md` and `<topic>.md`) in your private `antigravity-user-config` repository.

## How it works in Antigravity 2.x
1. Place `MEMORY.md` and topic-specific markdown files (`<topic>.md`) in `memory/` of your private repository.
2. `scripts/install.py` and `scripts/memory.py --restore` install them under `~/.gemini/config/skills/global-memory/references/` alongside a minimal `SKILL.md` wrapper so they remain readable under Antigravity 2.36+'s hardcoded protection boundary on `~/.gemini/config/`.
3. Point `~/.gemini/AGENTS.md` to `~/.gemini/config/skills/global-memory/references/MEMORY.md` for on-demand lookup.
4. Use `python -B scripts/memory.py --backup` and `python -B scripts/memory.py --restore` to synchronize `~/.gemini/config/skills/global-memory/references/` with your private repository.

For an existing installation, see [Upgrade global memory](../config/README.md#upgrade-global-memory--升级全局记忆)
before restoring or pruning.

> **Security Note**: Never commit personal memories or project history to a public template repository. Keep real memory files in your private `antigravity-user-config` repository only.
