"""Olitin v0.5.5 tests: `olitin check` syntax checker, space3d (Vec3/Vec2, basis vectors, 6 Materials, Textures, Skybox, 6 model formats, Bones/Animations, Physics/Gravity/Massless, Weld & Mutual Link, 2D/3D/Global Sound, glide+Vec3)."""

import io
import json
import struct
import subprocess
import sys
import tempfile
import unittest
import wave
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from olitin.checker import check_source
from olitin.interpreter import execute


def run_code(source: str, filename: str = "test.oli"):
    out = io.StringIO()
    err = io.StringIO()
    interp = execute(source, filename, stdout=out, stderr=err)
    return interp, out.getvalue(), err.getvalue()


def _write_test_png(path: Path, r: int = 255, g: int = 128, b: int = 0) -> None:
    def chunk(ctype: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
    w, h = 4, 4
    rows = b"".join(b"\x00" + bytes((r, g, b, 255)) * w for _ in range(h))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def _write_test_wav(path: Path) -> None:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(8000)
        wf.writeframes(b"\x00\x00" * 100)


class LiveSyntaxCheckerTests(unittest.TestCase):
    def test_checker_catches_missing_variable_name_and_valid_code(self):
        diags = check_source("variable = 1\n", "bad.oli")
        self.assertEqual(len(diags), 1)
        self.assertEqual(diags[0]["line"], 1)
        self.assertEqual(diags[0]["severity"], "error")
        self.assertIn("variable name", diags[0]["message"])

        ok = check_source("variable x = 1\nprint(x)\n", "ok.oli")
        self.assertEqual(ok, [])

    def test_cli_check_stdin_json(self):
        env = {"PYTHONPATH": str(ROOT / "src")}
        p = subprocess.run(
            [sys.executable, "-m", "olitin", "check", "--stdin", "--json", "--filename", "editor.oli"],
            input="variable = 1\n",
            text=True,
            capture_output=True,
            env=env,
        )
        self.assertEqual(p.returncode, 0)
        payload = json.loads(p.stdout)
        self.assertFalse(payload["ok"])
        self.assertEqual(len(payload["diagnostics"]), 1)
        self.assertEqual(payload["diagnostics"][0]["line"], 1)


class Space3DMathAndMaterialsTests(unittest.TestCase):
    def test_vec3_vec2_operators_type_lock_and_basis_vectors(self):
        interp, _, _ = run_code(
            """
            import space3d
            from space3d import Vec3, Vec2, Mesh, Object3D

            Vec3 variable a = Vec3(1, 2, 3)
            Vec3 variable b = Vec3(4, 5, 6)
            Vec3 variable sum = a + b
            Vec3 variable neg = -a
            Vec3 variable scaled = a * 2
            variable dotVal = a.dot(b)

            Vec2 variable p = Vec2(3, 4)
            variable plen = p.length
            Vec2 variable negp = -p

            variable sc = space3d.Scene(120, 90, "Test", "headless")
            Object3D variable obj = sc.add(Mesh.cube(1.0), { position = Vec3(0, 0, 0), rotation = Vec3(0, 90, 0) })
            Vec3 variable lv = obj.lookVector
            Vec3 variable rv = obj.rightVector
            Vec3 variable leftv = -obj.rightVector
            Vec3 variable uv = obj.upVector
            """
        )
        env = interp.env
        self.assertEqual((env["sum"].value.data.x, env["sum"].value.data.y, env["sum"].value.data.z), (5.0, 7.0, 9.0))
        self.assertEqual((env["neg"].value.data.x, env["neg"].value.data.y, env["neg"].value.data.z), (-1.0, -2.0, -3.0))
        self.assertEqual(env["dotVal"].value.data, 32.0)
        self.assertAlmostEqual(env["plen"].value.data, 5.0, places=5)
        self.assertEqual((env["negp"].value.data.x, env["negp"].value.data.y), (-3.0, -4.0))
        self.assertAlmostEqual(env["lv"].value.data.x, 1.0, places=4)
        self.assertAlmostEqual(env["lv"].value.data.z, 0.0, places=4)
        self.assertAlmostEqual(env["rv"].value.data.z, -1.0, places=4)
        self.assertAlmostEqual(env["leftv"].value.data.z, 1.0, places=4)
        self.assertAlmostEqual(env["uv"].value.data.y, 1.0, places=4)

    def test_six_materials_reflectance_transparency_and_straight_lock(self):
        interp, _, _ = run_code(
            """
            import space3d
            from space3d import Mesh, Material, Vec3

            variable sc = space3d.Scene(120, 90, "Mats", "headless")
            variable mNone = sc.add(Mesh.cube(), { material = Material.None })
            variable mSmooth = sc.add(Mesh.cube(), { material = Material.Smooth })
            variable mNeon = sc.add(Mesh.cube(), { material = Material.Neon, color = color.lime })
            variable mShiny = sc.add(Mesh.sphere(), { material = Material.Shiny, color = color.gold, lightRange = 15 })
            variable mStraight = sc.add(Mesh.cube(), { material = Material.Straight, reflectance = 0.9 })
            mStraight.reflectance = 0.8
            variable mGlass = sc.add(Mesh.cube(), { material = Material.Glass })

            variable rStraight = mStraight.reflectance
            variable tGlass = mGlass.transparency
            variable rGlass = mGlass.reflectance
            variable lrShiny = mShiny.lightRange
            """
        )
        env = interp.env
        self.assertEqual(env["rStraight"].value.data, 0.0)
        self.assertGreater(env["tGlass"].value.data, 0.4)
        self.assertGreater(env["rGlass"].value.data, 0.3)
        self.assertEqual(env["lrShiny"].value.data, 15.0)


class Space3DPhysicsWeldLinkTests(unittest.TestCase):
    def test_gravity_toggle_scale_anchored_and_massless(self):
        interp, _, _ = run_code(
            """
            import space3d
            from space3d import Vec3, Mesh

            variable sc = space3d.Scene(120, 90, "Phys", "headless")
            variable anchoredBox = sc.add(Mesh.cube(), { position = Vec3(0, 10, 0), anchored = true })
            variable normalBox = sc.add(Mesh.cube(), { position = Vec3(0, 10, 0), anchored = false, gravityScale = 1.0 })
            variable heavyGravBox = sc.add(Mesh.cube(), { position = Vec3(0, 10, 0), anchored = false, gravityScale = 2.0 })
            variable zeroGravBox = sc.add(Mesh.cube(), { position = Vec3(0, 10, 0), anchored = false, gravityScale = 0.0 })
            variable masslessBox = sc.add(Mesh.cube(), { position = Vec3(0, 10, 0), anchored = false, mass = 50.0, massless = true })

            for i = 1, 20 do
                sc.step(0.02)
            end

            variable yAnchored = anchoredBox.position.y
            variable yNormal = normalBox.position.y
            variable yDouble = heavyGravBox.position.y
            variable yZero = zeroGravBox.position.y
            variable effMass = masslessBox.effectiveMass

            sc.gravityEnabled = false
            normalBox.velocity = Vec3(0, 0, 0)
            variable beforeOff = normalBox.position.y
            sc.step(0.05)
            variable afterOff = normalBox.position.y
            """
        )
        env = interp.env
        self.assertAlmostEqual(env["yAnchored"].value.data, 10.0, places=5)
        self.assertAlmostEqual(env["yZero"].value.data, 10.0, places=5)
        self.assertLess(env["yNormal"].value.data, 10.0)
        drop1 = 10.0 - env["yNormal"].value.data
        drop2 = 10.0 - env["yDouble"].value.data
        self.assertAlmostEqual(drop2 / drop1, 2.0, places=3)
        self.assertEqual(env["effMass"].value.data, 0.0)
        self.assertAlmostEqual(env["beforeOff"].value.data, env["afterOff"].value.data, places=5)

    def test_weld_part0_part1_and_mutual_peer_link(self):
        interp, _, _ = run_code(
            """
            import space3d
            from space3d import Vec3, Mesh

            variable sc = space3d.Scene(120, 90, "Attach", "headless")

            variable p0 = sc.add(Mesh.cube(), { position = Vec3(0, 0, 0), anchored = true })
            variable p1 = sc.add(Mesh.cube(), { position = Vec3(2, 0, 0), anchored = true })
            variable w = sc.weld(p0, p1)
            p0.position = Vec3(10, 5, 0)
            variable p1_after_p0 = p1.position

            variable a = sc.add(Mesh.cube(), { position = Vec3(0, 0, 0), anchored = true })
            variable b = sc.add(Mesh.cube(), { position = Vec3(0, 3, 0), anchored = true })
            variable lnk = sc.link(a, b)

            a.position = Vec3(5, 0, 0)
            variable b_after_a = b.position

            b.position = Vec3(-4, 10, 2)
            variable a_after_b = a.position
            """
        )
        env = interp.env
        self.assertAlmostEqual(env["p1_after_p0"].value.data.x, 12.0, places=4)
        self.assertAlmostEqual(env["p1_after_p0"].value.data.y, 5.0, places=4)
        self.assertAlmostEqual(env["b_after_a"].value.data.x, 5.0, places=4)
        self.assertAlmostEqual(env["b_after_a"].value.data.y, 3.0, places=4)
        self.assertAlmostEqual(env["a_after_b"].value.data.x, -4.0, places=4)
        self.assertAlmostEqual(env["a_after_b"].value.data.y, 7.0, places=4)
        self.assertAlmostEqual(env["a_after_b"].value.data.z, 2.0, places=4)


class Space3DModelsTexturesSkyboxSoundGlideTests(unittest.TestCase):
    def test_load_obj_stl_ply_fbx_gltf_with_bones_and_texture_and_skybox(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            tex_p = d / "brick.png"
            _write_test_png(tex_p, 220, 80, 40)

            (d / "tri.mtl").write_text("newmtl m\nKd 0.8 0.2 0.2\nmap_Kd brick.png\n", encoding="utf-8")
            obj_p = d / "tri.obj"
            obj_p.write_text("mtllib tri.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nvt 0 0\nvt 1 0\nvt 0 1\nf 1/1 2/2 3/3\n", encoding="utf-8")

            stl_p = d / "tri.stl"
            stl_p.write_text("solid s\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 1 0 0\nvertex 0 1 0\nendloop\nendfacet\nendsolid s\n", encoding="utf-8")

            ply_p = d / "tri.ply"
            ply_p.write_text("ply\nformat ascii 1.0\nelement vertex 3\nproperty float x\nproperty float y\nproperty float z\nelement face 1\nproperty list uchar int vertex_indices\nend_header\n0 0 0\n1 0 0\n0 1 0\n3 0 1 2\n", encoding="utf-8")

            fbx_p = d / "rig.fbx"
            fbx_p.write_text(
                'Model: 100, "Model::ArmBone", "LimbNode" {}\n'
                'Vertices: *9 { a: 0,0,0, 1,0,0, 0,1,0 }\n'
                'PolygonVertexIndex: *3 { a: 0,1,-3 }\n',
                encoding="utf-8",
            )

            pos_bytes = struct.pack("<9f", 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0)
            j_bytes = struct.pack("<12B", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
            w_bytes = struct.pack("<12f", 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0)
            t_bytes = struct.pack("<2f", 0.0, 1.0)
            tr_bytes = struct.pack("<6f", 0.0, 0.0, 0.0, 0.0, 5.0, 0.0)
            buf_all = pos_bytes + j_bytes + w_bytes + t_bytes + tr_bytes
            (d / "anim.bin").write_bytes(buf_all)
            o_j = len(pos_bytes)
            o_w = o_j + len(j_bytes)
            o_t = o_w + len(w_bytes)
            o_tr = o_t + len(t_bytes)
            gltf_obj = {
                "asset": {"version": "2.0"},
                "buffers": [{"uri": "anim.bin", "byteLength": len(buf_all)}],
                "bufferViews": [
                    {"buffer": 0, "byteOffset": 0, "byteLength": len(pos_bytes)},
                    {"buffer": 0, "byteOffset": o_j, "byteLength": len(j_bytes)},
                    {"buffer": 0, "byteOffset": o_w, "byteLength": len(w_bytes)},
                    {"buffer": 0, "byteOffset": o_t, "byteLength": len(t_bytes)},
                    {"buffer": 0, "byteOffset": o_tr, "byteLength": len(tr_bytes)},
                ],
                "accessors": [
                    {"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
                    {"bufferView": 1, "componentType": 5121, "count": 3, "type": "VEC4"},
                    {"bufferView": 2, "componentType": 5126, "count": 3, "type": "VEC4"},
                    {"bufferView": 3, "componentType": 5126, "count": 2, "type": "SCALAR"},
                    {"bufferView": 4, "componentType": 5126, "count": 2, "type": "VEC3"},
                ],
                "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "JOINTS_0": 1, "WEIGHTS_0": 2}}]}],
                "nodes": [{"name": "RootBone", "translation": [0.0, 0.0, 0.0]}],
                "skins": [{"joints": [0]}],
                "animations": [{
                    "name": "Lift",
                    "samplers": [{"input": 3, "output": 4}],
                    "channels": [{"sampler": 0, "target": {"node": 0, "path": "translation"}}],
                }],
            }
            gltf_p = d / "anim.gltf"
            gltf_p.write_text(json.dumps(gltf_obj), encoding="utf-8")

            wav_p = d / "ping.wav"
            _write_test_wav(wav_p)
            out_png = d / "frame.png"

            p_str = lambda x: str(x).replace("\\", "/")
            script = (
                "import space3d\n"
                "import glide\n"
                "from space3d import Vec3, Vec2, Mesh, Texture\n"
                f'variable mObj = Mesh.load("{p_str(obj_p)}")\n'
                f'variable mStl = Mesh.load("{p_str(stl_p)}")\n'
                f'variable mPly = Mesh.load("{p_str(ply_p)}")\n'
                f'variable mFbx = Mesh.load("{p_str(fbx_p)}")\n'
                f'variable mGltf = Mesh.load("{p_str(gltf_p)}")\n'
                "variable objHasTex = mObj.hasTexture\n"
                "variable fbxHasSkel = mFbx.hasSkeleton\n"
                "variable gltfHasSkel = mGltf.hasSkeleton\n"
                'variable sc = space3d.Scene(64, 48, "Full", "headless")\n'
                f'sc.setSkybox("{p_str(tex_p)}")\n'
                f'variable cube = sc.add(Mesh.cube(1.5), {{ position = Vec3(0, 0, 4), texture = Texture.load("{p_str(tex_p)}") }})\n'
                "variable rig = sc.add(mGltf, { position = Vec3(0, 0, 5) })\n"
                'rig.playAnimation("Lift")\n'
                "sc.step(0.5)\n"
                'variable bonePosY = rig.getBone("RootBone").position.y\n'
                f'sc.saveFrame("{p_str(out_png)}", 32, 24)\n'
                "variable ansi = sc.renderText(20, 12)\n"
                f'variable sGlobal = sc.createSound("{p_str(wav_p)}", {{ volume = 0.8 }})\n'
                f'variable sRight2D = sc.createSound("{p_str(wav_p)}", Vec2(1.0, 0.0))\n'
                "sc.camera.position = Vec3(0, 0, 0)\n"
                "sc.camera.rotation = Vec3(0, 0, 0)\n"
                f'variable sLeft3D = sc.createSound("{p_str(wav_p)}", Vec3(-5.0, 0.0, 0.0))\n'
                "variable gLeft = sGlobal.leftGain\n"
                "variable gRight = sGlobal.rightGain\n"
                "variable r2dLeft = sRight2D.leftGain\n"
                "variable r2dRight = sRight2D.rightGain\n"
                "variable l3dPan = sLeft3D.pan\n"
                "variable anim = glide.create(cube, { duration = 0.06, direction = glide.Direction.OutIn }, { position = Vec3(3, 4, 5) })\n"
                "anim.play()\n"
                "anim.wait()\n"
                "variable finalX = cube.position.x\n"
            )
            interp, _, _ = run_code(script)
            env = interp.env
            self.assertTrue(env["objHasTex"].value.data)
            self.assertTrue(env["fbxHasSkel"].value.data)
            self.assertTrue(env["gltfHasSkel"].value.data)
            self.assertAlmostEqual(env["bonePosY"].value.data, 0.25, places=2)
            self.assertTrue(out_png.is_file() and out_png.stat().st_size > 50)
            self.assertIn("▀", env["ansi"].value.data)
            self.assertAlmostEqual(env["gLeft"].value.data, 0.8, places=4)
            self.assertAlmostEqual(env["gRight"].value.data, 0.8, places=4)
            self.assertLess(env["r2dLeft"].value.data, 0.01)
            self.assertGreater(env["r2dRight"].value.data, 0.95)
            self.assertAlmostEqual(env["l3dPan"].value.data, -1.0, places=4)
            self.assertAlmostEqual(env["finalX"].value.data, 3.0, places=2)


    def test_default_olitin_window_icon_and_custom_ico(self):
        from olitin.libs.space3d.renderer import _default_olitin_icon_paths

        ico_def, png_def = _default_olitin_icon_paths()
        self.assertIsNotNone(ico_def)
        self.assertIsNotNone(png_def)
        self.assertTrue(ico_def.is_file())
        self.assertTrue(png_def.is_file())

        ico_str = str(ico_def).replace("\\", "/")
        interp, _, _ = run_code(
            f"""
            import space3d
            from space3d import Texture

            variable sc = space3d.Scene(120, 90, "IconTest", "headless")
            variable defIcon = sc.icon

            sc.setIcon("{ico_str}")
            variable customIcon = sc.icon

            sc.icon = Texture.solid(color.cyan)
            variable texKind = type(sc.icon)

            sc.icon = null
            variable resetIcon = sc.icon
            """
        )
        env = interp.env
        self.assertEqual(env["defIcon"].value.data, "default")
        self.assertTrue(env["customIcon"].value.data.endswith("olitin.ico"))
        self.assertEqual(env["texKind"].value.data, "Texture")
        self.assertEqual(env["resetIcon"].value.data, "default")


if __name__ == "__main__":
    unittest.main()
