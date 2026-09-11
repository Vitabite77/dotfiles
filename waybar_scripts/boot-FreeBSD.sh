#!/usr/bin/env fish

# Узнать boot-номер винды можно через: efibootmgr | grep -i windows
set FREEBSD_ENTRY "0002"

# Подтверждение через rofi, чтобы не улететь в винду случайным кликом
set CONFIRM (echo -e "Да\nНет" | rofi -dmenu -p "Перезагрузиться в FreeBSD?" -theme "/home/vitabite/.config/rofi/theme.rasi"  -theme-str 'entry { enabled: false; }')

if test "$CONFIRM" = "Да"
    python3 ~/.config/hypr/scripts/win-transition-minimal.py
    sudo efibootmgr --bootnext $FREEBSD_ENTRY
    systemctl reboot
end
