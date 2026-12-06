#!/usr/bin/env bash
set -euo pipefail

# flaky-hunter installer
# Copies the skill files into detected or specified agent skill directories.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_NAME="flaky-hunter"

DRY_RUN=0
FORCE=0
TARGET_AGENT=""
PROJECT_DIR=""
HOME_DIR="${HOME:-}"

usage() {
  cat <<EOF
Usage: ./install.sh [OPTIONS]

Install the $SKILL_NAME skill into supported coding agent directories.

Options:
  --agent <name>    Install only for one agent: claude, codex, cursor, gemini, antigravity
  --project [dir]   Install into project-local skill directories (default: current directory)
  --home <dir>      Override HOME directory for global installs (useful for testing)
  --dry-run         Show what would be installed without writing files
  --force           Overwrite existing destination if it already exists
  -h, --help        Show this help message

Supported agents and paths:
  claude       ~/.claude/skills/$SKILL_NAME/       or <project>/.claude/skills/$SKILL_NAME/
  codex        ~/.codex/skills/$SKILL_NAME/        or <project>/.codex/skills/$SKILL_NAME/
  cursor       ~/.cursor/skills/$SKILL_NAME/       or <project>/.cursor/skills/$SKILL_NAME/
  gemini       ~/.gemini/skills/$SKILL_NAME/       or <project>/.gemini/skills/$SKILL_NAME/
  antigravity  (project only)                         <project>/.agent/skills/$SKILL_NAME/
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --agent)
      if [[ $# -lt 2 || -z "${2:-}" ]]; then
        echo "Error: --agent requires a value." >&2
        exit 2
      fi
      TARGET_AGENT="$2"
      shift 2
      ;;
    --project)
      if [[ $# -gt 1 && "${2:-}" != --* ]]; then
        PROJECT_DIR="$2"
        shift 2
      else
        PROJECT_DIR="$(pwd)"
        shift
      fi
      ;;
    --home)
      if [[ $# -lt 2 || -z "${2:-}" ]]; then
        echo "Error: --home requires a directory path." >&2
        exit 2
      fi
      HOME_DIR="$2"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --force)
      FORCE=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Error: Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ -n "$TARGET_AGENT" ]]; then
  case "$TARGET_AGENT" in
    claude|codex|cursor|gemini|antigravity) ;;
    *)
      echo "Error: Unsupported agent '$TARGET_AGENT'. Expected: claude, codex, cursor, gemini, antigravity." >&2
      exit 2
      ;;
  esac
fi

if [[ ! -f "$SCRIPT_DIR/SKILL.md" ]]; then
  echo "Error: SKILL.md not found in $SCRIPT_DIR. Run this script from the flaky-hunter repository." >&2
  exit 1
fi

declare -a DESTS=()

add_dest_if_present() {
  local base_dir="$1"
  local rel_skill_dir="$2"
  local label="$3"
  if [[ -d "$base_dir" ]]; then
    DESTS+=("$rel_skill_dir|$label")
  fi
}

if [[ -n "$PROJECT_DIR" ]]; then
  if [[ ! -d "$PROJECT_DIR" ]]; then
    echo "Error: Project directory does not exist: $PROJECT_DIR" >&2
    exit 1
  fi
  if [[ -n "$TARGET_AGENT" ]]; then
    case "$TARGET_AGENT" in
      claude)      DESTS+=("$PROJECT_DIR/.claude/skills/$SKILL_NAME|Claude Code (project)") ;;
      codex)       DESTS+=("$PROJECT_DIR/.codex/skills/$SKILL_NAME|Codex CLI (project)") ;;
      cursor)      DESTS+=("$PROJECT_DIR/.cursor/skills/$SKILL_NAME|Cursor (project)") ;;
      gemini)      DESTS+=("$PROJECT_DIR/.gemini/skills/$SKILL_NAME|Gemini CLI (project)") ;;
      antigravity) DESTS+=("$PROJECT_DIR/.agent/skills/$SKILL_NAME|Antigravity IDE (project)") ;;
    esac
  else
    add_dest_if_present "$PROJECT_DIR/.claude" "$PROJECT_DIR/.claude/skills/$SKILL_NAME" "Claude Code (project)"
    add_dest_if_present "$PROJECT_DIR/.codex"  "$PROJECT_DIR/.codex/skills/$SKILL_NAME"  "Codex CLI (project)"
    add_dest_if_present "$PROJECT_DIR/.cursor" "$PROJECT_DIR/.cursor/skills/$SKILL_NAME" "Cursor (project)"
    add_dest_if_present "$PROJECT_DIR/.gemini" "$PROJECT_DIR/.gemini/skills/$SKILL_NAME" "Gemini CLI (project)"
    add_dest_if_present "$PROJECT_DIR/.agent"  "$PROJECT_DIR/.agent/skills/$SKILL_NAME"  "Antigravity IDE (project)"
  fi
else
  if [[ -z "$HOME_DIR" || ! -d "$HOME_DIR" ]]; then
    echo "Error: HOME directory is not set or does not exist ('$HOME_DIR'). Use --project or --home." >&2
    exit 1
  fi
  if [[ -n "$TARGET_AGENT" ]]; then
    case "$TARGET_AGENT" in
      claude) DESTS+=("$HOME_DIR/.claude/skills/$SKILL_NAME|Claude Code (global)") ;;
      codex)  DESTS+=("$HOME_DIR/.codex/skills/$SKILL_NAME|Codex CLI (global)") ;;
      cursor) DESTS+=("$HOME_DIR/.cursor/skills/$SKILL_NAME|Cursor (global)") ;;
      gemini) DESTS+=("$HOME_DIR/.gemini/skills/$SKILL_NAME|Gemini CLI (global)") ;;
      antigravity)
        echo "Error: Antigravity IDE uses a project-local path (.agent/skills/$SKILL_NAME/). Re-run with --project." >&2
        exit 2
        ;;
    esac
  else
    add_dest_if_present "$HOME_DIR/.claude" "$HOME_DIR/.claude/skills/$SKILL_NAME" "Claude Code (global)"
    add_dest_if_present "$HOME_DIR/.codex"  "$HOME_DIR/.codex/skills/$SKILL_NAME"  "Codex CLI (global)"
    add_dest_if_present "$HOME_DIR/.cursor" "$HOME_DIR/.cursor/skills/$SKILL_NAME" "Cursor (global)"
    add_dest_if_present "$HOME_DIR/.gemini" "$HOME_DIR/.gemini/skills/$SKILL_NAME" "Gemini CLI (global)"
  fi
fi

if [[ -z "${DESTS[*]-}" ]]; then
  echo "No supported agent directories detected." >&2
  echo "Specify one explicitly with --agent <claude|codex|cursor|gemini|antigravity> (and --project for Antigravity IDE)." >&2
  exit 1
fi

copy_skill_files() {
  local dest="$1"
  mkdir -p "$dest"
  cp "$SCRIPT_DIR/SKILL.md" "$dest/"
  cp "$SCRIPT_DIR/LICENSE" "$dest/"
  cp -R "$SCRIPT_DIR/references" "$dest/"
  cp -R "$SCRIPT_DIR/scripts" "$dest/"
  cp -R "$SCRIPT_DIR/examples" "$dest/"
  if [[ -f "$dest/scripts/repro-loop.sh" ]]; then
    chmod +x "$dest/scripts/repro-loop.sh" 2>/dev/null || true
  fi
}

overwrite_skill_files() {
  local dest="$1"
  local parent_dir
  parent_dir="$(dirname "$dest")"
  mkdir -p "$parent_dir"
  local staging
  staging="$(mktemp -d "${parent_dir}/.${SKILL_NAME}.tmp.XXXXXX")"
  copy_skill_files "$staging"
  rm -rf "$dest"
  mv "$staging" "$dest"
}

for entry in ${DESTS[@]+"${DESTS[@]}"}; do
  dest="${entry%%|*}"
  label="${entry#*|}"

  if [[ -e "$dest" ]]; then
    if [[ "$FORCE" -eq 1 ]]; then
      if [[ "$DRY_RUN" -eq 1 ]]; then
        echo "[dry-run] Would overwrite $label at: $dest"
      else
        overwrite_skill_files "$dest"
        echo "Updated $label at: $dest"
      fi
    else
      if [[ "$DRY_RUN" -eq 1 ]]; then
        echo "[dry-run] Would skip existing $label at: $dest (use --force to overwrite)"
      elif [[ -t 0 ]]; then
        read -r -p "$label already exists at $dest. Overwrite? [y/N] " reply
        if [[ "$reply" =~ ^[Yy]$ ]]; then
          overwrite_skill_files "$dest"
          echo "Updated $label at: $dest"
        else
          echo "Skipped $label at: $dest"
        fi
      else
        echo "Skipped existing $label at: $dest (re-run with --force to overwrite)"
      fi
    fi
  else
    if [[ "$DRY_RUN" -eq 1 ]]; then
      echo "[dry-run] Would install $label to: $dest"
    else
      copy_skill_files "$dest"
      echo "Installed $label to: $dest"
    fi
  fi
done

