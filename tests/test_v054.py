"""Olitin v0.5.4 tests: -?-, richPrint/richInput/richFormat, situational comments, @SCES, @Tag aliases, import, custom type locking, glide."""

import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from olitin.errors import OlitinError
from olitin.interpreter import execute


def run_code(source: str, filename: str = "test.oli", stdin_text: str = "", sleep_fn=None):
    out = io.StringIO()
    err = io.StringIO()
    inp = io.StringIO(stdin_text)
    interp = execute(source, filename, stdout=out, stdin=inp, stderr=err, sleep_fn=sleep_fn)
    return interp, out.getvalue(), err.getvalue()


class ChoiceOperatorTests(unittest.TestCase):
    def test_lazy_random_choice_and_equal_flattening(self):
        interp, out, _ = run_code(
            """
            math.randomseed(42)
            variable hits = 0
            function pick(string label)
                hits += 1
                return label
            end

            variable chosen = pick("A") -?- pick("B") -?- pick("C")
            print("ONE") -?- print("TWO") -?- print("THREE")
            """
        )
        self.assertEqual(interp.env["hits"].value.data, 1)
        self.assertIn(interp.env["chosen"].value.data, ("A", "B", "C"))
        lines = [ln for ln in out.strip().splitlines() if ln]
        self.assertEqual(len(lines), 1)
        self.assertIn(lines[0], ("ONE", "TWO", "THREE"))

    def test_choice_distribution_uniform_vs_nested_parens(self):
        interp, _, _ = run_code(
            """
            math.randomseed(12345)
            variable c1 = 0
            variable c2 = 0
            variable c3 = 0
            for i = 1, 900 do
                local variable r = 1 -?- 2 -?- 3
                if r == 1 then c1 += 1
                elseif r == 2 then c2 += 1
                else c3 += 1 end
            end

            variable w1 = 0
            variable w2 = 0
            for i = 1, 900 do
                local variable r = 1 -?- (2 -?- 3)
                if r == 1 then w1 += 1 else w2 += 1 end
            end
            """
        )
        c1 = interp.env["c1"].value.data
        c2 = interp.env["c2"].value.data
        c3 = interp.env["c3"].value.data
        for c in (c1, c2, c3):
            self.assertGreater(c, 220)
            self.assertLess(c, 380)
        w1 = interp.env["w1"].value.data
        self.assertGreater(w1, 380)
        self.assertLess(w1, 520)


class RichTextTests(unittest.TestCase):
    def test_rich_format_print_and_input(self):
        interp, out, _ = run_code(
            """
            variable formatted = richFormat("<b><font color=\\"#00FFAA\\">Olitin</font></b> <i>v0.5.4</i> <u color=\\"yellow\\">ok</u> <s>old</s> <mark>hi</mark><br>next &lt;tag&gt;")
            richPrint("<b><font color=\\"red\\">Alert:</font></b> ready")
            variable name = richInput("<font color=\\"cyan\\">Name:</font> ")
            """,
            stdin_text="Ali\n",
        )
        fmt = interp.env["formatted"].value.data
        self.assertIn("\033[1m", fmt)
        self.assertIn("\033[38;2;0;255;170m", fmt)
        self.assertIn("\033[3m", fmt)
        self.assertIn("\033[4m", fmt)
        self.assertIn("\033[9m", fmt)
        self.assertIn("\033[48;2;250;204;21m", fmt)
        self.assertIn("\nnext <tag>", fmt)
        self.assertTrue(fmt.endswith("\033[0m") or "\033[0m" in fmt)
        self.assertEqual(interp.env["name"].value.data, "Ali")
        self.assertIn("\033[38;2;239;68;68mAlert:", out)
        self.assertIn("\033[38;2;6;182;212mName:", out)


class SituationalCommentAndTagAliasTests(unittest.TestCase):
    def test_line_and_inline_situational_comments(self):
        interp, out, err = run_code(
            """
            variable debug = true
            variable vip = false

            |?(debug) print("DEBUG_ON")
            |!(debug) print("DEBUG_OFF")
            |?(vip) print("VIP_ONLY")
            |!(vip) print("NORMAL_USER")

            print("Hello", |?(vip)> "[VIP]" <)
            print("Hello", |!(vip)> "[GUEST]" <)

            variable msg1 = "Welcome" |?(vip)> .. " [VIP]" <
            variable msg2 = "Welcome" |!(vip)> .. " [Standard]" <
            variable bonus = 10 |?(debug)> + 5 <
            """
        )
        lines = out.strip().splitlines()
        self.assertEqual(lines, ["DEBUG_ON", "NORMAL_USER", "Hello", "Hello [GUEST]"])
        self.assertEqual(interp.env["msg1"].value.data, "Welcome")
        self.assertEqual(interp.env["msg2"].value.data, "Welcome [Standard]")
        self.assertEqual(interp.env["bonus"].value.data, 15)
        self.assertEqual(err, "")

    def test_sces_runtime_syntax_log_and_unused_warning(self):
        interp, out, err = run_code(
            """
            variable x = true

            @SituationalCommentErrorState
            |?(x == true) prit(x)

            @SCES("log")
            |?(x == true) print(((

            @SCES
            |? nonexistentFunc(123)

            @SCES
            print("SafeInline", |?(x == true)> brokenVar + 1 <)

            @SCES
            variable normalVar = 42

            print("SURVIVED", normalVar)
            """
        )
        self.assertEqual(out.strip().splitlines(), ["SafeInline", "SURVIVED 42"])
        self.assertIn("[SCES] Skipped error:", err)
        self.assertIn("Unused @SituationalCommentErrorState", err)

    def test_all_tag_shorteners(self):
        interp, _, err = run_code(
            """
            @Abs
            class Base
                @Stat int variable n = 0
                @Prot int variable secret = 7
                @Abs int function calc() end
                @Fin int function fixed() return 99 end
            end

            @Fin
            class Sub extends Base
                @Ovr int function calc()
                    Base.n += 1
                    return this.secret + Base.n
                end
            end

            @Cch
            int function fib(int k)
                if k <= 1 then return k end
                return fib(k - 1) + fib(k - 2)
            end

            @Dep("old")
            int function legacy() return 1 end

            @NN
            int variable mustExist = 5

            variable res = Sub().calc()
            variable f20 = fib(20)
            variable lg = legacy()
            """
        )
        self.assertEqual(interp.env["res"].value.data, 8)
        self.assertEqual(interp.env["f20"].value.data, 6765)
        self.assertEqual(interp.env["lg"].value.data, 1)
        self.assertIn("[Deprecated] 'legacy' is deprecated: old", err)

        with self.assertRaises(OlitinError):
            run_code("@NN\nint variable a = null")


class ImportAndCustomTypeLockingTests(unittest.TestCase):
    def test_custom_type_locking_for_class_struct_enum_and_glide(self):
        interp, _, _ = run_code(
            """
            import glide
            from glide import Glide

            class Animal
                string variable name = "a"
            end
            class Dog extends Animal
            end
            struct Vec2
                float variable x = 0.0
                float variable y = 0.0
            end
            enum Dir { North, South }

            Animal variable pet = Dog()
            Vec2 variable pos = Vec2(1.0, 2.0)
            Dir variable d = Dir.North
            Glide variable anim = glide.create({ x = 0.0 }, 0.05, { x = 1.0 })

            Vec2 function shift(Vec2 p, float dx)
                p.x += dx
                return p
            end

            Vec2 variable moved = shift(pos, 5.0)
            variable is_g = isinstance(anim, Glide)
            variable tp = type(anim)
            """
        )
        self.assertEqual(interp.env["moved"].value.data.fields["x"].value.data, 6.0)
        self.assertEqual(interp.env["pos"].value.data.fields["x"].value.data, 1.0)
        self.assertTrue(interp.env["is_g"].value.data)
        self.assertEqual(interp.env["tp"].value.data, "Glide")

        with self.assertRaises(OlitinError):
            run_code(
                """
                struct Vec2
                    float variable x = 0.0
                end
                Vec2 variable p = 123
                """
            )

    def test_import_local_oli_module(self):
        mod_file = ROOT / "examples" / "demo_v04.oli"
        interp, _, _ = run_code(
            """
            import mod_helper as mh
            from mod_helper import kare, surum
            variable a = mh.kare(6)
            variable b = kare(9)
            variable v = surum
            """,
            filename=str(mod_file),
        )
        self.assertEqual(interp.env["a"].value.data, 36)
        self.assertEqual(interp.env["b"].value.data, 81)
        self.assertEqual(interp.env["v"].value.data, "0.4")


class GlideLibraryTests(unittest.TestCase):
    def test_outin_easing_and_lerp(self):
        interp, _, _ = run_code(
            """
            import glide
            variable e0 = glide.eval(0.0, glide.Style.Quad, glide.Direction.OutIn)
            variable e5 = glide.eval(0.5, glide.Style.Quad, glide.Direction.OutIn)
            variable e1 = glide.eval(1.0, glide.Style.Quad, glide.Direction.OutIn)
            variable e25 = glide.eval(0.25, glide.Style.Quad, glide.Direction.OutIn)
            variable e75 = glide.eval(0.75, glide.Style.Quad, glide.Direction.OutIn)

            variable smid = glide.lerp("abc", "tygh", 0.5)
            variable send = glide.lerp("abc", "tygh", 1.0)
            """
        )
        env = interp.env
        self.assertAlmostEqual(env["e0"].value.data, 0.0, places=5)
        self.assertAlmostEqual(env["e5"].value.data, 0.5, places=5)
        self.assertAlmostEqual(env["e1"].value.data, 1.0, places=5)
        self.assertGreater(env["e25"].value.data, 0.25)
        self.assertLess(env["e75"].value.data, 0.75)
        self.assertEqual(len(env["smid"].value.data), 4)
        self.assertEqual(env["send"].value.data, "tygh")

    def test_glide_create_play_complete_types_and_bool_untouched(self):
        interp, _, _ = run_code(
            """
            import glide
            from glide import Glide

            variable obj = {
                x = 0.0,
                hp = 100,
                flag = true,
                col = color.red,
                label = "abc"
            }

            table variable events = {}

            Glide variable anim = glide.create(obj, {
                duration = 0.08,
                style = glide.Style.Quad,
                direction = glide.Direction.OutIn,
                fps = 60,
                onPlay = () => table.insert(events, "play"),
                onComplete = () => table.insert(events, "done")
            }, {
                x = 10.0,
                hp = 20,
                flag = false,
                col = color.blue,
                label = "tygh"
            })

            variable initState = anim.state
            anim.play()
            anim.wait()
            variable endState = anim.state
            variable trace = table.concat(events, ",")
            """
        )
        env = interp.env
        obj = env["obj"].value.data
        self.assertEqual(env["initState"].value.data, "Idle")
        self.assertEqual(env["endState"].value.data, "Completed")
        self.assertEqual(env["trace"].value.data, "play,done")
        self.assertAlmostEqual(obj.get(env["obj"].value.data.entries[0][0]).data, 10.0, places=3)
        self.assertEqual(obj.get(env["obj"].value.data.entries[1][0]).data, 20)
        self.assertTrue(obj.get(env["obj"].value.data.entries[2][0]).data)
        self.assertEqual(obj.get(env["obj"].value.data.entries[4][0]).data, "tygh")

    def test_glide_pause_resume_cancel_and_callbacks(self):
        interp, _, _ = run_code(
            """
            import glide

            variable obj = { x = 0.0 }
            table variable log = {}

            variable anim = glide.create(obj, {
                duration = 2.0,
                fps = 60,
                onPlay = () => table.insert(log, "play"),
                onPause = () => table.insert(log, "pause"),
                onResume = () => table.insert(log, "resume"),
                onCancel = () => table.insert(log, "cancel"),
                onComplete = () => table.insert(log, "complete")
            }, { x = 100.0 })

            anim.play()
            wait(0.05)
            anim.pause()
            variable pausedState = anim.state
            variable midX = obj.x
            wait(0.05)
            variable stillX = obj.x
            anim.resume()
            wait(0.03)
            anim.cancel()
            variable endState = anim.state
            variable trace = table.concat(log, ",")
            """
        )
        env = interp.env
        self.assertEqual(env["pausedState"].value.data, "Paused")
        self.assertAlmostEqual(env["midX"].value.data, env["stillX"].value.data, places=3)
        self.assertEqual(env["endState"].value.data, "Cancelled")
        self.assertEqual(env["trace"].value.data, "play,pause,resume,cancel")

    def test_glide_value_and_struct_guard(self):
        interp, _, _ = run_code(
            """
            import glide

            table variable vals = {}
            variable anim = glide.value(0.0, 1.0, 0.06, glide.Style.Sine, (v) => do
                table.insert(vals, v)
            end)
            anim.wait()
            variable count = len(vals)
            variable last = vals[count]
            """
        )
        self.assertGreaterEqual(interp.env["count"].value.data, 2)
        self.assertAlmostEqual(interp.env["last"].value.data, 1.0, places=3)

        with self.assertRaises(OlitinError):
            run_code(
                """
                import glide
                struct Vec2
                    float variable x = 0.0
                end
                variable v = Vec2(0.0)
                glide.create(v, 0.1, { x = 5.0 })
                """
            )


if __name__ == "__main__":
    unittest.main()
