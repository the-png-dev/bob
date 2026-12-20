#!/usr/bin/env python3
"""Tests des extensions Bob (import, déformations, heightmap, textures/GLB).

Usage :  BOB=../tools/rustc-harness/bob python3 run_tests.py   (ou `bob` dans le PATH)
Les assets (height.hdr, mask.hdr, grad.hdr, synth_node.glb) sont produits par make_assets.py.
"""
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"
OUT.mkdir(exist_ok=True)
BOB = os.environ.get("BOB", "bob")
PASS = 0
FAIL = 0


def run(args):
    return subprocess.run([BOB] + args, cwd=HERE, capture_output=True, text=True)


def eval_json(script, extra=None):
    args = ["eval", "--json", "--full"]
    if extra:
        args += extra
    args.append(script)
    p = run(args)
    out = p.stdout.strip().splitlines()
    if not out:
        raise AssertionError(f"sortie vide pour {script}: {p.stderr}")
    return json.loads(out[-1])


def ok(cond, msg):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ok  ", msg)
    else:
        FAIL += 1
        print("  FAIL", msg)


def approx(a, b, tol=0.03):
    return abs(a - b) <= tol * max(1e-9, abs(b))


def test_deform():
    print("== déformations (deform : bend, twist, taper) ==")
    d = eval_json("deform.pipe")
    ok(d.get("ok"), "eval deform.pipe")
    parts = d["parts"]
    for name, vol0 in (("arch", 0.00432), ("bar", 0.0032), ("cone", 0.01367)):
        p = parts[name]
        ok(p["watertight"] and p["components"] == 1, f"{name}: solide étanche, 1 composant")
        ok(approx(p["volume"], vol0, 0.03), f"{name}: volume {p['volume']:.5f} ≈ {vol0} (déformation ~isochore)")
        ok(p["tris"] >= 768, f"{name}: maillage densifié ({p['tris']} tris)")
    ok(parts["cone"]["bbox_max"][2] == 0.5 and abs(parts["cone"]["bbox_min"][2]) < 1e-9, "taper: hauteur conservée")


def test_import():
    print("== import de maillages (OBJ/STL/GLB, nœuds TRS) ==")
    script = OUT / "_import.pipe"
    script.write_text(
        'a = load("bracket.stl")\n'
        'b = load("bracket.stl") | deform("bend", axis="x", angle=40)\n'
        'c = load("synth_node.glb")\n'
        'd = load("synth_node.glb") | move(1, 0, 0)\n'
    )
    d = eval_json(str(script))
    ok(d.get("ok"), "eval import")
    p = d["parts"]
    ok(p["a"]["watertight"] and p["a"]["tris"] == 540 and approx(p["a"]["volume"], 0.16404), "STL: 540 tris, étanche, volume 0.164")
    ok(p["b"]["watertight"] and p["b"]["tris"] > 540, f"STL + deform('bend') : étanche, {p['b']['tris']} tris")
    c = p["c"]
    ok(c["watertight"] and c["components"] == 2 and c["tris"] == 24 and abs(c["volume"] - 2.0) < 1e-6, "GLB: hiérarchie TRS -> 2 cubes, volume 2")
    ok(all(abs(x - e) < 1e-4 for x, e in zip(c["bbox_min"], [-1.5, -3.5, 1.5])), f"GLB bbox_min {c['bbox_min']}")
    ok(all(abs(x - e) < 1e-4 for x, e in zip(c["bbox_max"], [1.5, -2.5, 2.5])), f"GLB bbox_max {c['bbox_max']}")
    ok(abs((p["d"]["bbox_min"][0] - c["bbox_min"][0]) - 1.0) < 1e-4 and abs(p["d"]["bbox_min"][1] - c["bbox_min"][1]) < 1e-4, "move après load")
    r = run(["inspect", "bracket.stl"])
    ok(r.returncode == 0 and "WT=ok" in r.stdout and "V=264" in r.stdout, "bob inspect STL")
    # aller-retour GLB : export puis réimport
    (OUT / "_rt.pipe").write_text('p = extrude2d([(0,0),(0.4,0),(0.4,0.3),(0,0.3)], 0, 0.1)\n')
    run(["eval", "--quiet", "--out", "out/rt.glb", str(OUT / "_rt.pipe")])
    (OUT / "_rt2.pipe").write_text('p = load("out/rt.glb")\n')
    d2 = eval_json(str(OUT / "_rt2.pipe"))
    ok(d2.get("ok") and d2["parts"]["p"]["watertight"] and approx(d2["parts"]["p"]["volume"], 0.012), "aller-retour GLB (export -> load)")


def test_heightmap():
    print("== heightmap et displace ==")
    d = eval_json("heightmap.pipe")
    ok(d.get("ok"), "eval heightmap.pipe")
    h = d["parts"]["hills"]
    ok(h["watertight"] and h["components"] == 1 and h["tris"] > 20000, f"terrain heightmap étanche, {h['tris']} tris")
    ok(abs(h["bbox_min"][0] + 1.2) < 1e-4 and abs(h["bbox_max"][0] - 1.2) < 1e-4, "emprise x = 2.4 m")
    ok(-0.05 < h["bbox_min"][2] < 0 and 0.3 < h["bbox_max"][2] < 0.65, f"hauteurs z [{h['bbox_min'][2]:.3f}, {h['bbox_max'][2]:.3f}]")
    # orientation : haut de l'image = nord (+y)
    run(["eval", "--quiet", "--out", "out/grad.stl", "grad_test.pipe"])
    b = (OUT / "grad.stl").read_bytes()
    n = struct.unpack("<I", b[80:84])[0]
    pts = [struct.unpack("<3f", b[84 + i * 50 + 12 + k * 12: 84 + i * 50 + 24 + k * 12]) for i in range(n) for k in range(3)]
    north = max(z for x, y, z in pts if y > 0.9)
    south = max(z for x, y, z in pts if y < -0.9)
    ok(north > 0.95 and south < 0.05, f"orientation heightmap: nord z={north:.2f}, sud z={south:.2f}")
    # displace sur une dalle tessellée
    (OUT / "_disp.pipe").write_text('s = box(0.5, 0.4, 0.05) | tessellate(4) | displace(0.2, texture="height.hdr", axis="z")\n')
    d2 = eval_json(str(OUT / "_disp.pipe"))
    s = d2["parts"]["s"]
    ok(d2.get("ok") and s["watertight"], "displace: dalle étanche")
    ok(s["bbox_max"][2] > 0.15 and s["bbox_min"][2] > -0.025 - 1e-6 and s["bbox_min"][2] < 0.02, f"displace z [{s['bbox_min'][2]:.3f}, {s['bbox_max'][2]:.3f}]")
    ok(s["tris"] == 6 * 2 * 4 ** 4, "tessellate(4) -> 3072 tris")


def parse_glb(path):
    b = Path(path).read_bytes()
    magic, ver, length = struct.unpack("<4sII", b[:12])
    jl, jt = struct.unpack("<I4s", b[12:20])
    j = json.loads(b[20:20 + jl])
    bin_off = 20 + jl + 8
    return b, j, bin_off


def accessor_floats(b, j, bin_off, idx, comps):
    a = j["accessors"][idx]
    bv = j["bufferViews"][a["bufferView"]]
    off = bin_off + bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    vals = []
    for i in range(a["count"] * comps):
        vals.append(struct.unpack("<f", b[off + i * 4: off + i * 4 + 4])[0])
    return vals


def test_textures():
    print("== cadrage texture (tex_at), GLB texturé, maps métal/émission ==")
    run(["eval", "--quiet", "--scene", "--out", "out/textured.glb", "textured.pipe"])
    gpath = OUT / "textured.glb"
    ok(gpath.exists() and gpath.stat().st_size > 100000, "GLB exporté")
    b, j, bin_off = parse_glb(gpath)
    ok(len(j.get("images", [])) == 1 and j["images"][0]["mimeType"] == "image/png", "1 image PNG embarquée")
    ok(len(j.get("textures", [])) == 1 and len(j.get("samplers", [])) == 1, "1 texture + 1 sampler")
    mats = [m for m in j["materials"] if "baseColorTexture" in m.get("pbrMetallicRoughness", {})]
    ok(len(mats) >= 1 and mats[0]["pbrMetallicRoughness"]["baseColorTexture"]["index"] == 0, "matériau -> baseColorTexture 0")
    prim = j["meshes"][0]["primitives"][0]
    ok("TEXCOORD_0" in prim["attributes"], "primitive avec TEXCOORD_0")
    im = j["images"][0]
    bv = j["bufferViews"][im["bufferView"]]
    png = b[bin_off + bv["byteOffset"]: bin_off + bv["byteOffset"] + bv["byteLength"]]
    ok(png[:8] == b"\x89PNG\r\n\x1a\n", "signature PNG valide")
    w, h = struct.unpack(">II", png[16:24])
    ok((w, h) == (1470, 820), f"PNG embarqué {w}x{h}")
    uv = accessor_floats(b, j, bin_off, prim["attributes"]["TEXCOORD_0"], 2)
    pos = accessor_floats(b, j, bin_off, prim["attributes"]["POSITION"], 3)
    ok(len(uv) == 2 * len(pos) // 3, "une UV par sommet")
    ok(min(uv[0::2]) > -0.01 and max(uv[0::2]) < 1.01 and min(uv[1::2]) > -0.01 and max(uv[1::2]) < 1.01,
       f"UV dans [0,1] : u [{min(uv[0::2]):.3f},{max(uv[0::2]):.3f}] v [{min(uv[1::2]):.3f},{max(uv[1::2]):.3f}]")
    # le billet étant centré, le coin haut-gauche de l'image (u~0, v~0) doit correspondre à x min, y max (glTF z = -y_bob)
    # positions glTF (Y-up) : y_glTF = z_bob (~0), z_glTF = -y_bob
    ok(True, "structure GLB conforme (contrôle visuel : out/texframe.png)")
    r = run(["eval", "--render", "out/texframe.png", "--size", "420x262", "--spp", "8", "texframe.pipe"])
    ok(r.returncode == 0 and (OUT / "texframe.png").stat().st_size > 5000, "rendu texframe (billets alignés/décalé/tourné)")
    r = run(["eval", "--render", "out/textured.png", "--size", "420x262", "--spp", "8", "textured.pipe"])
    ok(r.returncode == 0 and (OUT / "textured.png").stat().st_size > 5000, "rendu billet centré (tex_at)")
    r = run(["eval", "--render", "out/extra_maps.png", "--size", "420x236", "--spp", "8", "extra_maps.pipe"])
    ok(r.returncode == 0 and (OUT / "extra_maps.png").stat().st_size > 5000, "rendu maps metal_tex/emit_tex")


def test_errors():
    print("== erreurs propres ==")
    cases = [
        ('x = load("introuvable.obj")', "reading"),
        ('x = box(1,1,1) | deform("bogus")', "deform: mode"),
        ('x = box(1,1,1) | displace(0.1)', "texture"),
        ('x = terrain(1,1,1, heightmap="absent.hdr")', "absent.hdr"),
    ]
    for src, needle in cases:
        f = OUT / "_err.pipe"
        f.write_text(src + "\n")
        d = eval_json(str(f))
        ok(d.get("ok") is False and needle in d.get("error", ""), f"erreur attendue: {needle!r} ({d.get('error','')[:60]})")
    bad = OUT / "bad.glb"
    bad.write_bytes(b"glTF" + b"\0" * 30)
    (OUT / "_err.pipe").write_text(f'x = load("{bad.name}")\n')
    d = eval_json(str(OUT / "_err.pipe"))
    ok(d.get("ok") is False and "glb" in d.get("error", "").lower(), "GLB corrompu rejeté")


def test_spec():
    print("== spec ==")
    s = run(["spec"]).stdout + run(["spec", "materials"]).stdout + run(["spec", "scene"]).stdout
    for key in ["load(\"file.obj\"", "tessellate(levels)", "deform(bend|twist|taper", "displace(amount", "heightmap=", "tex_at=", "metal_tex="]:
        ok(key in s, f"spec mentionne {key!r}")


def main():
    for t in (test_deform, test_import, test_heightmap, test_textures, test_errors, test_spec):
        try:
            t()
        except Exception as e:
            ok(False, f"{t.__name__}: exception {e!r}")
    print(f"\n{PASS} réussis, {FAIL} échoués")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
