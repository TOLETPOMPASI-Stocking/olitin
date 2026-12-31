# Olitin v0.5.6 Update Documentation

Olitin **v0.5.6** evolves `space3d` into a full 3D + 2D GUI & particle engine: complete mouse/window input control, Roblox Studio-style 2D GUI + layout/visual modifiers + `BillboardGui`, `ParticleEmitter2D` & `ParticleEmitter3D`, `render`/`unfocusOnHide` frustum culling, `Material.Metal` + `materialAffectsMass`, Unity-style animated sprite sheets (`Texture.animated`), distance `Fog`, 3D collisions/raycasting, and the native Linux GTK 4 IDE **Olitin Studio** contributed by **[@baturai](https://github.com/baturai)**.

> **Note:** Because GitHub Markdown does not yet include a native `olitin` grammar, code blocks use `lua` for the closest visual highlighting. Full v0.5.6 highlighting works in VS Code (`olitin-vscode-0.5.6.vsix`), Acode (`olitin-acode-0.5.6.zip`), and Olitin Studio.

---

## 1. Mouse System (`MouseBehavior`), Window Controls & `closeKeybind`

* **`scene.closeKeybind`:** Hardcoded `ESC`-to-quit has been removed. Defaults to `"Alt+F4"` and can be customized (`"Ctrl+Q"`, `"F10"`) or set to `null` to disable keyboard closing.
* **`MouseBehavior` (`Default`, `LockCenter`, `LockCurrent`):**
  * `LockCenter` does **not** automatically hide the cursor; set `scene.mouse.visible = false` explicitly when desired.
  * Switching between lock modes is completely controlled by user code (e.g., on `TAB` or `ESC`).
* **Mouse API (`scene.mouse`):** `.position` (`Vec2`), `.delta` (`Vec2`), `.wheel`, `.visible`, `.behavior`, `.cursor`, `.isOverUI`, `.isDown("left"/"right"/"middle")`, `.wasPressed(...)`, `.wasReleased(...)`, `.setPosition(Vec2)`, `.setCursor(...)`, and `.raycast(maxDist?)`.
* **Keyboard & Window:** `scene.wasKeyPressed(key)`, `scene.wasKeyReleased(key)`, `scene.fullscreen`, `scene.resizable`, live `scene.fps`, plus event callbacks (`onMouseDown`, `onMouseUp`, `onMouseMove`, `onMouseWheel`, `onKeyDown`, `onKeyUp`).

---

## 2. Roblox-Style 2D GUI System & `BillboardGui` (`scene.gui`)

* **Widgets:** `Frame`, `TextLabel`, `TextButton`, `ImageLabel`, `ImageButton`, `ProgressBar`, `TextBox` (focus, typing, `onSubmit`), `ScrollingFrame` (mouse-wheel scrolling), and 3D-attached **`BillboardGui`**.
* **Layout & Visual Modifiers (`elem.add(...)`):**
  * `UIListLayout`, `UIGridLayout`, `UIPadding`, `UICorner`, `UIStroke`, `UIShadow`, `UIGradient`, `UIScale`, and `UIAspectRatioConstraint`.
* **`glide` Integration & Click Protection:** Animate any `UIElement` or modifier with `glide.create(...)`; `scene.mouse.isOverUI` prevents UI clicks from triggering 3D world raycasts.

---

## 3. `ParticleEmitter2D` & `ParticleEmitter3D`

* **`ParticleEmitter2D`:** Emits camera-facing billboards when attached to a 3D `Object3D`, or 2D `Vec2` particles when attached to a `UIElement`.
* **`ParticleEmitter3D`:** Emits real 3D `Mesh` instances (`meshes = { Mesh.cube(1), Mesh.pyramid(1) }`) with materials, lighting, and 3D rotation. When attached to a 2D UI element, particles travel along 2D `Vec2` axes while rendering as **spinning 3D perspective meshes** on the UI layer.
* **Built-in Controls & Performance Guards:** `lockedToObject` (Roblox `LockedToPart`), `maxParticles` (default 2D=200, 3D=60), `cullDistance`, pooling, `.emit(count)`, and `.clear()`.

---

## 4. `render` (`focus`), `unfocusOnHide` & Camera Visibility Queries

* **`render` (alias `focus`):** Available on all `Object3D`, `UIElement`, and `ParticleEmitter2D`/`3D` instances (`bool`, default `true`). Setting `false` skips rendering completely.
* **`unfocusOnHide` (`bool`, default `false`):** Automatically sets `render = false` when an `Object3D` leaves the camera frustum and restores `render = true` when visible again.
* **Camera Queries:** `scene.camera.getVisibleObjects(maxDistance?)` and `scene.camera.isVisible(obj, maxDistance?)`.

---

## 5. `Material.Metal`, `materialAffectsMass` & `Texture.animated`

* **`Material.Metal`:** High-reflectance (`0.75`) metallic material with tinted specular highlights.
* **`materialAffectsMass` (default `false`):** When enabled per-object or per-scene, `effectiveMass = mass * materialDensity` (`Metal = 3.5x`, `Glass = 1.6x`, `None/Smooth = 1.0x`, `Straight = 0.9x`, `Shiny = 0.7x`, `Neon = 0.6x`). `massless = true` always locks mass to `0`.
* **`Texture.animated`:** Unity-style sprite sheet animation supporting `"horizontal"` (default, e.g. `64x16`), `"vertical"` (e.g. `16x64`), and 2D grids (`cols`/`rows`) with `.play()`, `.pause()`, `.stop()`, `.frame`, and `.fps` across 3D objects, `ImageLabel`, and `ParticleEmitter2D`.

---

## 6. Distance `Fog`, 3D Collisions, General Raycast & Multi-Line `from ... import (...)`

* **Fog:** `scene.fogEnabled`, `scene.fogColor`, `scene.fogStart`, `scene.fogEnd` in both OpenGL and software backends.
* **Collisions & Raycast:** `obj.intersects(other)`, `scene.getCollisions(obj)`, and `scene.raycast(origin, dir, maxDist)`.
* **Syntax Bonus:** Added Python-style multi-line `from module import (A, B, ...)` support.

---

## 7. Olitin Studio (Linux GTK 4 IDE) — Contributed by [@baturai](https://github.com/baturai)

Created in C++17 + GTK 4 by **[@baturai](https://github.com/baturai)**, **Olitin Studio** is now included in `olitin-studio/` with cleaned build scripts (`olitin-studio` target) and updated v0.5.6 syntax highlighting.
