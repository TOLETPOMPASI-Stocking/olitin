# Olitin Language Support (v0.5.61)

Official cross-platform VS Code extension for the **Olitin** programming language (`.oli`, `.olitin`) on **Windows, Linux, and macOS**.

## Features
- **Live Red-Squiggle Syntax Checker:** Runs Olitin's real Lexer & Parser as you type (`olitin check --stdin --json`) to catch syntax errors (`variable = 1`, missing `end`, invalid tokens, unknown `@Tag`s) before running!
- **Live Warnings & Deprecation:** Automatic strikethrough for `@Deprecated` / `@Dep` plus yellow warnings for unused `@SCES` and misplaced class-only tags.
- **Full v0.5.61 Syntax Highlighting & Completions:** Supports `space3d` (Mouse & `MouseBehavior`, `closeKeybind`, Roblox-style GUI widgets, `UIListLayout`, `UIGridLayout`, `UICorner`, `UIStroke`, `UIShadow`, `UIPadding`, `UIGradient`, `UIScale`, `UIAspectRatioConstraint`, `BillboardGui`, `ParticleEmitter2D`, `ParticleEmitter3D`, `Material.Metal`, `Texture.animated`, `render`/`unfocusOnHide`, `Fog`), `glide`, `richPrint`/`richInput`/`richFormat`, situational comments (`|?`, `|!`), `-?-`, `@Tag` short aliases, `struct`, `enum`, `defer`, arrow lambdas (`=>`), and null operators (`??`, `?.`, `?[`).
- **Customizable Highlight Colors:** Open Settings (`Ctrl+,`) → search `olitin.colors` (or click the palette icon).
- **Cross-Platform Run & Stop Buttons:** One-click Run (`Ctrl+Alt+R`) and Stop (`Ctrl+Alt+S`) on Windows, Linux, and macOS.
- **Custom File Icons:** Official Olitin olive & cruet file icons.

## What's New in v0.5.61
- Fixed syntax highlighting for `and`, `or`, `not`, arrow lambdas (`=>`), special operators (`-?-`, `??`, `?.`, `?[`, `\/`), and `#` type casts in Dark Modern / Dark+.
- Prevented member properties (e.g. `hit.object.color`) from colliding with primitive type scopes.
- Added autocomplete for `space3d` v0.5.61 live window APIs: `setResolution()`, `maximize()`, `restore()`, `maximized`, and `fullscreen`.
