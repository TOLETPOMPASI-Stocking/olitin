# Olitin v0.5.4 Update Documentation

Olitin **v0.5.4** introduces the lazy random choice operator (`-?-`), HTML/RichText-style terminal output (`richPrint`, `richInput`, `richFormat`), situational comments (`|?`, `|!`, `|?><`, `|!><`), error-safe `@SituationalCommentErrorState` (`@SCES`), short aliases for all `@Tag`s, the native `import` statement, custom type locking, and Olitin's first built-in animation library: **`glide`**.

> **Note:** Because GitHub Markdown does not yet have a built-in `olitin` syntax grammar, code blocks below use `lua` for the closest visual highlighting. Inside VS Code with `olitin-vscode-0.5.4.vsix` installed, `.oli` and `.olitin` files receive full native Olitin highlighting and live diagnostics.

---

## 1. `-?-` Lazy Random Choice Operator

Randomly selects **one** option and evaluates **only the chosen branch** (lazy evaluation). Unparenthesized chains flatten so every branch has an equal $1/N$ chance; parentheses allow weighted probabilities.

```lua
| Statement form (only 1 executes — 1/3 chance each):
print("Option 1") -?- print("Option 2") -?- print("Option 3")

| Expression form:
variable loot = "Gold" -?- "Diamond" -?- "Emerald"

| Weighted with parentheses (50% A, 25% B, 25% C):
variable weighted = "A" -?- ("B" -?- "C")
```

---

## 2. `richPrint`, `richInput`, and `richFormat` (HTML / RichText Styling)

Brings Roblox-style `RichText` markup to the terminal. `richPrint` writes formatted output, `richInput` displays a rich prompt before reading stdin, and `richFormat` returns the ANSI-formatted string.

**Supported Tags:** `<b>` / `<strong>`, `<i>` / `<em>`, `<u>` (optional `color="..."`), `<s>` / `<strike>`, `<dim>`, `<font color="..." bg="...">`, `<color="...">`, `<bg color="...">`, `<mark>`, `<br>`, plus `&lt;`, `&gt;`, `&amp;` entities. Accepts `#HEX`, `rgb(r,g,b)`, and named colors (`red`, `cyan`, `gold`, etc.).

```lua
richPrint("<b><font color=\"#00FFAA\">Olitin</font></b> <i>v0.5.4</i> <u color=\"yellow\">ready!</u>")
variable name = richInput("<b><font color=\"cyan\">Name:</font></b> ")
variable styled = richFormat("<mark>NOTE</mark> <s>Old</s><br>Next line")
print(styled)
```

---

## 3. Situational Comments (`|?`, `|!`, `|?><`, `|!><`) & `@SCES`

Line and inline comments that activate or stay commented out based on a runtime condition.

| Syntax | Runs When | Example |
| :--- | :--- | :--- |
| `\|?(cond) stmt` | `cond` is truthy | `\|?(debug) print("Log active")` |
| `\|!(cond) stmt` | `cond` is falsy | `\|!(debug) print("Release")` |
| `\|?(cond)> part <` | Inline — active if truthy | `print("Hi", \|?(vip)> "[VIP]" <)` |
| `\|!(cond)> part <` | Inline — active if falsy | `variable s = "Welcome" \|!(vip)> .. " [Guest]" <` |
| `\|? stmt` *(with `@SCES`)* | Unconditional — runs unless it errors | `@SCES` above `\|? prit(x)` |

### `@SituationalCommentErrorState` (`@SCES`)

* When a situational comment evaluates and encounters a **runtime** or **syntax** error, `@SCES` safely suppresses the error and skips the statement/fragment like a comment.
* Use `@SCES("log")` to print a dim diagnostic message to `stderr` whenever an error is skipped.
* Placing `@SCES` above a statement that contains no situational comment (`|?` / `|!`) ignores the tag, emits a yellow runtime warning, and triggers a **yellow squiggly warning** in VS Code.

```lua
variable x = true

@SituationalCommentErrorState
|?(x == true) prit(x)          | Silently skipped because it errors

@SCES("log")
|?(x == true) print(((         | Syntax error is also caught and logged

@SCES
print("Safe", |?(x)> missingVar + 1 <)   | Prints only "Safe"
```

---

## 4. All `@Tag` Short Aliases

Every tag works identically in both full and short form:

| Full Tag | Short Alias | Description |
| :--- | :---: | :--- |
| `@NoNullable` | `@NN` | Forbids `null` values |
| `@NoAssignCancel` | `@NAC` | Prevents inner `print` from cancelling assignment |
| `@NoPrintCancel` | `@NPC` | Prevents inner `return` from cancelling `print` |
| `@NoSelfReturnEffect` | `@NSRE` | Ignores incoming `selfReturn` value |
| `@SituationalCommentErrorState` | `@SCES` | Safely skips erroring situational comments (`@SCES("log")`) |
| `@Override` | `@Ovr` | Verifies parent method override |
| `@Final` | `@Fin` | Locks class inheritance or method overriding |
| `@Abstract` | `@Abs` | Declares abstract class or method |
| `@Static` | `@Stat` | Class/struct-level static field or method |
| `@Protected` | `@Prot` | Accessible only to declaring class and subclasses |
| `@Cache` | `@Cch` | Memoizes function/method results |
| `@Deprecated` | `@Dep` | Runtime warning + VS Code strikethrough |

---

## 5. Native `import` & Custom Type Locking

* **`import`:** Resolves built-in Olitin libraries (such as `glide`) first, then local `.oli` / `.olitin` modules. Supports `import mod as m`, `from mod import name`, and `local` visibility.
* **Custom Type Locking:** Variables, parameters, and return types now support locking to `class` (with inheritance), `struct`, `enum`, and built-in runtime types like `Glide`:

```lua
import glide
from glide import Glide

Glide variable anim = glide.create({ x = 0.0 }, 1.0, { x = 100.0 })

struct Vec2
    float variable x = 0.0
    float variable y = 0.0
end

Vec2 variable pos = Vec2(3.0, 4.0)
```

---

## 6. Built-in `glide` Animation Library

Olitin's first built-in library smoothly interpolates properties and values in the background without blocking execution.

* **Supported Types:** `float`, `int` (rounded per frame), `Color3` / `color`, and `string` (simultaneous character-code morphing using printable space `32` as the empty-character base, or `stringMode = "typewriter"`). `bool` values are safely ignored.
* **Easing Styles (`glide.Style`):** `Linear`, `Quad`, `Cubic`, `Quart`, `Quint`, `Sine`, `Expo`, `Circ`, `Back`, `Elastic`, `Bounce`.
* **Easing Directions (`glide.Direction`):** `In`, `Out`, `InOut`, and **`OutIn`**.
* **Controls (`Glide` handle):** `.play()`, `.pause()`, `.resume()`, `.cancel()`, `.wait()`, `.state`, `.progress`, `.isPlaying`, `.isPaused`, `.isCancelled`, `.isDone`.
* **Optional Callbacks & Options:** `onPlay`, `onPause`, `onResume`, `onCancel`, `onUpdate`, `onComplete`, plus `delay`, `repeat` (`-1` for infinite), `yoyo`, and `fps`.

```lua
import glide
from glide import Glide

variable player = { x = 0.0, hp = 100, text = "abc", tint = color.red }

Glide variable anim = glide.create(player, {
    duration = 1.2,
    style = glide.Style.Quad,
    direction = glide.Direction.OutIn,
    fps = 60,
    onPlay = () => print("Started!"),
    onCancel = () => print("Cancelled!"),
    onComplete = () => print("Done!")
}, {
    x = 100.0,
    hp = 25,
    text = "tygh",
    tint = color.cyan
})

anim.play()
anim.wait()

| Standalone value (or struct) helper:
variable a = glide.value(0.0, 1.0, 0.8, glide.Style.Sine, (v) => do
    print(`Progress: {math.round(v * 100)}%`)
end)
a.wait()
```

---

## 7. VS Code Extension v0.5.4 Highlights

* Both `@Deprecated` and `@Dep` render with live strikethrough diagnostics.
* Live **yellow squiggly warnings** for unused `@SituationalCommentErrorState` / `@SCES` tags and misplaced class-only tags (`@Override`/`@Static`/`@Protected` outside a class/struct).
* Updated syntax highlighting, autocomplete, and snippets (`glide`, `rprint`, `sces`) for `-?-`, `|?`, `|!`, `import`, `richPrint`/`richInput`/`richFormat`, `glide`, custom type locking, and all short `@Tag`s.
