<p align="center">
  <img src="assets/olitin_logo.png" alt="Olitin Logo" width="220" />
</p>

<h1 align="center">Olitin Programming Language</h1>

<p align="center">
  <b>A modern Lua / Python hybrid programming language with OOP tags, <code>glide</code> animations, built-in <code>space3d</code> 3D engine, <code>pyimport</code>, and live VS Code &amp; Acode support.</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-0.5.5-06b6d4?style=flat-square" alt="Version" />
  <img src="https://img.shields.io/badge/platform-Windows%20%7C%20Linux%20%7C%20Android%20(Termux)-0078D6?style=flat-square" alt="Platforms" />
  <img src="https://img.shields.io/badge/license-MIT-22c55e?style=flat-square" alt="License" />
</p>

---

## Features

* **Lua + Python Hybrid Syntax:** Clean `end`-delimited blocks, 1-based unified tables, optional static & custom type locking (`int`, `float`, `string`, `bool`, `table`, `color`, `Vec3`, `Object3D`, `Glide`, user `class`/`struct`/`enum`), `const`, `local`/`global`, short forms (`l c i v x = 10`), arrow lambdas (`=>`), null operators (`??`, `??=`, `?.`, `?[`), `defer`, and the lazy random choice operator (`-?-`).
* **OOP, Value Types & `@Tag` System:** `class`, `extends`, `super`, `struct` (copy-by-value), `enum`, real class `local` privacy, plus `@Override` (`@Ovr`), `@Final` (`@Fin`), `@Abstract` (`@Abs`), `@Static` (`@Stat`), `@Protected` (`@Prot`), `@Cache` (`@Cch`), `@Deprecated` (`@Dep`), `@NoNullable` (`@NN`), and `@SituationalCommentErrorState` (`@SCES`).
* **Situational Comments & Rich Terminal Output:** Conditional line (`|?`, `|!`) and inline (`|?><`, `|!><`) comments with `@SCES` error safety, plus HTML/RichText terminal formatting via `richPrint`, `richInput`, and `richFormat`.
* **Built-in `space3d` 3D Engine (v0.5.5):**
  * Multi-backend renderer: Hardware **OpenGL 3.3** (`moderngl` + `pygame-ce`), Pygame 3D, Tkinter 3D, 24-bit ANSI Terminal 3D, and offscreen PNG rendering, with default Olitin window icon & customizable `scene.setIcon("my.ico")`.
  * 6 model formats: **`.obj` (+ `.mtl`), `.fbx` (ASCII & Binary), `.gltf`/`.glb`, `.stl`, `.ply`** — with skeletal **bones & animations** plus `.png`/`.jpg`/`.bmp` textures.
  * 6 Roblox-style **Materials** (`None`, `Smooth`, `Neon`, `Shiny` dynamic light, `Straight` zero-reflectance, `Glass`), `reflectance`, `transparency`, `.lookVector` / `.rightVector` / `.upVector`, visual **Skybox**, **Physics** (`gravityEnabled`, `gravity`, `gravityScale`, `anchored`, `mass`, `massless`), rigid **`Weld`** (`Part0 -> Part1`), equal-peer **`Link`**, and Global / 3D `Vec3` / 2D `Vec2` **`Sound`**.
* **Built-in `glide` Animation Library:** Smooth background tweening for `float`, `int`, `Color3`, `string` (character morphing & typewriter), `Vec3`, and `Vec2` with `In`, `Out`, `InOut`, and **`OutIn`** easing plus `play`/`pause`/`resume`/`cancel`/`wait` and lifecycle callbacks.
* **Python Bridge (`pyimport`) & Native `import`:** Use built-in Olitin libraries (`import space3d`, `import glide`), local `.oli` modules, or Python packages (`olitin pip install ...`) seamlessly.
* **Cross-Platform Editor Support:**
  * **VS Code (Windows, Linux, macOS):** `olitin-vscode-0.5.5.vsix` — live **red-squiggle syntax error checking** (`olitin check`), `@Deprecated`/`@Dep` strikethrough, yellow warnings, customizable highlight colors, autocomplete, snippets, file icons, and Run/Stop buttons.
  * **Acode (Android):** `olitin-acode-0.5.5.zip` — `.oli`/`.olitin` syntax highlighting (Ace & CodeMirror) and Olitin file icons.

---

## Quick Example

```lua
import space3d
import glide
from space3d import Vec3, Mesh, Material

richPrint("<b><font color=\"#00FFAA\">Olitin v0.5.5</font></b> — <i>space3d + glide</i>")

variable scene = space3d.Scene(800, 600, "Olitin 3D")
scene.floorY = -2.0

variable lamp = scene.add(Mesh.sphere(0.6), {
    position = Vec3(-2.0, 2.0, 6.0),
    color = color.cyan,
    material = Material.Shiny,
    anchored = true
})

variable box = scene.add(Mesh.cube(1.8), {
    position = Vec3(0.0, 3.0, 6.0),
    color = color.gold,
    material = Material.Smooth,
    anchored = false,
    gravityScale = 1.0
})

| Smoothly glide the shiny lamp with OutIn easing!
glide.create(lamp, {
    duration = 2.0,
    style = glide.Style.Sine,
    direction = glide.Direction.OutIn,
    repeat = -1,
    yoyo = true,
    autoPlay = true
}, { position = Vec3(2.0, 2.0, 6.0), color = color.magenta })

scene.run((dt) => do
    box.rotation = box.rotation + Vec3(20 * dt, 55 * dt, 0)
end)
```

---

## Installation

### Windows
1. Go to the **[Releases](../../releases)** page and download **`OlitinSetup-0.5.5.exe`**.
   *(If Windows SmartScreen appears, click **More info → Run anyway**.)*
2. Run the installer — it installs `olitin.exe`, adds `olitin` to `PATH`, associates `.oli` / `.olitin` files with the Olitin icon, and installs **`olitin-vscode-0.5.5.vsix`** automatically.
3. *(Optional, for hardware OpenGL 3D & stereo audio)* run:
   ```powershell
   olitin pip install pygame-ce moderngl pillow numpy
   ```

### Linux & macOS
```bash
git clone https://github.com/TOLETPOMPASI-Stocking/olitin.git
cd olitin
bash installer/install.sh
```
*(Installs `olitin` to `~/.local/bin`, registers `.oli`/`.olitin` icons on Linux, and auto-installs the VS Code extension if `code`/`codium` is present. For GPU OpenGL 3D, run `olitin pip install pygame-ce moderngl pillow numpy`.)*

### Android (Termux + Acode)
1. **In Termux:**
   ```bash
   pkg update && pkg install -y git python
   git clone https://github.com/TOLETPOMPASI-Stocking/olitin.git
   cd olitin
   bash installer/install_termux.sh
   ```
2. **In Acode (Syntax Highlighting):** Open **Settings → Plugins → `+` → Local** and install **`olitin-acode-0.5.5.zip`** from Releases or `acode-plugin/`.

---

## Documentation

* [Full Language Docs (TR)](docs/OLITIN_DOCS_TR.md) | [Full Language Docs (EN)](docs/OLITIN_DOCS_EN.md)
* [Linux & Android (Termux + Acode) Install Guide](docs/OLITIN_INSTALL_LINUX_ANDROID.md)
* [Python Bridge Guide (`pyimport`)](docs/OLITIN_PYIMPORT_GUIDE.md)
* [v0.5.3 Update (TR)](docs/OLITIN_V053_UPDATE_TR.md) | [v0.5.3 Update (EN)](docs/OLITIN_V053_UPDATE_EN.md)
* [v0.5.4 Update (TR)](docs/OLITIN_V054_UPDATE_TR.md) | [v0.5.4 Update (EN)](docs/OLITIN_V054_UPDATE_EN.md)
* [v0.5.5 Update — `space3d` & Live Syntax Check (TR)](docs/OLITIN_V055_UPDATE_TR.md) | [v0.5.5 Update (EN)](docs/OLITIN_V055_UPDATE_EN.md)
