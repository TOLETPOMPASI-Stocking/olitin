# Olitin v0.5.3 Update Documentation

Olitin **v0.5.3** introduces OOP safety & utility tags, real class-level privacy (`local` / `@Protected`), value-type `struct`s, `enum`s, scoped cleanup via `defer`, arrow lambdas (`=>`), null-safety operators (`??`, `??=`, `?.`, `?[`, `?.()`), and live `@Deprecated` strikethrough diagnostics in the VS Code extension.

> **Note:** Because GitHub Markdown does not yet include a built-in `olitin` highlighter, the code blocks below use `lua` for the closest visual syntax highlighting. Inside VS Code with the Olitin extension installed, `.oli` / `.olitin` files receive full native Olitin highlighting.

---

## 1. OOP & Function Tags (`@Tag`)

| Tag | Applies To | Behavior |
| :--- | :--- | :--- |
| `@Override` | Class method | Verifies the method overrides an existing method in a parent class; raises an error on typos/mismatches. |
| `@Final` | Class or method | Prevents subclassing (`extends`) on classes, or prevents overriding on methods. |
| `@Abstract` | Class or method | Marks an abstract blueprint. Cannot be instantiated directly; concrete subclasses must implement all `@Abstract` methods. |
| `@Static` | Class/struct field or method | Belongs to the type itself (`ClassName.member`) rather than individual instances. |
| `@Protected` | Class field or method | Accessible only within the declaring class and its subclasses. |
| `local` (inside class) | Class/struct field or method | **True private visibility:** accessible only inside the declaring class itself (`this.secret`). |
| `@Cache` | Function or method | Memoizes return values keyed by arguments for near-instant repeated lookups. |
| `@Deprecated` | Function, method, class, struct, enum | Prints a yellow runtime warning and renders with a strikethrough in VS Code. |

### Example: `@Abstract`, `@Override`, `@Final`, `@Static`, `@Protected`, and `local`

```lua
@Abstract
class Entity
    @Static int variable count = 0
    local string variable secretCode = "XYZ-01"   | Private to Entity only
    @Protected int variable baseHp = 100          | Accessible to Entity and subclasses
    string variable name

    function init(string name)
        this.name = name
        Entity.count += 1
    end

    @Abstract string function speak()
    end

    @Final string function badge()
        return `[Entity: {this.name}]`
    end

    @Static int function total()
        return Entity.count
    end
end

@Final
class Wolf extends Entity
    function init(string name)
        super(name)
        this.baseHp += 25   | Allowed because baseHp is @Protected
    end

    @Override string function speak()
        return `{this.name} howls! (HP: {this.baseHp})`
    end
end

variable w = Wolf("Fang")
print(w.badge(), "->", w.speak(), "| Total:", Entity.total())
```

### Example: `@Cache` and `@Deprecated`

```lua
@Cache
int function fib(int n)
    if n <= 1 then return n end
    return fib(n - 1) + fib(n - 2)
end
print(fib(35))   | 9227465 (computed in < 1 ms)

@Deprecated("use greetV2() instead")
string function oldGreet(string name)
    return "Hello " .. name
end
print(oldGreet("Olitin"))
```

---

## 2. `struct` (Value Type)

While `class` is a reference type (`b = a` shares the same object), **`struct`** is a **value type**: it is automatically copied on assignment, parameter passing, and return, and supports structural value equality (`a == c`).

* When no `init` method is defined, Olitin automatically provides positional and named construction (`Vec2(3.0, 4.0)` or `Vec2(x = 3.0, y = 4.0)`).

```lua
struct Vec2
    float variable x = 0.0
    float variable y = 0.0

    float function length()
        return math.sqrt(this.x * this.x + this.y * this.y)
    end
end

variable a = Vec2(3.0, 4.0)
variable b = a          | Independent copy
b.x = 99.0

print(a.x, b.x)         | 3.0  99.0 (a is untouched)
print(a == Vec2(3, 4))  | true (value equality)
```

---

## 3. `enum` (Enumerations)

Supports both brace syntax (`enum Name { ... }`) and block syntax (`enum Name ... end`). Members auto-increment starting from `1` unless assigned explicit values.

```lua
enum Direction { North, South, East, West }

enum HttpStatus
    Ok = 200
    NotFound = 404
    Error = 500
end

variable st = HttpStatus.NotFound
print(st, st.name, st.value)                    | HttpStatus.NotFound  NotFound  404
print(HttpStatus.fromValue(200) == HttpStatus.Ok) | true
print(Direction.North in Direction, len(Direction)) | true  4

for d in Direction do
    print(d.name, "->", d.value)
end
```

---

## 4. Arrow Lambdas (`=>`)

A concise alternative to `function ... end` for callbacks and short expressions. Multi-statement bodies use `=> do ... end`.

```lua
variable dbl = x => x * 2
variable add = (int a, int b = 10) => a + b
variable incSq = (x) => do
    local variable y = x + 1
    return y * y
end

table variable nums = {5, 1, 9, 3, 7}
table.sort(nums, (a, b) => a > b)
print(nums)   | { 9, 7, 5, 3, 1 }
```

---

## 5. Null-Safety Operators (`??`, `??=`, `?.`, `?[`, `?.()`)

| Operator | Meaning | Example |
| :--- | :--- | :--- |
| `a ?? b` | Returns `b` only if `a` is `null` or `void` (`false` and `0` are preserved). | `variable theme = cfg ?? "Dark"` |
| `a ??= b` | Assigns `b` only if `a` is currently `null`. | `cfg.theme ??= "Default"` |
| `a?.prop` | Returns `null` safely if `a` is `null`. | `player?.weapon?.dmg ?? 0` |
| `a?[i]` | Returns `null` safely if `a` is `null`. | `items?[1] ?? -1` |
| `fn?.(x)` | Skips call and returns `null` if `fn` is `null`. | `callback?.("done")` |

```lua
variable data = null
variable name = data?.profile?.name ?? "Guest"
variable first = data?[1] ?? -1

variable x = null
x ??= 42
x ??= 100   | Ignored because x is no longer null (stays 42)
```

---

## 6. `defer` (Scoped Cleanup)

Schedules a statement or `do ... end` block to run automatically when leaving the enclosing block or function — whether via normal completion, early `return`, or thrown error — in **LIFO (last-in, first-out)** order.

```lua
function process()
    print("1. Opened")
    defer print("3. Final cleanup")
    defer do
        print("2. Inner cleanup")
    end
    return "OK"
end

print(process())
```

---

## 7. VS Code Extension v0.5.3 Highlights

* **Live `@Deprecated` strikethrough:** Any function, method, class, struct, or enum tagged with `@Deprecated` is automatically rendered with a strikethrough at both its declaration and all usages in the file, with hover reason messages.
* Added highlighting, autocomplete, folding, and snippets for `struct`, `enum`, `defer`, `=>`, `??`, `??=`, `?.`, `?[`, and all new `@Tag`s.
