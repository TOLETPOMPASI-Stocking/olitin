"""Olitin v0.3 feature tests: functions, loops, repeat/until, do..end, delay, try/catch, with, stdlib, Color3, multi-return."""

import io
import os
import sys
import tempfile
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


class FunctionAndMultiReturnTests(unittest.TestCase):
    def test_lua_and_typed_hybrid_functions(self):
        interp, out, _ = run_code(
            """
            function greet(name)
                return "Hello " .. name
            end

            local int function add(int a, int b = 5)
                return a + b
            end

            l i fn mul(i a, i b)
                return a * b
            end

            void function shout(string msg)
                print(msg.upper())
            end

            variable f = function(x) return x ** 2 end
            variable g = fn(x) return x + 1 end

            variable r1 = greet("Olitin")
            variable r2 = add(10)
            variable r3 = add(10, 20)
            variable r4 = mul(3, 4)
            variable r5 = f(6)
            variable r6 = g(9)
            shout("ok")
            """
        )
        env = interp.env
        self.assertEqual(env["r1"].value.data, "Hello Olitin")
        self.assertEqual(env["r2"].value.data, 15)
        self.assertEqual(env["r3"].value.data, 30)
        self.assertEqual(env["r4"].value.data, 12)
        self.assertEqual(env["r5"].value.data, 36)
        self.assertEqual(env["r6"].value.data, 10)
        self.assertEqual(out, "OK\n")

    def test_function_type_safety_and_void_and_nonullable(self):
        with self.assertRaises(OlitinError):
            run_code('int function bad() return "nope" end\nbad()')
        with self.assertRaises(OlitinError):
            run_code("void function v() return 5 end\nv()")
        with self.assertRaises(OlitinError):
            run_code("@NoNullable\nfunction f() return null end\nf()")
        with self.assertRaises(OlitinError):
            run_code('function f(int x) return x end\nf("str")')

    def test_closures_and_recursion(self):
        interp, _, _ = run_code(
            """
            function makeCounter()
                local variable n = 0
                return function()
                    n += 1
                    return n
                end
            end

            int function fact(int n)
                if n <= 1 then return 1 end
                return n * fact(n - 1)
            end

            variable c = makeCounter()
            variable a = c()
            variable b = c()
            variable f5 = fact(5)
            """
        )
        self.assertEqual(interp.env["a"].value.data, 1)
        self.assertEqual(interp.env["b"].value.data, 2)
        self.assertEqual(interp.env["f5"].value.data, 120)

    def test_multi_return_multi_self_return_and_swap(self):
        interp, out, _ = run_code(
            """
            function pair()
                return 10, 20
            end
            variable a, b = pair()
            a, b = b, a

            do
                selfReturn 100, 200
            end
            variable c, d

            do
                selfReturn "X", "Y"
            end
            print("Z:")
            """
        )
        self.assertEqual((interp.env["a"].value.data, interp.env["b"].value.data), (20, 10))
        self.assertEqual((interp.env["c"].value.data, interp.env["d"].value.data), (100, 200))
        self.assertEqual(out, "Z: X Y\n")


class LoopAndBlockTests(unittest.TestCase):
    def test_standalone_do_end_scope_and_parent(self):
        interp, _, _ = run_code(
            """
            variable x = 1
            do
                local variable x = 50
                this.Parent.x = x + 5
            end
            """
        )
        self.assertEqual(interp.env["x"].value.data, 55)

    def test_numeric_and_generic_for(self):
        interp, _, _ = run_code(
            """
            variable sum = 0
            for i = 1, 5 do
                sum += i
            end

            variable down = 0
            for i = 10, 2, -2 do
                down += i
            end

            table variable t = {10, 20, 30, extra = 40}
            variable isum = 0
            for i, v in ipairs(t) do
                isum += i * v
            end

            variable pcount = 0
            for k, v in pairs(t) do
                pcount += 1
            end
            """
        )
        self.assertEqual(interp.env["sum"].value.data, 15)
        self.assertEqual(interp.env["down"].value.data, 30)
        self.assertEqual(interp.env["isum"].value.data, 140)
        self.assertEqual(interp.env["pcount"].value.data, 4)

    def test_repeat_until_sees_body_locals(self):
        interp, _, _ = run_code(
            """
            variable total = 0
            repeat
                local variable step = 3
                total += step
            until total >= 9 and step == 3
            """
        )
        self.assertEqual(interp.env["total"].value.data, 9)

    def test_delay_short_block_and_func_ref(self):
        interp, out, sleeps = run_code(
            """
            function cb()
                print("from_cb")
            end
            delay(0.5, print("short"))
            delay(1.0) do
                print("block")
            end
            delay(0.25, cb)
            """
        )
        self.assertEqual(sorted(sleeps), [0.25, 0.5, 1.0])
        self.assertIn("short", out)
        self.assertIn("block", out)
        self.assertIn("from_cb", out)


class ConversionAndChainingTests(unittest.TestCase):
    def test_converters_and_dot_chaining(self):
        interp, _, _ = run_code(
            """
            variable s = (3 + 5).tostring
            variable s2 = (3 + 5).tostring()
            variable i = "42".toint
            variable f = 7.tofloat
            variable b1 = tobool("true")
            variable b2 = tobool("false")
            variable b3 = 5.tobool
            variable b4 = 0.tobool
            variable b5 = (-2.5).tobool
            variable b6 = 0.1.tobool
            variable t = (3 + 5).tostring.type
            """
        )
        env = interp.env
        self.assertEqual(env["s"].value.data, "8")
        self.assertEqual(env["s2"].value.data, "8")
        self.assertEqual((env["i"].value.kind, env["i"].value.data), ("int", 42))
        self.assertEqual((env["f"].value.kind, env["f"].value.data), ("float", 7.0))
        self.assertTrue(env["b1"].value.data)
        self.assertFalse(env["b2"].value.data)
        self.assertTrue(env["b3"].value.data)
        self.assertFalse(env["b4"].value.data)
        self.assertFalse(env["b5"].value.data)
        self.assertTrue(env["b6"].value.data)
        self.assertEqual(env["t"].value.data, "string")

        with self.assertRaises(OlitinError):
            run_code('tobool("yes")')
        with self.assertRaises(OlitinError):
            run_code("tobool({})")
        with self.assertRaises(OlitinError):
            run_code("tobool(null)")


class InTryCatchAndWithTests(unittest.TestCase):
    def test_in_and_not_in(self):
        interp, _, _ = run_code(
            """
            variable a = "evet" in {"evet", "e", "yes"}
            variable b = "hayir" not in {"evet", "e"}
            variable c = "oli" in "olitin"
            variable d = 1 in {10, 20}
            """
        )
        self.assertTrue(interp.env["a"].value.data)
        self.assertTrue(interp.env["b"].value.data)
        self.assertTrue(interp.env["c"].value.data)
        self.assertFalse(interp.env["d"].value.data)

    def test_try_catch_finally_and_throw(self):
        interp, out, _ = run_code(
            """
            variable caught = ""
            variable fin = false
            try
                throw "ozel hata"
            catch err
                caught = err
            finally
                fin = true
            end
            """
        )
        self.assertEqual(interp.env["caught"].value.data, "ozel hata")
        self.assertTrue(interp.env["fin"].value.data)
        self.assertEqual(out, "")

    def test_with_color_file_and_custom_table(self):
        tmp_dir = tempfile.mkdtemp()
        fpath = os.path.join(tmp_dir, "hello.txt").replace("\\", "/")
        interp, out, _ = run_code(
            f"""
            with color.red do
                print("red")
            end

            with io.open("{fpath}", "w") as f do
                f.write("merhaba olitin")
            end

            variable content = ""
            with io.open("{fpath}", "r") as f do
                content = f.read()
            end

            variable closed_after = false
            table variable ctx = {{
                __enter = function(self) return 42 end,
                __exit = function(self, err) closed_after = true end
            }}
            variable got = 0
            with ctx as v do
                got = v
            end
            """
        )
        self.assertIn("\033[38;2;", out)
        self.assertIn("\033[0m", out)
        self.assertEqual(interp.env["content"].value.data, "merhaba olitin")
        self.assertEqual(interp.env["got"].value.data, 42)
        self.assertTrue(interp.env["closed_after"].value.data)


class StdLibTests(unittest.TestCase):
    def test_table_library_and_freeze(self):
        interp, _, _ = run_code(
            """
            table variable t = {3, 1, 2}
            table.sort(t)
            table.insert(t, 4)
            variable popped = table.remove(t, 1)
            variable idx = table.find(t, 3)
            variable joined = table.concat(t, "-")
            t["abc"] = 5
            variable by_bracket = t["abc"]
            variable by_dot = t.abc

            table variable copy = table.clone(t)
            table.freeze(t)
            variable is_frz = table.isfrozen(t)
            variable copy_frz = table.isfrozen(copy)
            variable a, b, c = table.unpack({7, 8, 9})
            """
        )
        env = interp.env
        self.assertEqual(env["popped"].value.data, 1)
        self.assertEqual(env["idx"].value.data, 2)
        self.assertEqual(env["joined"].value.data, "2-3-4")
        self.assertEqual(env["by_bracket"].value.data, 5)
        self.assertEqual(env["by_dot"].value.data, 5)
        self.assertTrue(env["is_frz"].value.data)
        self.assertFalse(env["copy_frz"].value.data)
        self.assertEqual((env["a"].value.data, env["b"].value.data, env["c"].value.data), (7, 8, 9))

        with self.assertRaises(OlitinError):
            run_code("table variable t = table.freeze({1, 2})\nt[1] = 9")
        with self.assertRaises(OlitinError):
            run_code("table variable t = table.freeze({1, 2})\ntable.insert(t, 3)")

    def test_math_library(self):
        interp, _, _ = run_code(
            """
            math.randomseed(42)
            variable r = math.random(1, 10)
            variable cl = math.clamp(99, 0, 10)
            variable lp = math.lerp(0, 100, 0.25)
            variable mp = math.map(5, 0, 10, 0, 100)
            variable sn = math.sign(-42)
            variable rd = math.round(4.5)
            variable ns = math.noise(0.5, 0.2, 0.1)
            variable mx = math.max(3, 9, 2)
            variable mn = math.min(3, 9, 2)
            variable whole, frac = math.modf(3.25)
            """
        )
        env = interp.env
        self.assertTrue(1 <= env["r"].value.data <= 10)
        self.assertEqual(env["cl"].value.data, 10)
        self.assertEqual(env["lp"].value.data, 25.0)
        self.assertEqual(env["mp"].value.data, 50.0)
        self.assertEqual(env["sn"].value.data, -1)
        self.assertEqual(env["rd"].value.data, 5)
        self.assertEqual(env["ns"].value.kind, "float")
        self.assertEqual(env["mx"].value.data, 9)
        self.assertEqual(env["mn"].value.data, 2)
        self.assertEqual((env["whole"].value.data, env["frac"].value.data), (3, 0.25))

    def test_string_library(self):
        interp, _, _ = run_code(
            """
            variable u = string.upper("abc")
            variable l = "XYZ".lower()
            variable sub = string.sub("Olitin", 2, 4)
            variable rev = string.reverse("abc")
            variable parts = string.split("a,b,c", ",")
            variable p2 = parts[2]
            variable s, e = string.find("hello 123", "%d+")
            variable m = string.match("id=987", "%d+")
            variable replaced, cnt = string.gsub("a1 b2", "%d", "X")
            variable fmt = string.format("%s:%d", "hp", 100)
            variable words = {}
            for w in string.gmatch("one two three", "%a+") do
                table.insert(words, w)
            end
            variable wc = len(words)
            """
        )
        env = interp.env
        self.assertEqual(env["u"].value.data, "ABC")
        self.assertEqual(env["l"].value.data, "xyz")
        self.assertEqual(env["sub"].value.data, "lit")
        self.assertEqual(env["rev"].value.data, "cba")
        self.assertEqual(env["p2"].value.data, "b")
        self.assertEqual((env["s"].value.data, env["e"].value.data), (7, 9))
        self.assertEqual(env["m"].value.data, "987")
        self.assertEqual((env["replaced"].value.data, env["cnt"].value.data), ("aX bX", 2))
        self.assertEqual(env["fmt"].value.data, "hp:100")
        self.assertEqual(env["wc"].value.data, 3)

    def test_color_and_color3(self):
        interp, _, _ = run_code(
            """
            color variable c1 = color.black
            color variable c2 = color.white
            color variable c3 = Color3.fromRGB(255, 0, 128)
            color variable c4 = Color3.fromHex("#00FF00")
            color variable c5 = Color3.fromHSV(0, 1, 1)
            color variable mid = c1.Lerp(c2, 0.5)
            variable h, s, v = c5.ToHSV()
            variable hex = c4.hex
            variable painted = c4.paint("hi")
            """
        )
        env = interp.env
        self.assertEqual(env["c1"].value.data.to_hex(), "#000000")
        self.assertEqual(env["c2"].value.data.to_hex(), "#FFFFFF")
        self.assertEqual(env["c3"].value.data.r255, 255)
        self.assertEqual(env["c3"].value.data.b255, 128)
        self.assertEqual(env["hex"].value.data, "#00FF00")
        self.assertEqual(env["mid"].value.data.r255, 128)
        self.assertAlmostEqual(env["h"].value.data, 0.0, places=4)
        self.assertAlmostEqual(env["s"].value.data, 1.0, places=4)
        self.assertAlmostEqual(env["v"].value.data, 1.0, places=4)
        self.assertIn("\033[38;2;0;255;0m", env["painted"].value.data)



    def test_table_sort_custom_comparator_and_pack(self):
        interp, _, _ = run_code(
            """
            table variable nums = {1, 5, 2, 4, 3}
            table.sort(nums, function(a, b) return a > b end)
            variable desc = table.concat(nums, ",")
            table variable packed = table.pack("a", "b", "c")
            variable pn = packed.n
            """
        )
        self.assertEqual(interp.env["desc"].value.data, "5,4,3,2,1")
        self.assertEqual(interp.env["pn"].value.data, 3)


if __name__ == "__main__":
    unittest.main()
