<p align="center">
  <img src="assets/olitin_logo.png" alt="Olitin Logo" width="220" />
</p>

<h1 align="center">Olitin Programming Language</h1>

<p align="center">
  <b>A lightweight Lua / Python hybrid programming language with classes, <code>pyimport</code>, cancellable tasks, and VS Code support.</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-0.5.2-06b6d4?style=flat-square" alt="Version" />
  <img src="https://img.shields.io/badge/platform-Windows-0078D6?style=flat-square" alt="Platform" />
  <img src="https://img.shields.io/badge/license-MIT-22c55e?style=flat-square" alt="License" />
</p>

---

## Features

* **Lua + Python Hybrid Syntax:** Clean `end`-delimited blocks, 1-based unified tables, optional static typing (`int`, `float`, `string`, `bool`, `table`, `color`), `const`, `local`/`global`, and short forms (`l c i v x = 10`).
* **Object-Oriented Programming:** `class`, `extends`, `super`, `this`, `isinstance`, custom `tostring()`, and `with` context managers (`__enter` / `__exit`).
* **Control Flow & Flow Tags:** `switch/case/default`, `if/elseif/else`, `for`/`while`/`repeat..until`, `try/catch/finally`, `selfReturn`, `this.Parent` scope traversal, and flow tags (`@NoNullable`, `@NoPrintCancel`, `@NoAssignCancel`, `@NoSelfReturnEffect`).
* **Python Bridge (`pyimport`):** Import and use Python libraries (standard or installed via `olitin pip`) directly with Olitin syntax and callbacks.
* **Cancellable Async Tasks (`task` & `delay`):** Run background tasks or separate `.oli` files with `task.runFile()` and cancel or wake active `wait()` calls instantly (`task.cancel`, `task.wake`).
* **Built-in Standard Library:** Full Luau-inspired `math`, `table`, `string`, `Color3` / `color`, `io`, `task`, and `require()` module system.
* **Interactive REPL & VS Code Extension:** Syntax-highlighted REPL with persistent `:lang en/tr`, plus a VS Code extension with customizable highlight colors, autocomplete, snippets, file icons, and Run/Stop buttons.

---

## Quick Example

```olitin
class Hero
    string variable name
    int variable hp = 100

    function init(string name)
        this.name = name
    end

    void function takeDamage(int amount)
        this.hp = math.max(0, this.hp - amount)
    end
end

variable p = Hero("Olitin")
p.takeDamage(25)
print(color.cyan.paint(`Hero: {p.name} | HP: {p.hp}`))
```

---

## Installation (Windows)

1. Go to the **[Releases](../../releases)** page and download **`OlitinSetup-0.5.2.exe`**.
2. Run the installer. *(If Windows SmartScreen appears because the installer is unsigned, click **More info → Run anyway**.)*
3. Open a new terminal (CMD or PowerShell) and run:
   ```powershell
   olitin --version
   olitin
   ```

---

## Documentation

* **Türkçe Dokümantasyon:** [`docs/OLITIN_DOCS_TR.md`](docs/OLITIN_DOCS_TR.md)
* **English Documentation:** [`docs/OLITIN_DOCS_EN.md`](docs/OLITIN_DOCS_EN.md)
* **`pyimport` Guide:** [`docs/OLITIN_PYIMPORT_GUIDE.md`](docs/OLITIN_PYIMPORT_GUIDE.md)

---

## Running Tests

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

---

## License

This project is licensed under the [MIT License](LICENSE).
