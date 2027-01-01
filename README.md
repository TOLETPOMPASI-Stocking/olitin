<p align="center">
  <img src="assets/olitin_logo.png" alt="Olitin Logo" width="220" />
</p>

<h1 align="center">Olitin Programming Language</h1>

<p align="center">
  <b>A modern Lua / Python hybrid programming language with OOP tags, <code>glide</code> animations, built-in <code>space3d</code> 3D &amp; GUI engine, <code>pyimport</code>, and cross-platform IDE support.</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-0.5.61-06b6d4?style=flat-square" alt="Version" />
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20Android%20(Termux)-0078D6?style=flat-square" alt="Platforms" />
  <img src="https://img.shields.io/badge/license-MIT-22c55e?style=flat-square" alt="License" />
</p>

---

## Features

* **Lua + Python Hybrid Syntax:** Clean `end`-delimited blocks, 1-based unified tables, optional static & custom type locking (`int`, `float`, `string`, `bool`, `table`, `color`, `Vec3`, `Object3D`, `Glide`, `UIElement`, user `class`/`struct`/`enum`), `const`, `local`/`global`, short forms (`l c i v x = 10`), arrow lambdas (`=>`), null operators (`??`, `??=`, `?.`, `?[`), `defer`, multi-line `from mod import (...)`, and the lazy random choice operator (`-?-`).
* **OOP, Value Types & `@Tag` System:** `class`, `extends`, `super`, `struct` (copy-by-value), `enum`, real class `local` privacy, plus `@Override` (`@Ovr`), `@Final` (`@Fin`), `@Abstract` (`@Abs`), `@Static` (`@Stat`), `@Protected` (`@Prot`), `@Cache` (`@Cch`), `@Deprecated` (`@Dep`), `@NoNullable` (`@NN`), and `@SituationalCommentErrorState` (`@SCES`).
* **Situational Comments & Rich Terminal Output:** Conditional line (`|?`, `|!`) and inline (`|?><`, `|!><`) comments with `@SCES` error safety, plus HTML/RichText terminal formatting via `richPrint`, `richInput`, and `richFormat`.
* **Built-in `space3d` 3D & 2D GUI Engine (v0.5.61):**
  * **Multi-Backend Renderer:** Hardware **OpenGL 3.3** (`moderngl` + `pygame-ce`), Pygame 3D, Tkinter 3D, 24-bit ANSI Terminal 3D, and offscreen PNG rendering, with default Olitin window icon & customizable `scene.setIcon("my.ico")`.
  * **Mouse, Input & Window Controls:** `MouseBehavior` (`Default`, `LockCenter`, `LockCurrent`), independent `mouse.visible`, `delta`, `wheel`, `wasPressed`/`wasReleased`, `mouse.raycast()`, `mouse.isOverUI`, customizable `scene.closeKeybind` (default `"Alt+F4"`), `fullscreen`, `resizable`, live `scene.fps`, and `Fog`.
  * **Roblox-Style 2D GUI & `BillboardGui`:** `Frame`, `TextLabel`, `TextButton`, `ImageLabel`, `ImageButton`, `ProgressBar`, `TextBox`, `ScrollingFrame`, and 3D-attached `BillboardGui` — plus `UIListLayout`, `UIGridLayout`, `UIPadding`, `UICorner`, `UIStroke`, `UIShadow`, `UIGradient`, `UIScale`, and `UIAspectRatioConstraint`.
  * **Particles (`ParticleEmitter2D` & `ParticleEmitter3D`):** Camera-facing 2D particles & real spinning 3D mesh particles usable on 3D `Object3D`s **and** inside 2D UI elements (`lockedToObject`, `maxParticles`, `cullDistance`).
  * **Performance & Visibility Controls:** Per-element `render` (`focus`) flag across all 3D/UI/Particle elements, automatic frustum culling (`unfocusOnHide`), `camera.isVisible()`, `camera.getVisibleObjects()`, `obj.intersects()`, `scene.getCollisions()`, and `scene.raycast()`.
  * **Models, Animated Textures, Materials & Physics:** `.obj` (+ `.mtl`), `.fbx`, `.gltf`/`.glb` (with skeletal bones & animations), `.stl`, `.ply`; `.png`/`.jpg`/`.bmp`/`.webp`/`.gif` & Unity-style **`Texture.animated`** sprite sheets; 7 materials (`None`, `Smooth`, `Neon`, `Shiny`, `Straight`, `Glass`, **`Metal`**) with optional `materialAffectsMass`; Skybox; Physics (`gravity`, `gravityScale`, `anchored`, `mass`, `massless`), `Weld`, `Link`, and Global / 3D `Vec3` / 2D `Vec2` `Sound`.
* **Built-in `glide` Animation Library:** Smooth background tweening for `float`, `int`, `Color3`, `string`, `Vec3`, `Vec2`, `Object3D`, `Camera`, `Bone`, and `UIElement` with `In`, `Out`, `InOut`, and **`OutIn`** easing plus `play`/`pause`/`resume`/`cancel`/`wait` and lifecycle callbacks.
* **Cross-Platform Editor & IDE Support:**
  * **VS Code (Windows, Linux, macOS):** `olitin-vscode-0.5.61.vsix` — live red-squiggle syntax error checking (`olitin check`), `@Deprecated`/`@Dep` strikethrough, yellow warnings, autocomplete, snippets, file icons, and Run/Stop buttons.
  * **Olitin Studio (Linux GTK 4 Desktop IDE):** Located in [`olitin-studio/`](olitin-studio/) — native C++17 + GTK 4 IDE with tabs, minimap, Zen mode, and integrated runner, created by **[@baturai](https://github.com/baturai)**.
  * **Acode (Android):** `olitin-acode-0.5.61.zip` — `.oli`/`.olitin` syntax highlighting (Ace & CodeMirror) and Olitin file icons.

---

## Installation

### Windows
1. Go to the **[Releases](../../releases)** page and download **`OlitinSetup-0.5.61.exe`**.
   *(If Windows SmartScreen appears, click **More info → Run anyway**.)*
2. Run the installer — it installs `olitin.exe`, adds `olitin` to `PATH`, associates `.oli` / `.olitin` files, and installs **`olitin-vscode-0.5.61.vsix`** automatically.
3. *(Recommended for hardware OpenGL 3D, GUI & stereo audio)* run:
   ```powershell
   olitin pip install pygame-ce moderngl pillow numpy
   ```

### Linux & macOS
```bash
git clone https://github.com/TOLETPOMPASI-Stocking/olitin.git
cd olitin
bash installer/install.sh
```
*(For the native GTK 4 Linux IDE by [@baturai](https://github.com/baturai), see [`olitin-studio/README.md`](olitin-studio/README.md).)*

### Android (Termux + Acode)
1. **In Termux:**
   ```bash
   pkg update && pkg install -y git python
   git clone https://github.com/TOLETPOMPASI-Stocking/olitin.git
   cd olitin
   bash installer/install_termux.sh
   ```
2. **In Acode (Syntax Highlighting):** Open **Settings → Plugins → `+` → Local** and install **`olitin-acode-0.5.61.zip`** from Releases or `acode-plugin/`.

---

## Documentation

* [Full Language Docs (TR)](docs/OLITIN_DOCS_TR.md) | [Full Language Docs (EN)](docs/OLITIN_DOCS_EN.md)
* [Linux & Android (Termux + Acode) Install Guide](docs/OLITIN_INSTALL_LINUX_ANDROID.md)
* [Olitin Studio — Linux GTK 4 IDE](olitin-studio/README.md) *(by [@baturai](https://github.com/baturai))*
* [Python Bridge Guide (`pyimport`)](docs/OLITIN_PYIMPORT_GUIDE.md)
* [v0.5.3 Update (TR)](docs/OLITIN_V053_UPDATE_TR.md) | [v0.5.3 Update (EN)](docs/OLITIN_V053_UPDATE_EN.md)
* [v0.5.4 Update (TR)](docs/OLITIN_V054_UPDATE_TR.md) | [v0.5.4 Update (EN)](docs/OLITIN_V054_UPDATE_EN.md)
* [v0.5.5 Update (TR)](docs/OLITIN_V055_UPDATE_TR.md) | [v0.5.5 Update (EN)](docs/OLITIN_V055_UPDATE_EN.md)
* [v0.5.61 Update — GUI, Mouse, Particles, Metal & Olitin Studio (TR)](docs/OLITIN_V056_UPDATE_TR.md) | [v0.5.61 Update (EN)](docs/OLITIN_V056_UPDATE_EN.md)
