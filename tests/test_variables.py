"""v0.1 regression tests: variables, values, comments, and type locks."""

import io
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from olitin.errors import OlitinError
from olitin.interpreter import execute
from olitin.lexer import Lexer
from olitin.tokens import TokenKind


def kinds(source: str) -> list[TokenKind]:
    tokens = Lexer(source, "test.oli").tokenize()
    return [token.kind for token in tokens if token.kind is not TokenKind.EOF]


class LexerTests(unittest.TestCase):
    def test_line_comment_hides_the_rest_of_the_line(self):
        source = 'variable x = "abc" | comment here\n| variable y = "no"\nvariable z = 1\n'
        self.assertEqual(
            kinds(source),
            [
                TokenKind.VARIABLE,
                TokenKind.IDENT,
                TokenKind.EQUAL,
                TokenKind.STRING,
                TokenKind.NEWLINE,
                TokenKind.NEWLINE,
                TokenKind.VARIABLE,
                TokenKind.IDENT,
                TokenKind.EQUAL,
                TokenKind.INT,
                TokenKind.NEWLINE,
            ],
        )

    def test_block_comment_can_sit_in_the_middle_of_a_line(self):
        source = '|>here is comment< variable x = "abc" | trailing\n'
        found = kinds(source)
        self.assertEqual(found[0], TokenKind.VARIABLE)
        self.assertIn(TokenKind.STRING, found)

    def test_quotes_do_not_interpolate(self):
        tokens = Lexer('"a{b}"', "test.oli").tokenize()
        self.assertEqual(tokens[0].value, "a{b}")
        tokens = Lexer("'a|b'", "test.oli").tokenize()
        self.assertEqual(tokens[0].value, "a|b")

    def test_float_suffix(self):
        tokens = Lexer("8f 8.0 8.0f .5", "test.oli").tokenize()
        self.assertEqual([token.kind for token in tokens[:4]], [TokenKind.FLOAT] * 4)
        self.assertEqual(tokens[0].value, 8.0)
        self.assertEqual(tokens[3].value, 0.5)

    def test_unterminated_block_comment(self):
        with self.assertRaises(OlitinError) as caught:
            Lexer("|> no end", "test.oli").tokenize()
        self.assertIn("unterminated block comment", str(caught.exception))

    def test_unterminated_string_points_at_start_line(self):
        with self.assertRaises(OlitinError) as caught:
            Lexer('variable a = 1\nvariable b = "unclosed\nline3\nline4', "test.oli").tokenize()
        self.assertEqual(caught.exception.line, 2)


class VariableTests(unittest.TestCase):
    def env(self, source: str):
        return execute(source, "test.oli", stdout=io.StringIO()).env

    def test_basic_values_and_reassignment(self):
        env = self.env(
            "\n".join(
                [
                    'variable x = "abc"',
                    "variable y = 1",
                    "variable z = 0.5",
                    "variable c = true",
                    "variable v = null",
                    "variable b = {}",
                    "x = 5",
                ]
            )
        )
        self.assertEqual(env["x"].value.kind, "int")
        self.assertEqual(env["x"].value.data, 5)
        self.assertEqual(env["y"].value.data, 1)
        self.assertEqual(env["z"].value.kind, "float")
        self.assertEqual(env["z"].value.data, 0.5)
        self.assertTrue(env["c"].value.data)
        self.assertEqual(env["v"].value.kind, "null")
        self.assertEqual(env["b"].value.kind, "table")
        self.assertEqual(env["b"].value.data.items, [])
        self.assertIsNone(env["x"].locked_type)
        self.assertFalse(env["x"].const)

    def test_free_variable_can_change_type(self):
        env = self.env('variable x = "abc"\nx = 5\nx = true\nx = null\nx = 1.5\nx = {}')
        self.assertEqual(env["x"].value.kind, "table")

    def test_locked_int_rejects_other_types(self):
        env = self.env("int variable x = 10\nx = 5")
        self.assertEqual(env["x"].value.data, 5)
        self.assertEqual(env["x"].locked_type, "int")
        with self.assertRaises(OlitinError) as string_error:
            self.env('int variable x = 10\nx = "abc"')
        self.assertIn("string", str(string_error.exception))
        with self.assertRaises(OlitinError) as float_error:
            self.env("int variable x = 10\nx = 0.25")
        self.assertIn("float", str(float_error.exception))

    def test_const_blocks_every_assignment(self):
        with self.assertRaises(OlitinError) as caught:
            self.env("const variable x = 15\nx = 5")
        self.assertIn("const", str(caught.exception))
        with self.assertRaises(OlitinError):
            self.env("const variable x = 15\nx = true")

    def test_const_and_type_together(self):
        env = self.env("const int variable x = 5")
        self.assertTrue(env["x"].const)
        self.assertEqual(env["x"].locked_type, "int")
        with self.assertRaises(OlitinError):
            self.env("const int variable x = 5\nx = 2")

    def test_short_forms(self):
        env = self.env(
            "\n".join(
                [
                    "v x = 5",
                    "i v n = 5",
                    'c v name = "abc"',
                    "c b v flag = true",
                    "f v amount = 8f",
                    's v label = "abc"',
                    "b v off = false",
                    "t v bag = {}",
                    "l c i v priv = 10",
                    'g c s v pub = "hi"',
                    "l v loc = true",
                ]
            )
        )
        self.assertEqual(env["x"].value.data, 5)
        self.assertEqual(env["n"].locked_type, "int")
        self.assertTrue(env["name"].const)
        self.assertEqual(env["flag"].locked_type, "bool")
        self.assertEqual(env["amount"].value.kind, "float")
        self.assertEqual(env["label"].locked_type, "string")
        self.assertEqual(env["off"].value.data, False)
        self.assertEqual(env["bag"].locked_type, "table")
        self.assertEqual(env["priv"].visibility, "local")
        self.assertTrue(env["priv"].const)
        self.assertEqual(env["pub"].visibility, "global")
        self.assertEqual(env["loc"].visibility, "local")

    def test_template_string_inserts_a_variable(self):
        env = self.env('variable x = "ABC"\nvariable line = `this is my {x}`')
        self.assertEqual(env["line"].value.data, "this is my ABC")

    def test_template_hole_can_be_another_template(self):
        env = self.env('variable word = "ABC"\nvariable nested = `see {`inner {word}`}`')
        self.assertEqual(env["nested"].value.data, "see inner ABC")

    def test_template_stringifies_other_values(self):
        env = self.env("variable line = `n {5} f {8f} b {true} z {null}`")
        self.assertEqual(env["line"].value.data, "n 5 f 8.0 b true z null")

    def test_plain_strings_keep_braces(self):
        env = self.env('variable a = "a{b}"\nvariable b = \'keep|this\'')
        self.assertEqual(env["a"].value.data, "a{b}")
        self.assertEqual(env["b"].value.data, "keep|this")

    def test_comments_around_declarations(self):
        env = self.env(
            "\n".join(
                [
                    'variable x = "abc" | comment here',
                    '| variable y = "nope"',
                    '|>here is comment< variable z = 1 | this still runs',
                    "variable |>skip< shown = 2",
                ]
            )
        )
        self.assertNotIn("y", env)
        self.assertEqual(env["x"].value.data, "abc")
        self.assertEqual(env["z"].value.data, 1)
        self.assertEqual(env["shown"].value.data, 2)

    def test_table_constructor_and_1_based_index(self):
        env = self.env('variable bag = {1, "a", label = "bag", ["k"] = 3,}')
        table = env["bag"].value.data
        self.assertEqual([item.data for item in table.items], [1, "a"])
        fields = {key.data: value.data for key, value in table.fields}
        self.assertEqual(fields, {"label": "bag", "k": 3})

    def test_copy_and_unary(self):
        env = self.env("variable y = 5\nvariable x = -y\nvariable z = +x")
        self.assertEqual(env["x"].value.data, -5)
        self.assertEqual(env["z"].value.data, -5)

    def test_float_lock_accepts_int_and_converts(self):
        env = self.env("float variable x = 8\nx = 12")
        self.assertEqual(env["x"].value.kind, "float")
        self.assertEqual(env["x"].value.data, 12.0)

    def test_errors_for_missing_and_repeated_names(self):
        with self.assertRaises(OlitinError) as missing:
            self.env("x = 1")
        self.assertIn("not defined", str(missing.exception))
        with self.assertRaises(OlitinError) as repeated:
            self.env("variable x = 1\nvariable x = 2")
        self.assertIn("already defined", str(repeated.exception))
        with self.assertRaises(OlitinError) as used:
            self.env("variable x = missing")
        self.assertIn("missing", str(used.exception))

    def test_interpolation_rejects_two_values(self):
        with self.assertRaises(OlitinError):
            self.env("variable x = `{1 2}`")

    def test_crlf_source(self):
        env = execute('variable x = "abc"\r\nx = 2\r\n', "test.oli").env
        self.assertEqual(env["x"].value.data, 2)


class CommandTests(unittest.TestCase):
    def test_runner_shows_variables(self):
        python = ROOT / "python" / "python.exe"
        example = ROOT / "examples" / "variables.ol"
        if not python.exists():
            self.skipTest("bundled python is not installed")
        completed = subprocess.run(
            [str(python), "-m", "olitin", "run", str(example), "--show"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("const int m = 5", completed.stdout)
        self.assertIn('line = "this is my ABC" (string)', completed.stdout)
        self.assertIn("after = 1 (int)", completed.stdout)


if __name__ == "__main__":
    unittest.main()
