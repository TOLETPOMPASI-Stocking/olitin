# Olitin Studio (Linux Desktop IDE)

Olitin programlama dili için **C++17 + GTK 4** tabanlı resmi Linux masaüstü IDE'si.  
Katkı / Geliştirici: **[@baturai](https://github.com/baturai)**

## Özellikler
- Çoklu sekme (tab), proje dosya ağacı (`.oli` / `.olitin` filtreleme), minimap, satır numaraları, arama çubuğu ve Zen modu
- **Olitin v0.5.6** sözdizimi renklendirmesi (`space3d`, `glide`, `struct`, `enum`, `defer`, `richPrint`, `import`, `pyimport` vb.)
- Tek tıkla `python3 -m olitin run` çalıştırma, durdurma ve sabit terminal konsolu
- Olitin kaynak kodu bilgisayarda yoksa ilk çalıştırmada resmi GitHub deposundan otomatik indirme (`~/.local/share/olitin-studio/runtime/olitin`)

## Gereksinimler (Linux)
- GTK 4 geliştirme paketleri, C++17 derleyicisi (`g++`), `cmake`, `pkg-config`, `python3`, `git`

```bash
# Debian / Ubuntu
sudo apt install -y libgtk-4-dev cmake g++ pkg-config python3 git

# Arch Linux
sudo pacman -S gtk4 cmake gcc pkgconf python git

# Fedora
sudo dnf install gtk4-devel cmake gcc-c++ pkgconf python3 git
```

## Derleme ve Çalıştırma

```bash
cd olitin-studio
cmake -S . -B build
cmake --build build
./build/olitin-studio
```

Alternatif hızlı derleme:
```bash
cd olitin-studio
bash build.sh
./build/olitin-studio
```
