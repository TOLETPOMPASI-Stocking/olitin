"""Olitin v0.5.6 tests: MouseBehavior, independent mouse.visible, closeKeybind, 3D raycast & collisions, Roblox-style GUI + Layouts + Modifiers + BillboardGui, ParticleEmitter2D/3D (3D & UI modes), render/unfocusOnHide/getVisibleObjects, Material.Metal + materialAffectsMass, Texture.animated (horizontal/vertical/grid), Fog, glide+GUI."""

import io
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from olitin.interpreter import execute
from olitin.libs.space3d.input import matches_keybind


def run_code(source: str, filename: str = "test.oli"):
    out = io.StringIO()
    err = io.StringIO()
    interp = execute(source, filename, stdout=out, stderr=err)
    return interp, out.getvalue(), err.getvalue()


def _write_strip_png(path: Path, frames_rgb: list[tuple[int, int, int]], vertical: bool = False, tile: int = 8) -> None:
    def chunk(ctype: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
    n = len(frames_rgb)
    w = tile if vertical else tile * n
    h = tile * n if vertical else tile
    rows = bytearray()
    for y in range(h):
        rows.append(0)
        for x in range(w):
            fi = (y // tile) if vertical else (x // tile)
            r, g, b = frames_rgb[fi]
            rows.extend((r, g, b, 255))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(rows))) + chunk(b"IEND", b""))


class MouseKeybindAndRaycastTests(unittest.TestCase):
    def test_close_keybind_matching_and_mouse_behavior_visible_independence(self):
        self.assertTrue(matches_keybind("Alt+F4", "F4", {"ALT", "F4"}))
        self.assertFalse(matches_keybind("Alt+F4", "ESCAPE", {"ESCAPE"}))
        self.assertTrue(matches_keybind("Ctrl+Q", "q", {"CTRL", "Q"}))
        self.assertFalse(matches_keybind(None, "F4", {"ALT", "F4"}))

        interp, _, _ = run_code(
            """
            import space3d
            from space3d import Vec2, Vec3, Mesh, MouseBehavior

            variable sc = space3d.Scene(800, 600, "MouseTest", "headless")
            variable defBind = sc.closeKeybind
            sc.closeKeybind = "Ctrl+Q"
            variable newBind = sc.closeKeybind

            sc.mouse.behavior = MouseBehavior.LockCenter
            variable visAfterLock = sc.mouse.visible
            sc.mouse.visible = false
            variable visManual = sc.mouse.visible

            sc.camera.position = Vec3(0, 0, 0)
            sc.camera.rotation = Vec3(0, 0, 0)
            variable target = sc.add(Mesh.cube(2.0), { name = "Target", position = Vec3(0, 0, 8) })
            variable hitRes = sc.mouse.raycast()
            variable hitOk = hitRes.hit
            variable hitName = hitRes.object.name
            variable hitDist = hitRes.distance

            variable other = sc.add(Mesh.cube(2.0), { name = "Overlap", position = Vec3(1.0, 0, 8) })
            variable far = sc.add(Mesh.cube(2.0), { name = "Far", position = Vec3(20, 0, 8) })
            variable doesHit = target.intersects(other)
            variable doesFar = target.intersects(far)
            variable cols = sc.getCollisions(target)
            variable colCount = len(cols)
            variable rcGeneral = sc.raycast(Vec3(0, 0, 0), Vec3(0, 0, 1), 50)
            """
        )
        env = interp.env
        self.assertEqual(env["defBind"].value.data, "Alt+F4")
        self.assertEqual(env["newBind"].value.data, "Ctrl+Q")
        self.assertTrue(env["visAfterLock"].value.data)
        self.assertFalse(env["visManual"].value.data)
        self.assertTrue(env["hitOk"].value.data)
        self.assertEqual(env["hitName"].value.data, "Target")
        self.assertAlmostEqual(env["hitDist"].value.data, 7.0, places=3)
        self.assertTrue(env["doesHit"].value.data)
        self.assertFalse(env["doesFar"].value.data)
        self.assertEqual(env["colCount"].value.data, 1)
        self.assertTrue(env["rcGeneral"].value.data.get(env["rcGeneral"].value.data.entries[0][0]).data)


class MetalMaterialFrustumCullingAndAnimatedTexTests(unittest.TestCase):
    def test_metal_material_mass_effect_render_and_unfocus_on_hide(self):
        interp, _, _ = run_code(
            """
            import space3d
            from space3d import Vec3, Mesh, Material

            variable sc = space3d.Scene(400, 300, "MetalCull", "headless")
            sc.camera.position = Vec3(0, 0, 0)
            sc.camera.rotation = Vec3(0, 0, 0)

            variable mDefault = sc.add(Mesh.cube(), { position = Vec3(0, 0, 6), material = Material.Metal, mass = 10.0 })
            variable effOff = mDefault.effectiveMass
            variable reflMetal = mDefault.reflectance

            mDefault.materialAffectsMass = true
            variable effOn = mDefault.effectiveMass

            mDefault.massless = true
            variable effMassless = mDefault.effectiveMass

            variable behind = sc.add(Mesh.cube(), { position = Vec3(0, 0, -10), unfocusOnHide = true })
            variable inFront = sc.add(Mesh.cube(), { position = Vec3(0, 0, 8), unfocusOnHide = true })
            sc.step(0.016)
            variable behindRender = behind.render
            variable frontRender = inFront.render
            variable visList = sc.camera.getVisibleObjects()
            variable visCount = len(visList)

            behind.position = Vec3(1, 0, 6)
            sc.step(0.016)
            variable behindRefocused = behind.render

            inFront.focus = false
            variable manualRender = inFront.render
            """
        )
        env = interp.env
        self.assertAlmostEqual(env["effOff"].value.data, 10.0, places=4)
        self.assertGreaterEqual(env["reflMetal"].value.data, 0.7)
        self.assertAlmostEqual(env["effOn"].value.data, 35.0, places=4)
        self.assertEqual(env["effMassless"].value.data, 0.0)
        self.assertFalse(env["behindRender"].value.data)
        self.assertTrue(env["frontRender"].value.data)
        self.assertEqual(env["visCount"].value.data, 2)
        self.assertTrue(env["behindRefocused"].value.data)
        self.assertFalse(env["manualRender"].value.data)

    def test_animated_texture_horizontal_and_vertical(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            h_png = d / "fire_h.png"
            v_png = d / "fire_v.png"
            frames = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
            _write_strip_png(h_png, frames, vertical=False, tile=8)
            _write_strip_png(v_png, frames, vertical=True, tile=8)

            hs = str(h_png).replace("\\", "/")
            vs = str(v_png).replace("\\", "/")
            script = (
                "import space3d\n"
                "from space3d import Texture, Mesh, Vec3\n"
                'variable sc = space3d.Scene(120, 90, "AnimTex", "headless")\n'
                f'variable tH = Texture.animated("{hs}", {{ frameWidth = 8, frameHeight = 8, fps = 10, direction = "horizontal" }})\n'
                f'variable tV = Texture.animated("{vs}", {{ frameWidth = 8, frameHeight = 8, fps = 10, direction = "vertical" }})\n'
                "variable fCountH = tH.frameCount\n"
                "variable fCountV = tV.frameCount\n"
                "variable f0 = tH.frame\n"
                "variable obj = sc.add(Mesh.cube(), { position = Vec3(0, 0, 5), texture = tH })\n"
                "sc.step(0.05)\n"
                "sc.step(0.05)\n"
                "sc.step(0.05)\n"
                "variable f1 = tH.frame\n"
                "tV.update(0.25)\n"
                "variable fv2 = tV.frame\n"
                "tV.stop()\n"
                "variable fvStop = tV.frame\n"
            )
            interp, _, _ = run_code(script)
            env = interp.env
            self.assertEqual(env["fCountH"].value.data, 4)
            self.assertEqual(env["fCountV"].value.data, 4)
            self.assertEqual(env["f0"].value.data, 0)
            self.assertEqual(env["f1"].value.data, 1)
            self.assertEqual(env["fv2"].value.data, 2)
            self.assertEqual(env["fvStop"].value.data, 0)


class GUILayoutBillboardAndParticlesTests(unittest.TestCase):
    def test_gui_list_grid_modifiers_billboard_textbox_and_glide(self):
        interp, _, _ = run_code(
            """
            import space3d
            import glide
            from space3d import (
                Vec2, Vec3, Mesh, Frame, TextButton, TextLabel,
                UIListLayout, UIGridLayout, UIPadding, UICorner, UIStroke,
                UIShadow, UIGradient, UIScale, UIAspectRatioConstraint
            )

            variable sc = space3d.Scene(800, 600, "GUITest", "headless")

            variable panel = sc.gui.addFrame({ position = Vec2(10, 10), size = Vec2(200, 200) })
            panel.add(UIPadding(10))
            panel.add(UIListLayout({ direction = "vertical", padding = 5 }))
            panel.add(UICorner(8))
            panel.add(UIStroke({ color = color.cyan, thickness = 2 }))
            panel.add(UIShadow({ offset = Vec2(3, 3) }))
            panel.add(UIGradient({ colorA = color.blue, colorB = color.purple }))

            variable clicked = 0
            variable b1 = panel.add(TextButton({ size = Vec2(100, 30), text = "B1", onClick = () => do clicked += 1 end }))
            variable b2 = panel.add(TextButton({ size = Vec2(100, 30), text = "B2" }))

            variable grid = sc.gui.addFrame({ position = Vec2(300, 10), size = Vec2(200, 200) })
            grid.add(UIGridLayout({ cellSize = Vec2(50, 50), cellPadding = Vec2(10, 10), columns = 2 }))
            variable g1 = grid.add(Frame({}))
            variable g2 = grid.add(Frame({}))
            variable g3 = grid.add(Frame({}))

            variable sq = sc.gui.addFrame({ size = Vec2(100, 40) })
            sq.add(UIAspectRatioConstraint(1.0))
            sq.add(UIScale(0.5))

            sc.camera.position = Vec3(0, 0, 0)
            sc.camera.rotation = Vec3(0, 0, 0)
            variable cube = sc.add(Mesh.cube(), { position = Vec3(0, 0, 6) })
            variable bb = sc.gui.addBillboard({ adornee = cube, studsOffset = Vec3(0, 1, 0), size = Vec2(100, 24) })

            sc.step(0.016)
            variable b1y = b1.absPosition.y
            variable b2y = b2.absPosition.y
            variable g2x = g2.absPosition.x
            variable g3y = g3.absPosition.y
            variable sqW = sq.absSize.x
            variable sqH = sq.absSize.y
            variable bbX = bb.absPosition.x

            variable bar = sc.gui.addProgressBar({ value = 100, maxValue = 100 })
            variable anim = glide.create(bar, { duration = 0.05 }, { value = 40 })
            anim.play()
            anim.wait()
            variable barEnd = bar.value
            """
        )
        env = interp.env
        self.assertAlmostEqual(env["b1y"].value.data, 20.0, places=3)
        self.assertAlmostEqual(env["b2y"].value.data, 55.0, places=3)
        self.assertAlmostEqual(env["g2x"].value.data, 360.0, places=3)
        self.assertAlmostEqual(env["g3y"].value.data, 70.0, places=3)
        self.assertAlmostEqual(env["sqW"].value.data, 50.0, places=3)
        self.assertAlmostEqual(env["sqH"].value.data, 50.0, places=3)
        self.assertAlmostEqual(env["bbX"].value.data, 350.0, places=2)
        self.assertAlmostEqual(env["barEnd"].value.data, 40.0, places=2)

    def test_particle_emitter_2d_and_3d_in_world_and_ui_modes(self):
        interp, _, _ = run_code(
            """
            import space3d
            from space3d import Vec2, Vec3, Mesh, ParticleEmitter2D, ParticleEmitter3D

            variable sc = space3d.Scene(400, 300, "Particles", "headless")
            variable cube = sc.add(Mesh.cube(), { position = Vec3(0, 0, 6) })

            variable em2d3d = ParticleEmitter2D({ rate = 0, lifetime = 1.0, lockedToObject = true, maxParticles = 50 })
            cube.add(em2d3d)
            em2d3d.emit(10)

            variable em3dWorld = ParticleEmitter3D({
                meshes = { Mesh.cube(0.5), Mesh.pyramid(0.5) },
                rate = 0,
                lifetime = 1.0,
                maxParticles = 12
            })
            cube.add(em3dWorld)
            em3dWorld.emit(20)

            variable btn = sc.gui.addButton({ position = Vec2(50, 50), size = Vec2(120, 40), text = "Boom" })
            variable em3dUI = ParticleEmitter3D({
                meshes = { Mesh.cube(0.5) },
                rate = 0,
                lifetime = 1.0,
                direction = Vec2(0, -1),
                maxParticles = 15
            })
            btn.add(em3dUI)
            em3dUI.emit(5)

            sc.step(0.02)
            variable c2d = em2d3d.particleCount
            variable c3d = em3dWorld.particleCount
            variable cUI = em3dUI.particleCount
            variable isUI3d = em3dUI.isUIMode
            variable isUIWorld = em3dWorld.isUIMode
            variable lockedFlag = em2d3d.lockedToObject
            """
        )
        env = interp.env
        self.assertEqual(env["c2d"].value.data, 10)
        self.assertEqual(env["c3d"].value.data, 12)
        self.assertEqual(env["cUI"].value.data, 5)
        self.assertTrue(env["isUI3d"].value.data)
        self.assertFalse(env["isUIWorld"].value.data)
        self.assertTrue(env["lockedFlag"].value.data)


if __name__ == "__main__":
    unittest.main()
