# Olitin Language Support for Acode (v0.5.5)

Official syntax highlighting & file icon plugin for the **Olitin** programming language (`.oli`, `.olitin`) on **Android (Acode Editor)**.

## Features
- Full syntax highlighting for `.oli` and `.olitin` files (supports both **Ace Editor** and **CodeMirror** versions of Acode)
- Highlights all Olitin keywords, short declarations (`l c i v x = 10`), `@Tags` & short aliases (`@SCES`, `@Ovr`, `@Fin`, `@Abs`, `@Stat`, `@Prot`, `@Cch`, `@Dep`, `@NN`), `|` and `|>...<` comments, situational comments (`|?`, `|!`, `|?><`, `|!><`), lazy random choice (`-?-`), arrow lambdas (`=>`), null operators (`??`, `?.`, `?[`), number suffixes (`8f`, `8.5ir`, `33.33fri`), template strings `` `...{code}` ``, and `space3d` / `glide` / `richPrint`
- Custom Olitin icon for `.oli` / `.olitin` files in Acode's file tree
- Quick command in Acode command palette: **"Olitin: Copy Run Command"** (copies `olitin "<file>"` so you can paste & run in Termux / AcodeX)

## Installation (Android)
1. Install **Acode** (Play Store / F-Droid) and **Termux** (F-Droid / GitHub).
2. In Acode, open **Settings → Plugins → `+` → Local** and select **`olitin-acode-0.5.5.zip`**.
3. Open any `.oli` or `.olitin` file to see Olitin syntax highlighting automatically!
4. To run Olitin files on Android, install Olitin inside Termux:
   ```bash
   bash installer/install_termux.sh
   olitin myfile.oli
   ```
