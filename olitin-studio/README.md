# Olitin Studio (Windows / Linux / macOS Desktop IDE)

Olitin programlama dili için **C++17 + GTK 4** tabanlı resmi çapraz platform masaüstü IDE'si.  
Geliştirici / Katkı: **[@baturai](https://github.com/baturai)**

## Özellikler
- **Canlı Hata & Uyarı Denetimi (VS Code Tarzı):** Çalıştırmadan önce anlık kırmızı hata çizgileri (`olitin check --stdin --json`), sarı uyarı çizgileri (`@SCES` kullanılmama, sınıf dışı `@Override`/`@Static`/`@Protected`, `@Deprecated` üstü çizili uyarı), satır kenarı noktaları, fare üstü bilgi balonları ve tıklanabilir **Sorunlar (Problems)** paneli.
- **Ayarlar (`Ctrl + ,`) & Çoklu Dil (Türkçe / English):** Canlı Türkçe ↔ İngilizce arayüz değiştirme, canlı hata denetimi aç/kapa, oturum geri yükleme aç/kapa, yazı boyutu (`Ctrl + Scroll` dahil), satır kaydırma ve minimap ayarları.
- **Oturum Hatırlama:** Kapatıp yeniden açtığında son açık klasör, açık sekmeler ve aktif dosya otomatik geri yüklenir.
- **Akıllı Editör & Renklendirme:** Boşluksuz `|` yorumları, `|>...<`, `|?`/`|!`, `@Tag`, kısa bildirim zincirleri (`l v x = 10`, `l c i v x = 10`, `g f v y = 2.5`), yerleşik **otomatik tamamlama (Autocomplete)**, akıllı `Ctrl+Z` değişiklik takibi ve otomatik odak yönlendirmesi.
- **Renk Paleti & Tema (`Ctrl + P` / Üst Çubuk `Tema` butonu):** 5 hazır tema + canlı `#HEX` renk özelleştirme.
- **Tam Dosya & Klasör Gezgini:** Alt klasör ağacı, **Yeni Dosya (`Ctrl+N`)**, **Yeni Klasör (`Ctrl+M`)**, sağ tık menüsü (**Yeni Dosya**, **Yeni Klasör**, **Yolu Kopyala**, **Yeniden Adlandır (`F2`)**, **Sil**).
- **Sessiz Windows Çalıştırıcı:** Windows'ta arka planda ekstra siyah Python konsol penceresi açmaz (`CREATE_NO_WINDOW`).

---

## Klavye Kısayolları

| Kısayol | İşlev |
| :--- | :--- |
| `F5` / `Shift + F5` | Çalıştır / Durdur |
| `Ctrl + ,` | Ayarlar (Dil: Türkçe / English, Denetim, Oturum) |
| `Ctrl + P` | Renk Paleti & Tema Düzenleyici |
| `Ctrl + Scroll` | Yazı boyutunu yakınlaştır / uzaklaştır |
| `Ctrl + S` / `Ctrl + Shift + S` | Kaydet / Farklı Kaydet |
| `Ctrl + N` / `Ctrl + M` | Yeni Dosya / Yeni Klasör (seçili klasörün içine) |
| `Ctrl + O` / `(Ctrl + O) + K` | Dosya Aç / Klasör Aç |
| `Ctrl + K` / `(Ctrl + K) + O` | Dosyayı Kapat / Klasörü Kapat (kaydetme onayıyla) |
| `Ctrl + F` / `Ctrl + H` | Bul aç-kapa / Bul ve Değiştir |
| `Ctrl + "` / `Ctrl + J` | Terminal / Sorunlar panelini aç-kapa |
| `Ctrl + Tab` / `Ctrl + Shift + Tab` | Açık sekmeler arasında sağa / sola geçiş |
| `Ctrl + Space` | Otomatik tamamlamayı aç |
| `Ctrl + D` / `Ctrl + /` | Satırı çoğalt / `| ` yorum yap-kaldır |
| `Alt + Yukarı/Aşağı` / `Ctrl + G` | Satırı taşı / Satıra git |
| `F2` / `Delete` | Gezginde seçili öğeyi yeniden adlandır / sil |
| `Ctrl + B` / `Ctrl + Shift + M` / `F11` | Gezgin / Minimap / Zen modu |

---

## Derleme ve Çalıştırma

### Windows (MSYS2 UCRT64)
```powershell
cd olitin-studio
.\build_windows.ps1
.\build\olitin-studio.exe
# Taşınabilir .exe + DLL paketi için:
.\build_windows.ps1 -Bundle
```

### Linux & macOS
```bash
cd olitin-studio
bash build.sh
./build/olitin-studio
```
