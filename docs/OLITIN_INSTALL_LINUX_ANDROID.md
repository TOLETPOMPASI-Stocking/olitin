# Olitin v0.5.5 — Linux & Android (Termux + Acode) Kurulum Rehberi

Olitin artık **Windows**, **Linux**, **macOS** ve **Android (Termux + Acode)** üzerinde doğrudan çalışır.

---

## 1. Linux (ve macOS) Kurulumu

### Gereksinimler
* Python **3.10 veya üzeri** (`python3 --version` ile kontrol et)
  * Ubuntu / Debian: `sudo apt update && sudo apt install -y python3 python3-pip`
  * Arch Linux: `sudo pacman -S python python-pip`
  * Fedora: `sudo dnf install python3 python3-pip`

### Tek Komutla Kurulum
Repoyu indirdikten sonra proje klasörünün içinde çalıştır:
```bash
bash installer/install.sh
```
Bu script şunları otomatik yapar:
* Olitin'i `~/.local/share/olitin` içine kurar ve `~/.local/bin/olitin` komutunu oluşturur.
* `~/.local/bin` yolunu `.bashrc` / `.zshrc` dosyana ekler.
* `.oli` ve `.olitin` dosyaları için Linux masaüstü MIME tanımını ve Olitin simgesini kaydeder.
* Bilgisayarında **VS Code** (`code` veya `codium`) kuruluysa **`olitin-vscode-0.5.5.vsix`** eklentisini otomatik yükler.

### Doğrulama & İsteğe Bağlı Donanım OpenGL 3D Desteği
```bash
olitin --version
olitin examples/demo_v054.oli

# Donanım OpenGL 3D (space3d) ve stereo ses için:
olitin pip install pygame-ce moderngl pillow numpy
olitin examples/demo_v055.oli
```

### Alternatif: `pip` ile Kurulum
```bash
pip install .
# veya geliştirici modu:
pip install -e .
```

### Kaldırma (Linux)
```bash
bash installer/uninstall.sh
```

---

## 2. Android Kurulumu (Termux + Acode)

Android'de Olitin'i çalıştırmak için **Termux**, renkli kod yazmak için **Acode** editörünü kullanabilirsin.

### Adım 1: Termux'ta Olitin'i Kur
1. **Termux**'u F-Droid veya GitHub Releases üzerinden kur (Google Play sürümü eski olduğu için önerilmez).
2. Termux'u açıp repoyu indir ve kurucuyu çalıştır:
   ```bash
   pkg update && pkg install -y git python
   git clone https://github.com/TOLETPOMPASI-Stocking/olitin.git
   cd olitin
   bash installer/install_termux.sh
   ```
3. Doğrula:
   ```bash
   olitin --version
   olitin
   ```
   *(İsteğe bağlı: `.png`/`.jpg` doku desteği için `pkg install python-pillow` çalıştırabilirsin. `space3d`, Android Termux'ta otomatik olarak 24-bit ANSI Terminal 3D modunda çalışır.)*

### Adım 2: Acode Editöründe Olitin Renklendirmesi (Highlight)
1. **Acode** uygulamasını aç.
2. **Ayarlar → Eklentiler (Plugins) → `+` → Yerel (Local)** yolunu izle.
3. GitHub Releases'tan veya `acode-plugin/` klasöründen **`olitin-acode-0.5.5.zip`** dosyasını seç.
4. Artık `.oli` ve `.olitin` dosyaların Olitin simgesiyle ve tam sözdizimi renklendirmesiyle (anahtar kelimeler, `@Tag` kısaltmaları, `|?`/`|!` durumsal yorumlar, `-?-`, `space3d`, `glide`) açılır!
5. Kodu çalıştırmak için Acode komut paletinden **"Olitin: Copy Run Command for Termux"** komutunu kullanıp AcodeX / Termux terminalinde çalıştırabilirsin.

### Kaldırma (Termux)
```bash
bash installer/uninstall_termux.sh
```
