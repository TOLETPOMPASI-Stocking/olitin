# Olitin v0.5.61 Güncelleme Notları (Türkçe)

**Olitin v0.5.61**, **Olitin Studio v0.5.61**, **VS Code Eklentisi v0.5.61** ve **Acode Eklentisi v0.5.61** sürümü; *The Parkour Above Clouds* 3D FPS parkur oyununun geliştirilmesi sırasında tespit edilen kritik performans, görsel derinlik, pencere yönetimi ve editör hatalarını tamamen çözen büyük bir kararlılık ve performans güncellemesidir.

---

## `space3d` 3D Motoru — 2K/4K 60 FPS & Canlı Pencere Yönetimi
- **%100 GPU-Yerel 2D GUI Motoru (`gui_prog`):** `Frame`, `TextButton`, `ProgressBar`, `ImageLabel`, `UICorner`, `UIGradient`, `UIStroke` ve yumuşak `UIShadow` artık CPU yüzey kopyalaması olmadan doğrudan OpenGL SDF shader üzerinde çizilir. Metinler küçük GPU doku önbelleğinde tutulur. 1080p/2K/4K çözünürlüklerde 30 FPS'e düşen sahneler **60 FPS**'e sabitlendi.
- **Donanım Derinlik Testli 3D Partikül Billboard Shader'ı (`billboard_prog`):** Dünya uzayındaki `ParticleEmitter2D` (duman, sis, bulut) partikülleri artık 2D GUI katmanı yerine 3D GPU geçişinde, donanım derinlik testi (`DEPTH_TEST`) ve sahne sisi (`scene.fog`) ile çizilir — sütun/duvar arkasında kalan efektler objelerin önüne geçmez, UI'ın arkasında kalır.
- **Statik Mesh VBO/VAO Önbelleği & Z-Fighting Çözümü:** Sabit 3D mesh'ler GPU'da önbelleğe alınır; 24-bit OpenGL derinlik tamponu (`GL_DEPTH_SIZE = 24`), yarı saydam geçişlerde `depth_mask = False` ve `AnimatedTexture` kare değişimlerinde anlık `build_mipmaps()` + `anisotropy = 4.0` eklendi.
- **Hiyerarşik GUI Z-Order:** Çocuk UI elemanları (butonlar, yazılar) artık her zaman kendi ebeveyn panellerinin üstünde çizilir (ESC duraklatma ve ayarlar menülerinin arka plan altında kalması düzeltildi).
- **Canlı Pencere & Çözünürlük API'si:** OpenGL bağlamını bozmadan canlı olarak çalışan yeni yöntemler:
  - `scene.setResolution(width, height)`
  - `scene.maximize()` / `scene.restore()` / `scene.maximized`
  - Canlı `scene.fullscreen = true / false`
- **Tıklama Alanı & `LockCenter` Kayma Düzeltmesi:** Çözünürlük veya tam ekran değişiminde OpenGL viewport ve GUI tıklama alanları anında senkronize edilir; tek sayılı maximized pencere yüksekliklerinde (örn. `1920x1009`) kameranın sürekli yukarı kaymasına yol açan yarım piksel yuvarlama hatası tam sayı merkez (`// 2`) ile giderildi.
- **Görünür Pencere Koruması:** Windows'ta gizli konsollu üst süreçten başlatıldığında oyun penceresinin gizlenmesini önleyen `_ensure_pygame_window_visible()` koruması eklendi.

---

## Olitin Studio v0.5.61 (GTK 4 Masaüstü IDE)
- **2 Geçişli Anlamsal Hata & Uyarı Denetleyicisi:** Yalnızca sözdizimi hatalarını değil, gerçek kod hatalarını da yazarken anında yakalar:
  - **Kırmızı Hatalar (`⊗`):** Tanımsız değişken/sembol ve yazım hataları, `const`/`c` sabitine yeniden atama, bilinmeyen `@Tag` dekoratörleri, döngü/switch dışı `break`, döngü dışı `continue`, fonksiyon dışı `return`/`selfReturn`, sabit `0`'a bölme (`/ 0`, `// 0`, `% 0`).
  - **Sarı Uyarılar (`⚠`):** Kullanılmayan tekil ifade/değer satırları, `return`/`break`/`continue`/`throw` sonrası erişilemeyen kod, dosya üst düzeyinde tekrar tanımlama, kendisiyle karşılaştırma (`x == x`), kullanılmayan `@SCES`, sınıf dışı `@Override`/`@Static`/`@Protected` ve üstü çizili `@Deprecated`.
- **Kalıcı Pencere & Çalışma Alanı Oturumu:** Kapatılırken pencere çözünürlüğü (`width`/`height`), **Ekranı Kapla (Maximized)** durumu, **Odak Modu (`F11`)** ve önceki panel görünürlükleri, sol gezgin / alt konsol bölme genişlikleri, son açık konsol sekmesi, dosya filtresi ve aktif dosyadaki imleç satır/sütun konumu kaydedilip sonraki açılışta geri yüklenir.
- **Klasör Değiştirme / Kapatma Temizliği:** Klasör kapatıldığında veya farklı bir klasör açıldığında önceki klasöre ait sekmeler (kaydedilmemiş değişiklikler için onay sorarak) otomatik olarak kapatılır.
- **Otomatik Disk Yenileme & Win32 Pencere Düzeltmesi:** `F5` artık dışarıdan güncellenmiş temiz dosyaların üstüne eski belleği yazmaz, diskten yeniler; `CREATE_NO_WINDOW` ile başlatılan oyun pencerelerinin gizlenmesine yol açan `SW_HIDE` hatası kaldırıldı.
- **`build_windows.ps1 -Install`:** Windows'ta yeniden derlerken çalışan `olitin-studio.exe`'yi kapatır ve isteğe bağlı `-Install` parametresiyle masaüstü kısayolundaki kurulu sürümü tek adımda günceller.

---

## VS Code & Acode Eklentileri v0.5.61
- **VS Code (`olitin-vscode-0.5.61.vsix`):** `and`, `or`, `not`, `=>`, `-?-`, `??`, `?.`, `?[`, `\/` ve `#` tip dönüşüm ekleri Dark Modern / Dark+ temasında net renklendirildi; nokta sonrası alan adlarının (`.color`, `.string`, `.table`) tip rengiyle çakışması giderildi; yeni `space3d` pencere yöntemleri (`setResolution`, `maximize`, `restore`, `maximized`, `fullscreen`) otomatik tamamlamaya eklendi.
- **Acode (`olitin-acode-0.5.61.zip`):** Android Acode eklentisinin Ace sözdizimi kuralları ve otomatik tamamlama listesi v0.5.61 ile tamamen senkronize edildi.
