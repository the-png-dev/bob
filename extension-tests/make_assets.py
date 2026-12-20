#!/usr/bin/env python3
"""Génère les assets de test : height.hdr, mask.hdr et synth_node.glb (hiérarchie TRS)."""
import json
import math
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
TOTEX = HERE.parent / "tools/totex.py"


def to_hdr(name, arr, linear=True):
    png = HERE / (name + ".png")
    Image.fromarray(arr, "L").convert("RGB").save(png)
    cmd = [sys.executable, str(TOTEX), str(png), str(HERE / (name + ".hdr")), "--max", str(arr.shape[1])]
    if linear:
        cmd.append("--linear")
    subprocess.run(cmd, check=True)
    png.unlink()


def make_height():
    w = h = 256
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = x / (w - 1), y / (h - 1)
    # haut de l'image = nord (v petit) ; crêtes, vallées et un bassin central
    f = 0.5 + 0.24 * np.sin((1 - v) * 7.0 + 0.4) * np.cos((u - 0.5) * 4.2)
    f += 0.16 * np.sin((u + (1 - v)) * 12.0 + 0.8) + 0.09 * np.cos(v * 19.0 - u * 5.0)
    r = np.sqrt((u - 0.52) ** 2 + (v - 0.55) ** 2)
    f -= 0.30 * np.exp(-(r / 0.13) ** 2)
    f = (f - f.min()) / (f.max() - f.min())
    to_hdr("height", (np.clip(f, 0, 1) * 255).astype(np.uint8))


def make_mask():
    w = h = 256
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = x / (w - 1), y / (h - 1)
    r = np.sqrt((u - 0.5) ** 2 + (v - 0.5) ** 2)
    m = np.clip(1.0 - r * 2.2, 0, 1) ** 1.5
    to_hdr("mask", (m * 255).astype(np.uint8))


def make_synth_glb():
    # Deux cubes glTF (Y-up), nœuds avec translation, rotation quat Z 90°, échelle 2.
    verts = [(-0.5, -0.5, -0.5), (0.5, -0.5, -0.5), (0.5, 0.5, -0.5), (-0.5, 0.5, -0.5),
             (-0.5, -0.5, 0.5), (0.5, -0.5, 0.5), (0.5, 0.5, 0.5), (-0.5, 0.5, 0.5)]
    verts = [(x * 0.5, y * 0.5, z * 0.5) for x, y, z in verts]  # cube enfant : ±0.25
    tris = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7), (0, 1, 5), (0, 5, 4),
            (2, 3, 7), (2, 7, 6), (1, 2, 6), (1, 6, 5), (3, 0, 4), (3, 4, 7)]
    bin_parts = []
    views = []
    accessors = []

    def add_view(data, target=None):
        off = sum(len(b) for b in bin_parts)
        while off % 4:
            bin_parts.append(b"\0")
            off += 1
        views.append({"buffer": 0, "byteOffset": off, "byteLength": len(data), **({"target": target} if target else {})})
        bin_parts.append(data)
        return len(views) - 1

    pos_data = b"".join(struct.pack("<3f", *v) for v in verts)
    idx_data = b"".join(struct.pack("<3H", *t) for t in tris)
    vp = add_view(pos_data, 34962)
    vi = add_view(idx_data, 34963)
    accessors.append({"bufferView": vp, "componentType": 5126, "count": len(verts), "type": "VEC3",
                      "min": [min(v[i] for v in verts) for i in range(3)], "max": [max(v[i] for v in verts) for i in range(3)]})
    accessors.append({"bufferView": vi, "componentType": 5123, "count": len(tris) * 3, "type": "SCALAR"})
    q = [0.0, 0.0, math.sin(math.pi / 4), math.cos(math.pi / 4)]
    root = {"name": "root", "mesh": 0, "translation": [1.0, 2.0, 3.0], "rotation": q, "scale": [2.0, 2.0, 2.0],
            "children": [1]}
    child = {"name": "child", "mesh": 0, "translation": [0.0, 1.0, 0.0]}
    doc = {
        "asset": {"version": "2.0", "generator": "bob-test"},
        "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [root, child],
        "meshes": [{"name": "box", "primitives": [{"attributes": {"POSITION": 0}, "indices": 1, "mode": 4}]}],
        "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": sum(len(b) for b in bin_parts)}],
    }
    while sum(len(b) for b in bin_parts) % 4:
        bin_parts.append(b"\0")
    doc["buffers"][0]["byteLength"] = sum(len(b) for b in bin_parts)
    js = json.dumps(doc, separators=(",", ":")).encode()
    while len(js) % 4:
        js += b" "
    bin_data = b"".join(bin_parts)
    out = struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(bin_data))
    out += struct.pack("<II", len(js), 0x4E4F534A) + js
    out += struct.pack("<II", len(bin_data), 0x004E4942) + bin_data
    (HERE / "synth_node.glb").write_bytes(out)
    print("écrit synth_node.glb", len(out), "octets")


def make_grad():
    # Bande verticale : haut de l'image = 1 (nord), bas = 0 (sud), pour tester l'orientation.
    h = np.tile(np.linspace(1.0, 0.0, 64)[:, None], (1, 64))
    to_hdr("grad", (h * 255).astype(np.uint8))


if __name__ == "__main__":
    make_height()
    make_mask()
    make_grad()
    make_synth_glb()
    print("assets générés dans", HERE)
