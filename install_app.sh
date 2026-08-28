sudo pacman -Syu cava firefox steam telegram-desktop qbittorrent flatpak blueman waybar fish mpv discord obs-studio plasma-meta sddm fastfetch wofi rofi thunar kitty alacritty git nvidia-open-lts nvidia-open nvidia-settings linux-headers
sudo pacman -Rns nvidia-open-dkms nvidia-open
sudo systemctl enable --now sddm
chsh -s /usr/bin/fish
git clone https://github.com/Vitabite77/dotfiles.git
sudo pacman -S --needed base-devel
git clone https://aur.archlinux.org/yay.git
cd yay
makepkg -si
yay -S spotify
reboot
