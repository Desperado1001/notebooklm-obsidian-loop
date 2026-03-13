---
name: notebooklm-obsidian-loop
description: Use NotebookLM as a source-grounded research engine and Obsidian as long-term memory. Query NotebookLM through a local bridge command, convert results into structured Obsidian notes, and export Obsidian notes back into NotebookLM for iterative research.
---

# NotebookLM ↔ Obsidian Loop Skill

## What this skill is for

Use this skill when the user wants any of the following:
- query NotebookLM from Claude Code and save the result into Obsidian
- export Obsidian notes back into NotebookLM as sources
- maintain a research loop across raw sources, structured notes, and follow-up questions
- create project notes, concept notes, or daily research logs from NotebookLM answers

This skill assumes **local Claude Code**. It is designed for a skill directory such as:
- `~/.claude/skills/notebooklm-obsidian-loop/`

This skill does **not** bundle an official NotebookLM API. NotebookLM access is delegated to a configurable local bridge command because current community solutions are typically unofficial wrappers, browser automation, or MCP/CLI tools.

## Required environment

At minimum:
- Python 3.10+
- an Obsidian vault on local disk
- one working local NotebookLM bridge command

Set these environment variables before using the skill:

- `OBSIDIAN_VAULT_PATH`
  - absolute path to your Obsidian vault
- `NOTEBOOKLM_ASK_CMD`
  - shell command template used to ask NotebookLM
  - must include `{question}` and may include `{notebook}`
- `NOTEBOOKLM_IMPORT_CMD`
  - shell command template used to import a file into NotebookLM
  - must include `{file}` and may include `{notebook}`

Optional:
- `OBSIDIAN_DAILY_FOLDER` default: `Daily`
- `OBSIDIAN_CONCEPTS_FOLDER` default: `Concepts`
- `OBSIDIAN_PROJECTS_FOLDER` default: `Projects`
- `NOTEBOOKLM_DEFAULT_NOTEBOOK` default notebook identifier

## Bridge command contract

This skill wraps an external NotebookLM integration. That integration can be based on:
- `notebooklm-py`
- `notebooklm-mcp-cli`
- your own Playwright/FastAPI wrapper
- any other local tool

The bridge command only needs to obey these simple conventions:

### Ask command
The value in `NOTEBOOKLM_ASK_CMD` should print the answer to stdout.

Example shape:
```bash
python /path/to/your_bridge.py ask --notebook "{notebook}" --question "{question}"
```

### Import command
The value in `NOTEBOOKLM_IMPORT_CMD` should import the given file and print a success message to stdout.

Example shape:
```bash
python /path/to/your_bridge.py import --notebook "{notebook}" --file "{file}"
```

## Files in this skill

- `scripts/obsidian_loop.py`
  - main command entrypoint
- `scripts/notebooklm_bridge.py`
  - bridge wrapper around the external NotebookLM command templates
- `templates/concept_note.md`
  - Obsidian concept note template
- `templates/project_note.md`
  - Obsidian project note template
- `README.md`
  - installation and examples

## Standard workflow

### 1. Preflight
Run:
```bash
python scripts/obsidian_loop.py preflight
```

### 2. Ask NotebookLM and create an Obsidian note
For a concept:
```bash
python scripts/obsidian_loop.py ask-and-save \
  --notebook "my-notebook" \
  --question "What does my embedded Linux notebook say about U-Boot env recovery?" \
  --note-type concept \
  --title "U-Boot env recovery"
```

For a project log:
```bash
python scripts/obsidian_loop.py ask-and-save \
  --notebook "my-project-notebook" \
  --question "Summarize the key constraints and next actions for the CLI MVP" \
  --note-type project \
  --title "CLI MVP constraints and next actions"
```

### 3. Export an Obsidian note back into NotebookLM
```bash
python scripts/obsidian_loop.py export-note \
  --note "Projects/CLI MVP constraints and next actions.md" \
  --notebook "my-project-notebook"
```

### 4. Append a research summary to today’s daily note
```bash
python scripts/obsidian_loop.py append-daily \
  --heading "NotebookLM research" \
  --text "Captured findings on U-Boot recovery and linked them to the boot-debug project."
```

## Agent behavior guidance

When this skill is relevant, follow this sequence:
1. Run preflight if the environment has not been validated in the current session.
2. Use `ask-and-save` for source-grounded research that should become long-term knowledge.
3. Prefer `note-type concept` for reusable ideas, patterns, or explanations.
4. Prefer `note-type project` for decision logs, plans, and task-oriented synthesis.
5. When the user wants iteration, export the refined note back into NotebookLM using `export-note`.
6. If the NotebookLM bridge is missing or fails, state that clearly and continue with Obsidian-only note creation if useful.

## What to avoid

- Do not claim this skill uses an official NotebookLM API.
- Do not silently invent NotebookLM results if the bridge command fails.
- Do not overwrite an existing note unless the user clearly asked for replacement.
- Do not export low-quality scratch notes back into NotebookLM unless the user wants rough notes imported.

## Recommended note taxonomy

- `Concepts/` for distilled reusable knowledge
- `Projects/` for active work, decisions, constraints, next steps
- `Daily/` for chronological logs and summaries
- `Inbox/` for raw captures before refinement

## Success criteria

A good run of this skill should leave behind:
- a source-grounded NotebookLM answer
- a structured Obsidian note with metadata
- cross-links or follow-up prompts suitable for the next iteration
