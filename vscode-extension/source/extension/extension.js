const vscode = require("vscode");
const path = require("path");
const fs = require("fs");

const KEYWORDS = [
  "variable", "const", "local", "global", "void",
  "int", "integer", "float", "string", "str", "bool", "boolean", "table", "color",
  "function", "fn", "class", "extends", "super", "this", "new",
  "if", "then", "else", "elseif", "switch", "case", "default", "end",
  "while", "do", "for", "in", "repeat", "until", "break", "continue",
  "try", "catch", "finally", "throw", "with", "as",
  "return", "selfReturn", "delay", "pyimport", "from",
  "true", "false", "null", "and", "or", "not"
];

const BUILTINS = [
  ["print", "print(...values) — Print values to stdout"],
  ["input", "input(prompt?) — Read a line from stdin"],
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
  ["error", "error(message) — Throw an Olitin runtime error"]
];

const TAGS = [
  ["NoNullable", "Forbid null values on this variable or function return"],
  ["NoAssignCancel", "Keep variable creation/assignment even when inner print runs"],
  ["NoPrintCancel", "Prevent inner return from cancelling print()"],
  ["NoSelfReturnEffect", "Ignore incoming selfReturn value from the block above"]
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
  io: ["read", "write", "open"],
  task: [
    "wait", "spawn", "delay", "runFile", "cancel", "wake", "cancelAll",
    "isCancelled", "isRunning", "isDone", "join", "current", "register", "get"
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
  ["join()", "Wait for a task handle to finish"]
];

const COLOR_SCOPE_MAP = [
  { key: "localGlobal", name: "Olitin: local / global / l / g", scope: "storage.modifier.visibility.olitin" },
  { key: "const", name: "Olitin: const / c", scope: "storage.modifier.const.olitin" },
  { key: "variable", name: "Olitin: variable / v", scope: "storage.modifier.variable.olitin" },
  { key: "types", name: "Olitin: types (int, float, i, f, s, b, t, void)", scope: "storage.type.primitive.olitin" },
  { key: "selfReturn", name: "Olitin: selfReturn", scope: "keyword.control.selfReturn.olitin" },
  { key: "return", name: "Olitin: return", scope: "keyword.control.return.olitin" },
  { key: "keywords", name: "Olitin: control keywords", scope: ["keyword.control.olitin", "keyword.operator.logical.olitin", "storage.modifier.olitin"] },
  { key: "tags", name: "Olitin: @Tags", scope: "entity.name.tag.decorator.olitin" },
  { key: "thisSuper", name: "Olitin: this / super / Parent", scope: "variable.language.this.olitin" },
  { key: "functions", name: "Olitin: function / fn & names", scope: ["storage.type.function.olitin", "entity.name.function.olitin", "entity.name.function.call.olitin"] },
  { key: "classes", name: "Olitin: class / extends & names", scope: ["storage.type.class.olitin", "storage.modifier.extends.olitin", "entity.name.type.class.olitin", "entity.other.inherited-class.olitin"] },
  { key: "builtins", name: "Olitin: builtins & stdlib", scope: ["support.function.builtin.olitin", "support.class.library.olitin"] },
  { key: "strings", name: "Olitin: strings & templates", scope: ["string.quoted.double.olitin", "string.quoted.single.olitin", "string.template.olitin"] },
  { key: "numbers", name: "Olitin: numbers & suffixes", scope: "constant.numeric.olitin" },
  { key: "comments", name: "Olitin: comments (| and |>...<)", scope: ["comment.line.pipe.olitin", "comment.block.olitin"] },
  { key: "operators", name: "Olitin: operators & # conversions", scope: ["keyword.operator.olitin", "keyword.operator.conversion.olitin"] }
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
    for (const candidate of [
      path.join(root, "olitin.exe"),
      path.join(root, "Current", "olitin.exe"),
      path.join(root, "olitin.bat"),
      path.join(root, "Current", "olitin.bat")
    ]) {
      if (fs.existsSync(candidate)) {
        return candidate;
      }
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
  const isPath =
    exe.includes("\\") ||
    exe.includes("/") ||
    exe.toLowerCase().endsWith(".bat") ||
    exe.toLowerCase().endsWith(".exe");
  const prefix = isPath ? `& ${quoteForShell(exe)}` : exe;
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

function activate(context) {
  setRunningState(false);
  applyCustomHighlightColors().catch(() => {});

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
