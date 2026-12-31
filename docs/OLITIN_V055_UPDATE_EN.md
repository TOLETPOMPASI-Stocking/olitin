# Olitin v0.5.5 Update Documentation

Olitin **v0.5.5** introduces a live **red-squiggle syntax error checker** in VS Code (`olitin check`) and Olitin's built-in 3D graphics, physics, skeletal animation, and spatial audio library: **`space3d`**.

> **Note:** Because GitHub Markdown does not yet include a native `olitin` grammar, code blocks below use `lua` for the closest visual syntax highlighting. Inside VS Code with `olitin-vscode-0.5.5.vsix`, `.oli` / `.olitin` files receive full native Olitin highlighting plus live red errors and yellow warnings.

---

## 1. Live Red-Squiggle Syntax Checker (`olitin check`)

Olitin can now statically check files through its real `Lexer` and `Parser` without executing code:

* **CLI:** `olitin check file.oli` or `olitin check --stdin --json`
* **VS Code Extension (`v0.5.5`):** Runs automatically while you type (~240 ms debounce) and underlines syntax errors (e.g., `variable = 1`, missing `end`, unclosed brackets, unknown `@Tag`s) with **red squiggles** and exact messages (`expected a variable name, found '='`).
* Works alongside `@Deprecated`/`@Dep` strikethroughs and unused `@SCES` / misplaced class-tag yellow warnings.

---

## 2. Built-in `space3d` 3D Engine

One unified API with 5 automatic rendering backends (`backend = "auto"`):

| Backend | Selection | Capabilities |
| :--- | :--- | :--- |
| **`opengl`** | Automatic when `olitin pip install pygame moderngl pillow` is installed | Hardware OpenGL 3.3, Z-buffer, GLSL shaders, textures, Skybox, and dynamic `Shiny` point lights |
| **`pygame`** | Automatic when only `pygame` is installed | Smooth software 3D window with zero GPU driver requirements |
| **`tkinter`** | Built-in fallback on Windows | Zero-dependency windowed 3D |
| **`terminal`** | Headless terminal fallback | 24-bit ANSI half-block (`▀`) 3D preview |
| **`headless`** | `Scene(..., "headless")` | Non-interactive simulation + `scene.saveFrame("out.png")` |

### 2.1. `Vec3`, `Vec2` & Basis Vectors (`lookVector`, `rightVector`, `upVector`)

* `Vec3(x, y, z)` and `Vec2(x, y)` support full math operators (`+`, `-`, `*`, `/`, unary `-v`), custom type locking (`Vec3 variable pos`), and **`glide` animations**.
* Every `Object3D` and `Camera` exposes Roblox-style **`.lookVector`**, **`.rightVector`**, and **`.upVector`** — negate them for opposite directions (`-obj.rightVector` = left, `-obj.upVector` = down).

```lua
import space3d
from space3d import Vec3, Mesh

variable sc = space3d.Scene(800, 600, "Vectors")
variable player = sc.add(Mesh.cube(1.0), { position = Vec3(0, 0, 5) })

variable forward = player.lookVector
variable left = -player.rightVector
variable down = -player.upVector
```

### 2.2. Primitives, 6 Model Formats & Skeletal Bone Animations

* **Primitives:** `Mesh.cube(size)`, `Mesh.box(w, h, d)`, `Mesh.pyramid(size, h)`, `Mesh.sphere(r, seg, rings)`, `Mesh.plane(w, d)`, `Mesh.cylinder(r, h, seg)`
* **Auto-detected Model Loaders (`Mesh.load("file")`):**
  * **`.obj`** (+ `.mtl` color & texture auto-loading)
  * **`.fbx`** (ASCII & Binary, bones + skinning + animation curves)
  * **`.gltf` / `.glb`** (recommended Blender format — textures, bones, and animation clips)
  * **`.stl`** (ASCII & Binary) and **`.ply`**
* **Skeleton Controls:** `obj.playAnimation("Walk", { loop = true, speed = 1.0 })`, `obj.pauseAnimation()`, `obj.stopAnimation()`, `obj.getBone("Arm")`, `obj.setBoneRotation("Arm", Vec3(0, 45, 0))`.

### 2.3. Textures (`.png`, `.jpg`, `.bmp`, `.webp`, `.gif`) & `Skybox`

* Embedded model textures load automatically; you can also assign custom `.png` / `.jpg` paths or procedural textures (`Texture.load(...)`, `Texture.checker(...)`, `Texture.solid(...)`) to any primitive like `Mesh.cube()`.
* **`Skybox`:** Visual-only background rendered behind everything (lowest Z-index). Supports single `.png`/`.jpg` backdrops, 6-face cubemaps (`{ front, back, left, right, up, down }`), or sky gradients (`{ top = color.navy, bottom = color.cyan }`).

### 2.4. 6 Roblox-Style Materials (`Material`)

| Material | Visual & Lighting Behavior |
| :--- | :--- |
| **`Material.None`** | Standard flat-shaded 3D surface |
| **`Material.Smooth`** | Smooth vertex normals & softer shading |
| **`Material.Neon`** | Self-illuminated glow in its own color (does not cast light) |
| **`Material.Shiny`** | Self-illuminated glow **and** casts colored point light onto nearby objects (`lightRange`, `lightIntensity`) |
| **`Material.Straight`** | Zero reflectance — locked to `0`, never reflects light |
| **`Material.Glass`** | Translucent glass shading with Fresnel rim reflection |

All objects also support `color`, `reflectance` (`0.0–1.0`), and `transparency` (`0.0–1.0`).

### 2.5. Physics, Gravity, `Weld` & Peer-to-Peer `Link`

* **Scene Gravity:** `scene.gravityEnabled = true/false`, `scene.gravity = Vec3(0, -9.81, 0)`, optional ground collision plane `scene.floorY`.
* **Object Physics:** `anchored`, `mass`, `massless` (`effectiveMass = 0`), **`gravityScale`** (`2.0` for 2x gravity, `0.0` for weightless), `velocity`, `applyForce(Vec3)`, `applyImpulse(Vec3)`.
* **`Weld` (`Part0 -> Part1`):** `scene.weld(part0, part1)` rigidly attaches `part1` to master `part0`.
* **`Link` (Equal Primary Parts):** `scene.link(partA, partB)` rigidly connects both parts as equals — moving either part moves the other, and physics integrates them as one shared assembly.

### 2.6. Global, 3D (`Vec3`) & 2D (`Vec2`) Spatial Sound

* **Global (no position):** `scene.playSound("bgm.wav", { volume = 0.7, loop = true })`
* **3D World Position (`Vec3`):** Distance attenuation + stereo panning relative to camera orientation (`scene.playSound("boom.wav", Vec3(-6, 0, 4))` or `{ attachTo = obj }`).
* **2D Screen Position (`Vec2`):** Pan audio across left/right speakers (e.g., `Vec2(1, 0)` plays purely in the right ear, `Vec2(-1, 0)` in the left).

### 2.7. `glide` + `space3d` Integration

`glide.create(...)` now directly animates `Object3D`, `Camera`, and `Bone` properties (`position`, `rotation`, `scale`, `color`, `transparency`, `reflectance`) with all easing styles and `In` / `Out` / `InOut` / `OutIn` directions!
