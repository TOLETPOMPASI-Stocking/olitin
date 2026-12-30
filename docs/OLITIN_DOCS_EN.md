# Olitin Programming Language — Official Documentation (v0.5.0)

**Olitin** is a modern programming language that blends Lua's clean syntax, C/Java's optional static typing, and Python's vast library ecosystem — enhanced with original control-flow features (`selfReturn`, `@Tag` annotations, `this.Parent*`), Luau-inspired standard libraries, and a bundled portable Python runtime.

* **File Extensions:** `.oli`, `.olitin`
* **Runtime:** Self-contained portable Python (no system Python required)

---

## Table of Contents

1. [CLI & Interactive REPL](#1-cli--interactive-repl)
2. [Comments & Statement Separators](#2-comments--statement-separators)
3. [Data Types & Truthiness](#3-data-types--truthiness)
4. [Variables, Short Forms & Visibility](#4-variables-short-forms--visibility)
5. [The `@Tag` System](#5-the-tag-system)
6. [Strings & Template Blocks (`{ ... }`)](#6-strings--template-blocks--)
7. [Number Suffixes, `#` Conversions & Dot-Chaining](#7-number-suffixes--conversions--dot-chaining)
8. [Operators](#8-operators)
9. [Tables (1-Based)](#9-tables-1-based)
10. [Control Flow (`if`, `switch`, Loops, `do`, `with`, `try`)](#10-control-flow)
11. [`selfReturn`, `return` & `this.Parent` Navigation](#11-selfreturn-return--thisparent-navigation)
12. [Functions (`function` / `fn`)](#12-functions-function--fn)
13. [Object-Oriented Programming (`class`)](#13-object-oriented-programming-class)
14. [Timing, `delay` & `task` Control](#14-timing-delay--task-control)
15. [Modules (`require`)](#15-modules-require)
16. [Standard Libraries (`io`, `math`, `table`, `string`, `color` & `Color3`)](#16-standard-libraries)

> **Note:** For using Python libraries (`tkinter`, `pygame`, `json`, `datetime`, etc.) with Olitin syntax, see the dedicated **[`OLITIN_PYIMPORT_GUIDE.md`](OLITIN_PYIMPORT_GUIDE.md)** guide.

---

## 1. CLI & Interactive REPL

```bash
# Run an Olitin script
olitin app.oli
olitin run app.olitin

# Run and display all top-level variables afterward
olitin app.oli --show

# Launch the syntax-highlighted REPL
olitin
olitin repl

# Install Python packages into Olitin's bundled runtime
olitin pip install pygame
olitin pip install prompt_toolkit

# Version & help
olitin --version
olitin --help
```

### REPL Commands
Defaults to English and persists your language choice across sessions:
* `:help` — show help
* `:vars` — list variables
* `:clear` — clear screen
* `:reset` — reset environment
* `:lang en` / `:lang tr` — switch & remember UI language
* `:exit` — quit REPL

---

## 2. Comments & Statement Separators

```olitin
variable x = 10 | Single-line comment
| Entire line is a comment

|> inline block comment < variable y = 20 | this runs!
variable |> mid-statement comment < z = 30
```

Statements are separated by newlines or semicolons (`;`):

```olitin
variable a = 1; variable b = 2; print(a + b)
```

---

## 3. Data Types & Truthiness

| Type | Keywords | Short | Examples |
| :--- | :--- | :--- | :--- |
| Integer | `int`, `integer` | `i` | `42`, `-7`, `8.5i` |
| Float | `float` | `f` | `3.14`, `8f`, `.5` |
| String | `string`, `str` | `s` | `"abc"`, `'abc'`, `` `x={x}` `` |
| Boolean | `bool`, `boolean` | `b` | `true`, `false` |
| Null | `null` | — | `null` |
| Table | `table` | `t` | `{1, 2, name = "Olitin"}` |
| Color | `color` | — | `color.red`, `Color3.fromRGB(255, 0, 0)` |

**Truthiness:** Lua-style — only `false` and `null` are falsy. `0`, `""`, and `{}` are truthy.

---

## 4. Variables, Short Forms & Visibility

```text
[local | global] [const] [type] variable name [= value]
```

* Omitting `local`/`global` defaults to **`global`**.
* Omitting `= value` defaults to **`null`** (no error unless `@NoNullable` is applied).
* `float` variables automatically promote integers (`float variable x = 8` → `8.0`).

```olitin
| Dynamic
variable x = "abc"; x = 5
v y = true
variable empty

| Typed (full & short)
int variable a = 10;       i v a2 = 10
float variable f1 = 8;     f v f2 = 8.5
string variable s1 = "hi"; s v s2 = 'hello'
bool variable b1 = false;  b v b2 = true
table variable t1 = {};    t v t2 = {1, 2}

| Const & Visibility
const variable pi = 3.14
c i v maxHp = 100
local const int variable secret = 10
l c i v secret2 = 10
global const string variable title = "Olitin"
g c s v title2 = "Olitin"

| Multi-declaration & swap
variable m, n = 1, 2
m, n = n, m
```

---

## 5. The `@Tag` System

Tags are placed directly above a statement and can be stacked:

| Tag | Behavior |
| :--- | :--- |
| `@NoNullable` | Forbids `null` assignment/initialization (and `null` return on functions). |
| `@NoAssignCancel` | Prevents `variable x = print(...)` from canceling assignment when `print` runs without `return` (`x` becomes `null`). |
| `@NoPrintCancel` | Prevents `return` inside a template from canceling `print`. |
| `@NoSelfReturnEffect` | Shields the statement from an incoming `selfReturn` value. |

---

## 6. Strings & Template Blocks (`{ ... }`)

* `"..."` and `'...'` are plain strings (no interpolation).
* `` `...{ code }...` `` executes full Olitin code blocks **before** the enclosing `print` outputs:

```olitin
print(`abc {print("xyz")}`) | Prints "xyz", then "abc "

print(`Sum: {
    variable total = 0
    for i = 1, 5 do total += i end
    selfReturn total
}`) | Prints: Sum: 15
```

**Concatenation:** `..` auto-stringifies both sides (`"Score: " .. 10`); `+` strictly concatenates two strings (`"a" + "b"`).

---

## 7. Number Suffixes, `#` Conversions & Dot-Chaining

| Suffix / `#` | Description | Examples |
| :--- | :--- | :--- |
| `i` / `#i` | Truncate to `int` | `8.5i` → `8`, `x#i` |
| `f` / `#f` | Convert to `float` | `8f` → `8.0`, `x#f` |
| `ir` / `#ir` | Round half-up to `int` | `8.5ir` → `9`, `8.4ir` → `8` |
| `ir<N>` / `#ir<N>` | Round to nearest multiple of `N` | `5ir10` → `10`, `4ir10` → `0`, `145#ir100` → `100` |
| `fr` / `#fr` | Force `.5` fractional part | `10fr` → `10.5`, `(100/3)#fr` → `33.5` |
| `fri` / `#fri` | Nearest `0.5` step (returns `float`) | `33.1fri` → `33.0`, `33.33fri` → `33.5`, `33.9fri` → `34.0` |
| `#s` / `#b` | Convert to `string` / `bool` | `42#s` → `"42"`, `1#b` → `true` |

**Converters & Dot-Chaining:** `toint()`, `tofloat()`, `tobool()` (`"true"`/`"false"`, numbers `> 0` true / `<= 0` false, tables error), `tostring()`, `type()`, `len()` — all work as `(3 + 5).tostring`, `"42".toint`, `1.tobool`, `x.type`, `x.len`.

---

## 8. Operators

* **Arithmetic:** `+`, `-`, `*`, `/`, `//`, `%`, `**`
* **Roots:** `\/25\/` (`5.0`), `3\/27\/` (`3.0`)
* **Assignment:** `=`, `+=`, `-=`, `*=`, `/=`, `//=`, `%=`, `**=`, `\/=` (`x \/= 3`)
* **Comparison:** `==`, `!=`, `~=`, `<`, `<=`, `>`, `>=`
* **Logical:** `and`, `or`, `not`
* **Membership:** `in`, `not in`

---

## 9. Tables (1-Based)

```olitin
table variable t = {"apple", "pear", name = "Basket", ["score"] = 100}
print(t[1], t.name, t["score"])
t[1] = "cherry"
t["score"] += 25
```

---

## 10. Control Flow

* **`if`:** `if cond then ... elseif / else if cond then ... else ... end`
* **`switch`:** `switch val case "a", "b": ... default: ... end` (no fallthrough; supports `:` or `then`)
* **`while`:** `while cond do ... end` (`break`, `continue`)
* **`repeat`:** `repeat ... until cond` (locals inside body are visible in `until`)
* **`for`:** `for i = 1, 10, 2 do ... end`, `for k, v in pairs(t) do`, `ipairs(t)`, `range(1, 5)`, `for x in t do`, `for ch in "abc" do`
* **`do ... end`:** Standalone scoped block
* **`with`:** `with color.cyan do ... end`, `with io.open("f.txt", "w") as f do ... end`, custom `__enter`/`__exit`
* **`try`:** `try ... catch [err] ... [finally ...] end` and `throw` / `error()`

---

## 11. `selfReturn`, `return` & `this.Parent` Navigation

* **`selfReturn [v1, v2, ...]`** exits only its immediate block and passes its value(s) to the **very next statement** (1-line lifespan):
  ```olitin
  if true then
      if true then selfReturn 15 end
      print("Value:") | Output: Value: 15
  end
  ```
* **`this.Parent`:** Reach shadowed outer variables via `this.Parent.x` (1 level up), `this.Parent3.x` (3 levels up), or `this.Parent*.x` (file root).

---

## 12. Functions (`function` / `fn`)

Supports Lua-style dynamic functions, C/Java-style typed functions, `void`, default parameters, named arguments, anonymous functions, closures, and multi-return:

```olitin
local int function multiply(int a, int b = 2)
    return a * b
end

l i fn square(i x) return x * x end
variable double = fn(x) return x * 2 end
print(multiply(b = 10, a = 3))
```

---

## 13. Object-Oriented Programming (`class`)

```olitin
class Hero
    string variable name
    int variable hp = 100
    function init(string name) this.name = name end
    void function hit(int dmg) this.hp -= dmg end
end

class Boss extends Hero
    function init(string name) super(name) end
    void function hit(int dmg) super.hit(dmg // 2) end
end

variable b = Boss("Dragon") | or: new Boss("Dragon")
b.hit(40)
print(b.hp, isinstance(b, Hero))
```

---

## 14. Timing, `delay` & `task` Control

* `wait(seconds)` — interruptible sleep (`task.wake(handle)` wakes it early).
* `delay(seconds, code)` / `delay(seconds) do ... end` — non-blocking background execution returning a `TaskHandle`.
* `task.cancel(h)` (or `h.cancel()`), `task.wake(h)`, `task.spawn(fn)`, `task.runFile("worker.oli")`, `task.join(h)`, `task.register("id")`, `task.get("id")`, `task.cancelAll()`.

---

## 15. Modules (`require`)

```olitin
variable utils = require("utils") | loads utils.oli or utils.olitin (cached)
```

`local` bindings remain private; if the module does not `return` a value, all `global` bindings are exported as a table.

---

## 16. Standard Libraries

* **`io`:** `print`, `input`, `io.read`, `io.write`, `io.open`
* **`math` (Full Luau set):** `pi`, `huge`, `e`, `tau`, `abs`, `acos`, `asin`, `atan`, `atan2`, `ceil`, `clamp`, `cos`, `cosh`, `deg`, `exp`, `floor`, `fmod`, `frexp`, `ldexp`, `lerp`, `log`, `log10`, `map`, `max`, `min`, `modf`, `noise`, `pow`, `rad`, `random`, `randomseed`, `round`, `sign`, `sin`, `sinh`, `sqrt`, `tan`, `tanh`
* **`table` (Full Luau set):** `insert`, `remove`, `find`, `contains`, `concat`, `sort`, `clone`, `clear`, `freeze`, `isfrozen`, `create`, `move`, `pack`, `unpack`, `maxn`, `keys`, `values`
* **`string` (Full Luau set, 1-based):** `upper`, `lower`, `len`, `reverse`, `trim`, `rep`, `sub`, `split`, `byte`, `char`, `find`, `match`, `gmatch`, `gsub`, `format`, `startswith`, `endswith`, `replace`
* **`color` & `Color3`:** 28 presets (`color.red`, `color.cyan`, `color.gold`, ...), `Color3.new`, `fromRGB`, `fromHSV`, `fromHSL`, `fromHex`, `.Lerp`, `.ToHSV`, `.ToHSL`, `.ToRGB`, `.hex`, `.paint`, `color.set`, `color.bg`, `color.reset`.