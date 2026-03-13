#!/usr/bin/env bash
set -euo pipefail

SKILL_NAME="${1:-notebooklm-obsidian-loop}"
TARGET="$HOME/.claude/skills/$SKILL_NAME"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

mkdir -p "$TARGET"
cp -R "$SCRIPT_DIR"/* "$TARGET"

echo ">> Installed to $TARGET"
echo ">> Set these env vars in your shell profile:"
echo "export OBSIDIAN_VAULT_PATH=/absolute/path/to/your/vault"
echo "export NOTEBOOKLM_DEFAULT_NOTEBOOK='My Research'"
echo "export NOTEBOOKLM_ASK_CMD='python \"$TARGET/scripts/bridge.py\" ask --notebook \"{notebook}\" --question \"{question}\"'"
echo "export NOTEBOOKLM_IMPORT_CMD='python \"$TARGET/scripts/bridge.py\" import --notebook \"{notebook}\" --file \"{file}\"'"
