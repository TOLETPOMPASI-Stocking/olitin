# Olitin v0.5.7 — Bitwise & `bit32`, `tagger`/`decay`/`signal`/`chrono`/`json`/`fs`, `coroutine`/`flow`, Rich Alerts, Stack Traces & Mobile Multi-Touch

## Türkçe Özet
**Olitin v0.5.7**, **Olitin Studio v0.5.7**, **VS Code Eklentisi v0.5.7** ve **Acode Eklentisi v0.5.7** yayınlandı! (114/114 birim testi geçti.)

### Öne Çıkan Yenilikler
- **Bitwise Operatörler, `bit32` ve Hex/Binary Sabitleri:** `&`, `\|`, `^`, `~`, `<<`, `>>` (+ bileşik atamalar), kelime biçimleri (`band`, `bor`, `bxor`, `bnot`, `lshift`, `rshift`), `0xFF` / `0b1010` sabitleri ve 14 fonksiyonlu **`bit32`** kütüphanesi.
- **Zengin Uyarı/Hata/IO & Stack Trace:** `warn()`, `richWarn()`, `richError()` (özel renkli seviye hataları — `try/catch` ile yakalanabilir), `assert()`, `io.richWrite()`, `io.richRead()`, `file.richWrite()`, `fs.richWriteText()` ve çalışma zamanı çağrı yığını (**Stack Trace**).
- **8 Yeni Standart Kütüphane:**
  - **`tagger`** *(ObjectTag / CollectionService)* & **`decay`** *(Debris / süreli temizlik)* — `space3d` objeleri ve GUI ile tam entegre.
  - **`coroutine`** (derin yığınlı) + **`flow`** (`for v in akis do` ile gezilebilen modern üreteç) + `task.defer()`.
  - **`chrono`** (yüksek hassasiyetli zaman & benchmark), **`json`**, **`fs`** (dosya/klasör API) ve **`signal`** (özel olaylar).
- **`space3d` v0.5.7:** OpenGL ve yazılım çizicisinde **`scene.backfaceCulling`** & **`obj.doubleSided`**, düzeltilmiş `Pyramid`/`Cylinder` normalleri ve tam çoklu dokunmatik Android/mobil desteği (**`scene.touch`**: `onTap`, `onDoubleTap`, `onLongPress`, `onDrag`, `onPinch`, `onTwoFingerDrag`, `simulateWithMouse`).
- **Olitin Studio v0.5.7:** Yerleşik konsolda **gerçek ANSI TrueColor/RichText renk ve Stack Trace desteği**, `return`/`selfReturn` hata düzeltmesi ve tüm v0.5.7 tamamlamaları.
- **VS Code & Acode Eklentileri v0.5.7:** Yeni operatörler, kütüphaneler, snippet'ler ve mobil dokunmatik tamamlamalarıyla güncellendi.

---

## English Summary
**Olitin v0.5.7**, **Olitin Studio v0.5.7**, **VS Code Extension v0.5.7**, and **Acode Extension v0.5.7** are live! (114/114 unit tests passing.)

### Highlights
- **Bitwise Operators, `bit32` & Hex/Binary Literals:** Symbolic (`&`, `\|`, `^`, `~`, `<<`, `>>`, compound assigns) and word aliases (`band`, `bor`, `bxor`, `bnot`, `lshift`, `rshift`), `0xFF` / `0b1010` literals, and the 14-function `bit32` library.
- **Rich Alerts, Rich IO & Runtime Stack Traces:** `warn()`, `richWarn()`, `richError()` (custom-colored catchable errors), `assert()`, `io.richWrite()`, `io.richRead()`, `file.richWrite()`, `fs.richWriteText()`, and full call-stack traces on runtime errors.
- **8 New Standard Libraries:** `tagger` (ObjectTag), `decay` (safe timed cleanup), `coroutine`, `flow` (`for..in` iterable generators), `task.defer`, `chrono`, `json`, `fs`, and `signal`.
- **`space3d` v0.5.7:** Hardware & software `scene.backfaceCulling` + `obj.doubleSided`, outward `Pyramid`/`Cylinder` winding, `scene.objects`, and full Android/mobile multi-touch (`scene.touch`: `onTap`, `onDoubleTap`, `onLongPress`, `onDrag`, `onPinch`, `onTwoFingerDrag`, GUI multi-touch, and `simulateWithMouse`).
- **Olitin Studio v0.5.7:** Native ANSI TrueColor/16-color RichText & Stack Trace terminal rendering, fixed top-level `return`/`selfReturn` diagnostic, and full v0.5.7 IntelliSense.
- **VS Code & Acode Extensions v0.5.7:** Synchronized syntax highlighting, snippets, and completions.

---

### Release Assets
| File | Platform | Description |
| :--- | :--- | :--- |
| `OlitinSetup-0.5.7.exe` | Windows | Olitin v0.5.7 Language & CLI Installer |
| `OlitinStudioSetup-0.5.7.exe` | Windows | Olitin Studio v0.5.7 Native GTK 4 IDE Installer |
| `olitin-vscode-0.5.7.vsix` | Win / Linux / macOS | Official VS Code Extension v0.5.7 |
| `olitin-acode-0.5.7.zip` | Android (Acode) | Official Acode Editor Plugin v0.5.7 |
