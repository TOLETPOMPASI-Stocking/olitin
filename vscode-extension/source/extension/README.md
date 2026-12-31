# Olitin Language Support (v0.5.4)

Official VS Code extension for the **Olitin** programming language (`.oli`, `.olitin`).

## Features
- **Full Syntax Highlighting:** Supports full & short declaration forms (`l c i v x = 10`, `l i fn add(i a, s b)`), custom type locking (`Glide variable anim`, `Vec2 variable pos`), `@Tags` & short aliases (`@Ovr`, `@Fin`, `@Abs`, `@Stat`, `@Prot`, `@Cch`, `@Dep`, `@SCES`, `@NN`), situational comments (`|?`, `|!`, `|?><`, `|!><`), lazy random choice (`-?-`), arrow lambdas (`=>`), null operators (`??`, `??=`, `?.`, `?[`), `struct`, `enum`, `defer`, `class`, `switch`, `import` / `pyimport`, `selfReturn`, template strings, and number suffixes (`8f`, `8.5ir`, `5ir10`, `33.33fri`)
- **Live Diagnostics:**
  - Automatic strikethrough for `@Deprecated` / `@Dep` declarations and usages
  - Yellow warnings for unused `@SituationalCommentErrorState` / `@SCES` tags and misplaced class-only tags (`@Override`, `@Static`, `@Protected`)
- **Customizable Highlight Colors:** Open Settings (`Ctrl+,`) → search `olitin.colors` (or click the palette icon in the editor title bar) to customize colors for `local/global`, `const`, `selfReturn`, `types`, `@Tags`, etc.
- **Run & Stop Buttons:** One-click Run (`Ctrl+Alt+R`) and Stop (`Ctrl+Alt+S`) buttons in the editor title bar
- **Autocomplete & Snippets:** Built-in completions for all keywords, `richPrint` / `richInput` / `richFormat`, `glide`, standard libraries, and snippets (`glide`, `rprint`, `sces`, `struct`, `enum`, `defer`, `lam`)
- **Custom File Icons:** Official Olitin olive & cruet file icons
