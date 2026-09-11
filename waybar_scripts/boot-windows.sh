#!/usr/bin/env fish

# Узнать boot-номер винды можно через: efibootmgr | grep -i windows
set WIN_ENTRY "0004"

# Подтверждение через rofi, чтобы не улететь в винду случайным кликом
set CONFIRM (echo -e "Да\nНет" | rofi -dmenu -p "Перезагрузиться в Windows?" -theme "/home/vitabite/.config/rofi/theme.rasi" -theme-str 'entry { enabled: false; }')

if test "$CONFIRM" = "Да"
    python3 ~/.config/hypr/scripts/win-transition-minimal.py
    sudo efibootmgr --bootnext $WIN_ENTRY
    systemctl reboot
end
