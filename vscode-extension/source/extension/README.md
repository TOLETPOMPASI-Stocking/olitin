# Olitin Language Support (v0.5.5)

Official cross-platform VS Code extension for the **Olitin** programming language (`.oli`, `.olitin`) on **Windows, Linux, and macOS**.

## Features
- **Live Red-Squiggle Syntax Checker:** Runs Olitin's real Lexer & Parser as you type (`olitin check --stdin --json`) to catch missing variable/function names (`variable = 1`), unclosed blocks/brackets, invalid tokens, and unknown `@Tag`s before you even hit Run!
- **Live Warnings & Deprecation:**
  - Automatic strikethrough for `@Deprecated` / `@Dep` declarations and usages
  - Yellow warnings for unused `@SituationalCommentErrorState` / `@SCES` tags and misplaced class-only tags (`@Override`, `@Static`, `@Protected`)
- **Full Syntax Highlighting:** Supports full & short declarations (`l c i v x = 10`), custom type locking (`Vec3`, `Object3D`, `Glide`, etc.), `@Tags` & short aliases (`@Ovr`, `@Fin`, `@Abs`, `@Stat`, `@Prot`, `@Cch`, `@Dep`, `@SCES`, `@NN`), situational comments (`|?`, `|!`, `|?><`, `|!><`), lazy random choice (`-?-`), arrow lambdas (`=>`), null operators (`??`, `??=`, `?.`, `?[`), `struct`, `enum`, `defer`, `class`, `switch`, `import` / `pyimport`, and `space3d` / `glide`
- **Customizable Highlight Colors:** Open Settings (`Ctrl+,`) → search `olitin.colors` (or click the palette icon in the editor title bar)
- **Cross-Platform Run & Stop Buttons:** One-click Run (`Ctrl+Alt+R`) and Stop (`Ctrl+Alt+S`) on Windows PowerShell, Linux Bash/Zsh, and macOS
- **Autocomplete & Snippets:** Built-in completions for `space3d`, `glide`, `richPrint`/`richInput`/`richFormat`, and snippets (`s3d`, `glide`, `rprint`, `sces`, `struct`, `enum`, `defer`, `lam`)
- **Custom File Icons:** Official Olitin olive & cruet file icons
