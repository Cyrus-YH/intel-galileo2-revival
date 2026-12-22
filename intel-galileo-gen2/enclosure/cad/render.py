"""Render V6.1 assembly and fit samples to a separate local build folder."""

import argparse
from pathlib import Path
import numpy as np
from PIL import Image

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument(
    "--rebuilt",
    action="store_true",
    help="Read the local build instead of the shipped meshes.",
)
root = Path(__file__).resolve().parents[1]
source = root / ("build" if parser.parse_args().rebuilt else "print")
out = root / "build" / "images"
out.mkdir(exist_ok=True, parents=True)


def unit(x):
    return x / np.linalg.norm(x)


def draw(explode, mode="assembly"):
    Z = unit(np.array([0.75, 1, 1.25] if mode == "joint" else [-0.75, 1, 1.35]))
    X = unit(np.cross([0, 0, 1], Z))
    M = np.array([X, np.cross(X, Z), Z]).T
    im = np.full((1800, 2400, 3), [237, 242, 245], dtype=np.uint8)
    depth = np.full(im.shape[:2], -1e6)
    for name, col in [("Base", [42, 97, 124]), ("Cover", [163, 206, 218])]:
        if mode == "inside" and name == "Base":
            continue
        if mode == "base" and name == "Cover":
            continue
        if mode == "joint":
            name = "Sample" + name
        t = np.fromfile(source / (name + ".stl"), dtype="3f4,(3,3)f4,u2", offset=84)[
            "f1"
        ].astype(float)
        if name == "Cover" and mode != "inside":
            t = t * [1, -1, -1] + [0, 78.8, 35.9 + explode]
        if name == "SampleCover":
            t = t[:, :, [1, 0, 2]] * [1, -1, 1] + [0, 18.4, 0]
        n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        n = n / np.linalg.norm(n, axis=1)[:, None]
        shade = (
            0.44
            + 0.46 * np.maximum(0, n @ unit(np.array([-0.85, 0.3, 1])))
            + 0.17 * n[:, 2]
        )
        p = (t - [65.3, 39.4, 17.95 + explode / 2]) @ M * (
            [13.3, 10.8][bool(explode)]
        ) + [1200, 900, 0]
        if mode == "joint":
            isbase = name == "SampleBase"
            p = (t - [9.2, 9.2, 9 if isbase else 15]) @ M * 39 + [
                610 if isbase else 1790,
                900,
                0,
            ]
        if mode == "inside":
            p = (t - [65.3, 39.4, 10]) @ M * 13.7 + [1200, 900, 0]
        if mode == "base":
            p = (t - [65.3, 39.4, 9]) @ M * 13.7 + [1200, 900, 0]
        for (a, b, c), light in zip(p[n @ Z > 0], shade[n @ Z > 0]):
            x, y = np.ceil(np.minimum(np.minimum(a, b), c)[:2]).astype(int)
            u, v = np.floor(np.maximum(np.maximum(a, b), c)[:2]).astype(int) + 1
            if u <= x or v <= y:
                continue
            Y, X0 = np.ogrid[y:v, x:u]
            P, Q = b - a, c - a
            d = P[0] * Q[1] - P[1] * Q[0]
            s = ((X0 - a[0]) * Q[1] - (Y - a[1]) * Q[0]) / d
            r = ((Y - a[1]) * P[0] - (X0 - a[0]) * P[1]) / d
            z = a[2] + s * P[2] + r * Q[2]
            mask = (s >= 0) & (r >= 0) & (s + r <= 1) & (z > depth[y:v, x:u])
            depth[y:v, x:u][mask] = z[mask]
            im[y:v, x:u][mask] = np.array(col) * light
    for i in (0, 1):
        mask = (depth - np.roll(depth, 1, i) > 6) & (depth > -1e5)
        im[mask] = im[mask] * 0.65
    file = (
        mode + ".png"
        if mode != "assembly"
        else "Exploded.png"
        if explode
        else "Preview.png"
    )
    Image.fromarray(im).resize((1000, 750), Image.Resampling.LANCZOS).save(out / file)


draw(0, "inside")
draw(0, "joint")
draw(0, "base")
draw(0)
draw(46)
