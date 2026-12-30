"""Olitin v0.4 feature tests: class/inheritance, switch, pyimport, require, task.cancel/wake/runFile, kwargs, REPL."""

import io
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from olitin.errors import OlitinError
from olitin.interpreter import execute
from olitin.repl import DEFAULT_LANG, load_saved_lang, needs_more_input, normalize_lang, save_lang


def run_code(source: str, filename: str = "test.oli", stdin_text: str = "", sleep_fn=None):
    out = io.StringIO()
    inp = io.StringIO(stdin_text)
    interp = execute(source, filename, stdout=out, stdin=inp, sleep_fn=sleep_fn)
    return interp, out.getvalue()


class ClassAndInheritanceTests(unittest.TestCase):
    def test_class_inheritance_super_isinstance_and_tostring(self):
        interp, out = run_code(
            """
            class Animal
                string variable name
                int variable hp = 100

                function init(string name)
                    this.name = name
                end

                string function speak()
                    return this.name .. " makes a sound"
                end

                string function tostring()
                    return `Animal({this.name})`
                end
            end

            class Dog extends Animal
                string variable breed = "mixed"

                function init(string name, string breed = "husky")
                    super(name)
                    this.breed = breed
                end

                string function speak()
                    return super.speak() .. " -> woof!"
                end
            end

            variable d = Dog("Rex", breed = "shepherd")
            variable d2 = new Dog("Luna")
            variable sp = d.speak()
            variable is_dog = isinstance(d, Dog)
            variable is_animal = isinstance(d, Animal)
            variable tp = type(d)
            print(d)
            """
        )
        env = interp.env
        self.assertEqual(env["sp"].value.data, "Rex makes a sound -> woof!")
        self.assertEqual(env["d2"].value.data.fields["breed"].value.data, "husky")
        self.assertTrue(env["is_dog"].value.data)
        self.assertTrue(env["is_animal"].value.data)
        self.assertEqual(env["tp"].value.data, "Dog")
        self.assertEqual(out, "Animal(Rex)\n")

    def test_class_field_type_lock_and_const_and_with(self):
        with self.assertRaises(OlitinError):
            run_code(
                """
                class Box
                    const int variable id = 1
                end
                variable b = Box()
                b.id = 2
                """
            )

        interp, _ = run_code(
            """
            variable exited = false
            class Guard
                function __enter()
                    return 77
                end
                void function __exit(err)
                    exited = true
                end
            end
            variable val = 0
            with Guard() as g do
                val = g
            end
            """
        )
        self.assertEqual(interp.env["val"].value.data, 77)
        self.assertTrue(interp.env["exited"].value.data)


class SwitchTests(unittest.TestCase):
    def test_switch_cases_multi_value_and_default(self):
        interp, out = run_code(
            """
            function label(x)
                switch x
                    case 1, 2:
                        return "low"
                    case 3 then
                        return "mid"
                    default:
                        return "high"
                end
            end
            variable a = label(2)
            variable b = label(3)
            variable c = label(9)
            """
        )
        self.assertEqual(interp.env["a"].value.data, "low")
        self.assertEqual(interp.env["b"].value.data, "mid")
        self.assertEqual(interp.env["c"].value.data, "high")
        self.assertEqual(out, "")


class PyImportAndKwargsTests(unittest.TestCase):
    def test_pyimport_modules_kwargs_and_callbacks(self):
        interp, _ = run_code(
            """
            pyimport json
            pyimport math as pymath
            from datetime pyimport date as pydate

            variable raw = json.dumps({a = 1, b = "ok"}, sort_keys = true)
            variable parsed = json.loads(raw)
            variable pa = parsed.a
            variable pb = parsed["b"]
            variable sq = pymath.sqrt(81)
            variable yr = pydate(2026, 5, 10).year

            | Pass an Olitin function as a Python callback (e.g. sorted key)!
            pyimport builtins as py
            table variable words = {"banana", "kiwi", "apple"}
            variable byLen = py.sorted(words, key = function(w) return len(w) end)
            variable shortest = byLen[1]
            """
        )
        env = interp.env
        self.assertEqual(env["pa"].value.data, 1)
        self.assertEqual(env["pb"].value.data, "ok")
        self.assertEqual(env["sq"].value.data, 9.0)
        self.assertEqual(env["yr"].value.data, 2026)
        self.assertEqual(env["shortest"].value.data, "kiwi")

    def test_olitin_function_kwargs(self):
        interp, _ = run_code(
            """
            int function calc(int a, int b = 2, int c = 3)
                return a * 100 + b * 10 + c
            end
            variable r = calc(1, c = 9)
            """
        )
        self.assertEqual(interp.env["r"].value.data, 129)


class RequireModuleTests(unittest.TestCase):
    def test_require_globals_vs_locals_and_explicit_return_and_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            mod_a = Path(tmp) / "utils.oli"
            mod_a.write_text(
                """
                local variable secret = 123
                global variable count = 1
                int function double(int x) return x * 2 end
                """,
                encoding="utf-8",
            )
            mod_b = Path(tmp) / "retmod.olitin"
            mod_b.write_text('return { greeting = "selam" }', encoding="utf-8")

            main_path = Path(tmp) / "main.oli"
            interp, _ = run_code(
                """
                variable u1 = require("utils")
                variable u2 = require("utils")
                variable r = require("retmod")
                variable d = u1.double(21)
                variable s = u1.secret
                variable same = u1 == u2
                variable g = r.greeting
                """,
                filename=str(main_path),
            )
            self.assertEqual(interp.env["d"].value.data, 42)
            self.assertEqual(interp.env["s"].value.kind, "null")
            self.assertTrue(interp.env["same"].value.data)
            self.assertEqual(interp.env["g"].value.data, "selam")


class TaskCancelAndCrossFileWaitTests(unittest.TestCase):
    def test_delay_returns_handle_and_can_be_cancelled(self):
        t0 = time.monotonic()
        interp, out = run_code(
            """
            variable fired = false
            variable handle = delay(5) do
                fired = true
                print("SHOULD_NOT_RUN")
            end
            task.cancel(handle)
            task.join(handle)
            variable was_cancelled = task.isCancelled(handle)
            """
        )
        elapsed = time.monotonic() - t0
        self.assertLess(elapsed, 1.0)
        self.assertFalse(interp.env["fired"].value.data)
        self.assertTrue(interp.env["was_cancelled"].value.data)
        self.assertEqual(out, "")

    def test_cross_file_wait_cancel_and_wake(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Worker 1: cancelled while inside wait(10)
            w1 = Path(tmp) / "slow_cancel.oli"
            w1.write_text(
                """
                print("W1_START")
                wait(10)
                print("W1_NEVER")
                """,
                encoding="utf-8",
            )
            # Worker 2: woken early from wait(10) and continues!
            w2 = Path(tmp) / "slow_wake.oli"
            w2.write_text(
                """
                variable completed = wait(10)
                return completed
                """,
                encoding="utf-8",
            )
            main_file = Path(tmp) / "main.oli"
            t0 = time.monotonic()
            interp, out = run_code(
                """
                variable t1 = task.runFile("slow_cancel.oli")
                variable t2 = task.runFile("slow_wake.oli")
                wait(0.08)
                task.cancel(t1)
                task.wake(t2)
                task.join(t1)
                variable w2_completed = task.join(t2)
                """,
                filename=str(main_file),
            )
            elapsed = time.monotonic() - t0
            self.assertLess(elapsed, 1.5)
            self.assertIn("W1_START", out)
            self.assertNotIn("W1_NEVER", out)
            # wait(10) returned false because it was woken early by task.wake()!
            self.assertFalse(interp.env["w2_completed"].value.data)


class ReplHelpersTests(unittest.TestCase):
    def test_multiline_block_detection(self):
        self.assertTrue(needs_more_input("if x > 5 then"))
        self.assertTrue(needs_more_input("class Player\n  int variable hp = 10"))
        self.assertFalse(needs_more_input("if x > 5 then\n  print(x)\nend"))
        self.assertFalse(needs_more_input("variable x = 10"))



    def test_repl_lang_default_and_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "config.json"
            self.assertEqual(load_saved_lang(cfg), DEFAULT_LANG)
            self.assertEqual(DEFAULT_LANG, "en")
            self.assertEqual(normalize_lang("TR"), "tr")
            self.assertEqual(normalize_lang("english"), "en")
            save_lang("tr", cfg)
            self.assertEqual(load_saved_lang(cfg), "tr")
            save_lang("en", cfg)
            self.assertEqual(load_saved_lang(cfg), "en")



    def test_loop_closures_and_parent_preserved_with_fast_paths(self):
        interp, _ = run_code(
            """
            table variable fns = {}
            for i = 1, 3 do
                table.insert(fns, function() return i end)
            end
            variable r1 = fns[1]()
            variable r2 = fns[2]()
            variable r3 = fns[3]()

            variable outer = 10
            variable k = 1
            while k <= 1 do
                local variable outer = 99
                this.Parent.outer = outer
                k += 1
            end
            """
        )
        self.assertEqual((interp.env["r1"].value.data, interp.env["r2"].value.data, interp.env["r3"].value.data), (1, 2, 3))
        self.assertEqual(interp.env["outer"].value.data, 99)


if __name__ == "__main__":
    unittest.main()
