const vscode = require("vscode");
const path = require("path");
const fs = require("fs");
const os = require("os");
const cp = require("child_process");

const KEYWORDS = [
  "variable", "const", "local", "global", "void",
  "int", "integer", "float", "string", "str", "bool", "boolean", "table", "color",
  "function", "fn", "class", "extends", "super", "this", "new", "struct", "enum", "defer",
  "if", "then", "else", "elseif", "switch", "case", "default", "end",
  "while", "do", "for", "in", "repeat", "until", "break", "continue",
  "try", "catch", "finally", "throw", "with", "as",
  "return", "selfReturn", "delay", "import", "pyimport", "from",
  "true", "false", "null", "and", "or", "not",
  "band", "bor", "bxor", "bnot", "lshift", "rshift"
];

const BUILTINS = [
  ["print", "print(...values) — Print values to stdout"],
  ["input", "input(prompt?) — Read a line from stdin"],
  ["richPrint", "richPrint(...values) — Print HTML/RichText formatted text to terminal"],
  ["richInput", "richInput(prompt?) — Prompt with HTML/RichText formatting and read stdin"],
  ["richFormat", "richFormat(...values) — Convert HTML/RichText markup to ANSI string"],
  ["wait", "wait(seconds) — Cancellable sleep (returns true if completed, false if woken)"],
  ["type", "type(value) — Return type or class name as string"],
  ["isinstance", "isinstance(obj, Class) — Check class inheritance"],
  ["tostring", "tostring(value) — Convert value to string"],
  ["toint", "toint(value) — Convert value to int"],
  ["tofloat", "tofloat(value) — Convert value to float"],
  ["tobool", "tobool(value) — Strict boolean conversion"],
  ["len", "len(value) — Length of string or table"],
  ["pairs", "pairs(tbl) — Iterate all key-value pairs"],
  ["ipairs", "ipairs(tbl) — Iterate 1-based sequential items"],
  ["range", "range(stop) / range(start, stop, step?) — Integer iterator"],
  ["require", "require(modulePath) — Import another .oli/.olitin module"],
  ["error", "error(message) — Throw an Olitin runtime error"],
  ["richError", "richError(...values) — Throw a custom-colored RichText error (catchable with try/catch)"],
  ["warn", "warn(...values) — Print a yellow [WARN] warning to stderr without stopping execution"],
  ["richWarn", "richWarn(...values) — Print a RichText-styled [WARN] warning to stderr"],
  ["assert", "assert(condition, message?) — Raise an error (supports RichText) if condition is falsy"]
];

const TAGS = [
  ["NoNullable", "Forbid null values on this variable or function return"],
  ["NoAssignCancel", "Keep variable creation/assignment even when inner print runs"],
  ["NoPrintCancel", "Prevent inner return from cancelling print()"],
  ["NoSelfReturnEffect", "Ignore incoming selfReturn value from the block above"],
  ["Override", "Verify this method overrides a method from a parent class"],
  ["Final", "Prevent a class from being extended or a method from being overridden"],
  ["Abstract", "Mark a class or method as abstract (subclasses must implement it)"],
  ["Static", "Belongs to the class/struct itself rather than instances"],
  ["Protected", "Accessible only inside the declaring class and its subclasses"],
  ["Cache", "Memoize function/method return values by arguments"],
  ["Deprecated", "Mark a function, method, class, struct, or enum as deprecated (shows strikethrough)"],
  ["SituationalCommentErrorState", "Skip situational comments that throw runtime or syntax errors (@SCES)"],
  ["SCES", "Short alias for @SituationalCommentErrorState (optional: @SCES(\"log\"))"],
  ["NN", "Short alias for @NoNullable"],
  ["NAC", "Short alias for @NoAssignCancel"],
  ["NPC", "Short alias for @NoPrintCancel"],
  ["NSRE", "Short alias for @NoSelfReturnEffect"],
  ["Ovr", "Short alias for @Override"],
  ["Fin", "Short alias for @Final"],
  ["Abs", "Short alias for @Abstract"],
  ["Stat", "Short alias for @Static"],
  ["Prot", "Short alias for @Protected"],
  ["Cch", "Short alias for @Cache"],
  ["Dep", "Short alias for @Deprecated (shows strikethrough)"]
];

const MEMBER_MAP = {
  math: [
    "pi", "huge", "e", "tau", "abs", "acos", "asin", "atan", "atan2", "ceil",
    "clamp", "cos", "cosh", "deg", "exp", "floor", "fmod", "frexp", "ldexp",
    "lerp", "log", "log10", "map", "max", "min", "modf", "noise", "pow",
    "rad", "random", "randomseed", "round", "sign", "sin", "sinh", "sqrt", "tan", "tanh"
  ],
  table: [
    "insert", "remove", "find", "contains", "concat", "sort", "clone",
    "clear", "freeze", "isfrozen", "create", "move", "pack", "unpack",
    "maxn", "keys", "values"
  ],
  string: [
    "upper", "lower", "len", "reverse", "trim", "rep", "sub", "split",
    "byte", "char", "find", "match", "gmatch", "gsub", "format",
    "startswith", "endswith", "replace"
  ],
  color: [
    "black", "white", "red", "green", "blue", "yellow", "cyan", "magenta",
    "orange", "purple", "pink", "gray", "lime", "teal", "gold", "silver",
    "new", "rgb", "hsv", "hsl", "hex", "set", "bg", "reset", "paint"
  ],
  Color3: ["new", "fromRGB", "fromHSV", "fromHSL", "fromHex"],
  io: ["read", "richRead", "write", "richWrite", "open"],
  glide: ["create", "value", "eval", "lerp", "Style", "Direction", "Glide"],
  space3d: ["Scene", "Mesh", "Vec3", "Vec2", "Material", "MouseBehavior", "Texture", "Skybox", "Sound", "playSound", "weld", "link", "Object3D", "Camera", "Weld", "Link", "Bone", "Frame", "TextLabel", "TextButton", "ImageLabel", "ImageButton", "ProgressBar", "TextBox", "ScrollingFrame", "BillboardGui", "UIListLayout", "UIGridLayout", "UICorner", "UIStroke", "UIShadow", "UIPadding", "UIGradient", "UIScale", "UIAspectRatioConstraint", "ParticleEmitter2D", "ParticleEmitter3D", "backend"],
  MouseBehavior: ["Default", "LockCenter", "LockCurrent"],
  Mesh: ["cube", "box", "pyramid", "sphere", "plane", "cylinder", "load", "loadOBJ", "loadFBX", "loadGLTF", "loadSTL", "loadPLY"],
  Material: ["None", "Smooth", "Neon", "Shiny", "Straight", "Glass", "Metal"],
  Texture: ["load", "solid", "checker", "animated"],
  task: [
    "wait", "spawn", "defer", "delay", "runFile", "cancel", "wake", "cancelAll",
    "isCancelled", "isRunning", "isDone", "join", "current", "register", "get"
  ],
  bit32: [
    "band", "bor", "bxor", "bnot", "btest", "lshift", "rshift",
    "arshift", "lrotate", "rrotate", "extract", "replace", "countlz", "countrz"
  ],
  chrono: [
    "now", "clock", "ms", "since", "date", "format", "parts", "sleep", "measure"
  ],
  json: ["encode", "decode", "tryDecode"],
  fs: [
    "exists", "isFile", "isDir", "readText", "writeText", "richWriteText",
    "appendText", "mkdir", "remove", "rename", "copy", "listDir",
    "cwd", "join", "basename", "dirname", "ext", "abspath", "size"
  ],
  tagger: [
    "add", "remove", "has", "get", "getTags", "clear", "allTags", "onAdded", "onRemoved"
  ],
  decay: ["after", "addItem", "cancel", "remaining", "count", "clear"],
  signal: ["new"],
  coroutine: [
    "create", "resume", "yield", "status", "wrap", "running", "isyieldable", "close"
  ],
  flow: ["create", "yield", "from", "range"],
  touch: [
    "count", "isTouching", "fingers", "enabled", "simulateWithMouse",
    "longPressTime", "doubleTapTime", "onTouchDown", "onTouchMove", "onTouchUp",
    "onTap", "onDoubleTap", "onLongPress", "onDrag", "onPinch", "onTwoFingerDrag"
  ]
};

const CHAIN_PROPS = [
  ["tostring", "Convert value to string"],
  ["toint", "Convert value to int"],
  ["tofloat", "Convert value to float"],
  ["tobool", "Convert value to bool"],
  ["type", "Get value type name"],
  ["len", "Get string or table length"],
  ["cancel()", "Cancel a task handle"],
  ["wake()", "Wake a waiting task early"],
  ["join()", "Wait for a task handle to finish"],
  ["play()", "Start or resume a Glide animation"],
  ["pause()", "Pause a running Glide animation"],
  ["resume()", "Resume a paused Glide animation"],
  ["wait()", "Wait until a Glide animation finishes or is cancelled"],
  ["lookVector", "Forward unit Vec3 of a 3D Object or Camera"],
  ["rightVector", "Right unit Vec3 of a 3D Object or Camera (negate for left)"],
  ["upVector", "Up unit Vec3 of a 3D Object or Camera (negate for down)"],
  ["weldTo()", "Rigidly weld another Object3D as Part1 to this Part0"],
  ["linkWith()", "Mutually link two equal primary Object3D parts"],
  ["playAnimation()", "Play a skeletal bone animation clip"],
  ["setResolution()", "Resize the 3D window live: scene.setResolution(width, height)"],
  ["maximize()", "Maximize the 3D window cleanly without breaking OpenGL"],
  ["restore()", "Restore the 3D window from maximized/fullscreen to windowed size"],
  ["maximized", "Boolean indicating whether the 3D window is maximized"],
  ["fullscreen", "Toggle borderless desktop fullscreen live (true / false)"],
  ["backfaceCulling", "Render only camera-facing polygons (true by default)"],
  ["doubleSided", "Render both sides of a 3D mesh (auto true for Plane & Glass)"],
  ["touch", "Mobile / Android multi-touch & gesture controller on Scene"],
  ["objects", "Table of all Object3D instances currently in the Scene"],
  ["addTag()", "Attach an ObjectTag (tagger) to this Object3D or UIElement"],
  ["removeTag()", "Remove an ObjectTag from this Object3D or UIElement"],
  ["hasTag()", "Check whether this Object3D or UIElement has an ObjectTag"],
  ["getTags()", "Return a table of all ObjectTags on this object"],
  ["destroy()", "Safely remove this Object3D or UIElement and clear its tags"],
  ["richWrite()", "Write RichText-formatted ANSI text to an open file handle"],
  ["connect()", "Connect a listener callback to a Signal"],
  ["once()", "Connect a one-shot listener callback to a Signal"],
  ["fire()", "Fire a Signal with arguments to all connected listeners"],
  ["disconnect()", "Disconnect a SignalConnection"],
  ["next()", "Advance a flow generator to its next yielded value"],
  ["reset()", "Reset a flow generator back to the beginning"],
  ["take()", "Take up to N values from a flow generator as a table"],
  ["collect()", "Collect remaining values from a flow generator into a table"]
];

const COLOR_SCOPE_MAP = [
  { key: "localGlobal", name: "Olitin: local / global / l / g", scope: "storage.modifier.visibility.olitin" },
  { key: "const", name: "Olitin: const / c", scope: "storage.modifier.const.olitin" },
  { key: "variable", name: "Olitin: variable / v", scope: "storage.modifier.variable.olitin" },
  { key: "types", name: "Olitin: types (int, float, i, f, s, b, t, void)", scope: "storage.type.primitive.olitin" },
  { key: "selfReturn", name: "Olitin: selfReturn", scope: "keyword.control.selfReturn.olitin" },
  { key: "return", name: "Olitin: return", scope: "keyword.control.return.olitin" },
  { key: "keywords", name: "Olitin: control keywords", scope: ["keyword.control.olitin", "keyword.control.situational.olitin", "keyword.operator.expression.logical.olitin", "storage.modifier.olitin"] },
  { key: "tags", name: "Olitin: @Tags", scope: "entity.name.tag.decorator.olitin" },
  { key: "thisSuper", name: "Olitin: this / super / Parent", scope: "variable.language.this.olitin" },
  { key: "functions", name: "Olitin: function / fn & names", scope: ["storage.type.function.olitin", "storage.type.function.arrow.olitin", "entity.name.function.olitin", "entity.name.function.call.olitin"] },
  { key: "classes", name: "Olitin: class / extends & names", scope: ["storage.type.class.olitin", "storage.modifier.extends.olitin", "entity.name.type.class.olitin", "entity.other.inherited-class.olitin"] },
  { key: "builtins", name: "Olitin: builtins & stdlib", scope: ["support.function.builtin.olitin", "support.class.library.olitin"] },
  { key: "strings", name: "Olitin: strings & templates", scope: ["string.quoted.double.olitin", "string.quoted.single.olitin", "string.template.olitin"] },
  { key: "numbers", name: "Olitin: numbers & suffixes", scope: "constant.numeric.olitin" },
  { key: "comments", name: "Olitin: comments (| and |>...<)", scope: ["comment.line.pipe.olitin", "comment.block.olitin"] },
  { key: "operators", name: "Olitin: operators & # conversions", scope: ["keyword.operator.olitin", "keyword.operator.expression.olitin", "keyword.operator.cast.conversion.olitin"] }
];

const MANAGED_RULE_PREFIX = "Olitin: ";

let olitinTerminal = null;
let isRunning = false;
let lastStopClickAt = 0;

function setRunningState(running) {
  isRunning = running;
  vscode.commands.executeCommand("setContext", "olitin.isRunning", running);
}

function resolveOlitinCommand(filePath) {
  const cfg = vscode.workspace.getConfiguration("olitin");
  const configured = (cfg.get("executablePath") || "olitin").trim();
  if (configured && configured !== "olitin") {
    return configured;
  }
  const isWin = process.platform === "win32";
  const folders = vscode.workspace.workspaceFolders || [];
  const searchRoots = folders.map((f) => f.uri.fsPath);
  if (filePath) {
    let dir = path.dirname(filePath);
    for (let i = 0; i < 4; i++) {
      searchRoots.push(dir);
      const parent = path.dirname(dir);
      if (parent === dir) break;
      dir = parent;
    }
  }
  for (const root of searchRoots) {
    const candidates = isWin
      ? [
          path.join(root, "olitin.exe"),
          path.join(root, "Current", "olitin.exe"),
          path.join(root, "olitin.bat"),
          path.join(root, "Current", "olitin.bat")
        ]
      : [
          path.join(root, "olitin.sh"),
          path.join(root, "Current", "olitin.sh"),
          path.join(root, "olitin")
        ];
    for (const candidate of candidates) {
      try {
        if (fs.existsSync(candidate) && fs.statSync(candidate).isFile()) {
          return candidate;
        }
      } catch (_) {}
    }
  }
  if (!isWin) {
    const home = os.homedir();
    for (const sysCand of [
      path.join(home, ".local", "bin", "olitin"),
      "/usr/local/bin/olitin"
    ]) {
      try {
        if (fs.existsSync(sysCand) && fs.statSync(sysCand).isFile()) {
          return sysCand;
        }
      } catch (_) {}
    }
  }
  return "olitin";
}

function getTerminal() {
  if (olitinTerminal && olitinTerminal.exitStatus === undefined) {
    return olitinTerminal;
  }
  olitinTerminal = vscode.window.createTerminal("Olitin");
  return olitinTerminal;
}

function quoteForShell(str) {
  return `"${str.replace(/"/g, '\\"')}"`;
}

function buildRunLine(exe, args) {
  const isWin = process.platform === "win32";
  const isPath =
    exe.includes("\\") ||
    exe.includes("/") ||
    exe.toLowerCase().endsWith(".bat") ||
    exe.toLowerCase().endsWith(".exe") ||
    exe.toLowerCase().endsWith(".sh");

  let prefix;
  if (isWin) {
    prefix = isPath ? `& ${quoteForShell(exe)}` : exe;
  } else if (exe.toLowerCase().endsWith(".sh")) {
    prefix = `bash ${quoteForShell(exe)}`;
  } else {
    prefix = isPath ? quoteForShell(exe) : exe;
  }

  if (!args || args.length === 0) {
    return prefix;
  }
  return `${prefix} ${args.map(quoteForShell).join(" ")}`;
}

async function applyCustomHighlightColors() {
  const olitinColors = vscode.workspace.getConfiguration("olitin.colors");
  const newRules = [];

  for (const entry of COLOR_SCOPE_MAP) {
    const raw = (olitinColors.get(entry.key) || "").trim();
    if (!raw) continue;
    const hex = raw.startsWith("#") ? raw : `#${raw}`;
    if (!/^#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?([0-9a-fA-F]{2})?$/.test(hex)) {
      continue;
    }
    newRules.push({
      name: entry.name,
      scope: entry.scope,
      settings: { foreground: hex }
    });
  }

  const editorCfg = vscode.workspace.getConfiguration("editor");
  const inspected = editorCfg.inspect("tokenColorCustomizations");
  const current = inspected && inspected.globalValue ? JSON.parse(JSON.stringify(inspected.globalValue)) : {};
  const existingRules = Array.isArray(current.textMateRules) ? current.textMateRules : [];

  const nonOlitinRules = existingRules.filter(
    (r) => !(r && typeof r.name === "string" && r.name.startsWith(MANAGED_RULE_PREFIX))
  );
  const merged = [...nonOlitinRules, ...newRules];

  // Skip writing if nothing changed (prevents settings.json churn)
  if (JSON.stringify(existingRules) === JSON.stringify(merged)) {
    return;
  }

  if (merged.length > 0) {
    current.textMateRules = merged;
  } else {
    delete current.textMateRules;
  }

  await editorCfg.update(
    "tokenColorCustomizations",
    Object.keys(current).length > 0 ? current : undefined,
    vscode.ConfigurationTarget.Global
  );
}


// --- Live Olitin Diagnostics: @Deprecated/@Dep strikethrough, unused @SCES & misplaced @Tag warnings ---

/**
 * Replaces string literals ("...", '...', `...`), inline block comments (|>...<),
 * and plain line comments (|... excluding |? and |!) with spaces of identical length
 * so tag/keyword scanners never false-match text inside strings or comments while
 * preserving exact column offsets.
 */
function maskStringsAndComments(line) {
  const chars = line.split("");
  const n = chars.length;
  let i = 0;
  while (i < n) {
    const ch = chars[i];
    // Plain strings and template strings
    if (ch === '"' || ch === "'" || ch === "`") {
      const quote = ch;
      chars[i] = " ";
      i++;
      while (i < n) {
        if (chars[i] === "\\" && i + 1 < n) {
          chars[i] = " ";
          chars[i + 1] = " ";
          i += 2;
          continue;
        }
        const cur = chars[i];
        chars[i] = " ";
        i++;
        if (cur === quote) {
          break;
        }
      }
      continue;
    }
    // Comments starting with `|` (keep `|?` and `|!` situational comments intact!)
    if (ch === "|") {
      const nxt = i + 1 < n ? chars[i + 1] : "";
      if (nxt === "?" || nxt === "!") {
        i += 2;
        continue;
      }
      if (nxt === ">") {
        // Inline block comment `|> ... <`
        chars[i] = " ";
        chars[i + 1] = " ";
        i += 2;
        while (i < n) {
          const cur = chars[i];
          chars[i] = " ";
          i++;
          if (cur === "<") {
            break;
          }
        }
        continue;
      }
      // Plain line comment `| ...` to end of line
      while (i < n) {
        chars[i] = " ";
        i++;
      }
      break;
    }
    i++;
  }
  return chars.join("");
}

function scanDeprecatedSymbols(document, collection) {
  if (!document || document.languageId !== "olitin") {
    return;
  }
  const text = document.getText();
  const lines = text.split(/\r?\n/);
  const maskedLines = lines.map(maskStringsAndComments);
  const deprecatedMap = new Map();
  const diagnostics = [];

  const tagLineRe = /^\s*@[A-Za-z_][A-Za-z0-9_]*(?:\s*\([^)]*\))?\s*$/;
  const depTagRe = /@(?:Deprecated|Dep)\b(?:\s*\([^)]*\))?/;
  const depReasonRe = /\(\s*(?:"([^"]*)"|'([^']*)')\s*\)/;
  const scesTagRe = /@(?:SituationalCommentErrorState|SCES)\b(?:\s*\([^)]*\))?/;
  const classOnlyTagRe = /@(Override|Ovr|Static|Stat|Protected|Prot)\b/;
  const declRe = /^(?:\s*(?:local|global|l|g)\s+)?(?:(?:int|integer|float|string|str|bool|boolean|table|color|void|i|f|s|b|t|[A-Z][A-Za-z0-9_]*)\s+)?(?:function|fn|class|struct|enum)\s+([A-Za-z_][A-Za-z0-9_]*)/;
  const classOpenRe = /^\s*(?:(?:local|global|l|g)\s+)?(?:class|struct)\s+[A-Za-z_]/;
  const blockOpenRe = /\b(?:if|while|for|repeat|switch|try|with|function|fn|class|struct|do)\b/;
  const blockCloseRe = /^\s*(?:end|until)\b/;

  let pendingDeprecated = null;
  let pendingSces = null;
  let typeBlockDepth = 0;
  const blockStack = [];

  for (let i = 0; i < lines.length; i++) {
    const rawLine = lines[i];
    const line = maskedLines[i];
    const trimmed = line.trim();

    if (trimmed === "") {
      continue;
    }

    if (classOpenRe.test(line)) {
      blockStack.push("type");
      typeBlockDepth++;
    } else if (blockCloseRe.test(line)) {
      const popped = blockStack.pop();
      if (popped === "type" && typeBlockDepth > 0) {
        typeBlockDepth--;
      }
    } else if (blockOpenRe.test(line) && !/\bend\b/.test(line)) {
      blockStack.push("other");
    }

    // 1. Misplaced class-only tags outside class/struct
    const coMatch = line.match(classOnlyTagRe);
    if (coMatch && typeBlockDepth === 0) {
      diagnostics.push(
        new vscode.Diagnostic(
          new vscode.Range(i, coMatch.index, i, coMatch.index + coMatch[0].length),
          `@${coMatch[1]} can only be used inside a class or struct.`,
          vscode.DiagnosticSeverity.Warning
        )
      );
    }

    // 2. Unused @SituationalCommentErrorState / @SCES
    const scesMatch = line.match(scesTagRe);
    if (scesMatch) {
      // If a previous @SCES was still pending and another @SCES appears without a situational comment, warn on the old one only if not stacked
      const afterSces = line.slice(scesMatch.index + scesMatch[0].length).trim();
      if (afterSces !== "") {
        if (!/\|[?!]/.test(afterSces)) {
          diagnostics.push(
            new vscode.Diagnostic(
              new vscode.Range(i, scesMatch.index, i, scesMatch.index + scesMatch[0].length),
              "Unused @SituationalCommentErrorState (@SCES): no situational comment (|? / |!) found on this statement.",
              vscode.DiagnosticSeverity.Warning
            )
          );
        }
      } else {
        pendingSces = { line: i, start: scesMatch.index, end: scesMatch.index + scesMatch[0].length };
      }
    } else if (pendingSces !== null) {
      if (!tagLineRe.test(line)) {
        if (!/\|[?!]/.test(line)) {
          diagnostics.push(
            new vscode.Diagnostic(
              new vscode.Range(pendingSces.line, pendingSces.start, pendingSces.line, pendingSces.end),
              "Unused @SituationalCommentErrorState (@SCES): no situational comment (|? / |!) found on the following statement.",
              vscode.DiagnosticSeverity.Warning
            )
          );
        }
        pendingSces = null;
      }
    }

    // 3. @Deprecated / @Dep declarations
    const depMatch = line.match(depTagRe);
    if (depMatch) {
      const rawTagSlice = rawLine.slice(depMatch.index, depMatch.index + depMatch[0].length);
      const reasonMatch = rawTagSlice.match(depReasonRe);
      pendingDeprecated = reasonMatch ? (reasonMatch[1] || reasonMatch[2] || "") : "";
      const afterTag = line.slice(depMatch.index + depMatch[0].length);
      const sameDecl = afterTag.match(declRe);
      if (sameDecl) {
        const name = sameDecl[1];
        const col = line.indexOf(name, depMatch.index + depMatch[0].length);
        deprecatedMap.set(name, { reason: pendingDeprecated, declLine: i });
        const diag = new vscode.Diagnostic(
          new vscode.Range(i, col, i, col + name.length),
          pendingDeprecated ? `'${name}' is deprecated: ${pendingDeprecated}` : `'${name}' is deprecated.`,
          vscode.DiagnosticSeverity.Hint
        );
        diag.tags = [vscode.DiagnosticTag.Deprecated];
        diagnostics.push(diag);
        pendingDeprecated = null;
      }
      continue;
    }

    if (pendingDeprecated !== null) {
      if (tagLineRe.test(line)) {
        continue;
      }
      const dm = line.match(declRe);
      if (dm) {
        const name = dm[1];
        const col = line.indexOf(name, Math.max(0, dm.index));
        deprecatedMap.set(name, { reason: pendingDeprecated, declLine: i });
        const diag = new vscode.Diagnostic(
          new vscode.Range(i, col, i, col + name.length),
          pendingDeprecated ? `'${name}' is deprecated: ${pendingDeprecated}` : `'${name}' is deprecated.`,
          vscode.DiagnosticSeverity.Hint
        );
        diag.tags = [vscode.DiagnosticTag.Deprecated];
        diagnostics.push(diag);
      }
      pendingDeprecated = null;
    }
  }

  if (pendingSces !== null) {
    diagnostics.push(
      new vscode.Diagnostic(
        new vscode.Range(pendingSces.line, pendingSces.start, pendingSces.line, pendingSces.end),
        "Unused @SituationalCommentErrorState (@SCES): no situational comment (|? / |!) found.",
        vscode.DiagnosticSeverity.Warning
      )
    );
  }

  if (deprecatedMap.size > 0) {
    const names = Array.from(deprecatedMap.keys()).map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
    const usageRe = new RegExp(`\\b(${names.join("|")})\\b`, "g");
    for (let i = 0; i < maskedLines.length; i++) {
      const codePart = maskedLines[i];
      let m;
      usageRe.lastIndex = 0;
      while ((m = usageRe.exec(codePart)) !== null) {
        const name = m[1];
        const info = deprecatedMap.get(name);
        if (info.declLine === i) continue;
        const diag = new vscode.Diagnostic(
          new vscode.Range(i, m.index, i, m.index + name.length),
          info.reason ? `'${name}' is deprecated: ${info.reason}` : `'${name}' is deprecated.`,
          vscode.DiagnosticSeverity.Hint
        );
        diag.tags = [vscode.DiagnosticTag.Deprecated];
        diagnostics.push(diag);
      }
    }
  }

  collection.set(document.uri, diagnostics);
}


// --- Live Syntax Error Checker (uses real `olitin check --stdin --json`) ---
const syntaxTimers = new Map();
const syntaxSeq = new Map();

function runSyntaxCheck(document, syntaxCollection) {
  if (!document || document.languageId !== "olitin") {
    return;
  }
  const uriKey = document.uri.toString();
  const nextSeq = (syntaxSeq.get(uriKey) || 0) + 1;
  syntaxSeq.set(uriKey, nextSeq);

  const filePath = document.uri && document.uri.fsPath ? document.uri.fsPath : "";
  const exe = resolveOlitinCommand(filePath);
  const checkArgs = ["check", "--stdin", "--json"];
  if (filePath) {
    checkArgs.push("--filename", path.basename(filePath));
  }

  let child;
  try {
    const isBat = exe.toLowerCase().endsWith(".bat") || exe.toLowerCase().endsWith(".cmd");
    const isSh = exe.toLowerCase().endsWith(".sh");
    if (isBat && process.platform === "win32") {
      child = cp.spawn("cmd.exe", ["/c", exe, ...checkArgs], {
        windowsHide: true,
        stdio: ["pipe", "pipe", "pipe"]
      });
    } else if (isSh && process.platform !== "win32") {
      child = cp.spawn("bash", [exe, ...checkArgs], {
        stdio: ["pipe", "pipe", "pipe"]
      });
    } else {
      child = cp.spawn(exe, checkArgs, {
        windowsHide: true,
        shell: exe === "olitin" && process.platform === "win32",
        stdio: ["pipe", "pipe", "pipe"]
      });
    }
  } catch (_) {
    return;
  }

  let stdout = "";
  let settled = false;

  const finish = () => {
    if (settled) return;
    settled = true;
    if (syntaxSeq.get(uriKey) !== nextSeq) {
      return;
    }
    try {
      const trimmed = stdout.trim();
      if (!trimmed) return;
      const startJson = trimmed.indexOf("{");
      if (startJson < 0) return;
      const payload = JSON.parse(trimmed.slice(startJson));
      const list = Array.isArray(payload.diagnostics) ? payload.diagnostics : [];
      const vsDiags = list.map((d) => {
        const lineIdx = Math.max(0, (d.line || 1) - 1);
        const startCol = Math.max(0, (d.column || 1) - 1);
        const endCol = Math.max(startCol + 1, (d.endColumn || (startCol + 2)) - 1);
        const diag = new vscode.Diagnostic(
          new vscode.Range(lineIdx, startCol, lineIdx, endCol),
          d.message || "Syntax error",
          vscode.DiagnosticSeverity.Error
        );
        diag.source = "Olitin";
        return diag;
      });
      syntaxCollection.set(document.uri, vsDiags);
    } catch (_) {}
  };

  child.stdout.on("data", (chunk) => {
    stdout += chunk.toString("utf8");
  });
  child.on("error", () => {
    settled = true;
  });
  child.on("close", finish);

  try {
    child.stdin.write(document.getText(), "utf8");
    child.stdin.end();
  } catch (_) {
    settled = true;
  }
}

function scheduleSyntaxCheck(document, syntaxCollection, immediate) {
  if (!document || document.languageId !== "olitin") {
    return;
  }
  const uriKey = document.uri.toString();
  const prev = syntaxTimers.get(uriKey);
  if (prev) {
    clearTimeout(prev);
  }
  if (immediate) {
    runSyntaxCheck(document, syntaxCollection);
    return;
  }
  const timer = setTimeout(() => {
    syntaxTimers.delete(uriKey);
    runSyntaxCheck(document, syntaxCollection);
  }, 240);
  syntaxTimers.set(uriKey, timer);
}

function activate(context) {
  setRunningState(false);
  applyCustomHighlightColors().catch(() => {});

  const depDiagnostics = vscode.languages.createDiagnosticCollection("olitin-deprecated");
  const syntaxDiagnostics = vscode.languages.createDiagnosticCollection("olitin-syntax");
  for (const doc of vscode.workspace.textDocuments) {
    scanDeprecatedSymbols(doc, depDiagnostics);
    scheduleSyntaxCheck(doc, syntaxDiagnostics, true);
  }
  const docOpenListener = vscode.workspace.onDidOpenTextDocument((doc) => {
    scanDeprecatedSymbols(doc, depDiagnostics);
    scheduleSyntaxCheck(doc, syntaxDiagnostics, true);
  });
  const docChangeListener = vscode.workspace.onDidChangeTextDocument((e) => {
    scanDeprecatedSymbols(e.document, depDiagnostics);
    scheduleSyntaxCheck(e.document, syntaxDiagnostics, false);
  });
  const docSaveListener = vscode.workspace.onDidSaveTextDocument((doc) => {
    scanDeprecatedSymbols(doc, depDiagnostics);
    scheduleSyntaxCheck(doc, syntaxDiagnostics, true);
  });
  const docCloseListener = vscode.workspace.onDidCloseTextDocument((doc) => {
    depDiagnostics.delete(doc.uri);
    syntaxDiagnostics.delete(doc.uri);
    const t = syntaxTimers.get(doc.uri.toString());
    if (t) {
      clearTimeout(t);
      syntaxTimers.delete(doc.uri.toString());
    }
  });

  const cfgListener = vscode.workspace.onDidChangeConfiguration((e) => {
    if (e.affectsConfiguration("olitin.colors")) {
      applyCustomHighlightColors().catch(() => {});
    }
  });

  const closeListener = vscode.window.onDidCloseTerminal((term) => {
    if (term === olitinTerminal) {
      olitinTerminal = null;
      setRunningState(false);
    }
  });

  // Automatically detect when script execution ends in VS Code 1.93+ terminals
  if (typeof vscode.window.onDidEndTerminalShellExecution === "function") {
    context.subscriptions.push(
      vscode.window.onDidEndTerminalShellExecution((e) => {
        if (e.terminal === olitinTerminal) {
          setRunningState(false);
        }
      })
    );
  }

  const runCmd = vscode.commands.registerCommand("olitin.runFile", async (uri) => {
    let filePath = uri && uri.fsPath ? uri.fsPath : null;
    if (!filePath && vscode.window.activeTextEditor) {
      const doc = vscode.window.activeTextEditor.document;
      if (doc.isDirty) {
        await doc.save();
      }
      filePath = doc.fileName;
    }
    if (!filePath) {
      vscode.window.showWarningMessage("Open an .oli or .olitin file first to run it.");
      return;
    }
    const exe = resolveOlitinCommand(filePath);
    const term = getTerminal();
    term.show(true);
    setRunningState(true);
    term.sendText(buildRunLine(exe, [filePath]), true);
  });

  const stopCmd = vscode.commands.registerCommand("olitin.stopFile", () => {
    if (!olitinTerminal || olitinTerminal.exitStatus !== undefined) {
      setRunningState(false);
      return;
    }
    const now = Date.now();
    // Send Ctrl+C to stop the running Olitin script while keeping output visible.
    // If pressed twice within 2 seconds (for stuck processes), force-close the terminal.
    if (now - lastStopClickAt < 2000) {
      olitinTerminal.dispose();
      olitinTerminal = null;
      setRunningState(false);
      lastStopClickAt = 0;
      vscode.window.setStatusBarMessage("Olitin terminal force-stopped.", 2500);
      return;
    }
    lastStopClickAt = now;
    olitinTerminal.show(true);
    olitinTerminal.sendText("\x03", false);
    setRunningState(false);
    vscode.window.setStatusBarMessage("Olitin: Sent stop signal (Ctrl+C).", 2500);
  });

  const replCmd = vscode.commands.registerCommand("olitin.openRepl", () => {
    const active = vscode.window.activeTextEditor ? vscode.window.activeTextEditor.document.fileName : null;
    const exe = resolveOlitinCommand(active);
    const term = getTerminal();
    term.show(false);
    setRunningState(true);
    term.sendText(buildRunLine(exe, []), true);
  });

  const customizeColorsCmd = vscode.commands.registerCommand("olitin.customizeColors", () => {
    vscode.commands.executeCommand("workbench.action.openSettings", "olitin.colors");
  });

  const resetColorsCmd = vscode.commands.registerCommand("olitin.resetColors", async () => {
    const olitinColors = vscode.workspace.getConfiguration("olitin.colors");
    for (const entry of COLOR_SCOPE_MAP) {
      await olitinColors.update(entry.key, undefined, vscode.ConfigurationTarget.Global);
    }
    await applyCustomHighlightColors();
    vscode.window.showInformationMessage("Olitin highlight colors reset to VS Code theme defaults.");
  });

  const completionProvider = vscode.languages.registerCompletionItemProvider(
    "olitin",
    {
      provideCompletionItems(document, position) {
        const linePrefix = document.lineAt(position).text.slice(0, position.character);

        if (/@[A-Za-z_]*$/.test(linePrefix)) {
          return TAGS.map(([name, desc]) => {
            const item = new vscode.CompletionItem(name, vscode.CompletionItemKind.Keyword);
            item.detail = `@${name}`;
            item.documentation = desc;
            return item;
          });
        }

        const nsMatch = linePrefix.match(/\b([A-Za-z_][A-Za-z0-9_]*)\.\s*[A-Za-z_]*$/);
        if (nsMatch) {
          const ns = nsMatch[1];
          if (MEMBER_MAP[ns]) {
            return MEMBER_MAP[ns].map((m) => {
              const item = new vscode.CompletionItem(m, vscode.CompletionItemKind.Method);
              item.detail = `${ns}.${m}`;
              return item;
            });
          }
          return CHAIN_PROPS.map(([m, desc]) => {
            const item = new vscode.CompletionItem(m, vscode.CompletionItemKind.Property);
            item.documentation = desc;
            return item;
          });
        }

        const items = [];
        for (const kw of KEYWORDS) {
          items.push(new vscode.CompletionItem(kw, vscode.CompletionItemKind.Keyword));
        }
        for (const [name, desc] of BUILTINS) {
          const item = new vscode.CompletionItem(name, vscode.CompletionItemKind.Function);
          item.documentation = desc;
          items.push(item);
        }
        for (const ns of Object.keys(MEMBER_MAP)) {
          items.push(new vscode.CompletionItem(ns, vscode.CompletionItemKind.Module));
        }
        return items;
      }
    },
    ".",
    "@"
  );

  context.subscriptions.push(
    cfgListener,
    closeListener,
    runCmd,
    stopCmd,
    replCmd,
    customizeColorsCmd,
    resetColorsCmd,
    depDiagnostics,
    syntaxDiagnostics,
    docOpenListener,
    docChangeListener,
    docSaveListener,
    docCloseListener,
    completionProvider
  );
}

function deactivate() {
  setRunningState(false);
  if (olitinTerminal) {
    olitinTerminal.dispose();
    olitinTerminal = null;
  }
}

module.exports = { activate, deactivate };
