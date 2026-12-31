/* Olitin Language Support Plugin for Acode (Android) - v0.5.6
 * Supports both Ace Editor (classic Acode) and CodeMirror (modern Acode).
 */
(function () {
  const PLUGIN_ID = "olitin.language.acode";
  const ICON_DATA_URI = "data:image/png;base64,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";

  const CONTROL_KEYWORDS =
    "if|then|else|elseif|switch|case|default|end|while|do|for|in|repeat|until|" +
    "break|continue|try|catch|finally|throw|with|as|delay|defer|import|pyimport|from|return|selfReturn";

  const STORAGE_KEYWORDS =
    "variable|const|local|global|function|fn|class|extends|struct|enum|new|void";

  const TYPE_KEYWORDS =
    "int|integer|float|string|str|bool|boolean|table|color|" +
    "Vec3|Vec2|Glide|Mesh|Scene|Object3D|Camera|Material|MouseBehavior|Texture|Skybox|Sound|Weld|Link|Bone|Frame|TextLabel|TextButton|ImageLabel|ImageButton|ProgressBar|TextBox|ScrollingFrame|BillboardGui|UIListLayout|UIGridLayout|UICorner|UIStroke|UIShadow|UIPadding|UIGradient|UIScale|UIAspectRatioConstraint|ParticleEmitter2D|ParticleEmitter3D";

  const BUILTIN_FUNCTIONS =
    "print|input|richPrint|richInput|richFormat|wait|type|isinstance|" +
    "tostring|toint|tofloat|tobool|len|pairs|ipairs|range|error|require";

  const LIBRARIES = "math|table|string|color|Color3|io|task|glide|space3d";
  const CONSTANTS = "true|false|null";
  const LANG_VARS = "this|super";
  const LOGIC_OPS = "and|or|not";

  function registerAceOlitinMode() {
    if (typeof window === "undefined" || !window.ace || typeof window.ace.define !== "function") {
      return false;
    }

    try {
      window.ace.define(
        "ace/mode/olitin_highlight_rules",
        ["require", "exports", "module", "ace/lib/oop", "ace/mode/text_highlight_rules"],
        function (require, exports) {
          const oop = require("../lib/oop");
          const TextHighlightRules = require("./text_highlight_rules").TextHighlightRules;

          const OlitinHighlightRules = function () {
            const keywordMapper = this.createKeywordMapper(
              {
                "keyword.control": CONTROL_KEYWORDS,
                "storage.type": STORAGE_KEYWORDS,
                "support.type": TYPE_KEYWORDS,
                "support.function": BUILTIN_FUNCTIONS,
                "support.class": LIBRARIES,
                "constant.language": CONSTANTS,
                "variable.language": LANG_VARS,
                "keyword.operator": LOGIC_OPS
              },
              "identifier"
            );

            this.$rules = {
              start: [
                // Inline block comment |> ... <
                {
                  token: "comment.block",
                  regex: "\\|>",
                  next: "block_comment"
                },
                // Situational comments |? / |! (highlight marker, keep code active!)
                {
                  token: "keyword.control",
                  regex: "\\|[?!](?=\\(|>|\\s|$)"
                },
                // Plain line comment | ...
                {
                  token: "comment.line",
                  regex: "\\|(?![?!>]).*$"
                },
                // @Tags and short aliases (@SCES, @Dep, @Ovr, etc.)
                {
                  token: "entity.name.tag",
                  regex: "@[A-Za-z_][A-Za-z0-9_]*"
                },
                // Template string `... {code} ...`
                {
                  token: "string.interpolated",
                  regex: "`",
                  next: "template_str"
                },
                // Double-quoted string
                {
                  token: "string.quoted.double",
                  regex: '"(?:\\\\.|[^"\\\\])*"'
                },
                // Single-quoted string
                {
                  token: "string.quoted.single",
                  regex: "'(?:\\\\.|[^'\\\\])*'"
                },
                // Numbers with Olitin suffixes (8f, 8.5ir, 5ir10, 33.33fri)
                {
                  token: "constant.numeric",
                  regex: "\\b(?:\\d+\\.\\d*|\\.\\d+|\\d+)(?:fri|ir\\d+|ir|fr|f|i)?\\b"
                },
                // Conversion suffix #i, #f, #ir10, #s, #b
                {
                  token: "keyword.operator",
                  regex: "#(?:fri|ir\\d+|ir|fr|int|integer|float|str|string|bool|boolean|i|f|s|b)\\b"
                },
                // Operators (-?-, =>, ??, ??=, ?., ?[, \/, \/=, .., etc.)
                {
                  token: "keyword.operator",
                  regex: "-\\?-|\\\\/=|\\\\/|=>|\\?\\?=|\\?\\?|\\?\\.|\\?\\[|==|!=|~=|<=|>=|\\*\\*=|//=|\\+=|-=|\\*=|/=|%=|\\*\\*|//|\\.\\.|[=+\\-*/%<>]"
                },
                // Short declaration prefixes (e.g. `l c i v x`)
                {
                  token: ["storage.modifier", "text", "storage.type"],
                  regex: "\\b(l|g)(\\s+)(v|fn|variable|function|class|struct|enum|const|c)\\b"
                },
                // Identifiers & keywords
                {
                  token: keywordMapper,
                  regex: "[A-Za-z_][A-Za-z0-9_]*"
                },
                {
                  token: "paren.lparen",
                  regex: "[\\[\\(\\{]"
                },
                {
                  token: "paren.rparen",
                  regex: "[\\]\\)\\}]"
                },
                {
                  token: "text",
                  regex: "\\s+"
                }
              ],
              block_comment: [
                {
                  token: "comment.block",
                  regex: "<",
                  next: "start"
                },
                {
                  defaultToken: "comment.block"
                }
              ],
              template_str: [
                {
                  token: "constant.character.escape",
                  regex: "\\\\."
                },
                {
                  token: "string.interpolated",
                  regex: "`",
                  next: "start"
                },
                {
                  token: "paren.lparen",
                  regex: "\\{",
                  next: "template_code"
                },
                {
                  defaultToken: "string.interpolated"
                }
              ],
              template_code: [
                {
                  token: "paren.rparen",
                  regex: "\\}",
                  next: "template_str"
                },
                {
                  include: "start"
                }
              ]
            };
            this.normalizeRules();
          };

          oop.inherits(OlitinHighlightRules, TextHighlightRules);
          exports.OlitinHighlightRules = OlitinHighlightRules;
        }
      );

      window.ace.define(
        "ace/mode/olitin",
        ["require", "exports", "module", "ace/lib/oop", "ace/mode/text", "ace/mode/olitin_highlight_rules"],
        function (require, exports) {
          const oop = require("../lib/oop");
          const TextMode = require("./text").Mode;
          const OlitinHighlightRules = require("./olitin_highlight_rules").OlitinHighlightRules;

          const Mode = function () {
            this.HighlightRules = OlitinHighlightRules;
            this.$behaviour = this.$defaultBehaviour;
          };
          oop.inherits(Mode, TextMode);
          Mode.prototype.lineCommentStart = "|";
          Mode.prototype.blockComment = { start: "|>", end: "<" };
          Mode.prototype.$id = "ace/mode/olitin";

          exports.Mode = Mode;
        }
      );

      // Register in Acode's aceModes helper if available
      if (typeof acode !== "undefined" && typeof acode.require === "function") {
        try {
          const aceModes = acode.require("aceModes");
          if (aceModes && typeof aceModes.addMode === "function") {
            aceModes.addMode("olitin", "oli|olitin", "Olitin");
          }
        } catch (_) {}
      }

      // Also patch Ace's built-in modelist so auto-detection always picks Olitin
      try {
        const modelist = window.ace.require("ace/ext/modelist");
        if (modelist && Array.isArray(modelist.modes)) {
          const exists = modelist.modes.some((m) => m.name === "olitin");
          if (!exists) {
            const olitinMode = {
              name: "olitin",
              caption: "Olitin",
              mode: "ace/mode/olitin",
              extensions: "oli|olitin",
              extRe: /^.*\.(?:oli|olitin)$/i,
              supportsFile: function (filename) {
                return /^.*\.(?:oli|olitin)$/i.test(filename || "");
              }
            };
            modelist.modes.push(olitinMode);
            if (modelist.modesByName) {
              modelist.modesByName.olitin = olitinMode;
            }
          }
        }
      } catch (_) {}

      return true;
    } catch (_) {
      return false;
    }
  }

  function registerCodeMirrorOlitinMode() {
    if (typeof acode === "undefined" || typeof acode.require !== "function") {
      return false;
    }
    try {
      const editorLanguages = acode.require("editorLanguages");
      if (!editorLanguages || typeof editorLanguages.register !== "function") {
        return false;
      }

      const kwSet = new Set(CONTROL_KEYWORDS.split("|").concat(STORAGE_KEYWORDS.split("|"), LOGIC_OPS.split("|")));
      const typeSet = new Set(TYPE_KEYWORDS.split("|"));
      const builtinSet = new Set(BUILTIN_FUNCTIONS.split("|").concat(LIBRARIES.split("|")));
      const atomSet = new Set(CONSTANTS.split("|").concat(LANG_VARS.split("|")));

      const olitinStreamParser = {
        name: "olitin",
        startState: function () {
          return { inBlockComment: false, inTemplate: false };
        },
        token: function (stream, state) {
          if (state.inBlockComment) {
            while (!stream.eol()) {
              if (stream.next() === "<") {
                state.inBlockComment = false;
                break;
              }
            }
            return "comment";
          }
          if (state.inTemplate) {
            while (!stream.eol()) {
              const ch = stream.next();
              if (ch === "\\") {
                stream.next();
              } else if (ch === "`") {
                state.inTemplate = false;
                break;
              }
            }
            return "string";
          }
          if (stream.eatSpace()) return null;

          if (stream.match("|>")) {
            state.inBlockComment = true;
            return "comment";
          }
          if (stream.match(/^\|[?!]/)) {
            return "keyword";
          }
          if (stream.peek() === "|") {
            stream.skipToEnd();
            return "comment";
          }
          if (stream.match(/^@[A-Za-z_][A-Za-z0-9_]*/)) {
            return "meta";
          }
          if (stream.eat("`")) {
            state.inTemplate = true;
            return "string";
          }
          if (stream.match(/^"(?:\\.|[^"\\])*"/) || stream.match(/^'(?:\\.|[^'\\])*'/)) {
            return "string";
          }
          if (stream.match(/^(?:\d+\.\d*|\.\d+|\d+)(?:fri|ir\d+|ir|fr|f|i)?\b/)) {
            return "number";
          }
          if (stream.match(/^(?:-\?-|\\\/=|\\\/|=>|\?\?=|\?\?|\?\.|\?\[|==|!=|~=|<=|>=|\*\*=|\/\/=|\+=|-=|\*=|\/=|%=|\*\*|\/\/|\.\.|[=+\-*/%<>#])/)) {
            return "operator";
          }
          if (stream.match(/^[A-Za-z_][A-Za-z0-9_]*/)) {
            const w = stream.current();
            if (kwSet.has(w)) return "keyword";
            if (typeSet.has(w)) return "typeName";
            if (builtinSet.has(w)) return "variableName.standard";
            if (atomSet.has(w)) return "atom";
            return "variableName";
          }
          stream.next();
          return null;
        }
      };

      const cmLang = acode.require("codemirrorLanguage") || acode.require("@codemirror/language");
      if (cmLang && cmLang.StreamLanguage && typeof cmLang.StreamLanguage.define === "function") {
        editorLanguages.register({
          name: "Olitin",
          extensions: ["oli", "olitin"],
          load: async () => cmLang.StreamLanguage.define(olitinStreamParser)
        });
        return true;
      }
    } catch (_) {}
    return false;
  }

  class OlitinAcodePlugin {
    constructor() {
      this.$style = null;
      this.onFileSwitch = null;
    }

    applyModeToActiveFile() {
      try {
        const activeFile = editorManager && editorManager.activeFile;
        if (!activeFile) return;
        const name = activeFile.filename || activeFile.name || "";
        if (!/\.(?:oli|olitin)$/i.test(name)) return;
        if (activeFile.session && typeof activeFile.session.setMode === "function") {
          activeFile.session.setMode("ace/mode/olitin");
        }
      } catch (_) {}
    }

    injectFileIconCSS() {
      if (typeof document === "undefined") return;
      this.$style = document.createElement("style");
      this.$style.id = "olitin-acode-icon-style";
      this.$style.textContent = `
        .file_type_oli::before,
        .file_type_olitin::before {
          content: "" !important;
          display: inline-block !important;
          width: 18px !important;
          height: 18px !important;
          background-image: url("${ICON_DATA_URI}") !important;
          background-size: contain !important;
          background-repeat: no-repeat !important;
          background-position: center !important;
          vertical-align: middle !important;
        }
      `;
      document.head.appendChild(this.$style);
    }

    registerCommands() {
      try {
        const editor = editorManager && editorManager.editor;
        if (!editor || !editor.commands || typeof editor.commands.addCommand !== "function") {
          return;
        }
        editor.commands.addCommand({
          name: "olitin:copyRunCommand",
          description: "Olitin: Copy Run Command for Termux",
          exec: () => {
            const activeFile = editorManager && editorManager.activeFile;
            const fname = (activeFile && (activeFile.filename || activeFile.name)) || "main.oli";
            const cmd = `olitin "${fname}"`;
            try {
              if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText(cmd);
              }
            } catch (_) {}
            if (typeof window.toast === "function") {
              window.toast(`Copied: ${cmd}`);
            }
          }
        });
      } catch (_) {}
    }

    async init() {
      registerAceOlitinMode();
      registerCodeMirrorOlitinMode();
      this.injectFileIconCSS();
      this.registerCommands();

      this.onFileSwitch = () => this.applyModeToActiveFile();
      if (typeof editorManager !== "undefined" && typeof editorManager.on === "function") {
        editorManager.on("switch-file", this.onFileSwitch);
        editorManager.on("rename-file", this.onFileSwitch);
      }
      this.applyModeToActiveFile();
    }

    async destroy() {
      if (this.$style && this.$style.parentNode) {
        this.$style.parentNode.removeChild(this.$style);
      }
      if (this.onFileSwitch && typeof editorManager !== "undefined" && typeof editorManager.off === "function") {
        editorManager.off("switch-file", this.onFileSwitch);
        editorManager.off("rename-file", this.onFileSwitch);
      }
    }
  }

  if (typeof window !== "undefined" && window.acode) {
    const plugin = new OlitinAcodePlugin();
    window.acode.setPluginInit(PLUGIN_ID, async (baseUrl, $page, options) => {
      await plugin.init(baseUrl, $page, options);
    });
    window.acode.setPluginUnmount(PLUGIN_ID, async () => {
      await plugin.destroy();
    });
  }
})();
