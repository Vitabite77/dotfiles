#!/bin/bash

set -e

DOTFILES="/home/vitabite/dotfiles"
CONFIG="/home/vitabite/.config"

# Синхронизация конфигураций
rsync -a --delete "$CONFIG/hypr/" "$DOTFILES/hypr/"
rsync -a --delete "$CONFIG/waybar/" "$DOTFILES/waybar/"
rsync -a --delete "$CONFIG/alacritty/" "$DOTFILES/alacritty/"
rsync -a --delete "$CONFIG/fastfetch/" "$DOTFILES/fastfetch/"
rsync -a --delete "$CONFIG/waybar_scripts/" "$DOTFILES/waybar_scripts/"

# Синхронизация waybar scripts
# Путь поправим после проверки, где они реально находятся.

cd "$DOTFILES"

# Добавляем изменения
git add .

# Создаём коммит только если действительно что-то изменилось
if ! git diff --cached --quiet; then
    git commit -m "auto: sync $(date '+%Y-%m-%d %H:%M')"
    git push origin main
fi
