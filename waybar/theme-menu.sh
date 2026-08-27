#!/bin/bash

THEMES_DIR="$HOME/.config/waybar/themes"
HYPR_CONF="$HOME/.config/hypr/hyprland.conf"
WAYBAR_CSS="$HOME/.config/waybar/style.css"
ALACRITTY_CONF="$HOME/.config/alacritty/alacritty.toml"
CURRENT="$HOME/.config/waybar/current-theme"

# Список папок которые реально существуют
chosen=$(ls -d "$THEMES_DIR"/*/  | xargs -n1 basename | rofi -dmenu -p " Тема" -i -theme "$HOME/.config/rofi/theme.rasi")

[ -z "$chosen" ] && exit

THEME="$THEMES_DIR/$chosen"

# Waybar CSS
cp "$THEME/waybar.css" "$WAYBAR_CSS"

# Alacritty
cp "$THEME/alacritty.toml" "$ALACRITTY_CONF"

if [ -f "$THEME/fastfetch.jsonc" ]; then
    cp "$THEME/fastfetch.jsonc" "$HOME/.config/fastfetch/config.jsonc"
fi

if [ -f "$THEME/hyprlock.conf" ]; then
    cp "$THEME/hyprlock.conf" "$HOME/.config/hypr/hyprlock.conf"
fi

# Wofi
if [ -f "$THEME/wofi.css" ]; then
    cp "$THEME/wofi.css" "$HOME/.config/wofi/style.css"
fi

# Rofi
if [ -f "$THEME/theme.rasi" ]; then
    cp "$THEME/theme.rasi" "$HOME/.config/rofi/theme.rasi"
fi


# Hyprland — меняем только строки с цветами
if [ -f "$THEME/hyprland.conf.patch" ]; then
    ACTIVE=$(grep "col.active_border" "$THEME/hyprland.conf.patch" | sed 's/.*= //')
    INACTIVE=$(grep "col.inactive_border" "$THEME/hyprland.conf.patch" | sed 's/.*= //')
    SHADOW=$(grep "^color" "$THEME/hyprland.conf.patch" | sed 's/.*= //')

    sed -i "s|col.active_border = .*|col.active_border = $ACTIVE|g" "$HYPR_CONF"
    sed -i "s|col.inactive_border = .*|col.inactive_border = $INACTIVE|g" "$HYPR_CONF"
    sed -i "s|color = rgba(1a1a1a.*|color = $SHADOW|g" "$HYPR_CONF"

    hyprctl reload
fi

# Цвет имени пользователя в fish
if [ -f "$THEME/fish_color_user" ]; then
    USER_COLOR=$(cat "$THEME/fish_color_user")
    /usr/bin/fish -c "set -U fish_color_user $USER_COLOR" > /tmp/theme-debug.log 2>&1
    echo "HOME=$HOME USER_COLOR=$USER_COLOR" >> /tmp/theme-debug.log
fi

# Обновляем надпись на баре
echo "$chosen" > "$CURRENT"

# 1. Запрашиваем у системы путь к картинкам (выдаст /home/vitabite/Изображения)
DIR_PICTURES=$(xdg-user-dir PICTURES)

# 2. Чистим имя темы от скрытых символов на всякий случай
CHOSEN_THEME=$(echo "$chosen" | tr -d '\r\n' | xargs)

# 3. Собираем путь БЕЗ явного написания кириллицы в коде
WALLPAPER="${DIR_PICTURES}/wallpapers/${CHOSEN_THEME}.jpg"

# 4. Проверяем файл и запускаем смену обоев
if [ -f "$WALLPAPER" ]; then
    awww img "$WALLPAPER" --transition-type fade --transition-duration 1
fi
pkill -SIGRTMIN+8 waybar


# Перезапускаем waybar с новым css
pkill waybar
sleep 0.3
waybar &
