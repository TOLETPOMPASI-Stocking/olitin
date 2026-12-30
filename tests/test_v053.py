"""Olitin v0.5.3 tests: @Override, @Final, @Abstract, @Static, @Protected, local privacy, @Cache, @Deprecated, struct, enum, defer, lambdas, null ops."""

import io
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from olitin.errors import OlitinError
from olitin.interpreter import execute


def run_code(source: str, filename: str = "test.oli"):
    out = io.StringIO()
    err = io.StringIO()
    interp = execute(source, filename, stdout=out, stderr=err)
    return interp, out.getvalue(), err.getvalue()


class OOPTagsAndPrivacyTests(unittest.TestCase):
    def test_override_valid_and_invalid(self):
        interp, _, _ = run_code(
            """
            class A
                string function greet() return "hi" end
            end
            class B extends A
                @Override string function greet() return "hello" end
            end
            variable r = B().greet()
            """
        )
        self.assertEqual(interp.env["r"].value.data, "hello")

        with self.assertRaises(OlitinError):
            run_code(
                """
                class A
                    string function greet() return "hi" end
                end
                class B extends A
                    @Override string function gret() return "typo" end
                end
                """
            )

    def test_final_class_and_final_method(self):
        with self.assertRaises(OlitinError):
            run_code(
                """
                @Final
                class Sealed
                end
                class Child extends Sealed
                end
                """
            )

        with self.assertRaises(OlitinError):
            run_code(
                """
                class Base
                    @Final void function lock() end
                end
                class Sub extends Base
                    void function lock() end
                end
                """
            )

    def test_abstract_class_and_methods(self):
        # Cannot instantiate abstract class
        with self.assertRaises(OlitinError):
            run_code(
                """
                @Abstract
                class Shape
                    @Abstract float function area() end
                end
                variable s = Shape()
                """
            )

        # Concrete subclass missing abstract method must fail
        with self.assertRaises(OlitinError):
            run_code(
                """
                class Shape
                    @Abstract float function area() end
                end
                class BadCircle extends Shape
                end
                """
            )

        # Concrete subclass implementing abstract method succeeds
        interp, _, _ = run_code(
            """
            @Abstract
            class Shape
                @Abstract float function area() end
            end
            class Square extends Shape
                float variable side = 4.0
                @Override float function area()
                    return this.side * this.side
                end
            end
            variable a = Square().area()
            """
        )
        self.assertEqual(interp.env["a"].value.data, 16.0)

    def test_static_fields_and_methods(self):
        interp, _, _ = run_code(
            """
            class Counter
                @Static int variable count = 0
                function init()
                    Counter.count += 1
                end
                @Static int function total()
                    return Counter.count
                end
            end
            variable c1 = Counter()
            variable c2 = Counter()
            variable t = Counter.total()
            """
        )
        self.assertEqual(interp.env["t"].value.data, 2)

    def test_local_private_and_protected_access(self):
        interp, _, _ = run_code(
            """
            class Parent
                local int variable secret = 42
                @Protected int variable family = 10

                int function readSecret()
                    return this.secret
                end
            end

            class Child extends Parent
                int function readFamily()
                    return this.family
                end
            end

            variable ch = Child()
            variable s = ch.readSecret()
            variable f = ch.readFamily()
            """
        )
        self.assertEqual(interp.env["s"].value.data, 42)
        self.assertEqual(interp.env["f"].value.data, 10)

        # Outside access to local (private) field must fail
        with self.assertRaises(OlitinError):
            run_code(
                """
                class Vault
                    local int variable pin = 1234
                end
                variable v = Vault()
                variable x = v.pin
                """
            )

        # Subclass access to parent's local (private) field must fail
        with self.assertRaises(OlitinError):
            run_code(
                """
                class Parent
                    local int variable pin = 1234
                end
                class Child extends Parent
                    int function steal() return this.pin end
                end
                variable x = Child().steal()
                """
            )

        # Outside access to @Protected field must fail
        with self.assertRaises(OlitinError):
            run_code(
                """
                class Parent
                    @Protected int variable family = 10
                end
                variable p = Parent()
                variable x = p.family
                """
            )

    def test_cache_and_deprecated(self):
        t0 = time.perf_counter()
        interp, _, err = run_code(
            """
            @Cache
            int function fib(int n)
                if n <= 1 then return n end
                return fib(n - 1) + fib(n - 2)
            end
            variable f35 = fib(35)

            @Deprecated("use newFn")
            int function oldFn(int x)
                return x + 1
            end
            variable v = oldFn(9)
            """
        )
        elapsed = time.perf_counter() - t0
        self.assertEqual(interp.env["f35"].value.data, 9227465)
        self.assertLess(elapsed, 0.5)
        self.assertEqual(interp.env["v"].value.data, 10)
        self.assertIn("[Deprecated] 'oldFn' is deprecated: use newFn", err)


class StructEnumDeferLambdaNullTests(unittest.TestCase):
    def test_struct_value_semantics_and_equality(self):
        interp, _, _ = run_code(
            """
            struct Vec2
                float variable x = 0.0
                float variable y = 0.0
                float function sum() return this.x + this.y end
            end

            variable a = Vec2(3.0, 4.0)
            variable b = a
            b.x = 99.0

            variable c = Vec2(3.0, 4.0)
            variable eq_ac = (a == c)
            variable eq_ab = (a == b)

            void function mutate(p)
                p.y = 500.0
            end
            mutate(a)

            variable ax = a.x
            variable ay = a.y
            variable bx = b.x
            variable is_v = isinstance(a, Vec2)
            variable tp = type(a)
            """
        )
        env = interp.env
        self.assertEqual(env["ax"].value.data, 3.0)
        self.assertEqual(env["ay"].value.data, 4.0)
        self.assertEqual(env["bx"].value.data, 99.0)
        self.assertTrue(env["eq_ac"].value.data)
        self.assertFalse(env["eq_ab"].value.data)
        self.assertTrue(env["is_v"].value.data)
        self.assertEqual(env["tp"].value.data, "Vec2")

    def test_enum_brace_and_block_and_iteration(self):
        interp, _, _ = run_code(
            """
            enum Status { Ok = 200, NotFound = 404, Error = 500 }
            enum Dir
                North
                South
            end

            variable s = Status.NotFound
            variable sname = s.name
            variable sval = s.value
            variable found = Status.fromValue(200) == Status.Ok
            variable is_st = isinstance(s, Status)
            variable count = len(Dir)
            variable in_ok = (Dir.North in Dir)

            table variable names = {}
            for m in Dir do
                table.insert(names, m.name)
            end
            variable joined = table.concat(names, ",")
            """
        )
        env = interp.env
        self.assertEqual(env["sname"].value.data, "NotFound")
        self.assertEqual(env["sval"].value.data, 404)
        self.assertTrue(env["found"].value.data)
        self.assertTrue(env["is_st"].value.data)
        self.assertEqual(env["count"].value.data, 2)
        self.assertTrue(env["in_ok"].value.data)
        self.assertEqual(env["joined"].value.data, "North,South")

    def test_defer_lifo_on_return_and_error(self):
        interp, _, _ = run_code(
            """
            table variable log = {}
            function work()
                table.insert(log, "start")
                defer table.insert(log, "d1")
                defer do
                    table.insert(log, "d2")
                end
                table.insert(log, "mid")
                return 7
            end
            variable r = work()

            try
                defer table.insert(log, "err_cleanup")
                throw "boom"
            catch e
                table.insert(log, "caught")
            end
            variable trace = table.concat(log, ",")
            """
        )
        self.assertEqual(interp.env["r"].value.data, 7)
        self.assertEqual(interp.env["trace"].value.data, "start,mid,d2,d1,err_cleanup,caught")

    def test_arrow_lambdas(self):
        interp, _, _ = run_code(
            """
            variable dbl = x => x * 2
            variable add = (int a, int b = 10) => a + b
            variable blk = (x) => do
                local variable y = x + 1
                return y * y
            end
            variable r1 = dbl(6)
            variable r2 = add(5)
            variable r3 = add(5, 2)
            variable r4 = blk(4)
            variable immediate = ((a, b) => a - b)(10, 3)

            table variable nums = {3, 1, 4, 2}
            table.sort(nums, (a, b) => a > b)
            variable top = nums[1]
            """
        )
        env = interp.env
        self.assertEqual(env["r1"].value.data, 12)
        self.assertEqual(env["r2"].value.data, 15)
        self.assertEqual(env["r3"].value.data, 7)
        self.assertEqual(env["r4"].value.data, 25)
        self.assertEqual(env["immediate"].value.data, 7)
        self.assertEqual(env["top"].value.data, 4)

    def test_null_operators(self):
        interp, _, _ = run_code(
            """
            variable a = null
            variable b = false
            variable c = 0
            variable r1 = a ?? "fallback"
            variable r2 = b ?? true
            variable r3 = c ?? 99

            variable x = null
            x ??= 42
            x ??= 100

            variable empty = null
            variable deep = empty?.user?.name ?? "Guest"
            variable idx = empty?[1] ?? -1
            variable fn = null
            variable called = fn?.(1, 2) ?? "skipped"

            table variable obj = { user = { name = "Ali" }, items = {10, 20} }
            variable ok1 = obj?.user?.name
            variable ok2 = obj?.items?[2]
            """
        )
        env = interp.env
        self.assertEqual(env["r1"].value.data, "fallback")
        self.assertFalse(env["r2"].value.data)
        self.assertEqual(env["r3"].value.data, 0)
        self.assertEqual(env["x"].value.data, 42)
        self.assertEqual(env["deep"].value.data, "Guest")
        self.assertEqual(env["idx"].value.data, -1)
        self.assertEqual(env["called"].value.data, "skipped")
        self.assertEqual(env["ok1"].value.data, "Ali")
        self.assertEqual(env["ok2"].value.data, 20)


if __name__ == "__main__":
    unittest.main()
