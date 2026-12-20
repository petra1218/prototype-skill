#!/usr/bin/env bash
# prototype-design 安装器：把 skills/prototype-design/ 复制到各 Agent 技能目录。幂等：重跑即覆盖更新。
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$SCRIPT_DIR/skills/prototype-design"
SKILL_NAME="prototype-design"
VERSION="$(git -C "$SCRIPT_DIR" describe --tags 2>/dev/null || echo dev)"

target_dir() {
  case "$1" in
    zcode)     echo "$HOME/.agents/skills/$SKILL_NAME" ;;
    claude)    echo "$HOME/.claude/skills/$SKILL_NAME" ;;
    codex)     echo "$HOME/.codex/skills/$SKILL_NAME" ;;
    cursor)    echo "$HOME/.claude/skills/$SKILL_NAME" ;;
    codebuddy) echo "$HOME/.codebuddy/skills/$SKILL_NAME" ;;
    workbuddy) echo "$HOME/.workbuddy/skills/$SKILL_NAME" ;;
    reasonx)   echo "$HOME/.reasonx/skills/$SKILL_NAME" ;;
    *) return 1 ;;
  esac
}

install_to() {
  local agent="$1" dest="$2"
  [ -d "$dest" ] && echo "[$agent] 覆盖安装: $dest" || echo "[$agent] 全新安装: $dest"
  mkdir -p "$(dirname "$dest")"
  rm -rf "$dest"
  cp -r "$SRC" "$dest"
  printf 'Runtime: Markdown\nVersion: %s\n' "$VERSION" > "$dest/runtime.conf"
  [ -f "$dest/SKILL.md" ] || { echo "[$agent] 错误: 安装不完整" >&2; exit 1; }
  echo "[$agent] 完成（版本 $VERSION）"
}

[ -f "$SRC/SKILL.md" ] || { echo "错误: 未找到 $SRC（请在仓库根目录运行）" >&2; exit 1; }

case "${1:-}" in
  --agent=zcode|--agent=claude|--agent=codex|--agent=cursor|--agent=codebuddy|--agent=workbuddy|--agent=reasonx)
    a="${1#--agent=}"; install_to "$a" "$(target_dir "$a")" ;;
  --agent=all)
    for a in zcode claude codex cursor codebuddy workbuddy reasonx; do install_to "$a" "$(target_dir "$a")"; done ;;
  *) echo "用法: ./install.sh --agent=<zcode|claude|codex|cursor|codebuddy|workbuddy|reasonx|all>"; exit 1 ;;
esac
