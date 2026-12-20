#!/usr/bin/env bash

set -Eeuo pipefail

DOTFILES="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
CONFIG="${XDG_CONFIG_HOME:-$HOME/.config}"
REMOTE=origin
BRANCH=main
MANAGED=(hypr waybar alacritty fastfetch waybar_scripts ai-agents)

command -v rsync >/dev/null || { echo "rsync is required" >&2; exit 1; }
command -v git >/dev/null || { echo "git is required" >&2; exit 1; }

if [[ ! -f "$CONFIG/hypr/hyprland.lua" ]]; then
    echo "Missing active Hyprland Lua config: $CONFIG/hypr/hyprland.lua" >&2
    exit 1
fi

cd "$DOTFILES"

# Bring the current system config into the repository first. Keep repo-only
# files intact; the old main hyprland.conf is removed explicitly below.
for directory in "${MANAGED[@]}"; do
    if [[ -d "$CONFIG/$directory" ]]; then
        mkdir -p "$DOTFILES/$directory"
        rsync -a "$CONFIG/$directory/" "$DOTFILES/$directory/"
    fi
done
rm -f "$DOTFILES/hypr/hyprland.conf"

git add -A -- "${MANAGED[@]}" sync-dotfiles.sh
if ! git diff --cached --quiet; then
    git commit -m "auto: sync $(date '+%Y-%m-%d %H:%M')"
fi

# Integrate GitHub changes, then apply the resulting repository state locally.
git pull --rebase "$REMOTE" "$BRANCH"
for directory in "${MANAGED[@]}"; do
    if [[ -d "$DOTFILES/$directory" ]]; then
        mkdir -p "$CONFIG/$directory"
        rsync -a "$DOTFILES/$directory/" "$CONFIG/$directory/"
    fi
done

git push "$REMOTE" "$BRANCH"
