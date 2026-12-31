"""Interactive Olitin REPL with live syntax highlighting, English default, and persistent `:lang`."""

import json
import os
from pathlib import Path
import re
import sys

from olitin import __version__
from olitin.ast import ExprStmt
from olitin.errors import OlitinError
from olitin.interpreter import Interpreter
from olitin.lexer import Lexer
from olitin.parser import Parser
from olitin.tokens import TokenKind
from olitin.values import display

_CYAN = "\033[38;2;6;182;212m"
_GREEN = "\033[38;2;34;197;94m"
_YELLOW = "\033[38;2;250;204;21m"
_RED = "\033[38;2;239;68;68m"
_DIM = "\033[90m"
_BOLD = "\033[1m"
_RESET = "\033[0m"

DEFAULT_LANG = "en"

_MESSAGES: dict[str, dict[str, str]] = {
    "en": {
        "subtitle": "Interactive Console (REPL)",
        "commands_bar": "Commands: :help  :vars  :lang  :clear  :reset  :exit",
        "tip_label": "Tip:",
        "tip_pt": "For live syntax highlighting run: olitin pip install prompt_toolkit",
        "help_vars": "show defined global variables",
        "help_lang": "switch REPL language (en / tr) — remembered next time",
        "help_clear": "clear the screen",
        "help_reset": "reset REPL memory",
        "help_exit": "exit the REPL",
        "no_vars": "(no variables defined yet)",
        "mem_reset": "Memory reset.",
        "lang_current": "Current language: {lang} (available: {avail})",
        "lang_usage": "Usage: :lang en  or  :lang tr",
        "lang_changed": "Language set to English (en). Saved for future sessions.",
        "lang_unknown": "Unknown language '{code}'. Available: {avail}",
        "internal_error": "Internal error: {err}",
    },
    "tr": {
        "subtitle": "Etkilesimli Konsol (REPL)",
        "commands_bar": "Komutlar: :help  :vars  :lang  :clear  :reset  :exit",
        "tip_label": "Ipucu:",
        "tip_pt": "Canli syntax renklendirmesi icin: olitin pip install prompt_toolkit",
        "help_vars": "tanimli global degiskenleri goster",
        "help_lang": "REPL dilini degistir (en / tr) — sonraki acilista hatirlanir",
        "help_clear": "ekrani temizle",
        "help_reset": "REPL hafizasini sifirla",
        "help_exit": "cikis",
        "no_vars": "(henuz degisken yok)",
        "mem_reset": "Hafiza sifirlandi.",
        "lang_current": "Mevcut dil: {lang} (desteklenen: {avail})",
        "lang_usage": "Kullanim: :lang en  veya  :lang tr",
        "lang_changed": "Dil Turkce (tr) olarak ayarlandi ve kaydedildi.",
        "lang_unknown": "Bilinmeyen dil '{code}'. Desteklenenler: {avail}",
        "internal_error": "Ic hata: {err}",
    },
}

_LANG_ALIASES = {
    "en": "en",
    "eng": "en",
    "english": "en",
    "tr": "tr",
    "tur": "tr",
    "turkish": "tr",
    "turkce": "tr",
}

_REPL_COMPLETIONS = [
    "variable", "const", "local", "global", "int", "float", "string", "bool", "table", "color", "void",
    "function", "fn", "class", "extends", "super", "this", "new", "struct", "enum", "defer",
    "if", "then", "else", "elseif", "switch", "case", "default", "end",
    "while", "for", "in", "do", "repeat", "until", "break", "continue",
    "try", "catch", "finally", "throw", "with", "as",
    "return", "selfReturn", "delay", "import", "pyimport", "from", "require",
    "true", "false", "null", "and", "or", "not",
    "@NoNullable", "@NoAssignCancel", "@NoPrintCancel", "@NoSelfReturnEffect", "@Override", "@Final", "@Abstract", "@Static", "@Protected", "@Cache", "@Deprecated", "@SituationalCommentErrorState", "@SCES", "@NN", "@NAC", "@NPC", "@NSRE", "@Ovr", "@Fin", "@Abs", "@Stat", "@Prot", "@Cch", "@Dep",
    "print", "input", "richPrint", "richInput", "richFormat", "wait", "type", "isinstance", "tostring", "toint", "tofloat", "tobool", "len",
    "pairs", "ipairs", "range", "error",
    "math.", "table.", "string.", "color.", "Color3.", "io.", "task.",
    "task.cancel", "task.wake", "task.spawn", "task.delay", "task.runFile", "task.wait", "task.join",
    ":help", ":vars", ":lang", ":clear", ":reset", ":exit",
]


def _default_config_path() -> Path:
    env_override = os.environ.get("OLITIN_CONFIG_PATH")
    if env_override:
        return Path(env_override)
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / "Olitin" / "config.json"
    return Path.home() / ".olitin" / "config.json"


def load_saved_lang(config_path: Path | None = None) -> str:
    path = _default_config_path() if config_path is None else config_path
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        lang = str(data.get("lang", DEFAULT_LANG)).lower()
        if lang in _MESSAGES:
            return lang
    except Exception:
        pass
    return DEFAULT_LANG


def save_lang(lang: str, config_path: Path | None = None) -> None:
    path = _default_config_path() if config_path is None else config_path
    data: dict = {}
    try:
        if path.is_file():
            data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        data = {}
    data["lang"] = lang
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except OSError:
        pass


def normalize_lang(raw: str) -> str | None:
    return _LANG_ALIASES.get(raw.strip().lower())


def needs_more_input(buffer: str) -> bool:
    """Return True if the current REPL buffer has an unclosed block, parenthesis, or string."""
    try:
        tokens = Lexer(buffer, "<repl>").tokenize()
    except OlitinError as err:
        return "unterminated" in err.message.lower()

    paren_depth = 0
    for tok in tokens:
        k = tok.kind
        if k in (TokenKind.LPAREN, TokenKind.LBRACE, TokenKind.LBRACK):
            paren_depth += 1
        elif k in (TokenKind.RPAREN, TokenKind.RBRACE, TokenKind.RBRACK):
            paren_depth = max(0, paren_depth - 1)

    depth = 0
    stmt_start = True
    i = 0
    n = len(tokens)
    while i < n:
        k = tokens[i].kind
        if k in (TokenKind.NEWLINE, TokenKind.SEMICOLON):
            stmt_start = True
            i += 1
            continue
        if k == TokenKind.IF:
            if not (i > 0 and tokens[i - 1].kind == TokenKind.ELSE):
                depth += 1
            stmt_start = False
        elif k in (TokenKind.WHILE, TokenKind.FOR, TokenKind.CLASS, TokenKind.STRUCT, TokenKind.SWITCH, TokenKind.TRY, TokenKind.WITH, TokenKind.REPEAT):
            depth += 1
            stmt_start = False
        elif k == TokenKind.FUNCTION or (
            k == TokenKind.IDENT and tokens[i].value == "fn" and i + 1 < n and tokens[i + 1].kind in (TokenKind.IDENT, TokenKind.LPAREN)
        ):
            depth += 1
            stmt_start = False
        elif k == TokenKind.ENUM:
            # Only open block depth for `enum Name ... end` (brace style handled by paren_depth)
            if i + 2 < n and tokens[i + 2].kind != TokenKind.LBRACE:
                depth += 1
            stmt_start = False
        elif k == TokenKind.DO:
            if stmt_start or (i > 0 and tokens[i - 1].kind in (TokenKind.RPAREN, TokenKind.DEFER, TokenKind.ARROW)):
                depth += 1
            stmt_start = False
        elif k in (TokenKind.END, TokenKind.UNTIL):
            depth = max(0, depth - 1)
            stmt_start = False
        else:
            stmt_start = False
        i += 1

    return depth > 0 or paren_depth > 0


_HIGHLIGHT_SPEC = re.compile(
    r"(?P<block_comment>\|>[^<]*<?)"
    r"|(?P<line_comment>\|[^\n]*)"
    r"|(?P<tag>@[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<string>\"(?:\\.|[^\"\\])*\"?|'(?:\\.|[^'\\])*'?|`(?:\\.|[^`\\])*`?)"
    r"|(?P<number>\b\d+(?:\.\d+)?(?:ir\d+|fri|ir|fr|i|f)?\b)"
    r"|(?P<keyword>\b(?:variable|const|local|global|void|if|then|else|elseif|switch|case|default|end|while|do|for|in|repeat|until|function|fn|class|extends|super|this|new|struct|enum|defer|return|selfReturn|break|continue|try|catch|finally|throw|with|as|delay|import|pyimport|from|and|or|not)\b)"
    r"|(?P<type>\b(?:int|integer|float|string|str|bool|boolean|table|color)\b)"
    r"|(?P<literal>\b(?:true|false|null)\b)"
    r"|(?P<builtin>\b(?:print|input|wait|type|isinstance|tostring|toint|tofloat|tobool|len|pairs|ipairs|range|error|require|math|table|string|color|Color3|io|task)\b)"
    r"|(?P<op>-\?-|\\/=|\\/|=>|\?\?=|\?\?|\?\.|\?\[|==|!=|~=|<=|>=|\*\*=|//=|\+=|-=|\*=|/=|%=|\*\*|//|\.\.|[=+\-*/%<>#])"
)

_TOKEN_STYLE_MAP = {
    "block_comment": "class:comment",
    "line_comment": "class:comment",
    "tag": "class:tag",
    "string": "class:string",
    "number": "class:number",
    "keyword": "class:keyword",
    "type": "class:type",
    "literal": "class:literal",
    "builtin": "class:builtin",
    "op": "class:op",
}


def _try_make_prompt_session(interp: Interpreter):
    try:
        from prompt_toolkit import PromptSession
        from prompt_toolkit.completion import Completer, Completion
        from prompt_toolkit.history import InMemoryHistory
        from prompt_toolkit.lexers import Lexer as PTLexer
        from prompt_toolkit.styles import Style
    except ImportError:
        return None

    class OlitinPTLexer(PTLexer):
        def lex_document(self, document):
            def get_line(lineno):
                line = document.lines[lineno]
                tokens = []
                pos = 0
                for m in _HIGHLIGHT_SPEC.finditer(line):
                    if m.start() > pos:
                        tokens.append(("", line[pos:m.start()]))
                    kind = m.lastgroup
                    tokens.append((_TOKEN_STYLE_MAP.get(kind, ""), m.group()))
                    pos = m.end()
                if pos < len(line):
                    tokens.append(("", line[pos:]))
                return tokens

            return get_line

    class OlitinCompleter(Completer):
        def get_completions(self, document, complete_event):
            word = document.get_word_before_cursor(WORD=True)
            if not word:
                return
            candidates = set(_REPL_COMPLETIONS) | set(interp.root_scope.bindings.keys())
            for cand in sorted(candidates):
                if cand.startswith(word):
                    yield Completion(cand, start_position=-len(word))

    style = Style.from_dict({
        "comment": "#6a9955 italic",
        "tag": "#dcdcaa bold",
        "string": "#ce9178",
        "number": "#b5cea8",
        "keyword": "#c586c0 bold",
        "type": "#4ec9b0 bold",
        "literal": "#569cd6 bold",
        "builtin": "#dcdcaa",
        "op": "#d4d4d4",
        "prompt": "#06b6d4 bold",
        "cont": "#64748b",
    })

    return PromptSession(
        lexer=OlitinPTLexer(),
        completer=OlitinCompleter(),
        style=style,
        history=InMemoryHistory(),
    )


def run_repl(config_path: Path | None = None) -> int:
    lang = load_saved_lang(config_path)

    def msg(key: str, **fmt) -> str:
        return _MESSAGES[lang][key].format(**fmt)

    interp = Interpreter("<repl>")
    session = _try_make_prompt_session(interp)

    print(f"{_CYAN}{_BOLD}Olitin {__version__}{_RESET} {_DIM}— {msg('subtitle')}{_RESET}")
    print(f"{_DIM}{msg('commands_bar')}{_RESET}")
    if session is None:
        print(f"{_YELLOW}{msg('tip_label')}{_RESET} {_DIM}{msg('tip_pt')}{_RESET}")
    print()

    buffer_lines: list[str] = []

    while True:
        try:
            is_cont = bool(buffer_lines)
            if session is not None:
                prompt_tokens = [("class:cont", "... ")] if is_cont else [("class:prompt", "oli> ")]
                line = session.prompt(prompt_tokens)
            else:
                prompt_str = f"{_DIM}... {_RESET}" if is_cont else f"{_CYAN}oli>{_RESET} "
                line = input(prompt_str)
        except KeyboardInterrupt:
            print()
            buffer_lines.clear()
            continue
        except EOFError:
            print()
            break

        stripped = line.strip()
        if not buffer_lines:
            if stripped in (":exit", ":quit", "exit", "quit"):
                break
            if stripped == ":help":
                print(f"{_CYAN}:vars{_RESET}        — {msg('help_vars')}")
                print(f"{_CYAN}:lang <en|tr>{_RESET} — {msg('help_lang')}")
                print(f"{_CYAN}:clear{_RESET}       — {msg('help_clear')}")
                print(f"{_CYAN}:reset{_RESET}       — {msg('help_reset')}")
                print(f"{_CYAN}:exit{_RESET}        — {msg('help_exit')}")
                continue
            if stripped == ":lang" or stripped.startswith(":lang "):
                parts = stripped.split(maxsplit=1)
                avail = ", ".join(sorted(_MESSAGES.keys()))
                if len(parts) == 1:
                    print(f"{_CYAN}{msg('lang_current', lang=lang, avail=avail)}{_RESET}")
                    print(f"{_DIM}{msg('lang_usage')}{_RESET}")
                else:
                    target = normalize_lang(parts[1])
                    if target is None:
                        print(f"{_RED}{msg('lang_unknown', code=parts[1], avail=avail)}{_RESET}")
                    else:
                        lang = target
                        save_lang(lang, config_path)
                        print(f"{_GREEN}{msg('lang_changed')}{_RESET}")
                continue
            if stripped == ":vars":
                lines = interp.lines()
                if not lines:
                    print(f"{_DIM}{msg('no_vars')}{_RESET}")
                else:
                    for item in lines:
                        print(f"  {_GREEN}{item}{_RESET}")
                continue
            if stripped == ":clear":
                os.system("cls" if os.name == "nt" else "clear")
                continue
            if stripped == ":reset":
                interp = Interpreter("<repl>")
                print(f"{_YELLOW}{msg('mem_reset')}{_RESET}")
                continue
            if not stripped:
                continue

        buffer_lines.append(line)
        source = "\n".join(buffer_lines)
        if needs_more_input(source):
            continue

        buffer_lines.clear()
        try:
            tokens = Lexer(source, "<repl>").tokenize()
            program = Parser(tokens, "<repl>").parse()
            if len(program.statements) == 1 and isinstance(program.statements[0], ExprStmt):
                val = interp._eval(program.statements[0].expr)
                if val.kind != "void":
                    print(f"{_DIM}=>{_RESET} {_GREEN}{display(val)}{_RESET}")
            else:
                interp.run(program, wait_for_tasks=True)
        except OlitinError as err:
            print(f"{_RED}{err}{_RESET}", file=sys.stderr)
        except Exception as err:
            print(f"{_RED}{msg('internal_error', err=err)}{_RESET}", file=sys.stderr)

    return 0
