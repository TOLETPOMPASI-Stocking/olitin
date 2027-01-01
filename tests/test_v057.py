"""Comprehensive tests for Olitin v0.5.7 features."""

from io import StringIO
import tempfile
import unittest
from pathlib import Path

from olitin.errors import OlitinError
from olitin.interpreter import execute
from olitin.values import Value


def run_code(source: str, filename: str = "test_v057.oli", stdin_text: str = ""):
    out = StringIO()
    err = StringIO()
    inp = StringIO(stdin_text)
    interp = execute(source, filename, stdout=out, stdin=inp, stderr=err)
    return interp, out.getvalue(), err.getvalue()


class BitwiseAndBit32Tests(unittest.TestCase):
    def test_symbolic_and_word_bitwise_operators(self):
        interp, _, _ = run_code(
            """
            variable a = 0xF0 & 0x3C
            variable b = 0xF0 band 0x3C
            variable c = 0xA0 \\| 0x05
            variable d = 0xA0 bor 0x05
            variable e = 0xFF ^ 0x0F
            variable f = 0xFF bxor 0x0F
            variable g = ~0
            variable h = bnot 0
            variable s1 = 1 << 5
            variable s2 = 1 lshift 5
            variable s3 = 64 >> 3
            variable s4 = 64 rshift 3
            variable binLit = 0b1010_0101

            variable mask = 1
            mask \\|= 4
            mask &= 5
            mask ^= 1
            mask <<= 2
            mask >>= 1
            """
        )
        self.assertEqual(interp.env["a"].value.data, 0x30)
        self.assertEqual(interp.env["b"].value.data, 0x30)
        self.assertEqual(interp.env["c"].value.data, 0xA5)
        self.assertEqual(interp.env["d"].value.data, 0xA5)
        self.assertEqual(interp.env["e"].value.data, 0xF0)
        self.assertEqual(interp.env["f"].value.data, 0xF0)
        self.assertEqual(interp.env["g"].value.data, 0xFFFFFFFF)
        self.assertEqual(interp.env["h"].value.data, 0xFFFFFFFF)
        self.assertEqual(interp.env["s1"].value.data, 32)
        self.assertEqual(interp.env["s2"].value.data, 32)
        self.assertEqual(interp.env["s3"].value.data, 8)
        self.assertEqual(interp.env["s4"].value.data, 8)
        self.assertEqual(interp.env["binLit"].value.data, 0b10100101)
        self.assertEqual(interp.env["mask"].value.data, 8)

    def test_bit32_library(self):
        interp, _, _ = run_code(
            """
            variable r_and = bit32.band(0xFF, 0x3A, 0x0F)
            variable r_or  = bit32.bor(1, 2, 8)
            variable r_xor = bit32.bxor(0xFF, 0xAA)
            variable r_not = bit32.bnot(0xFFFFFFFF)
            variable r_tst1 = bit32.btest(6, 2)
            variable r_tst2 = bit32.btest(4, 2)
            variable r_lsh = bit32.lshift(3, 4)
            variable r_rsh = bit32.rshift(48, 4)
            variable r_ash = bit32.arshift(0x80000000, 1)
            variable r_lrot = bit32.lrotate(0x80000001, 1)
            variable r_rrot = bit32.rrotate(0x00000003, 1)
            variable r_ext = bit32.extract(0xABCD, 4, 8)
            variable r_rep = bit32.replace(0xABCD, 0x00, 4, 8)
            variable r_clz = bit32.countlz(1)
            variable r_crz = bit32.countrz(16)
            """
        )
        self.assertEqual(interp.env["r_and"].value.data, 0x0A)
        self.assertEqual(interp.env["r_or"].value.data, 11)
        self.assertEqual(interp.env["r_xor"].value.data, 0x55)
        self.assertEqual(interp.env["r_not"].value.data, 0)
        self.assertTrue(interp.env["r_tst1"].value.data)
        self.assertFalse(interp.env["r_tst2"].value.data)
        self.assertEqual(interp.env["r_lsh"].value.data, 48)
        self.assertEqual(interp.env["r_rsh"].value.data, 3)
        self.assertEqual(interp.env["r_ash"].value.data, 0xC0000000)
        self.assertEqual(interp.env["r_lrot"].value.data, 3)
        self.assertEqual(interp.env["r_rrot"].value.data, 0x80000001)
        self.assertEqual(interp.env["r_ext"].value.data, 0xBC)
        self.assertEqual(interp.env["r_rep"].value.data, 0xA00D)
        self.assertEqual(interp.env["r_clz"].value.data, 31)
        self.assertEqual(interp.env["r_crz"].value.data, 4)


class DiagnosticsWarnRichAndStackTraceTests(unittest.TestCase):
    def test_warn_richwarn_richerror_assert_and_rich_io(self):
        with tempfile.TemporaryDirectory() as td:
            p_file = (Path(td) / "rich_out.txt").as_posix()
            code = f"""
            warn("Low FPS detected")
            richWarn("<color='cyan'>[SV1]</color> Minor hiccup")

            variable caughtMsg = ""
            try
                richError("<color='purple'><b>[SV3]</b></color> Critical failure")
            catch e
                caughtMsg = e
            end

            assert(2 + 2 == 4, "math broke")
            variable assertCaught = ""
            try
                assert(false, "<color='green'>[SV1]</color> Check failed")
            catch e2
                assertCaught = e2
            end

            io.richWrite("<color='gold'>Hello</color> ")
            variable ans = io.richRead("<color='cyan'>Name?</color> ")

            with io.open("{p_file}", "w") as fp do
                fp.richWrite("<color='red'>LOG</color>")
            end
            variable savedTxt = fs.readText("{p_file}")
            """
            interp, out, err = run_code(code, stdin_text="OlitinHero\n")
            self.assertIn("[WARN] Low FPS detected", err)
            self.assertIn("[SV1]", err)
            self.assertIn("\033[", err)
            self.assertIn("[SV3]", interp.env["caughtMsg"].value.data)
            self.assertIn("\033[", interp.env["caughtMsg"].value.data)
            self.assertIn("Check failed", interp.env["assertCaught"].value.data)
            self.assertEqual(interp.env["ans"].value.data, "OlitinHero")
            self.assertIn("Hello", out)
            self.assertIn("\033[", interp.env["savedTxt"].value.data)
            self.assertIn("LOG", interp.env["savedTxt"].value.data)

    def test_uncaught_rich_error_and_stack_trace(self):
        code = """
        function level3()
            richError("<color='purple'>[SV3]</color> Boom inside level3")
        end
        function level2()
            level3()
        end
        function level1()
            level2()
        end
        level1()
        """
        with self.assertRaises(OlitinError) as ctx:
            run_code(code, filename="trace_demo.oli")
        err = ctx.exception
        self.assertTrue(err.is_rich)
        self.assertEqual([f[0] for f in err.traceback_frames], ["level1", "level2", "level3"])
        formatted = str(err)
        self.assertIn("Stack trace (most recent call last):", formatted)
        self.assertIn("at level1", formatted)
        self.assertIn("at level2", formatted)
        self.assertIn("at level3", formatted)


class ChronoJsonFsSignalTests(unittest.TestCase):
    def test_chrono_json_and_fs(self):
        with tempfile.TemporaryDirectory() as td:
            sub = (Path(td) / "saves").as_posix()
            cfg = (Path(td) / "saves" / "settings.json").as_posix()
            rlog = (Path(td) / "saves" / "rich.log").as_posix()
            code = f"""
            variable t0 = chrono.clock()
            variable m = chrono.measure(() => do
                variable s = 0
                for i = 1, 200 do s += i end
                return s
            end)
            variable elapsed = chrono.since(t0)
            variable dtStr = chrono.date("%Y")
            variable parts = chrono.parts()

            fs.mkdir("{sub}")
            variable payload = {{ fov = 90, player = "Batur", scores = {{10, 20, 30}} }}
            variable encoded = json.encode(payload, 2)
            fs.writeText("{cfg}", encoded)
            fs.richWriteText("{rlog}", "<color='lime'>Saved!</color>")

            variable loaded = json.decode(fs.readText("{cfg}"))
            variable bad = json.tryDecode("{{not valid json")
            variable files = fs.listDir("{sub}")
            variable fsize = fs.size("{cfg}")
            variable bname = fs.basename("{cfg}")
            variable extn = fs.ext("{cfg}")
            """
            interp, _, _ = run_code(code)
            self.assertEqual(interp.env["m"].value.data.get(Value("string", "result")).data, 20100)
            self.assertGreaterEqual(interp.env["elapsed"].value.data, 0.0)
            self.assertEqual(len(interp.env["dtStr"].value.data), 4)
            self.assertGreater(interp.env["fsize"].value.data, 10)
            self.assertEqual(interp.env["bname"].value.data, "settings.json")
            self.assertEqual(interp.env["extn"].value.data, ".json")
            loaded = interp.env["loaded"].value.data
            self.assertEqual(loaded.get(Value("string", "fov")).data, 90)
            self.assertEqual(loaded.get(Value("string", "player")).data, "Batur")
            scores = loaded.get(Value("string", "scores")).data
            self.assertEqual(scores.get(Value("int", 3)).data, 30)
            bad = interp.env["bad"].value.data
            self.assertFalse(bad.get(Value("string", "ok")).data)

    def test_signal_connect_once_disconnect(self):
        interp, _, _ = run_code(
            """
            variable onScore = signal.new("ScoreChanged")
            variable total = 0
            variable onceHits = 0

            variable c1 = onScore.connect((pts) => do total += pts end)
            onScore.once((pts) => do onceHits += pts end)

            onScore.fire(10)
            onScore.fire(25)
            c1.disconnect()
            onScore.fire(100)
            variable isConn = c1.connected
            """
        )
        self.assertEqual(interp.env["total"].value.data, 35)
        self.assertEqual(interp.env["onceHits"].value.data, 10)
        self.assertFalse(interp.env["isConn"].value.data)


class TaggerDecayCoroutineFlowTests(unittest.TestCase):
    def test_tagger_and_decay_with_space3d_objects(self):
        interp, _, _ = run_code(
            """
            import space3d
            variable sc = space3d.Scene(320, 240, "TagDecay", "headless")
            variable c1 = sc.add(space3d.Mesh.cube(1.0))
            variable c2 = sc.add(space3d.Mesh.cube(1.0))

            variable addedCount = 0
            variable removedCount = 0
            tagger.onAdded("Coin", (obj, tg) => do addedCount += 1 end)
            tagger.onRemoved("Coin", (obj, tg) => do removedCount += 1 end)

            c1.addTag("Coin")
            tagger.add(c2, "Coin")
            variable beforeCnt = len(tagger.get("Coin"))
            variable has1 = c1.hasTag("Coin")

            decay.after(c1, 5.0)
            variable rem1 = decay.remaining(c1)
            variable cancelled = decay.cancel(c1)

            variable expiredFlag = false
            decay.after(c2, 0.05, (o) => do expiredFlag = true end)
            wait(0.20)

            variable afterCnt = len(tagger.get("Coin"))
            variable stillHas2 = c2.hasTag("Coin")
            variable objCount = len(sc.objects)
            """
        )
        self.assertEqual(interp.env["beforeCnt"].value.data, 2)
        self.assertTrue(interp.env["has1"].value.data)
        self.assertEqual(interp.env["addedCount"].value.data, 2)
        self.assertGreater(interp.env["rem1"].value.data, 1.0)
        self.assertTrue(interp.env["cancelled"].value.data)
        self.assertTrue(interp.env["expiredFlag"].value.data)
        self.assertEqual(interp.env["afterCnt"].value.data, 1)
        self.assertFalse(interp.env["stillHas2"].value.data)
        self.assertEqual(interp.env["removedCount"].value.data, 1)
        self.assertEqual(interp.env["objCount"].value.data, 1)

    def test_coroutine_deep_yield_and_wrap(self):
        interp, _, _ = run_code(
            """
            function helper(x)
                return coroutine.yield(x * 10)
            end

            variable co = coroutine.create((start) => do
                local variable a = helper(start)
                local variable b = helper(a + 1)
                return b + 2
            end)

            variable s0 = coroutine.status(co)
            variable ok1, v1 = coroutine.resume(co, 3)
            variable s1 = coroutine.status(co)
            variable ok2, v2 = coroutine.resume(co, 7)
            variable ok3, v3 = coroutine.resume(co, 20)
            variable s2 = coroutine.status(co)
            variable ok4, err4 = coroutine.resume(co)

            variable w = coroutine.wrap(() => do
                coroutine.yield("A")
                return "B"
            end)
            variable w1 = w()
            variable w2 = w()
            """
        )
        self.assertEqual(interp.env["s0"].value.data, "suspended")
        self.assertTrue(interp.env["ok1"].value.data)
        self.assertEqual(interp.env["v1"].value.data, 30)
        self.assertEqual(interp.env["s1"].value.data, "suspended")
        self.assertTrue(interp.env["ok2"].value.data)
        self.assertEqual(interp.env["v2"].value.data, 80)
        self.assertTrue(interp.env["ok3"].value.data)
        self.assertEqual(interp.env["v3"].value.data, 22)
        self.assertEqual(interp.env["s2"].value.data, "dead")
        self.assertFalse(interp.env["ok4"].value.data)
        self.assertEqual(interp.env["w1"].value.data, "A")
        self.assertEqual(interp.env["w2"].value.data, "B")

    def test_flow_generator_for_in_reset_and_task_defer(self):
        interp, _, _ = run_code(
            """
            variable waves = flow.create((emit, n) => do
                for i = 1, n do
                    emit(i * i)
                end
            end, 4)

            variable sum1 = 0
            for v in waves do
                sum1 += v
            end
            variable isDone1 = waves.done

            waves.reset()
            variable firstTwo = waves.take(2)
            waves.close()

            variable rangeSum = 0
            for k in flow.range(2, 10, 2) do
                rangeSum += k
            end

            variable deferredRan = false
            variable h = task.defer(() => do deferredRan = true end)
            h.join(1.0)
            """
        )
        self.assertEqual(interp.env["sum1"].value.data, 1 + 4 + 9 + 16)
        self.assertTrue(interp.env["isDone1"].value.data)
        self.assertEqual(interp.env["firstTwo"].value.data.array_length(), 2)
        self.assertEqual(interp.env["rangeSum"].value.data, 2 + 4 + 6 + 8 + 10)
        self.assertTrue(interp.env["deferredRan"].value.data)


class Space3DCullingAndMobileTouchTests(unittest.TestCase):
    def test_backface_culling_and_double_sided(self):
        interp, _, _ = run_code(
            """
            import space3d
            from space3d import Vec3, Mesh
            variable sc = space3d.Scene(320, 240, "CullTest", "headless")
            variable box = sc.add(Mesh.cube(2.0), { position = Vec3(0, 0, 6) })
            variable pln = sc.add(Mesh.plane(4.0, 4.0), { position = Vec3(0, -2, 6) })
            variable defBfc = sc.backfaceCulling
            variable boxDs = box.doubleSided
            variable plnDs = pln.doubleSided
            """
        )
        self.assertTrue(interp.env["defBfc"].value.data)
        self.assertFalse(interp.env["boxDs"].value.data)
        self.assertTrue(interp.env["plnDs"].value.data)

        from olitin.libs.space3d.renderer import project_scene_triangles
        sc = interp.env["sc"].value.data
        sc.backface_culling = True
        tris_culled = len(project_scene_triangles(sc, 320, 240))
        sc.backface_culling = False
        tris_all = len(project_scene_triangles(sc, 320, 240))
        self.assertLess(tris_culled, tris_all)

    def test_mobile_multitouch_gestures_and_gui_multitouch(self):
        interp, _, _ = run_code(
            """
            import space3d
            from space3d import Vec2, TextButton

            variable sc = space3d.Scene(800, 600, "MobileTouch", "headless")
            variable taps = 0
            variable doubleTaps = 0
            variable longPresses = 0
            variable dragDx = 0.0
            variable pinchDelta = 0.0
            variable twoDragX = 0.0
            variable jumpClicks = 0

            variable jumpBtn = sc.gui.addButton({
                position = Vec2(20, 480), size = Vec2(120, 90), text = "JUMP",
                onClick = () => do jumpClicks += 1 end
            })

            sc.touch.onTap = (pos) => do taps += 1 end
            sc.touch.onDoubleTap = (pos) => do doubleTaps += 1 end
            sc.touch.onLongPress = (pos) => do longPresses += 1 end
            sc.touch.onDrag = (fid, pos, delta) => do dragDx += delta.x end
            sc.touch.onPinch = (sd, center, dist) => do pinchDelta += sd end
            sc.touch.onTwoFingerDrag = (center, delta) => do twoDragX += delta.x end

            sc.step(0.05)
            sc.touch.recordDown(1, 400, 300)
            sc.step(0.05)
            sc.touch.recordUp(1, 400, 300)
            sc.step(0.10)
            sc.touch.recordDown(2, 405, 302)
            sc.step(0.05)
            sc.touch.recordUp(2, 405, 302)

            sc.touch.recordDown(3, 500, 250)
            sc.step(0.50)
            sc.touch.recordUp(3, 500, 250)

            sc.touch.recordDown(10, 60, 520)
            sc.touch.recordDown(11, 500, 300)
            sc.touch.recordMove(11, 540, 300)
            sc.touch.recordUp(10, 60, 520)
            sc.touch.recordUp(11, 540, 300)

            sc.touch.recordDown(20, 300, 300)
            sc.touch.recordDown(21, 400, 300)
            sc.touch.recordMove(21, 450, 300)
            sc.touch.recordUp(20, 300, 300)
            sc.touch.recordUp(21, 450, 300)
            """
        )
        self.assertEqual(interp.env["taps"].value.data, 1)
        self.assertEqual(interp.env["doubleTaps"].value.data, 1)
        self.assertEqual(interp.env["longPresses"].value.data, 1)
        self.assertEqual(interp.env["jumpClicks"].value.data, 1)
        self.assertAlmostEqual(interp.env["dragDx"].value.data, 40.0, places=3)
        self.assertAlmostEqual(interp.env["pinchDelta"].value.data, 50.0, places=3)
        self.assertAlmostEqual(interp.env["twoDragX"].value.data, 25.0, places=3)


if __name__ == "__main__":
    unittest.main()
