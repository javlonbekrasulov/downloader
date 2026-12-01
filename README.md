## Linux Desktop app for downloading videos and music, built with GTK4 and yt-dlp
<p align="center">
 <img src="screen.png" width="500">
</p>

### First install the dependencies: 

On Arch:
```bash
$ sudo pacman -S --needed python-gobject gtk4 libadwaita yt-dlp ffmpeg mpv libnotify
```

On Ubuntu / Debian:
```bash
$ sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 ffmpeg mpv libnotify-bin pipx
$ pipx install yt-dlp
```

On Fedora:
```bash
$ sudo dnf install python3-gobject gtk4 libadwaita yt-dlp ffmpeg mpv libnotify
```

### Then get the repo on your machine:
```bash
$ git clone https://github.com/javlonbekrasulov/downloader.git
$ cd downloader
```

### Finally, install the app!
```bash
$ ./install.sh
```

Open **Downloader** from your app menu, paste a link, and press **Download**.
Videos are saved to `~/Videos` and MP3s to `~/Music`.

### Downloads failing? Update yt-dlp:
```bash
$ sudo pacman -Syu yt-dlp
```

### To uninstall:
```bash
$ ./install.sh --uninstall
```

### Themes:
Default app theme is Tokyo Night.
If you are Omarchy Arch linux user, the app is theme adaptive