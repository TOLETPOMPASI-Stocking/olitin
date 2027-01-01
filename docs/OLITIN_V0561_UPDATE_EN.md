# Olitin v0.5.61 Release Notes (English)

**Olitin v0.5.61**, **Olitin Studio v0.5.61**, **VS Code Extension v0.5.61**, and **Acode Extension v0.5.61** deliver a major performance, rendering, window-management, and IDE intelligence upgrade battle-tested while building *The Parkour Above Clouds* (a full 3D FPS parkour game written in Olitin).

---

## `space3d` 3D Engine — Locked 60 FPS at 2K/4K & Live Window API
- **100% GPU-Native 2D GUI Renderer (`gui_prog`):** `Frame`, `TextButton`, `ProgressBar`, `ImageLabel`, `UICorner`, `UIGradient`, `UIStroke`, and soft `UIShadow` now render directly on the GPU via an OpenGL SDF shader with a compact GPU text texture cache — eliminating per-frame full-screen CPU→GPU uploads and boosting 1080p/2K/4K scenes from ~30 FPS to a locked **60 FPS**.
- **Hardware Depth-Tested 3D Billboard Particles (`billboard_prog`):** World-space `ParticleEmitter2D` effects (smoke, mist, clouds) now render in the 3D OpenGL pass with hardware `DEPTH_TEST` and scene fog, properly occluding behind pillars/walls while staying cleanly behind 2D HUD & menus.
- **Static Mesh VBO/VAO Caching & Zero Z-Fighting:** Static 3D meshes are cached in VRAM; added 24-bit depth buffer (`GL_DEPTH_SIZE = 24`), `depth_mask = False` for transparent passes, and automatic `build_mipmaps()` + `anisotropy = 4.0` on `AnimatedTexture` frame updates.
- **Hierarchical GUI Z-Order:** Child UI widgets always render above their parent panels, fixing pause/settings menus being occluded by backdrops.
- **Live Window & Resolution API:** Resize or switch display modes cleanly without breaking OpenGL state:
  - `scene.setResolution(width, height)`
  - `scene.maximize()` / `scene.restore()` / `scene.maximized`
  - Live `scene.fullscreen = true / false`
- **Hitbox Alignment & `LockCenter` Zero-Drift Fix:** Viewport and GUI layout resync immediately on resize/maximize/fullscreen; `LockCenter` now uses integer `// 2` coordinates with motion-spike suppression, fixing continuous upward camera drift on odd-height maximized windows (e.g. `1920x1009`).
- **Child Window Visibility Guard:** Added `_ensure_pygame_window_visible()` so Windows child GUI windows always appear even when launched from hidden-console parents.

---

## Olitin Studio v0.5.61 (Native GTK 4 IDE)
- **2-Pass Semantic & Lint Diagnostics Engine:** Real-time diagnostics beyond syntax parsing:
  - **Errors (`⊗`):** Undefined variables/symbols & typos, `const`/`c` reassignment, unknown `@Tag` decorators, `break` outside loop/switch, `continue` outside loop, `return`/`selfReturn` outside functions, literal division/modulo by zero.
  - **Warnings (`⚠`):** Unused standalone expressions/literals, unreachable code after `return`/`break`/`continue`/`throw`, duplicate top-level declarations, self-comparisons (`x == x`), unused `@SCES`, misplaced class-only tags, and `@Deprecated` strikethrough.
- **Full Persistent Window & Workspace State:** Remembers unmaximized window resolution, maximized state, **Zen Mode (`F11`)** (plus pre-Zen panel states), sidebar/console splitter positions, bottom tab selection, file filter toggle, and active cursor line/column across restarts.
- **Clean Workspace Tab Switching:** Closing a folder or opening a different project folder cleanly closes tabs from the previous workspace (prompting to save any dirty files first).
- **External Auto-Reload & Windows Launch Fix:** `F5` reloads externally modified clean files instead of overwriting them; removed `SW_HIDE` from `STARTUPINFOW` so `space3d` game windows launched from Studio always show on Windows.
- **Windows Build Automation:** `build_windows.ps1` auto-stops running `olitin-studio.exe` before linking and adds `-Install` to sync newly compiled binaries straight to the installed shortcut target.

---

## VS Code & Acode Extensions v0.5.61
- **VS Code (`olitin-vscode-0.5.61.vsix`):** Fixed Dark Modern / Dark+ highlighting for `and`, `or`, `not`, `=>`, `-?-`, `??`, `?.`, `?[`, `\/`, and `#` type casts; isolated `.property` access from primitive type scopes; added completions for `setResolution()`, `maximize()`, `restore()`, `maximized`, and `fullscreen`.
- **Acode (`olitin-acode-0.5.61.zip`):** Synchronized Ace syntax grammar and autocomplete list for Android with v0.5.61.
