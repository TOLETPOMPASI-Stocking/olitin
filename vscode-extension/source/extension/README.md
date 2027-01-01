# Olitin Language Support (v0.5.7)

Official cross-platform VS Code extension for the **Olitin** programming language (`.oli`, `.olitin`, `.ol`) on **Windows, Linux, and macOS**.

## What's New in v0.5.7
- **Bitwise Operators & `bit32`:** Full highlighting & autocomplete for symbolic bitwise ops (`&`, `\|`, `^`, `~`, `<<`, `>>`, `&=`, `\|=`, `^=`, `<<=`, `>>=`), word aliases (`band`, `bor`, `bxor`, `bnot`, `lshift`, `rshift`), hex (`0xFF`) & binary (`0b1010`) integer literals, and the 32-bit `bit32` library.
- **Rich Diagnostics & IO:** Built-in support for `warn()`, `richWarn()`, `richError()`, `assert()`, `io.richWrite()`, `io.richRead()`, `file.richWrite()`, and `fs.richWriteText()`.
- **New Standard Libraries:** Autocomplete and syntax scopes for **`tagger`** (ObjectTag), **`decay`** (timed cleanup), **`signal`** (custom events), **`coroutine`**, **`flow`** (reusable `for..in` generators), **`chrono`**, **`json`**, **`fs`**, and `task.defer()`.
- **`space3d` v0.5.7 Engine APIs:** Autocomplete for `scene.backfaceCulling`, `obj.doubleSided`, `scene.objects`, `obj.addTag()` / `hasTag()` / `destroy()`, and mobile/Android multi-touch **`scene.touch`** (`onTap`, `onDoubleTap`, `onLongPress`, `onDrag`, `onPinch`, `onTwoFingerDrag`, `simulateWithMouse`).
- **New v0.5.7 Snippets:** `rwarn`, `rerr`, `flow`, `signal`, and `touch`.

## Core Features
- **Live Red-Squiggle Syntax Checker:** Runs `olitin check --stdin --json` as you type.
- **Live Warnings & Deprecation:** Automatic strikethrough for `@Deprecated` / `@Dep` plus yellow warnings for unused `@SCES` and misplaced class-only tags.
- **Customizable Highlight Colors:** Settings (`Ctrl+,`) → `olitin.colors`.
- **Cross-Platform Run & Stop Buttons:** One-click Run (`Ctrl+Alt+R`) and Stop (`Ctrl+Alt+S`).
- **Official Olitin File Icons:** Custom olive & cruet `.oli` / `.olitin` icons.
