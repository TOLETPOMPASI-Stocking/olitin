# Olitin v0.5.7 Release Notes (English)

**Olitin v0.5.7**, **Olitin Studio v0.5.7**, **VS Code Extension v0.5.7**, and **Acode Extension v0.5.7** introduce bitwise operators & `bit32`, custom-colored `warn`/`richWarn`/`richError`/`assert`, full runtime Stack Traces, 8 new standard libraries, `space3d` Backface Culling, and Android/mobile multi-touch gesture support.

## 1. Bitwise Operators, `bit32` & Hex/Binary Literals
- **Dual Syntax:** Both symbolic (`&`, `\|`, `^`, `~`, `<<`, `>>`, compound `&=`, `\|=`, `^=`, `<<=`, `>>=`) and word aliases (`band`, `bor`, `bxor`, `bnot`, `lshift`, `rshift`).
- **Hex & Binary Literals:** `0xFF`, `0xA0_0D`, and `0b1010_0101`.
- **`bit32` Library:** `band`, `bor`, `bxor`, `bnot`, `btest`, `lshift`, `rshift`, `arshift`, `lrotate`, `rrotate`, `extract`, `replace`, `countlz`, `countrz`.

## 2. Rich Warnings, Custom-Severity Errors, Rich IO & Stack Trace
- **`warn()` / `richWarn()`:** Emits real `[WARN]` diagnostics to `stderr` without halting execution.
- **`richError()` / `assert()`:** Throws real catchable (`try/catch`) errors with custom RichText colors/levels and prints a full **Stack Trace** (`at level1 -> at level2 -> at level3`) when uncaught.
- **Rich IO:** `io.richWrite()`, `io.richRead()`, `file.richWrite()`, and `fs.richWriteText()`.

## 3. New Standard Libraries
- **`tagger` (ObjectTag / CollectionService):** `add`, `remove`, `has`, `get`, `getTags`, `clear`, `allTags`, `onAdded`, `onRemoved` + `.addTag()`, `.removeTag()`, `.hasTag()`, `.getTags()`, `.destroy()` on `Object3D` & `UIElement`.
- **`decay` (Debris):** Safe timed cleanup via `decay.after(obj, secs [, onExpire])`, `cancel`, `remaining`, `count`, `clear` (automatically clears `tagger` tags and removes `space3d` objects/UI/particles/sounds).
- **`coroutine` + `flow` + `task.defer`:** Deep-stack cooperative coroutines plus reusable `for..in` iterable `flow` generators (`create`, `yield`, `from`, `range`, `.next()`, `.reset()`, `.take()`, `.collect()`, `.close()`).
- **`chrono`**, **`json`**, **`fs`**, and **`signal`** (`BindableEvent`-style custom events).

## 4. `space3d` v0.5.7 — Backface Culling & Mobile Multi-Touch (`scene.touch`)
- **Backface Culling:** `scene.backfaceCulling = true` (default) and per-object `obj.doubleSided` (auto `true` for `Plane` & `Glass`) in both OpenGL and software renderers, plus fixed outward winding for `Pyramid` and `Cylinder`.
- **Android / Mobile Multi-Touch (`scene.touch`):** `onTap`, `onDoubleTap`, `onLongPress`, `onDrag`, `onPinch`, `onTwoFingerDrag`, GUI-aware simultaneous multi-finger input, and `simulateWithMouse = true` for desktop testing.

## 5. Olitin Studio, VS Code & Acode v0.5.7
- **Olitin Studio v0.5.7:** Added full **ANSI 24-bit TrueColor & 16-color terminal rendering** + Stack Trace highlighting in the built-in console, fixed `return`/`selfReturn` top-level diagnostic false positive, and synced all v0.5.7 keywords, libraries, and completions.
- **VS Code v0.5.7 & Acode v0.5.7:** Synchronized syntax grammars, snippets, and autocompletions across desktop and Android.
