# Olitin v0.5.61 — 2K 60 FPS GPU GUI, Semantic IDE Diagnostics & Live Window API

## Türkçe Özet
**Olitin v0.5.61**, **Olitin Studio v0.5.61**, **VS Code Eklentisi v0.5.61** ve **Acode Eklentisi v0.5.61** yayınlandı!

### Öne Çıkanlar
- **`space3d` %100 GPU-Yerel 2D GUI & 3D Derinlikli Partiküller:** 1080p/2K/4K çözünürlüklerde 30 FPS'e düşen sahneler **60 FPS**'e sabitlendi; duman/bulut partikülleri artık donanım derinlik testiyle (Z-buffer) objelerin arkasında gizleniyor ve sis efektine uyum sağlıyor.
- **`space3d` Canlı Pencere API'si:** `scene.setResolution(w, h)`, `scene.maximize()`, `scene.restore()`, `scene.maximized` ve canlı `scene.fullscreen` eklendi; Z-fighting, GUI Z-order, çözünürlük tıklama kayması ve maximized `LockCenter` kamera kayması düzeltildi.
- **Olitin Studio v0.5.61:** 2 geçişli anlamsal hata/uyarı denetleyicisi (tanımsız değişkenler, `const` ataması, bilinmeyen `@Tag`, erişilemeyen kod, sıfıra bölme vb.), pencere boyutu/ekranı kaplama/Odak Modu (`F11`)/imleç hatırlama, klasör değişince eski sekmeleri kapatma, otomatik dosya yenileme ve Windows oyun penceresi görünürlük düzeltmesi.
- **VS Code & Acode Eklentileri v0.5.61:** `and`/`or`/`not`, `=>`, `-?-`, `#` dönüşüm operatörleri ve `.property` renklendirmeleri düzeltildi; yeni `space3d` pencere yöntemleri otomatik tamamlamaya eklendi.

---

## English Summary
**Olitin v0.5.61**, **Olitin Studio v0.5.61**, **VS Code Extension v0.5.61**, and **Acode Extension v0.5.61** are out!

### Highlights
- **`space3d` 100% GPU-Native 2D GUI & Depth-Tested 3D Billboard Particles:** Locked **60 FPS** at 1080p/2K/4K, static mesh VBO/VAO caching, 24-bit depth buffer, live `AnimatedTexture` mipmaps, hierarchical GUI Z-order, and fog-aware depth-tested world particles.
- **`space3d` Live Window Management API:** Added `scene.setResolution(w, h)`, `scene.maximize()`, `scene.restore()`, `scene.maximized`, and live `scene.fullscreen` with zero-drift `LockCenter` and instant hitbox sync.
- **Olitin Studio v0.5.61:** Added a 2-pass Semantic & Lint Analyzer (undefined symbols, `const` reassignment, unknown `@Tag`s, control-flow errors, division by zero, unreachable code, duplicate declarations, self-comparison), full window/maximized/`F11` Zen Mode/cursor persistence, clean tab reset on folder switch/close, external file auto-reload, and Windows child-window visibility fix.
- **VS Code & Acode Extensions v0.5.61:** Updated syntax highlighting (`and`/`or`/`not`, `=>`, `-?-`, `#` casts, `.property` isolation) and added autocomplete for all v0.5.61 `space3d` window APIs.

---

### Release Assets
| File | Platform | Description |
| :--- | :--- | :--- |
| `OlitinSetup-0.5.61.exe` | Windows | Olitin v0.5.61 Language & CLI Installer |
| `OlitinStudioSetup-0.5.61.exe` | Windows | Olitin Studio v0.5.61 Native GTK 4 IDE Installer |
| `olitin-vscode-0.5.61.vsix` | Win / Linux / macOS | Official VS Code Extension v0.5.61 |
| `olitin-acode-0.5.61.zip` | Android (Acode) | Official Acode Editor Plugin v0.5.61 |
