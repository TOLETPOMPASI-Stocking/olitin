"""Olitin v0.2 feature tests: operators, conversions, tags, if/while, selfReturn, this.Parent."""

import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from olitin.errors import OlitinError
from olitin.interpreter import execute


def run_code(source: str, stdin_text: str = ""):
    out = io.StringIO()
    inp = io.StringIO(stdin_text)
    sleeps: list[float] = []
    interp = execute(source, "test.oli", stdout=out, stdin=inp, sleep_fn=sleeps.append)
    return interp, out.getvalue(), sleeps


class ConversionAndSuffixTests(unittest.TestCase):
    def test_number_suffixes(self):
        interp, _, _ = run_code(
            """
            variable a = 8.5i
            variable b = 8.5ir
            variable c = 8.4ir
            variable d = 10fr
            variable e = 33.33fr
            variable f1 = 33.1fri
            variable f2 = 33.33fri
            variable f3 = 33.9fri
            variable t1 = 5ir10
            variable t2 = 4ir10
            """
        )
        env = interp.env
        self.assertEqual((env["a"].value.kind, env["a"].value.data), ("int", 8))
        self.assertEqual((env["b"].value.kind, env["b"].value.data), ("int", 9))
        self.assertEqual((env["c"].value.kind, env["c"].value.data), ("int", 8))
        self.assertEqual((env["d"].value.kind, env["d"].value.data), ("float", 10.5))
        self.assertEqual((env["e"].value.kind, env["e"].value.data), ("float", 33.5))
        self.assertEqual((env["f1"].value.kind, env["f1"].value.data), ("float", 33.0))
        self.assertEqual((env["f2"].value.kind, env["f2"].value.data), ("float", 33.5))
        self.assertEqual((env["f3"].value.kind, env["f3"].value.data), ("float", 34.0))
        self.assertEqual((env["t1"].value.kind, env["t1"].value.data), ("int", 10))
        self.assertEqual((env["t2"].value.kind, env["t2"].value.data), ("int", 0))

    def test_hash_conversions_on_expressions(self):
        interp, _, _ = run_code(
            """
            float variable x = 8.5
            int variable y = x#ir
            int variable z = x#i
            float variable h = (100 / 3)#fr
            float variable nh = (100 / 3)#fri
            int variable ten = 15#ir10
            """
        )
        env = interp.env
        self.assertEqual(env["y"].value.data, 9)
        self.assertEqual(env["z"].value.data, 8)
        self.assertEqual(env["h"].value.data, 33.5)
        self.assertEqual(env["nh"].value.data, 33.5)
        self.assertEqual(env["ten"].value.data, 20)


class OperatorAndTableTests(unittest.TestCase):
    def test_arithmetic_and_compound(self):
        interp, _, _ = run_code(
            r"""
            variable a = 10 + 5 * 2
            variable b = 7 // 2
            variable c = 7 % 4
            variable d = 2 ** 3
            variable sq = \/25\/
            variable cb = 3\/27\/
            variable x = 10; x += 5; x -= 3; x *= 2; x //= 4; x **= 2; x %= 10
            variable r = 27; r \/= 3
            """
        )
        env = interp.env
        self.assertEqual(env["a"].value.data, 20)
        self.assertEqual(env["b"].value.data, 3)
        self.assertEqual(env["c"].value.data, 3)
        self.assertEqual(env["d"].value.data, 8)
        self.assertEqual(env["sq"].value.data, 5.0)
        self.assertEqual(env["cb"].value.data, 3.0)
        self.assertEqual(env["x"].value.data, 6)
        self.assertEqual(env["r"].value.data, 3.0)

    def test_comparisons_logic_and_concat(self):
        interp, _, _ = run_code(
            """
            variable c1 = 5 == 5 and 3 != 4 and 3 ~= 5
            variable c2 = not false or false
            variable s1 = "merhaba " + "dunya"
            variable s2 = "skor: " .. 42
            """
        )
        self.assertTrue(interp.env["c1"].value.data)
        self.assertTrue(interp.env["c2"].value.data)
        self.assertEqual(interp.env["s1"].value.data, "merhaba dunya")
        self.assertEqual(interp.env["s2"].value.data, "skor: 42")

    def test_short_letter_variables_do_not_conflict(self):
        interp, _, _ = run_code(
            """
            variable t = {10, 20}
            variable i = 1
            variable s = "a"
            t[1] = 99
            i += 2
            s += "b"
            variable first = t[1]
            """
        )
        self.assertEqual(interp.env["first"].value.data, 99)
        self.assertEqual(interp.env["i"].value.data, 3)
        self.assertEqual(interp.env["s"].value.data, "ab")

    def test_1_based_table_unified_override(self):
        interp, _, _ = run_code(
            """
            table variable t = {"a", "b", [1] = "override", name = "ok"}
            variable v1 = t[1]
            variable v2 = t[2]
            variable vn = t.name
            variable missing = t[99]
            """
        )
        self.assertEqual(interp.env["v1"].value.data, "override")
        self.assertEqual(interp.env["v2"].value.data, "b")
        self.assertEqual(interp.env["vn"].value.data, "ok")
        self.assertEqual(interp.env["missing"].value.kind, "null")


class NullabilityAndTagsTests(unittest.TestCase):
    def test_default_null_and_no_nullable(self):
        interp, _, _ = run_code("variable x\nint variable y")
        self.assertEqual(interp.env["x"].value.kind, "null")
        self.assertEqual(interp.env["y"].value.kind, "null")

        with self.assertRaises(OlitinError):
            run_code("@NoNullable\nvariable x = 10\nx = null")

        with self.assertRaises(OlitinError):
            run_code("@NoNullable\nvariable x")

    def test_print_return_and_tags(self):
        interp, out, _ = run_code(
            'variable x = print(`abc {if 5 >= 3 then return 15 else selfReturn "No" end}`)'
        )
        self.assertEqual(out, "")
        self.assertEqual(interp.env["x"].value.data, 15)

        interp, out, _ = run_code(
            'variable x = print(`abc {if 1 >= 3 then return 15 else selfReturn "No" end}`)'
        )
        self.assertEqual(out, "abc No\n")
        self.assertNotIn("x", interp.env)

        interp, out, _ = run_code(
            '@NoAssignCancel\nvariable x = print(`abc {if 1 >= 3 then return 15 else selfReturn "No" end}`)'
        )
        self.assertEqual(out, "abc No\n")
        self.assertIn("x", interp.env)
        self.assertEqual(interp.env["x"].value.kind, "null")

        interp, out, _ = run_code(
            '@NoPrintCancel\nvariable x = print(`abc {if 5 >= 3 then return 15 else selfReturn "No" end}`)'
        )
        self.assertEqual(out.strip(), "abc")
        self.assertEqual(interp.env["x"].value.data, 15)

        with self.assertRaises(OlitinError):
            run_code(
                '@NoNullable\n@NoAssignCancel\nvariable x = print(`abc {if 1 >= 3 then return 15 else selfReturn "No" end}`)'
            )


class ControlFlowAndSelfReturnTests(unittest.TestCase):
    def test_if_else_if_elseif_else(self):
        _, out, _ = run_code(
            """
            variable n = 2
            if n == 1 then
                print("one")
            else if n == 2 then
                print("two")
            elseif n == 3 then
                print("three")
            else
                print("other")
            end
            """
        )
        self.assertEqual(out, "two\n")

    def test_template_executes_before_print_and_global_persists(self):
        interp, out, sleeps = run_code(
            """
            print(`abc{
                variable x = 50
                while x >= 50 do
                    wait(1)
                    x -= 1
                end
            }`)
            print(`abc {print("xyz")}`)
            """
        )
        self.assertEqual(sleeps, [1.0])
        self.assertEqual(interp.env["x"].value.data, 49)
        self.assertEqual(out, "abc\nxyz\nabc \n")

    def test_template_self_return_vs_return(self):
        interp, out, _ = run_code(
            """
            print(`abc {variable x = 5; if x >= 5 then selfReturn x else return end}`)
            print(`never {if true then return end}`)
            print("after", x)
            """
        )
        self.assertEqual(out, "abc 5\nafter 5\n")
        self.assertEqual(interp.env["x"].value.data, 5)

    def test_nested_if_return_vs_self_return(self):
        _, out, _ = run_code(
            """
            variable x = 10
            if x == 10 then
                if x >= 10 then
                    return
                end
                print("skipped")
            end
            print("continued")
            """
        )
        self.assertEqual(out, "continued\n")

        _, out2, _ = run_code(
            """
            variable x = 10
            if x == 10 then
                if x >= 10 then
                    selfReturn 15
                end
                print("abc")
            end
            """
        )
        self.assertEqual(out2, "abc 15\n")

    def test_self_return_into_variable_and_no_effect_tag(self):
        interp, out, _ = run_code(
            """
            if true then
                if true then
                    selfReturn 15
                end
                variable captured
            end
            if true then
                if true then
                    selfReturn 99
                end
                @NoSelfReturnEffect
                variable ignored
                print("clean")
            end
            if true then
                if true then
                    selfReturn 77
                end
                variable explicit = 500
                print("still_clean")
            end
            """
        )
        self.assertEqual(interp.env["captured"].value.data, 15)
        self.assertEqual(interp.env["ignored"].value.kind, "null")
        self.assertEqual(interp.env["explicit"].value.data, 500)
        self.assertEqual(out, "clean\nstill_clean\n")

    def test_this_parent_shadowing(self):
        interp, _, _ = run_code(
            """
            variable x = 5
            if x >= 5 then
                local variable x = 50
                this.Parent.x = x
            end
            variable y = 1
            if true then
                if true then
                    if true then
                        local variable y = 999
                        this.Parent3.y = y
                    end
                end
            end
            variable z = 1
            if true then
                if true then
                    local variable z = 42
                    this.Parent*.z = z
                end
            end
            """
        )
        self.assertEqual(interp.env["x"].value.data, 50)
        self.assertEqual(interp.env["y"].value.data, 999)
        self.assertEqual(interp.env["z"].value.data, 42)

    def test_input_and_io(self):
        interp, out, _ = run_code(
            """
            variable name = input("Ad: ")
            io.write("Merhaba ", name, "\\n")
            variable num = io.read("*n")
            """,
            stdin_text="Ali\n42\n",
        )
        self.assertEqual(interp.env["name"].value.data, "Ali")
        self.assertEqual(interp.env["num"].value.data, 42)
        self.assertEqual(out, "Ad: Merhaba Ali\n")


if __name__ == "__main__":
    unittest.main()
