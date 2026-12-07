#!/usr/bin/env bash
#   ./install.sh               fumi を ~/.local/bin にリンクする
#   ./install.sh --uninstall   ~/.local/bin のリンクを外す
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/fumi"
LINK="$HOME/.local/bin/fumi"

case "${1:-}" in
  "")
    mkdir -p "$(dirname "$LINK")"
    if [[ -e "$LINK" && ! -L "$LINK" ]]; then
      echo "error: $LINK はリンクではありません" >&2
      exit 1
    fi
    ln -sfn "$SRC" "$LINK"
    echo "linked   $LINK -> $SRC"
    ;;
  --uninstall)
    if [[ -L "$LINK" && "$(readlink "$LINK")" == "$SRC" ]]; then
      rm "$LINK"
      echo "removed  $LINK"
    fi
    ;;
  *) sed -n '2,3p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' >&2; exit 2 ;;
esac
