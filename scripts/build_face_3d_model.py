"""Local metric head study. Camera looks down -Z, +Y is up. Internal units are mm.

uv run --no-project --python 3.12 --with mediapipe --with opencv-python-headless \
 --with numpy --with scipy --with trimesh --with pillow --with matplotlib --with numba \
 scripts/build_face_3d_model.py --input portraits --output private_head \
 --references 6,1,8 --texture 6 --ipd 64 --profile profile.json

Indices are one-based in sorted filename order. Omit --profile to leave records alone.
All portrait processing is local. Only two public MediaPipe assets are downloaded.
The posterior head and styling volumes are procedural, not scans.
"""

import argparse
import ast
import base64
import hashlib
import itertools
import json
import math
import os
import urllib.request
from pathlib import Path

import cv2
import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont, ImageOps
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation

ASSETS = {
    "face_landmarker.task": (
        "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
        "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff",
    ),
    "canonical_face_model.obj": (
        "https://raw.githubusercontent.com/google-ai-edge/mediapipe/master/mediapipe/modules/face_geometry/data/canonical_face_model.obj",
        "8bac80443397e113f41a8b565ea72c59390bc031d9defab289dba7bc0c54e618",
    ),
}
OVAL = [
    10,
    338,
    297,
    332,
    284,
    251,
    389,
    356,
    454,
    323,
    361,
    288,
    397,
    365,
    379,
    378,
    400,
    377,
    152,
    148,
    176,
    149,
    150,
    136,
    172,
    58,
    132,
    93,
    234,
    127,
    162,
    21,
    54,
    103,
    67,
    109,
]
EYES = [
    [33, 246, 161, 160, 159, 158, 157, 173, 133, 155, 154, 153, 145, 144, 163, 7],
    [263, 466, 388, 387, 386, 385, 384, 398, 362, 382, 381, 380, 374, 373, 390, 249],
]
INNER = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308, 324, 318, 402, 317, 14, 87, 178, 88, 95]


def unit(v):
    return v / np.maximum(1e-10, np.linalg.norm(v, axis=-1, keepdims=True))


def clip(x):
    return np.clip(x, 0, 1)


def smooth(x):
    x = clip(x)
    return x * x * (3 - 2 * x)


def dump(path, data):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False, default=lambda x: x.tolist())
        + "\n",
        encoding="utf8",
    )
    temp.replace(path)


def get_assets(cache):
    cache.mkdir(exist_ok=True, parents=True)
    for name, (url, sha) in ASSETS.items():
        f = cache / name
        blob = f.read_bytes() if f.exists() else urllib.request.urlopen(url, timeout=90).read()
        if hashlib.sha256(blob).hexdigest() != sha:
            raise ValueError("Unexpected asset digest for " + name)
        if not f.exists():
            f.write_bytes(blob)
    lines = (cache / "canonical_face_model.obj").read_text().splitlines()
    return (
        np.array([x.split()[1:] for x in lines if x.startswith("v ")], float) * 10,
        np.array([[int(t.split("/")[0]) - 1 for t in x.split()[1:]] for x in lines if x.startswith("f ")]),
    )


def photo(path):
    with Image.open(path) as im:
        return np.array(ImageOps.exif_transpose(im).convert("RGB"))


def extract(files, cache):
    import mediapipe as mp

    vision = mp.tasks.vision
    opts = vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_buffer=(cache / "face_landmarker.task").read_bytes()),
        output_face_blendshapes=True,
        output_facial_transformation_matrixes=True,
        num_faces=3,
        min_face_detection_confidence=0.4,
        min_face_presence_confidence=0.48,
    )
    all_obs = []
    with vision.FaceLandmarker.create_from_options(opts) as detector:
        for path in files:
            rgb = photo(path)
            h, w = rgb.shape[:2]

            def detect(x, y, ww, hh, rgb=rgb, w=w, h=h):
                crop = rgb[y : y + hh, x : x + ww].copy()
                res = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=crop))
                candidates = []
                for i, pts in enumerate(res.face_landmarks):
                    p = np.array([[v.x * ww + x, v.y * hh + y, v.z * ww] for v in pts])
                    if (
                        len(p) != 478
                        or np.any(p[:468, :2].min(0) < 0)
                        or np.any(p[:468, :2].max(0) >= [w, h])
                    ):
                        continue
                    bs = {v.category_name: float(v.score) for v in res.face_blendshapes[i]}
                    mat = res.facial_transformation_matrixes[i].astype(float)
                    candidates.append((p, bs, mat))
                return candidates

            hits = detect(0, 0, w, h)
            if not hits:
                for f in (0.55, 0.34):
                    size = int(f * min(w, h))
                    for y in range(0, h - size + 1, int(size * 0.55)):
                        for x in np.linspace(0, w - size, math.ceil(w / (size * 0.55))).astype(int):
                            hits += detect(x, y, size, size)
                    if hits:
                        break
            if not hits:
                raise ValueError(f"No face detected in {path.name}")

            def span(a):
                return np.linalg.norm(a[0][454] - a[0][234])

            initial = max(hits, key=span)
            center = initial[0][[10, 152], :2].mean(0)
            size = int(min(h, w, span(initial) * 2.05))
            x, y = np.clip((center - size / 2).astype(int), 0, [w - size, h - size])
            refit = detect(x, y, size, size)
            p, bs, mat = max(refit, key=span) if refit else initial
            if np.linalg.norm(p[1, :2] - initial[0][1, :2]) > 0.2 * span(initial):
                p, bs, mat = initial
            jitter = np.linalg.norm((initial[0] - p)[:, :2], axis=1) / span(initial)
            print(
                path.name,
                "face px",
                round(span((p,))),
                "blendshapes",
                len(bs),
                "jaw",
                round(bs["jawOpen"], 3),
                flush=True,
            )
            all_obs.append({"file": path.name, "p": p, "blendshapes": bs, "matrix": mat, "jitter": jitter})
    return all_obs


def fit(x, y, w):
    """Weighted similarity registering row vectors, excluding reflections."""
    w = w / w.sum()
    a, b = w @ x, w @ y
    u, s, v = np.linalg.svd(((x - a) * w[:, None]).T @ (y - b))
    d = np.array([1.0, 1.0, np.sign(np.linalg.det(u @ v))])
    rot = (u * d) @ v
    scale = (s @ d) / (w @ np.square(x - a).sum(1))
    return (x - a) @ rot * scale + b


def metric(x, ipd):
    return (x - x[[468, 473]].mean(0)) * (ipd / np.linalg.norm(x[468] - x[473]))


def fusion(obs, canonical, refs, ipd):
    raw = np.array([o["p"] for o in obs]) * [1, -1, -1]
    raw = np.array([metric(x, ipd) for x in raw])
    jit = np.array([o["jitter"] for o in obs])
    reliable = 1 / (1 + (jit / 0.018) ** 3)
    # Stable periorbital / nasal anchors control global alignment.
    anchors = np.full(478, 0.35)
    anchors[468:] = 0
    anchors[[33, 133, 263, 362, 168, 6, 197, 4, 1, 98, 327, 205, 425, 50, 280, 116, 345]] = 3
    anchors[OVAL] = 0.65
    anchors[INNER] = 0.05
    base = np.ones(len(obs))
    for i, o in enumerate(obs):
        b = o["blendshapes"]
        ang = Rotation.from_matrix(np.array(o["matrix"])[:3, :3]).as_euler("xyz", degrees=True)
        o["pose_xyz_deg"] = dict(zip(("pitch", "yaw", "roll"), ang.round(2)))
        quality = np.median(reliable[i]) * np.exp(-np.sum((ang / [30, 32, 60]) ** 2))
        o["stability"] = round(float(quality), 4)
        base[i] = quality * (4 if i in refs else 1) * (1.5 if refs and i == refs[0] else 1)
        if b["jawOpen"] > 0.17 or max(b["eyeBlinkLeft"], b["eyeBlinkRight"]) > 0.6 or quality < 0.18:
            base[i] = 0
        reliable[i, INNER] *= np.exp(-10 * b["jawOpen"])
    if not np.any(base):
        raise ValueError("Need at least one unobstructed neutral view")
    goal = np.vstack((canonical, np.zeros((10, 3))))
    for _ in range(6):
        fitted = np.array([metric(fit(x, goal, anchors * w), ipd) for x, w in zip(raw, reliable)])
        err = np.linalg.norm(fitted - np.median(fitted[base > 0], axis=0), axis=2)
        weights = base[:, None] * reliable / (1 + (err / 4) ** 2)
        weights[err > 12] = 0
        if (weights.sum(0) == 0).any():
            raise ValueError("Inconsistent views. Check subject and crops")
        weights /= weights.sum(0)
        goal = metric(np.sum(fitted * weights[:, :, None], axis=0), ipd)
    # Make interpupillary axis horizontal. Preserve natural facial asymmetry.
    x = unit(goal[473] - goal[468])
    z = unit(np.cross(x, [0, 1, 0]))
    basis = np.stack((x, np.cross(z, x), z), axis=1)
    for i, o in enumerate(obs):
        o["fusion_weight"] = round(float(weights[i].mean()), 5)
        o["rms_mm"] = round(float(np.sqrt(np.mean(np.sum((fitted[i] - goal) ** 2, axis=1)))), 2)
        o["excluded_points"] = int((weights[i] == 0).sum())
        o["confidence_proxy"] = round(float(o["stability"] * np.exp(-np.median(err[i]) / 10)), 3)
    return goal @ basis, fitted @ basis


def iris_topology(p, faces):
    # Insert the ten iris landmarks into the canonical 468-point disk.
    f = faces.copy()
    surface = p.copy()
    # Correct slight upper/lower lip reversals on a closed neutral mouth.
    for top, bottom in zip(INNER[1:10], INNER[:10:-1]):
        margin = max(0, 0.28 - surface[top, 1] + surface[bottom, 1]) / 2
        surface[top, 1] += margin
        surface[bottom, 1] -= margin
    for k in range(468, 478):
        a, b, c = surface[f].transpose(1, 0, 2)
        tri = np.stack((b - a, c - a), axis=-1)[:, :2]
        uv = np.linalg.pinv(tri) @ (p[k, :2] - a[:, :2])[..., None]
        w = np.c_[1 - uv.sum((1, 2)), uv[:, :, 0]]
        idx = np.argmax(w.min(1))
        if w[idx].min() < -1e-5:
            raise ValueError("Iris projected outside canonical face")
        i, j, l = f[idx]
        surface[k, 2] = w[idx] @ surface[f[idx], 2]
        f[idx] = [i, j, k]
        f = np.vstack([f, [j, l, k], [l, i, k]])
    return surface, f


def bridge(f, a, b):
    for i, j, k, l in zip(a, np.roll(a, -1), b, np.roll(b, -1)):
        f.extend([[i, j, k], [j, l, k]])


def rect(grid, t0, t1, j0, j1):
    return np.r_[
        grid[t0, j0:j1], grid[t0:t1, j1], grid[t1, j0 + 1 : j1 + 1][::-1], grid[t0 + 1 : t1 + 1, j0][::-1]
    ]


def head_surface(p, f):
    """Loft a cranium from the measured oval. Replace 3 grid windows by
    continuous ear and neck patches sharing the same boundary indices."""
    size = (p[454, 0] - p[234, 0]) / 160
    verts = p.tolist()
    faces = f.tolist()

    def add(a):
        start = len(verts)
        verts.extend(a.tolist())
        return np.arange(start, len(verts))

    j = np.arange(36)
    r = np.minimum(j, 36 - j)
    side = np.where(j <= 18, 1, -1)
    oval = p[OVAL] / size
    c = np.cos(np.pi * r / 18)
    s = np.sin(np.pi * r / 18) * side
    # The face edge recedes at each temple. Transition to more regular
    # coronal sections across the vault and underside of the jaw.
    knots = [oval]
    for width, top, axis, base, zt, zs, zb in [
        (81, 83, -17, -118, -13, -79, -39),
        (82, 103, -13, -106, -45, -96, -78),
        (80, 111, -10, -95, -83, -118, -111),
        (72, 103, -7, -84, -122, -141, -140),
        (52, 78, -6, -66, -155, -163, -160),
        (23, 36, -6, -35, -176, -177, -174),
    ]:
        a = np.c_[
            width * s * (1 + 0.12 * np.maximum(c, 0)),
            axis + np.where(c > 0, top - axis, axis - base) * c,
            zs + (np.where(c > 0, zt, zb) - zs) * c * c,
        ]
        knots.append(a)
    rings = PchipInterpolator(np.arange(7) * 4, knots)(np.arange(25)) * size
    grid = np.vstack((OVAL, add(rings[1:].reshape(-1, 3)).reshape(-1, 36)))
    holes = [(4, 16, 13, 23), (2, 10, 6, 10), (2, 10, 26, 30)]
    for t in range(24):
        for h in j:
            if any(t0 <= t < t1 and j0 <= h < j1 for t0, t1, j0, j1 in holes):
                continue
            a, b, d, e = grid[t, h], grid[t, (h + 1) % 36], grid[t + 1, h], grid[t + 1, (h + 1) % 36]
            faces.extend([[a, b, d], [b, e, d]])
    pole = add(np.array([[0, -5, -180.0]]) * size)[0]
    faces.extend([[a, b, pole] for a, b in zip(grid[-1], np.roll(grid[-1], -1))])

    neck = rect(grid, *holes[0])
    n = len(neck)
    ang = (5 - np.arange(n)) * 2 * np.pi / n
    prev = neck
    for y, rx, rz, cz in [
        (-116, 53, 52, -93),
        (-129, 52, 53, -94),
        (-148, 52, 54, -95),
        (-169, 56, 55, -95),
        (-184, 66, 59, -94),
        (-199, 94, 66, -93),
        (-214, 130, 74, -90),
        (-223, 144, 77, -89),
        (-228, 144, 77, -89),
        (-229, 141, 75, -89),
    ]:
        muscle = np.exp(-(((np.abs(ang) - (0.48 + (y + 175) * 0.009)) / 0.17) ** 2)) * max(
            0, 1 - abs(y + 151) / 48
        )
        a = np.c_[
            (rx + 7 + 2 * muscle) * np.sin(ang),
            y + np.sin(ang) ** 2 * min(8, max(0, (y + 225) * 0.5)),
            cz + (rz + 3 * muscle) * np.cos(ang),
        ]
        if y == -116:
            boundary = np.array(verts)[neck] / size
            a = 0.48 * a + 0.52 * boundary
            a[:, 1] = np.minimum(a[:, 1], boundary[:, 1] - 4)
        row = add(a * size)
        bridge(faces, prev, row)
        prev = row
    center = add(np.array([[0, -229, -89.0]]) * size)[0]
    faces.extend([[i, k, center] for i, k in zip(prev, np.roll(prev, -1))])
    for sign, window in zip([1, -1], holes[1:]):
        prev = rect(grid, *window)
        a = (np.arange(len(prev)) - 2) * 2 * np.pi / len(prev)
        u, v = np.cos(a), -np.sin(a) * sign
        for rad, bump in [
            (0.63, 3),
            (0.57, 6),
            (0.79, 11),
            (0.94, 15),
            (0.92, 17),
            (0.78, 17),
            (0.72, 9),
            (0.6, 7),
            (0.54, 12),
            (0.42, 10),
            (0.32, 6),
            (0.17, 4),
        ]:
            yy = -23 + v * rad * 32
            zz = -85 + rad * (u * (16 + 3 * v) - v * 6)
            xx = (
                77
                + 0.74 * bump
                + rad * (4 * v - 6 * u - 5 * v * v)
                + 4 * np.exp(-((u * rad - 0.44) ** 2 + (v * rad + 0.12) ** 2) / 0.038)
            )
            xx += 6.5 * smooth((-v + 0.18) / 0.95)
            row = add(np.c_[sign * xx, yy, zz] * size)
            bridge(faces, prev, row)
            prev = row
        center = add(np.array([[sign * 81, -23, -85.0]]) * size)[0]
        faces.extend([[i, k, center] for i, k in zip(prev, np.roll(prev, -1))])
    m = trimesh.Trimesh(verts, faces, process=False)
    # Relax only fitted patches and transition bands. Keep observed features fixed.
    import scipy.sparse as sp

    edges = m.edges
    graph = sp.csr_matrix(
        (np.ones(len(edges) * 2), (edges.flatten(), edges[:, ::-1].flatten())), shape=(len(verts),) * 2
    )
    avg = sp.diags(1 / np.maximum(1, graph.sum(1).A1)) @ graph
    alpha = np.full((len(verts), 1), 0.28)
    alpha[:478] = 0
    alpha[OVAL] = 0.13
    alpha[grid[1:24].ravel()] = 0.53
    # Keep the attachment edges in the relaxation pass.
    for _ in range(3):
        m.vertices += alpha * (avg @ m.vertices - m.vertices)
    retained = m.referenced_vertices
    layout = np.cumsum(retained) - 1
    m.metadata["loft"] = layout[grid].tolist()
    m.remove_unreferenced_vertices()
    m.fix_normals()
    assert m.is_volume and m.euler_number == 2
    return m, rings


def bake(rgb, obs, p, mesh, output):
    """Warp the selected camera onto individual canonical triangles.
    Feather the mask into estimated skin albedo before the UV cut."""
    src = np.array(obs["p"])[:, :2]
    dim = 2048
    lo, hi = src.min(0), src.max(0)
    scale = 0.88 * dim / (hi - lo).max()
    xy = (src - (lo + hi) / 2) * scale + dim / 2
    im = cv2.warpAffine(
        rgb,
        np.c_[np.eye(2) * scale, dim / 2 - (lo + hi) / 2 * scale],
        (dim, dim),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REFLECT,
    )
    im = cv2.addWeighted(im, 1.45, cv2.GaussianBlur(im, (0, 0), 6), -0.45, 0)
    cheek = xy[[50, 280, 205, 425, 203, 423, 123, 352, 117, 346]].astype(int)
    skin = np.median(im[cheek[:, 1], cheek[:, 0]], axis=0)
    # Compensate for broad lighting differences without removing detail.
    low = cv2.resize(cv2.GaussianBlur(cv2.resize(im, (128, 128)), (0, 0), 10), (dim, dim))
    im = im.astype(np.float32) + 0.38 * (skin.astype("f") - low)
    mask = np.zeros((dim, dim), np.uint8)
    cv2.fillPoly(mask, [np.rint(xy[OVAL]).astype(np.int32)], 255)
    d = cv2.distanceTransform(mask, cv2.DIST_L2, 3)
    alpha = smooth((d - 12) / 130) * smooth((np.arange(dim)[:, None] - xy[10, 1] - 32) / 155)
    tex = np.clip(skin + (im - skin) * alpha[:, :, None], 0, 255).astype("uint8")
    Image.fromarray(tex).save(output / "face_texture.png")
    # Separate texture indices at the perimeter keep the body uniformly
    # shaded. OBJ retains a single connected position index at the seam.
    uv = (xy + 0.5) / dim
    uv[:, 1] = 1 - uv[:, 1]
    return tex, uv


def textured_mesh(mesh, nface, uv, tex):
    extra = np.unique(mesh.faces[nface:])
    lookup = np.zeros(len(mesh.vertices), int)
    lookup[extra] = np.arange(len(extra)) + 478
    mv = np.vstack([mesh.vertices[:478], mesh.vertices[extra]])
    mf = np.vstack([mesh.faces[:nface], lookup[mesh.faces[nface:]]])
    out = trimesh.Trimesh(
        mv,
        mf,
        vertex_normals=np.vstack([mesh.vertex_normals[:478], mesh.vertex_normals[extra]]),
        process=False,
    )
    material = trimesh.visual.material.PBRMaterial(
        name="Skin",
        baseColorTexture=Image.fromarray(tex),
        metallicFactor=0.0,
        roughnessFactor=0.69,
        doubleSided=False,
    )
    out.visual = trimesh.visual.TextureVisuals(
        uv=np.vstack([uv, np.full((len(extra), 2), 0.01)]), material=material
    )
    return out


def obj_write(mesh, nface, uv, out):
    with (out / "head_topology.obj").open("w", encoding="ascii") as stream:
        stream.write("# meters, Y up, +Z front\nmtllib head_topology.mtl\no Head\n")
        np.savetxt(stream, mesh.vertices / 1000, fmt="v %.8f %.8f %.8f")
        np.savetxt(stream, np.vstack([uv, [0.01, 0.01]]), fmt="vt %.8f %.8f")
        np.savetxt(stream, mesh.vertex_normals, fmt="vn %.7f %.7f %.7f")
        stream.write("usemtl Skin\ns 1\n")
        for i, face in enumerate(mesh.faces + 1):
            stream.write("f " + " ".join(f"{v}/{v if i < nface else 479}/{v}" for v in face) + "\n")
    (out / "head_topology.mtl").write_text(
        "newmtl Skin\nKd 1 1 1\nKs .12 .12 .12\nNs 22\nPr .69\nPm 0\nmap_Kd face_texture.png\n",
        encoding="ascii",
    )


STYLES = [
    (
        "textured_crop",
        "纹理前刺短寸",
        20,
        3,
        "3–5",
        "0.5 → 3 → 6",
        "前缘向上挑，露出眉上至发际线",
        "哑光发泥，逆吹发根再捏束",
        "白 T、炭黑短夹克",
    ),
    (
        "side_swept_37",
        "三七微分碎盖",
        25,
        7,
        "6–8",
        "1.5 → 6 → 9",
        "长侧落在眉上约 1 cm，分缝露小三角",
        "轻质发粉，顺分缝向外吹",
        "浅灰针织、深蓝直筒裤",
    ),
    (
        "comma_part",
        "三七复古括号",
        30,
        5,
        "7–10",
        "3 → 6 → 9",
        "两束向内卷至眉上，额心留空",
        "圆梳抬根，少量造型乳固定弯度",
        "深棕翻领夹克、白衬衫",
    ),
    (
        "modern_quiff",
        "侧分微湿背头",
        35,
        3.5,
        "8–11",
        "0.5 → 3 → 6",
        "全露额，发根立起后向斜后方梳",
        "水基发油薄涂，前区少量定型喷雾",
        "深藏青西装、白色开领衬衫",
    ),
]


def hairname(i):
    return f"hair_{i + 1:02}_{STYLES[i][0]}.glb"


def path_tubes(curves, radii, nsides=8, guide=None, flat=1.0):
    """Batch parallel rings with variable section and closed tip fans."""
    tangent = unit(np.gradient(curves, axis=1))
    if guide is None:
        guide = np.broadcast_to(np.array([0.0, 0.0, 1.0]), tangent.shape).copy()
        guide[np.abs(tangent[:, :, 2]) > 0.92] = [1, 0, 0]
    x = unit(np.cross(tangent, guide))
    # Avoid sign changes when a tangent passes through the guide axis.
    flip = np.where(np.sum(x[:, 1:] * x[:, :-1], axis=-1) < 0, -1, 1)
    x[:, 1:] *= np.cumprod(flip, axis=1)[..., None]
    y = np.cross(tangent, x)
    theta = np.arange(nsides) * 2 * np.pi / nsides
    offset = (
        x[:, :, None, :] * np.cos(theta)[None, None, :, None]
        + flat * y[:, :, None, :] * np.sin(theta)[None, None, :, None]
    )
    v = curves[:, :, None, :] + radii[:, :, None, None] * offset
    ids = np.arange(np.prod(v.shape[:3])).reshape(v.shape[:3])
    a = ids[:, :-1].flatten()
    b = np.roll(ids, -1, axis=2)[:, :-1].flatten()

    def cap(k):
        r = ids[:, k, :]
        return np.stack([np.repeat(r[:, 0], nsides - 2), r[:, 1:-1].ravel(), r[:, 2:].ravel()], 1)

    f = np.vstack([np.c_[a, b, b + nsides], np.c_[a, b + nsides, a + nsides], cap(0)[:, ::-1], cap(-1)])
    return trimesh.Trimesh(v.reshape(-1, 3), f, process=False)


class Scalp:
    """Smooth radial sampling of the fused face and loft, excluding pinnae."""

    def __init__(self, p, f, rings):
        self.size = (p[454, 0] - p[234, 0]) / 160
        self.center = np.array([0, -10, -82]) * self.size
        v = np.vstack([p, rings[1:].reshape(-1, 3), self.center + [0, 0, -98 * self.size]])
        grid = np.vstack([OVAL, np.arange(478, len(v) - 1).reshape(-1, 36)])
        ff = f.tolist()
        for a, b in itertools.pairwise(grid):
            bridge(ff, a, b)
        ff.extend([[i, j, len(v) - 1] for i, j in zip(grid[-1], np.roll(grid[-1], -1))])
        for _ in range(2):
            v, ff = trimesh.remesh.subdivide(v, np.asarray(ff))
        # Anisotropic distances give a nearly spherical sampling domain.
        self.aspect = np.array([0.84, 1.18, 1.0])
        q = (v - self.center) / self.aspect
        self.tree = cKDTree(unit(q))
        self.dist = np.linalg.norm(q, axis=1)

    def project(self, q):
        dist, k = self.tree.query(q, k=12)
        w = 1 / (0.00035 + dist**2) ** 1.5
        length = (w * self.dist[k]).sum(-1) / w.sum(-1)
        return self.center + length[..., None] * q * self.aspect

    def at(self, theta, r, style):
        # Accent the temple recession and taper into the nape behind the ears.
        angle = abs(np.rad2deg(theta))
        degrees = np.interp(
            angle,
            [0, 23, 37, 48, 60, 69, 74, 79, 85, 93, 102, 115, 135, 180],
            [49, 50, 54, 57, 69, 79, 96, 97, 83, 80, 85, 102, 114, 119],
        )
        front = np.exp(-((angle / 46) ** 4))
        degrees = degrees + front * [1, 4, 0, -4][style]
        phi = np.deg2rad(degrees) * r
        direction = np.stack([np.sin(phi) * np.sin(theta), np.cos(phi), np.sin(phi) * np.cos(theta)], -1)
        normal = unit(direction / self.aspect)
        point = self.project(direction)
        high, side = STYLES[style][2:4]
        lift = smooth((direction[..., 1] - 0.03) / 0.93)
        swell = np.exp(-(((direction[..., 2] - 0.60) / 0.32) ** 2)) * lift
        length = side + (high - side) * lift + [2, 8, 11, 24][style] * swell
        if style:
            part = direction[..., 0] - 0.28 + 0.1 * direction[..., 2]
            length *= 1 - 0.44 * np.exp(-((part / 0.052) ** 2)) * smooth(direction[..., 2] * 3) * lift
        length *= 0.16 + 0.84 * smooth((1 - r) / 0.23)
        return point, normal, length


def hairstyle(scalp, i):
    rng = np.random.default_rng(120 + i)
    n, m = 112, 34
    a, t = np.meshgrid(np.arange(n) * 2 * np.pi / n - np.pi, np.linspace(1 / m, 1, m))
    base, norm, h = scalp.at(a, t, i)
    outer = base + norm * h[..., None]
    inner = base - norm * (2.8 * scalp.size)
    crown = scalp.project(np.array([0.0, 1.0, 0.0]))
    v = np.vstack(
        [
            crown + [0, STYLES[i][2], 0],
            outer.reshape(-1, 3),
            inner[::-1].reshape(-1, 3),
            crown - [0, 2.8 * scalp.size, 0],
        ]
    )
    grid = np.arange(1, len(v) - 1).reshape(-1, n)
    f = []
    for l, r in itertools.pairwise(grid):
        bridge(f, l, r)
    for row, k in [(grid[0, ::-1], 0), (grid[-1], len(v) - 1)]:
        f.extend([[x, y, k] for x, y in zip(row, np.roll(row, -1))])
    cap = trimesh.Trimesh(v, f, process=False)
    cap.fix_normals()
    parts = [cap]
    # Groomed bundles follow meridians over this subject's scalp, with
    # shorter, flatter sections approaching the temples and occiput.
    count = 560
    steps = 11
    T = np.linspace(0, 1, steps)[None, :]
    u = rng.uniform(-np.pi, np.pi, (count, 1))
    start = rng.uniform(0.11, 1, (count, 1))
    is_front = abs(u) < 1.18
    side = rng.normal(0, 0.065 if i == 0 else 0.028, (count, 1))
    theta = u + T * (side + [-0.03, -0.32, -0.23, -0.38][i] * is_front * np.where(u < 0.26, 1, -0.55))
    change = [-0.20, 0.26, 0.27, -0.28][i]
    radial = np.clip(start + (T - 0.5) * np.where(is_front, change, 0.17), 0.019, 0.985)
    b, norm, h = scalp.at(theta, radial, i)
    fullness = clip((norm[..., 1] + 0.15) * 1.35)
    apex = np.sin(T * np.pi)
    rise = (rng.uniform(1.2, 4.3, (count, 1)) + [0.5, 1, 1, 0][i]) * fullness
    strands = (
        b + norm * (h - 0.85 + rise * apex**1.4 - 2 * (1 - T) + (0.8 if i == 0 else -0.6) * T)[..., None]
    )
    width = (
        rng.uniform(2, 5.4, (count, 1))
        * (0.28 + 0.72 * fullness)
        * (0.035 + 0.965 * np.sin(T * np.pi) ** 0.68)
    )
    parts.append(path_tubes(strands, width, 7, norm, 0.54))
    # Individual forelocks use curved cubic centerlines. Each starting
    # point lies inside the volume, the silhouette is formed by the tips.
    count = 88
    s = np.linspace(-1, 1, count)[:, None] + rng.normal(0, 0.016, (count, 1))
    angle = s * 1.04
    split = 0.29
    long = s < split
    hairline, _, _ = scalp.at(angle, np.ones_like(angle) * 0.985, i)
    root, n0, h0 = scalp.at(angle, np.ones_like(angle) * (0.66 if i != 3 else 0.94), i)
    start = (root + n0 * (h0 - 5)[..., None])[:, 0]
    front = hairline[:, 0]
    direction = np.where(long, -1.0, 1.0)
    rnd = rng.normal(0, 1, (count, 3))
    w = s[:, 0]
    if i == 0:
        ctrl1 = start + [0, 10, 17]
        ctrl2 = front + [0, 21, 15] + rnd * 2
        tip = front + [0, 21, 22] + rnd * [5, 6, 4]
        tip[:, 0] -= w * 7
    elif i == 1:
        start[:, 0] = 0.56 * start[:, 0] + 12
        ctrl1 = start + np.c_[direction * 14, np.full(count, 8), np.full(count, 22)]
        ctrl2 = front + np.c_[direction * 15, np.full(count, 2), np.full(count, 22)]
        tip = (
            front
            + np.c_[
                direction * 7,
                (-28 + 14 * abs(s) + 10 * np.exp(-(((s - split) / 0.17) ** 2))),
                np.full(count, 15),
            ]
            + rnd * [2, 4, 2]
        )
    elif i == 2:
        start[:, 0] = 0.55 * start[:, 0] + 11
        ctrl1 = start + np.c_[direction * 32, np.full(count, 6), np.full(count, 24)]
        ctrl2 = front + np.c_[direction * 29, np.full(count, 3), np.full(count, 25)]
        tip = front + np.c_[direction * 6, (-19 + 11 * abs(s)), np.full(count, 15)] + rnd * [2, 3, 1]
        tip[:, 0] = np.where(long[:, 0], -10 + 34 * w, 13 + 32 * w)
        tip[:, 1] -= 6 * (1 - abs(w))
        ctrl2[:, 0] += direction[:, 0] * 9
    else:
        ctrl1 = front + np.c_[-5 + 0 * w, 47 - 15 * abs(w), 26 - 6 * abs(w)]
        end, n1, h1 = scalp.at(angle - 0.38, np.full_like(angle, 0.24), i)
        tip = (end + n1 * (h1 - 2)[..., None])[:, 0] + rnd * 2
        ctrl2 = tip + np.c_[w * 20 - 20, 8 - 12 * abs(w), 49 + 0 * w]
    S = np.linspace(0, 1, 18)[None, :, None]
    curves = (
        (1 - S) ** 3 * start[:, None]
        + 3 * S * (1 - S) ** 2 * ctrl1[:, None]
        + 3 * S * S * (1 - S) * ctrl2[:, None]
        + S**3 * tip[:, None]
    )
    width = (0.02 + np.sin(S[0, :, 0] * np.pi) ** 0.67) * rng.uniform(2.3, 5.5, (count, 1))
    guide = unit(curves - scalp.center)
    parts.append(path_tubes(curves, width, 9, guide, 0.62))
    hair = trimesh.util.concatenate(parts)
    # Slight lock-to-lock variation, shared by WebGL, glTF and the renderer.
    target = STYLES[i][2]
    top = 108.5 * scalp.size
    hair.vertices[:, 1] -= (hair.bounds[1, 1] - top - target) * smooth(
        (hair.vertices[:, 1] - top + 30) / 43
    )
    tone = np.r_[
        np.full(len(cap.vertices), 0.86),
        np.repeat(rng.uniform(0.70, 1.42, 560), steps * 7),
        np.repeat(rng.uniform(0.75, 1.38, count), 18 * 9),
    ]
    fade = smooth((np.abs(hair.vertices[:, 0]) - 59) / 20) * smooth(
        ([52, 36, 39, 51][i] - hair.vertices[:, 1]) / 52
    )
    color = tone[:, None] * [34, 33, 35] + fade[:, None] * [63, 47, 37] * [1.0, 0.5, 0.55, 0.94][i]
    hair.visual.vertex_colors = np.c_[color, np.full(len(tone), 255)].astype("uint8")
    return hair


def edge_paths(mesh, scalp):
    """Snap anatomical guide paths to connected edges of the final mesh."""
    from scipy.sparse import csr_matrix
    from scipy.sparse.csgraph import dijkstra

    e = mesh.edges_unique
    graph = csr_matrix((mesh.edges_unique_length, (e[:, 0], e[:, 1])), shape=(len(mesh.vertices),) * 2)
    routes = {
        "orbital": [e + [e[0]] for e in EYES]
        + [
            [130, 247, 30, 29, 27, 28, 56, 190, 243, 112, 26, 22, 23, 24, 110, 25, 130],
            [359, 467, 260, 259, 257, 258, 286, 414, 463, 341, 256, 252, 253, 254, 339, 255, 359],
        ],
        "nasal": [
            [107, 168, 336],
            [168, 6, 197, 195, 5, 4, 1, 19, 94, 2],
            [
                193,
                122,
                196,
                3,
                51,
                45,
                220,
                115,
                48,
                64,
                98,
                2,
                327,
                294,
                278,
                344,
                440,
                275,
                281,
                248,
                419,
                351,
                417,
            ],
        ],
        "nasolabial": [[129, 203, 206, 165, 57, 43, 106, 182], [358, 423, 426, 391, 287, 273, 335, 406]],
        "oral": [
            INNER + [INNER[0]],
            [61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291, 375, 321, 405, 314, 17, 84, 181, 91, 146, 61],
            [
                57,
                186,
                92,
                165,
                167,
                164,
                393,
                391,
                322,
                410,
                287,
                273,
                335,
                406,
                313,
                18,
                83,
                182,
                106,
                43,
                57,
            ],
        ],
        "zygomatic_jaw": [
            OVAL[7:30],
            [127, 34, 143, 116, 123, 50, 205, 187, 147, 213, 172],
            [356, 264, 372, 345, 352, 280, 425, 411, 376, 433, 397],
        ],
        "temporal": [OVAL[29:] + OVAL[:8], [127, 139, 70, 105, 107], [356, 368, 300, 334, 336]],
    }
    ids = {}
    for name, paths in routes.items():
        ids[name] = []
        for path in paths:
            route = [path[0]]
            for a, b in itertools.pairwise(path):
                _, prev = dijkstra(graph, directed=False, indices=a, return_predecessors=True)
                seq = [b]
                while seq[-1] != a:
                    seq.append(int(prev[seq[-1]]))
                route.extend(seq[-2::-1])
            ids[name].append(route)
    from scipy.sparse.csgraph import shortest_path

    tree = cKDTree(mesh.vertices)

    def project(q):
        path = tree.query(q)[1]
        path = path[np.r_[True, np.diff(path) != 0]]
        route = [int(path[0])]
        for a, b in itertools.pairwise(path):
            _, prev = shortest_path(graph, directed=False, indices=int(a), return_predecessors=True)
            segment = [int(b)]
            while segment[-1] != a:
                segment.append(int(prev[segment[-1]]))
            route.extend(segment[-2::-1])
        return route

    t = np.linspace(-np.pi, np.pi, 150)
    ids["hairline"] = [project(scalp.at(t, np.ones_like(t) * 0.925, 0)[0])]
    grid = np.array(mesh.metadata["loft"])
    ids["cranial"] = [grid[k, np.arange(-6, 7)].tolist() for k in (5, 8, 11, 14, 17, 20, 23)]
    ids["cranial"] += [grid[:24, k].tolist() for k in (-5, -3, -1, 0, 1, 3, 5)]
    return ids


GOLD = {"nasal", "zygomatic_jaw", "hairline", "temporal"}


def make_lines(m, ids):
    layers = {}
    for name, group in ids.items():
        segments = np.vstack([np.c_[path[:-1], path[1:]] for path in group])
        curves = m.vertices[segments] + m.vertex_normals[segments] * 0.58
        r = 0.54 if name in GOLD else 0.41
        tubes = path_tubes(curves, np.full(curves.shape[:2], r), 7)
        color = [255, 187, 77] if name in GOLD else [21, 225, 221]
        tubes.visual = trimesh.visual.TextureVisuals(
            material=trimesh.visual.material.PBRMaterial(
                name=name,
                baseColorFactor=color + [255],
                emissiveFactor=np.array(color) / 550,
                metallicFactor=0.0,
                roughnessFactor=0.65,
            )
        )
        layers[name] = tubes
    return layers


def glb(output, parts):
    scene = trimesh.Scene()
    for name, obj in parts.items():
        m = obj.copy()
        m.apply_scale(0.001)
        scene.add_geometry(m, node_name=name, geom_name=name)

    def pbr(tree):
        if output.name.startswith("hair_"):
            tree["materials"] = [
                {
                    "name": "Hair",
                    "pbrMetallicRoughness": {
                        "metallicFactor": 0.0,
                        "roughnessFactor": 0.37 if "quiff" in output.name else 0.58,
                    },
                }
            ]
            tree["meshes"][0]["primitives"][0]["material"] = 0

    output.write_bytes(scene.export(file_type="glb", include_normals=True, tree_postprocessor=pbr))


# CPU z-buffer. An optional JIT makes offline high-resolution proofs faster.
def raster(v, f, attr, z, buf):
    n = z.shape[0]
    for k in range(len(f)):
        a, b, c = f[k]
        x, y, z0 = v[a]
        bx, by, bz = v[b]
        cx, cy, cz = v[c]
        dx = bx - x
        dy = by - y
        ex = cx - x
        ey = cy - y
        det = dx * ey - dy * ex
        if abs(det) < 1e-8:
            continue
        for j in range(max(0, math.ceil(min(y, by, cy))), min(n, math.floor(max(y, by, cy)) + 1)):
            for i in range(max(0, math.ceil(min(x, bx, cx))), min(n, math.floor(max(x, bx, cx)) + 1)):
                u = ((i - x) * ey - (j - y) * ex) / det
                w = ((j - y) * dx - (i - x) * dy) / det
                if u < -0.000001 or w < -0.000001 or u + w > 1.000001:
                    continue
                d = (1 - u - w) * z0 + u * bz + w * cz
                if d > z[j, i]:
                    z[j, i] = d
                    for l in range(attr.shape[1]):
                        buf[j, i, l] = (1 - u - w) * attr[a, l] + u * attr[b, l] + w * attr[c, l]


try:
    import numba

    raster = numba.njit(nogil=True)(raster)
except ImportError:
    pass


def camera(yaw, pitch=0):
    return Rotation.from_euler("yx", [yaw, pitch], degrees=True).as_matrix().T


def draw3d(head, hair=None, angle=0, lines=None, clay=False, n=900, span=400, center=(0, -43, -65)):
    rot = camera(angle)

    def project(v):
        return ((v - center) @ rot * [n / span, -n / span, 1] + [n / 2, n / 2, 0]).astype("f")

    z = np.full((n, n), -1e3, "f")
    buf = np.zeros((n, n, 7), "f")
    for m in [head, hair]:
        if m is None:
            continue
        normals = m.vertex_normals @ rot
        if m is head:
            attr = np.c_[normals, m.visual.uv, np.zeros((len(normals), 2))]
        else:
            attr = np.c_[normals, m.visual.vertex_colors[:, :3], np.ones(len(normals))]
        raster(project(m.vertices), np.array(m.faces, dtype="i"), attr.astype("f"), z, buf)
    mask = z > -999
    tex = np.asarray(head.visual.material.baseColorTexture)
    uv = buf[:, :, 3:5]
    rgb = cv2.remap(
        tex, uv[:, :, 0] * tex.shape[1] - 0.5, (1 - uv[:, :, 1]) * tex.shape[0] - 0.5, cv2.INTER_LINEAR
    ).astype("f")
    if clay:
        rgb[:] = [170, 189, 200]
    hairs = buf[:, :, 6] > 0.5
    rgb[hairs] = buf[hairs, 3:6]
    N = unit(buf[:, :, :3])
    light = unit(np.array([-0.55, 0.72, 0.74], "f"))
    bright = clip(N @ light)
    rim = clip(N @ unit(np.array([0.8, 0.45, -0.55], "f")))
    spec = clip(N @ unit(light + [0, 0, 1])) ** 25
    # Depth-aware ambient occlusion and a short screen-space key shadow.
    occ = np.zeros_like(z)
    shade = np.zeros_like(z)
    for radius in (2, 6, 14, 29):
        for a in np.arange(8) * np.pi / 4:
            dx, dy = np.rint(np.array([np.cos(a), np.sin(a)]) * max(1, radius * n / span)).astype(int)
            dz = np.roll(z, (-dy, -dx), (0, 1)) - z
            occ += clip(
                (N[:, :, 0] * dx * span / n - N[:, :, 1] * dy * span / n + N[:, :, 2] * dz)
                / np.sqrt(radius**2 + dz**2)
                - 0.08
            ) * clip(1 - abs(dz) / 65)
    for dist in [2, 5, 10, 17, 27, 40, 59]:
        dx, dy = np.rint(light[:2] * n / span * dist).astype(int)
        diff = np.roll(z, (dy, -dx), (0, 1)) - z - light[2] * dist
        shade = np.maximum(shade, smooth((diff - 1) / 4) * clip(1 - diff / 80))
    ao = np.exp(-occ * 0.068)
    key = (1 - shade * 0.65) * bright
    gain = (0.67 + 0.42 * key + 0.08 * N[:, :, 1] + 0.12 * rim) * ao
    rgb = rgb * gain[..., None] + (
        (spec * (1 - shade) * np.where(hairs, 26, 10) + rim**2 * np.where(hairs, 41, 25)) * ao
    )[..., None] * [0.84, 0.93, 1.0]
    if lines:
        # Occlude rear edges against actual surface depth.
        overlay = np.zeros((n, n, 3), np.uint8)
        v = project(head.vertices)
        for name, group in lines.items():
            color = (255, 192, 94) if name in GOLD else (25, 225, 224)
            for path in group:
                points = path if isinstance(path, np.ndarray) and path.ndim == 2 else v[path]
                if points.shape[1] == 3 and isinstance(path, np.ndarray):
                    points = project(points)
                for a, b in itertools.pairwise(points):
                    count = max(3, math.ceil(np.linalg.norm(a[:2] - b[:2])) + 1)
                    samples = np.linspace(a, b, count)
                    x, y = np.clip(np.rint(samples[:, :2]).astype(int).T, 0, n - 1)
                    visible = samples[:, 2] + 1.7 >= z[y, x]
                    for run in np.split(np.c_[x, y, visible], np.flatnonzero(np.diff(visible)) + 1):
                        if (
                            len(run) > 1
                            and run[0, 2]
                            and (z[run[len(run) // 2, 1], run[len(run) // 2, 0]] > -999)
                        ):
                            cv2.polylines(
                                overlay,
                                [run[:, :2].astype("i")],
                                False,
                                color,
                                max(1, round(n / 440)),
                                cv2.LINE_AA,
                            )
        ink = overlay.max(2) > 0
        rgb[ink] = overlay[ink]
    im = Image.fromarray(np.clip(rgb, 0, 255).astype("uint8"))
    im.putalpha(Image.fromarray(mask.astype("uint8") * 255))
    return im


def measures(p, scalp):
    hairline = float(scalp.at(np.array([0.0]), np.array([0.925]), 0)[0][0, 1])
    brow = (p[8, 1] + p[9, 1]) / 2
    y = np.array([hairline, brow, p[2, 1], p[152, 1]])
    thirds = -np.diff(y)
    x = p[[234, 33, 133, 362, 263, 454], 0]
    fifths = np.diff(x)
    width = np.array([p[b, 0] - p[a, 0] for a, b in [(234, 454), (172, 397), (162, 389)]])

    def angle(a, b, c):
        return math.degrees(
            math.acos(np.clip(unit(p[a, 1:] - p[b, 1:]) @ unit(p[c, 1:] - p[b, 1:]), -1, 1))
        )

    jaw = np.array([angle(234, 172, 152), angle(454, 397, 152)])
    return {
        "thirds_y_mm": y.round(2),
        "thirds_mm": thirds.round(2),
        "thirds_percent": (100 * thirds / thirds.sum()).round(2),
        "fifths_x_mm": x.round(2),
        "fifths_mm": fifths.round(2),
        "fifths_in_eye_widths": (2 * fifths / (fifths[1] + fifths[3])).round(3),
        "cheek_jaw_temple_mm": width.round(2),
        "cheek_jaw_temple_ratio": (width / width[0]).round(3),
        "estimated_hairline_to_chin_mm": round(float(thirds.sum()), 2),
        "length_width": round(float(thirds.sum() / width[0]), 3),
        "landmark_10_to_chin_mm": round(float(p[10, 1] - p[152, 1]), 2),
        "jaw_outline_deg": jaw.round(2),
        "jaw_mean_deg": round(float(jaw.mean()), 2),
    }


def report(obs, p, aligned, scalp, head, hairs, args, texture_index):
    data = measures(p, scalp)
    valid = [measures(a, scalp) for a, o in zip(aligned, obs) if o["fusion_weight"] > 0]
    spread = {
        k: np.std([x[k] for x in valid], axis=0, ddof=0).round(2)
        for k in ["cheek_jaw_temple_mm", "jaw_outline_deg", "landmark_10_to_chin_mm", "fifths_mm"]
    }
    # Maximum transverse measurement on the shell alone, excluding ears,
    # base, and lateral hair volume. Sample a common height interval.
    v = head.vertices[np.array(head.metadata["loft"])[:, :].ravel()]
    width = np.ptp(v[(v[:, 1] > 0) & (v[:, 1] < 65), 0])
    data.update(
        head_width_excluding_ears_mm=round(float(width), 2),
        shoulder_width_mm=args.shoulder * 10 if args.shoulder else None,
        head_per_shoulder=round(float(width / (args.shoulder * 10)), 4) if args.shoulder else None,
        shoulder_in_head_widths=round(float(args.shoulder * 10 / width), 3) if args.shoulder else None,
    )
    styles = []
    for i, (key, name, height, temple, length, clipper, fringe, product, wear) in enumerate(STYLES):
        h = hairs[i]
        styles.append(
            {
                "id": key,
                "name": name,
                "asset": "hair_3d_variants/" + hairname(i),
                "top_length_cm": length,
                "clipper_mm": clipper,
                "fringe": fringe,
                "styling": product,
                "outfit": wear,
                "crown_target_mm": height,
                "crown_above_shell_mm": round(float(h.bounds[1, 1] - head.bounds[1, 1]), 2),
                "side_allowance_mm": temple,
                "forehead": ["露额短刺", "小三角分缝", "额心露出、两侧内弯", "全露额"][i],
                "max_width_mm": round(float(h.extents[0]), 2),
            }
        )
    note = "原片短碎刘海贴近眉峰，深发色与浓眉容易连成一片。两侧外扩时，正面颞区显宽。优先收鬓角，保留顶部支撑和额心留白。"
    return {
        "method": "MediaPipe Face Landmarker / canonical 468 + 10 iris landmarks / robust weighted similarity registration",
        "units": "mm, degrees. +X image-right, +Y up, +Z toward camera. OBJ and GLB in meters.",
        "assumed_ipd_mm": args.ipd,
        "texture_source": obs[texture_index]["file"],
        "limitations": [
            "以指定瞳距做比例标定，实际尺寸随真实瞳距同比例变化。各图深度由单目模型估计。",
            "发际线受刘海遮挡。颅顶、后脑、双耳和颈肩为参数化补全。下颌角为软组织轮廓侧投影估计，不能代替影像学测量。",
            "每图置信度为关键点重检稳定性、姿态和配准残差的组合分数，不是识别概率。样本离散度不包含系统误差。",
        ],
        "definitions": {
            "thirds": "estimated scalp hairline, midpoint 8/9, subnasale proxy 2, chin 152; vertical spans",
            "fifths": "horizontal spans 234–33–133–362–263–454, in image order",
            "widths": "234/454, 172/397, 162/389; horizontal skin contour proxies",
            "jaw": "sagittal YZ projection, 234–172–152 and 454–397–152, image left then right",
            "head": "outer loft span at 0–65 mm above pupils, excluding ears and hair",
            "confidence_proxy": "stability × exp(-median point residual in mm / 10). Weights include pose, reference priority, expression and point rejection.",
            "points": "The metric PLY stores all fused positions. The shaded mesh conforms iris depths to the eyelid surface, separates closed lips and relaxes the seam.",
        },
        "measurements": data,
        "between_view_sd_mm_or_deg": spread,
        "photos": [{k: v for k, v in o.items() if k not in ("p", "jitter")} for o in obs],
        "current_hair_assessment": note,
        "recommendation": "日常优先 02，想更利落选 01，复古外套选 03，正式场合选 04。",
        "hairstyles": styles,
    }


def annotate(out, head, hairs, paths, p, stats, fontfile):
    """Print-ready orthographic color plates using common scales."""
    W = 3600
    bg = "#0e1823"
    paper = "#182736"
    white = "#f0f5fa"
    muted = "#a2b9c9"
    aqua = "#57e0d8"
    gold = "#ffc570"
    fonts = {}

    def label(x, y, text, size, color=white, anchor="la"):
        if size not in fonts:
            fonts[size] = ImageFont.truetype(fontfile, size)
        d.text((x, y), text, fill=color, font=fonts[size], anchor=anchor)

    def line(coords, color=muted, w=2):
        d.line(coords, fill=color, width=w)

    def header(no, cn, en, detail):
        label(78, 52, "FORM   /   " + no, 32, aqua)
        label(78, 106, cn, 65)
        label(3520, 64, en, 35, white, "ra")
        label(3520, 127, detail, 30, muted, "ra")
        line((78, 219, 3520, 219), "#395062")

    def place(pic, x, y, size):
        im = pic.resize((size, size), Image.Resampling.LANCZOS)
        page.paste(im, (int(x - size / 2), y), im)

    def dim(x1, x2, y):
        line((x1, y, x2, y), gold, 3)
        for x in (x1, x2):
            line((x, y - 10, x, y + 10), gold, 3)

    data = stats["measurements"]
    page = Image.new("RGB", (W, 1920), bg)
    d = ImageDraw.Draw(page)
    header(
        "01",
        "面部结构与排线",
        "FACIAL TOPOLOGY     /     ORTHOGRAPHIC",
        f"瞳距假设 {stats['assumed_ipd_mm']:g} mm    ·    478 个三维点    ·    青色  眼口与颅顶    /    金色  骨相轮廓与鼻梁",
    )
    centers = [490, 1360, 2230, 3100]
    span = 355
    size = 1040
    scale = size / span
    y0 = 342
    for i, (yaw, name) in enumerate(
        zip([0, -45, 45, 90], ["正面   0°", "左转   45°", "右转   45°", "侧面   90°"])
    ):
        cx = centers[i]
        label(cx, 259, name, 34, white, "ma")
        # Light neutral clay keeps edges readable; the first view retains albedo.
        pic = draw3d(head, angle=yaw, lines=paths, n=1490, span=span, center=(0, -57, -65), clay=i > 0)
        place(pic, cx, y0, size)
    cx = centers[0]
    cy = y0 + size / 2 - 57 * scale
    yy = cy - scale * np.array(data["thirds_y_mm"])
    for k, y in enumerate(yy):
        line((124, y, 220, y), gold)
        if k < 3:
            line((147, y, 147, yy[k + 1]), gold)
            label(139, (y + yy[k + 1]) / 2, f"{data['thirds_mm'][k]:.1f}", 26, gold, "rm")
    xx = cx + scale * np.array(data["fifths_x_mm"])
    for k, (a, b) in enumerate(itertools.pairwise(xx)):
        dim(a, b, 350)
        label((a + b) / 2, 318, f"{data['fifths_mm'][k]:.0f}", 23, gold, "ma")
    projected = (p - [0, -57, -65]) @ camera(90) * [scale, -scale, 1] + [centers[3], y0 + size / 2, 0]
    a, b, c = projected[[234, 172, 152], :2]
    for end in (a, c):
        line([tuple(b), tuple(end)], gold, 4)
    start, stop = np.rad2deg([np.arctan2(*(q - b)[::-1]) for q in (a, c)])
    d.arc([*(b - 61), *(b + 61)], start, stop, fill=gold, width=5)
    label(b[0] + 81, b[1] - 74, f"{data['jaw_outline_deg'][0]:.1f}°", 31, gold)
    for i, (title, value, sub) in enumerate(
        [
            (
                "三庭  /  自上而下",
                "   ·   ".join(f"{t:.1f}%" for t in data["thirds_percent"]),
                "发际线估计点至眉间、鼻底、颏底",
            ),
            (
                "五眼  /  折合平均眼宽",
                "  ".join(f"{t:.2f}" for t in data["fifths_in_eye_widths"]),
                "从画面左侧颧缘到右侧颧缘",
            ),
            (
                "颧宽  /  下颌宽  /  颞宽",
                "   ·   ".join(f"{t:.1f}" for t in data["cheek_jaw_temple_mm"]) + " mm",
                "皮肤表面横向距离",
            ),
            ("下颌轮廓角  /  左右平均", f"{data['jaw_mean_deg']:.1f}°", "颧侧、下颌转折与颏底的侧面投影"),
        ]
    ):
        x = 75 + 870 * i
        d.rounded_rectangle([x, 1440, x + 835, 1732], 20, fill=paper)
        label(x + 34, 1474, title, 31, aqua)
        label(x + 34, 1542, value, 43)
        label(x + 34, 1646, sub, 27, muted)
    label(
        80,
        1802,
        "标尺单位为毫米。正面照片推算深度，发际线、后脑、耳廓及颈肩由模型补全。轮廓角不代表骨骼实测。",
        31,
        muted,
    )
    page.save(out / "render_topology_sheet.png")
    page = Image.new("RGB", (W, 2510), bg)
    d = ImageDraw.Draw(page)
    header(
        "02",
        "四款发型体量对照",
        "HAIR VOLUME     /     FRONT + 45°",
        "同一头模与比例    ·    上排正面    /    下排右转 45°    ·    体量为造型示意",
    )
    for i, (hair, style) in enumerate(zip(hairs, stats["hairstyles"])):
        cx = centers[i]
        label(cx, 270, f"0{i + 1}     {style['name']}", 43, white, "ma")
        label(cx, 348, style["forehead"], 29, aqua, "ma")
        for y, yaw in [(415, 0), (1290, 45)]:
            im = draw3d(head, hair, angle=yaw, n=1160, span=355, center=(0, -9, -65))
            place(im, cx, y, 838)
        value = f"颅顶 +{style['crown_above_shell_mm']:.0f} mm    /    顶部留长 {style['top_length_cm']} cm"
        label(cx, 2176, value, 32, gold, "ma")
        label(cx, 2241, f"侧区推剪  {style['clipper_mm']} mm", 29, muted, "ma")
    line((78, 2350, 3520, 2350), "#395062")
    label(
        80,
        2392,
        "顶部留长指发丝长度，颅顶增高指造型后最高点相对裸头的高度。两侧从鬓角向上渐变。",
        31,
        muted,
    )
    page.save(out / "render_hair_volumes_3d.png")


BLENDER = r'''"""Blender 4.x: open in the Text Editor, Run Script. Creates a fresh scene.
Keep this script next to the OBJ, PNG and GLB assets. All lengths use metres.
"""
from pathlib import Path
import math
import bpy
from mathutils import Vector

root=Path(__file__).resolve().parent
scene=bpy.data.scenes.new('Portrait | Head study')
bpy.context.window.scene=scene
scene.unit_settings.system='METRIC'
scene.unit_settings.length_unit='MILLIMETERS'
scene.render.engine='CYCLES'
scene.cycles.samples=40
scene.cycles.use_denoising=True
scene.render.resolution_x=1800
scene.render.resolution_y=2000
scene.render.resolution_percentage=100
scene.world=bpy.data.worlds.new('Studio')
scene.world.use_nodes=True
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.07,.095,.14,1)
scene.view_settings.view_transform='AgX'


def collection(name):
    group=bpy.data.collections.new(name)
    scene.collection.children.link(group)
    return group


def move(obj,group):
    for parent in list(obj.users_collection):
        parent.objects.unlink(obj)
    group.objects.link(obj)


def smooth(obj):
    for poly in obj.data.polygons:
        poly.use_smooth=True


def imports(path,group):
    old=set(scene.objects)
    if path.suffix=='.obj':
        bpy.ops.wm.obj_import(filepath=str(path),forward_axis='NEGATIVE_Z',up_axis='Y')
    else:
        bpy.ops.import_scene.gltf(filepath=str(path))
    meshes=[]
    for obj in set(scene.objects)-old:
        move(obj,group)
        if obj.type=='MESH':
            meshes.append(obj)
            smooth(obj)
    return meshes


base=collection('00 | Portrait')
head,=imports(root/'head_topology.obj',base)
head.name='Head | fused'
skin=bpy.data.materials.new('Face | projected')
skin.use_nodes=True
nodes=skin.node_tree.nodes
shader=nodes.get('Principled BSDF')
shader.inputs['Roughness'].default_value=.69
texture=nodes.new('ShaderNodeTexImage')
texture.image=bpy.data.images.load(str(root/'face_texture.png'),check_existing=True)
texture.location=(-420,300)
skin.node_tree.links.new(texture.outputs['Color'],shader.inputs['Base Color'])
head.data.materials.clear()
head.data.materials.append(skin)
sub=head.modifiers.new('Smooth portrait','SUBSURF')
sub.levels=1
sub.render_levels=1
sub.uv_smooth='PRESERVE_BOUNDARIES'
wire=collection('10 | Wireframe')
cage=head.copy()
cage.data=head.data.copy()
wire.objects.link(cage)
cage.name='Original triangulation'
cage.modifiers.clear()
cage.data.materials.clear()
ink=bpy.data.materials.new('Wire | teal')
ink.diffuse_color=(.02,.67,.63,1)
ink.use_nodes=True
ink.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=ink.diffuse_color
cage.data.materials.append(ink)
wf=cage.modifiers.new('Edges','WIREFRAME')
wf.thickness=.00027
wf.offset=1.
wf.use_even_offset=False
wire.hide_render=wire.hide_viewport=True
loops=collection('11 | Facial edge flow')
for obj in imports(root/'facial_edge_flow.glb',loops):
    for m in obj.data.materials:
        if m:
            head.data.materials.append(m)
loops.hide_render=loops.hide_viewport=True
for i,path in enumerate(sorted((root/'hair_3d_variants').glob('hair_0[1-4]_*.glb'))):
    group=collection('2'+str(i+1)+' | '+path.stem)
    for obj in imports(path,group):
        if obj.active_material and obj.active_material.use_nodes:
            node=obj.active_material.node_tree.nodes.get('Principled BSDF')
            if node:
                node.inputs['Metallic'].default_value=0
                node.inputs['Roughness'].default_value=.37 if i==3 else .56
    group.hide_render=group.hide_viewport=i!=1

rig=collection('30 | Studio')
target=Vector((0,.065,-.041))


def aim(obj,pos):
    rig.objects.link(obj)
    obj.location=pos
    obj.rotation_euler=(target-Vector(pos)).to_track_quat('-Z','Y').to_euler()


for name,loc,energy,size,color in [
    ('Key',(-.41,-.52,.48),12,.52,(1,.87,.77)),
    ('Fill',(.48,-.34,.18),6,.56,(.75,.86,1)),
    ('Rim',(.16,.53,.39),15,.36,(.8,.93,1))]:
    lamp=bpy.data.lights.new(name,'AREA')
    lamp.energy=energy
    lamp.shape='DISK'
    lamp.size=size
    lamp.color=color
    aim(bpy.data.objects.new(name,lamp),loc)
for deg in [0,-45,45,90]:
    camera=bpy.data.cameras.new('View %d'%deg)
    camera.type='ORTHO'
    camera.ortho_scale=.43
    camera.clip_start=.005
    camera.clip_end=10
    obj=bpy.data.objects.new(camera.name,camera)
    a=math.radians(deg)
    aim(obj,target+Vector((-.85*math.sin(a),-.85*math.cos(a),0)))
    if deg==0:
        scene.camera=obj
for area in bpy.context.screen.areas if bpy.context.screen else []:
    if area.type=='VIEW_3D':
        area.spaces.active.region_3d.view_perspective='CAMERA'
        area.spaces.active.overlay.show_overlays=False
        area.spaces.active.shading.type='MATERIAL'
bpy.context.view_layer.update()
print('Head study ready:',len(scene.objects),'objects. Use collections 10, 11 and 21–24 for variants.')
'''


def export(out, p, f, m, head, ids, hairs):
    trimesh.Trimesh(p, f, process=False).export(out / "face_478_metric.ply")
    glb(out / "head_textured.glb", {"Head": head})
    obj_write(m, len(f), head.visual.uv[:478], out)
    glb(out / "facial_edge_flow.glb", make_lines(m, ids))
    dump(
        out / "edge_flow.json",
        {
            "units": "mm",
            "index_base": 0,
            "vertex_order": "head_topology.obj",
            "layers": ids,
            "positions": {
                name: [np.round(m.vertices[path], 4) for path in group] for name, group in ids.items()
            },
        },
    )
    (out / "hair_3d_variants").mkdir(exist_ok=True)
    for i, hair in enumerate(hairs):
        linear = hair.copy()
        color = hair.visual.vertex_colors[:, :3] / 255.0
        linear.visual.vertex_colors = np.c_[
            np.rint(255 * ((color + 0.055) / 1.055) ** 2.4), np.full(len(color), 255)
        ].astype("uint8")
        glb(out / "hair_3d_variants" / hairname(i), {STYLES[i][0]: linear})
    (out / "blender_reconstruct_head.py").write_text(BLENDER, encoding="utf8")


VIEWER = r"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src blob: data:; connect-src 'none'">
<title>三维头型研究 · 离线查看器</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0b141d;color:#e6edf4;font:15px/1.65 "Microsoft YaHei",sans-serif}
main{display:grid;height:100dvh;grid-template-columns:minmax(0,1fr) 360px}
section{position:relative;min-height:0;background:radial-gradient(ellipse at 49% 43%,#2f4353,#152431 60%,#0c1620)}
canvas{display:block;width:100%;height:100%;touch-action:none;cursor:grab}canvas:active{cursor:grabbing}
aside{padding:30px 26px;overflow:auto;border-left:1px solid #2a3947}h1{font-weight:500;font-size:26px;margin:5px 0 20px}
small,b{font:12px/1.6 Consolas,monospace;letter-spacing:2px;color:#6fe3db}
nav{display:flex;flex-wrap:wrap;gap:7px}button{font:inherit;border:1px solid #344756;border-radius:8px;background:#182635;color:#c1d2df;cursor:pointer;padding:8px 13px;transition:background .14s}
button:hover{background:#284352}button[aria-pressed=true]{background:#99efe5;color:#102527;border-color:transparent}
#styles button{width:100%;text-align:left}h2{color:#9fb4c4;font-size:13px;font-weight:500;margin:22px 0 9px}
p{font-size:13px;color:#90a5b7;margin:13px 0}#info{color:#dce8f0;font-size:14px;min-height:100px}
#info strong{color:#ffcc84;font-weight:500}#view{position:absolute;bottom:18px;left:50%;transform:translateX(-50%);width:max-content;max-width:100%;justify-content:center}
#view button{font-size:13px;background:#0e1b27c9;color:#eff6fa;padding:6px 12px}
#angle{position:absolute;top:20px;left:24px;pointer-events:none}
hr{border:0;border-top:1px solid #2a3947;margin:22px 0}#error{position:absolute;left:8%;top:45%;color:#ffc478}
@media(max-width:780px){main{display:block;height:auto}section{height:55dvh;position:sticky;top:0;z-index:1}aside{padding:14px 18px;border:0}
h1{font-size:21px;display:inline;margin-left:10px}h2{margin:12px 0 6px}#styles button{width:calc(50% - 4px);font-size:13px;padding:8px}
#view{bottom:8px}#view button{padding:4px 8px}#angle{top:8px;left:10px}}
</style></head><body>
<main><section><canvas id="screen" aria-label="可旋转的三维头颈模型"></canvas>
<b id="angle"></b><div id="error" role="alert"></div>
<nav id="view"><button data-y="0">正面</button><button data-y="-45">左 45°</button><button data-y="45">右 45°</button><button data-y="90">侧面</button><button data-y="180">背面</button><button id="reset">复位</button></nav>
</section><aside><small>FORM / 03</small><h1>三维头型研究</h1>
<p>拖动旋转 · 滚轮缩放 · 双击复位</p>
<h2>表面与排线</h2><nav><button id="skin">贴图</button><button id="clay">粘土白模</button><button id="lines">面部排线</button></nav>
<h2>发型体量</h2><nav id="styles"></nav>
<div id="info"></div><hr><p>模型已嵌入此页，可断网使用。包含私人面部数据，请仅在本机保存。</p>
<p>按 __IPD__ mm 假设瞳距定标。颅顶、后脑、耳廓和颈肩由参数补全。发束用于比较轮廓与露额程度。</p>
</aside></main>
<script>
'use strict';
const $=s=>document.getElementById(s);
const styles=__STYLES__;
const files=__FILES__;
async function boot(){
 const canvas=$('screen'),gl=canvas.getContext("webgl2",{antialias:true,alpha:true});
 if(!gl)throw Error('当前环境未开启 WebGL 2，请在支持硬件加速的浏览器中打开。');
 const vs='#version 300 es\n'+
 'layout(location=0) in vec3 pos;layout(location=1) in vec3 normal;layout(location=2) in vec2 uv;layout(location=3) in vec4 tint;'+
 'out vec3 N;out vec2 U;out vec3 C;uniform vec2 scale;uniform mat3 rot;'+
 'void main(){vec3 p=rot*(pos+vec3(0.,.038,.066));gl_Position=vec4(p.xy*scale,-p.z*3.,1.);N=rot*normal;U=uv;C=tint.rgb;}';
 const fs='#version 300 es\nprecision highp float;in vec3 N;in vec2 U;in vec3 C;out vec4 outColor;'+
 'uniform sampler2D albedo;uniform int mode;uniform vec3 ink;'+
 'void main(){vec3 n=normalize(N),key=normalize(vec3(-.6,.72,.85));'+
 'float d=max(0.,dot(n,key));float r=max(0.,dot(n,normalize(vec3(.8,.5,-.55))));'+
 'float s=pow(max(0.,dot(n,normalize(key+vec3(0.,0.,1.)))),30.);'+
 'vec3 base=mode==0?texture(albedo,U).rgb:(mode==1?vec3(.72,.79,.82):max(vec3(0.),1.055*pow(C,vec3(1./2.4))-.055));'+
 'vec3 lit=base*(.61+.5*d+.09*n.y+.09*r)+vec3(.85,.93,1.)*(s*(mode==2?.14:.05)+r*r*.15);'+
 'outColor=vec4(mode==3?ink:lit,1.);}';
 const program=gl.createProgram();
 for(const [type,src] of [[gl.VERTEX_SHADER,vs],[gl.FRAGMENT_SHADER,fs]]){
  const sh=gl.createShader(type);gl.shaderSource(sh,src);gl.compileShader(sh);
  if(!gl.getShaderParameter(sh,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(sh));
  gl.attachShader(program,sh);
 }
 gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));
 gl.useProgram(program);gl.enable(gl.DEPTH_TEST);
 const uniform=name=>gl.getUniformLocation(program,name);
 const rotLoc=uniform('rot'),scaleLoc=uniform('scale'),modeLoc=uniform('mode'),inkLoc=uniform('ink');
 const gpu=(kind,values)=>{let b=gl.createBuffer();gl.bindBuffer(kind,b);gl.bufferData(kind,values,gl.STATIC_DRAW)};
 // Static, tightly packed primitives exported by this builder. No external requests.
 async function load(text){
  const raw=Uint8Array.from(atob(text),c=>c.charCodeAt(0)),dv=new DataView(raw.buffer);
  const len=dv.getUint32(12,true),meta=JSON.parse(new TextDecoder().decode(raw.subarray(20,20+len))),offset=28+len;
  function chunk(i){let w=meta.bufferViews[i],start=offset+(w.byteOffset||0);return raw.subarray(start,start+w.byteLength)}
  if(meta.images){
   const img=await createImageBitmap(new Blob([chunk(meta.images[0].bufferView)],{type:'image/png'}));
   gl.bindTexture(gl.TEXTURE_2D,gl.createTexture());gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,img);gl.generateMipmap(gl.TEXTURE_2D);img.close();
  }
  return meta.meshes.map(m=>{
   const p=m.primitives[0],vao=gl.createVertexArray();gl.bindVertexArray(vao);
   ['POSITION','NORMAL','TEXCOORD_0','COLOR_0'].forEach((name,i)=>{
    const a=meta.accessors[p.attributes[name]];if(!a)return;
    gpu(gl.ARRAY_BUFFER,chunk(a.bufferView));gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,[3,3,2,4][i],a.componentType,!!a.normalized,0,a.byteOffset||0);
   });
   const idx=meta.accessors[p.indices];gpu(gl.ELEMENT_ARRAY_BUFFER,chunk(idx.bufferView));
   const color=meta.materials?.[p.material]?.pbrMetallicRoughness?.baseColorFactor;
   return mode=>{gl.bindVertexArray(vao);gl.uniform1i(modeLoc,mode);if(color)gl.uniform3fv(inkLoc,color.slice(0,3));gl.drawElements(gl.TRIANGLES,idx.count,idx.componentType,idx.byteOffset||0)};
  });
 }
 let yaw=0,pitch=0,zoom=1,style=2,clay=false,lines=false;
 const models=[];for(let k=0;k<files.length;k++){models.push(await load(files[k]));files[k]=null}
 function paint(){
  const w=canvas.width,h=canvas.height;if(!w||!h)return;
  gl.viewport(0,0,w,h);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  const a=Math.cos(yaw),b=Math.sin(yaw),c=Math.cos(pitch),d=Math.sin(pitch),factor=Math.min(w/.36,h/.47)*zoom*2;
  gl.uniformMatrix3fv(rotLoc,false,[a,b*d,-b*c,0,c,d,b,-a*d,a*c]);gl.uniform2f(scaleLoc,factor/w,factor/h);
  models[0].forEach(fn=>fn(clay?1:0));if(style)models[style+1].forEach(fn=>fn(2));if(lines)models[1].forEach(fn=>fn(3));
  $('angle').textContent='YAW '+Math.round((yaw*180/Math.PI%360+540)%360-180)+'°   /   '+zoom.toFixed(2)+'×';
 }
 function refresh(){
  for(let [key,on] of [['skin',!clay],['clay',clay],['lines',lines]])$(key).setAttribute('aria-pressed',on);
  [...$('styles').children].forEach((el,i)=>el.setAttribute('aria-pressed',i===style));
  let data=styles[style-1];
  $('info').innerHTML=style?'<p><strong>顶部 '+data.top_length_cm+' cm　/　增高 '+Math.round(data.crown_above_shell_mm)+' mm</strong></p>侧区 '+data.clipper_mm+' mm<br>'+data.fringe+'<br>'+data.styling+'<br>'+data.outfit:'<p>隐藏发型，查看面部与颅顶轮廓。</p>';
  paint()
 }
 ['头型基底',...styles.map(s=>s.name)].forEach((name,i)=>{
  let btn=document.createElement('button');btn.textContent='0'+i+'　'+name;btn.onclick=()=>{style=i;refresh()};$('styles').appendChild(btn)
 });
 $('skin').onclick=()=>{clay=false;refresh()};$('clay').onclick=()=>{clay=true;refresh()};$('lines').onclick=()=>{lines=!lines;refresh()};
 document.querySelectorAll('[data-y]').forEach(b=>b.onclick=()=>{yaw=Number(b.dataset.y)*Math.PI/180;pitch=0;paint()});
 canvas.ondblclick=$('reset').onclick=()=>{yaw=pitch=0;zoom=1;paint()};
 let prev=null;canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);prev=[e.clientX,e.clientY]};
 canvas.onpointermove=e=>{if(!prev)return;yaw+=(e.clientX-prev[0])*.009;pitch=Math.max(-1.5,Math.min(1.5,pitch+(e.clientY-prev[1])*.008));prev=[e.clientX,e.clientY];paint()};
 canvas.onlostpointercapture=canvas.onpointercancel=canvas.onpointerup=()=>{prev=null};
 canvas.addEventListener('wheel',e=>{e.preventDefault();zoom=Math.max(.55,Math.min(3.5,zoom*Math.exp(-e.deltaY*.001)));paint()},{passive:false});
 function size(){let k=Math.min(2,devicePixelRatio);canvas.width=Math.round(canvas.clientWidth*k);canvas.height=Math.round(canvas.clientHeight*k);paint()}
 new ResizeObserver(size).observe(canvas);size();refresh();
}
boot().catch(e=>{$('error').textContent=e.message;console.error(e)});
</script></body></html>"""


def viewer(out, stats):
    files = [out / "head_textured.glb", out / "facial_edge_flow.glb"] + [
        out / "hair_3d_variants" / hairname(i) for i in range(4)
    ]
    data = [base64.b64encode(f.read_bytes()).decode("ascii") for f in files]
    html = (
        VIEWER.replace("__FILES__", json.dumps(data))
        .replace("__STYLES__", json.dumps(stats["hairstyles"]))
        .replace("__IPD__", f"{stats['assumed_ipd_mm']:g}")
    )
    (out / "viewer_3d.html").write_text(html, encoding="utf8")


def validate(out, ipd):
    result = {"geometry": {}, "png": {}}
    expected = [
        out / "head_textured.glb",
        out / "head_topology.obj",
        out / "face_478_metric.ply",
        out / "facial_edge_flow.glb",
    ] + [out / "hair_3d_variants" / hairname(i) for i in range(4)]
    for f in expected:
        mesh = trimesh.load(f, force="mesh", process=False)
        if not (
            len(mesh.faces)
            and len(mesh.vertices)
            and np.isfinite(mesh.vertices).all()
            and np.isfinite(mesh.vertex_normals).all()
            and mesh.faces.min() >= 0
            and mesh.faces.max() < len(mesh.vertices)
        ):
            raise ValueError(f"Invalid mesh data in {f.name}")
        mm = f.suffix == ".ply"
        scale = 1 if mm else 1000
        dims = mesh.extents * scale
        assert 80 < dims.max() < 520 and 30 < dims.min()
        line = f.name.startswith("facial_edge")
        rec = {
            "import_vertices": len(mesh.vertices),
            "triangles": len(mesh.faces),
            "bbox_mm": (mesh.bounds * scale).round(3),
            "extents_mm": dims.round(3),
            "finite": True,
        }
        if f.name.startswith("head_"):
            assert mesh.visual.uv is not None and np.isfinite(mesh.visual.uv).all()
            assert mesh.visual.material is not None
            mesh.merge_vertices(merge_tex=True, merge_norm=True)
            assert mesh.is_volume and mesh.euler_number == 2 and mesh.area_faces.min() > 0
            rec.update(
                welded_vertices=len(mesh.vertices),
                euler=mesh.euler_number,
                volume_ml=round(float(mesh.volume * 1e6), 2),
            )
        if mm:
            assert len(mesh.vertices) == 478 and len(mesh.faces) == 918 and mesh.euler_number == 1
            rec["ipd_mm"] = float(np.linalg.norm(mesh.vertices[468] - mesh.vertices[473]))
            assert abs(rec["ipd_mm"] - ipd) < 0.001
        if f.name.startswith("hair_"):
            assert mesh.is_volume and mesh.area_faces.min() > 0
        if line:
            assert len(trimesh.load_scene(f).geometry) == 8
        rec["watertight_after_uv_weld"] = bool(mesh.is_watertight)
        result["geometry"][f.name] = rec
    for name in ["face_texture.png", "render_topology_sheet.png", "render_hair_volumes_3d.png"]:
        with Image.open(out / name) as im:
            im.load()
            assert im.format == "PNG" and min(im.size) >= 1600
            result["png"][name] = im.size
    ast.parse((out / "blender_reconstruct_head.py").read_text(encoding="utf8"))
    assert "map_Kd face_texture.png" in (out / "head_topology.mtl").read_text()
    assert 'getContext("webgl2"' in (out / "viewer_3d.html").read_text(encoding="utf8")
    result["blender_python_syntax"] = "ok"
    dump(out / "validation.json", result)
    return result


def sync_profile(path, out, stats):
    original = path.read_bytes()
    profile = json.loads(original)

    def merge(key, data):
        if key in profile and not isinstance(profile[key], dict):
            raise TypeError(f"Existing {key} is not a JSON object")
        profile.setdefault(key, {}).update(data)

    m = stats["measurements"]
    merge(
        "facial_model",
        dict(
            source=os.path.relpath(out / "facial_anthropometry.json", path.parent).replace(os.sep, "/"),
            views=len(stats["photos"]),
            neutral_views=sum(o["fusion_weight"] > 0 for o in stats["photos"]),
            assumed_ipd_mm=stats["assumed_ipd_mm"],
            basis="多图表面估计，发际线及后脑由模型补全，非骨骼实测",
            **{
                k: m[k]
                for k in (
                    "thirds_percent",
                    "fifths_in_eye_widths",
                    "cheek_jaw_temple_mm",
                    "cheek_jaw_temple_ratio",
                    "length_width",
                    "jaw_mean_deg",
                    "head_width_excluding_ears_mm",
                    "shoulder_in_head_widths",
                )
            },
        ),
    )
    merge(
        "hairstyle_blueprint",
        {
            "note": stats["current_hair_assessment"],
            "recommendation": stats["recommendation"],
            "variants": [
                {
                    k: s[k]
                    for k in ("id", "name", "top_length_cm", "clipper_mm", "fringe", "styling", "outfit")
                }
                for s in stats["hairstyles"]
            ],
        },
    )
    if path.read_bytes() != original:
        raise RuntimeError("Profile changed during update")
    dump(path, profile)
    fresh = json.loads(path.read_bytes())
    for key, val in json.loads(original).items():
        if key not in ("facial_model", "hairstyle_blueprint"):
            assert fresh[key] == val


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--input", "--input-dir", type=Path, required=True)
    cli.add_argument("--output", "--output-dir", type=Path, required=True)
    cli.add_argument(
        "--references", default="", help="preferred view indices in descending order, one-based"
    )
    cli.add_argument("--texture", type=int, help="one-based index, defaults to highest weighted portrait")
    cli.add_argument("--ipd", type=float, default=64, help="assumed interpupillary distance in mm")
    cli.add_argument("--shoulder", type=float, help="shoulder width in cm, overrides profile")
    cli.add_argument("--profile", type=Path, help="optional local JSON file to enrich after validation")
    cli.add_argument("--font", default="msyh.ttc", help="Chinese TrueType font")
    args = cli.parse_args()
    if args.profile:
        args.profile = args.profile.resolve(strict=True)
        if args.shoulder is None:
            args.shoulder = json.loads(args.profile.read_bytes()).get("shoulder_cm")
    if not 35 <= args.ipd <= 95 or (args.shoulder is not None and args.shoulder <= 0):
        cli.error("invalid scale")
    files = sorted(
        p for p in args.input.iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
    )
    refs = [int(x) - 1 for x in args.references.split(",") if x.strip()]
    if (
        not files
        or any(i < 0 or i >= len(files) for i in refs)
        or (args.texture is not None and not 1 <= args.texture <= len(files))
    ):
        cli.error("check input images and one-based reference/texture indices")
    out = args.output.resolve()
    out.mkdir(exist_ok=True, parents=True)
    cache = out / ".cache"
    ImageFont.truetype(args.font, 24)
    c, f = get_assets(cache)
    obs = extract(files, cache)
    p, aligned = fusion(obs, c, refs, args.ipd)
    texid = args.texture - 1 if args.texture else int(np.argmax([o["fusion_weight"] for o in obs]))
    if obs[texid]["fusion_weight"] == 0:
        raise ValueError("Texture source rejected by neutral expression/pose filter")
    surface, f = iris_topology(p, f)
    m, rings = head_surface(surface, f)
    scalp = Scalp(surface, f, rings)
    tex, uv = bake(photo(files[texid]), obs[texid], p, m, out)
    head = textured_mesh(m, len(f), uv, tex)
    ids = edge_paths(m, scalp)
    paths = {key: [np.asarray(m.vertices[r]) for r in group] for key, group in ids.items()}
    hairs = [hairstyle(scalp, i) for i in range(4)]
    export(out, p, f, m, head, ids, hairs)
    stats = report(obs, p, aligned, scalp, m, hairs, args, texid)
    dump(out / "facial_anthropometry.json", stats)
    viewer(out, stats)
    print("Rendering offline proofs...", flush=True)
    annotate(out, head, hairs, paths, p, stats, args.font)
    summary = validate(out, args.ipd)
    if args.profile:
        sync_profile(args.profile, out, stats)
    print(json.dumps(summary, ensure_ascii=False, indent=2, default=lambda arr: arr.tolist()))


if __name__ == "__main__":
    main()
