"""yard_kit.py — the FPS demo's yard kit: low-poly pieces and the pictures they are painted with, one GLB, each piece
one named mesh, and beside it the pictures the yard's own boxes are painted with.

    blender -b --factory-startup -P art/scripts/yard_kit.py -- [--out content/models/yard_kit.glb]
        [--textures content/textures] [--render DIR]

A record places a piece by its mesh's name, as kyoten reads a model's mesh (its content-delivery-tool.md § Decided,
question 35):

    "Mesh": { "model": "models/yard_kit.glb", "mesh": "crate" }

THE PIECES, each a glTF mesh of that name, its size in metres (x by y by z, glTF):
  - `yard_floor`   20 by 0.2 by 20: a hundred 2 m concrete slabs in two tones, over a dark bed seen in the joints
  - `crate`        1 by 1 by 1: a wooden crate, its frame and braces darker than its panels
  - `barrel`       0.6 by 0.88 by 0.6: a red steel drum, three dark bands and a bung
  - `barrel_blue`  the same drum in blue
  - `wall`         4 by 3 by 0.4: a concrete wall, two ribs a side and a darker cap
  - `pillar`       0.8 by 3 by 0.8: a concrete column, its base and cap darker, a yellow band between black ones
  - `barrier`      2 by 0.8 by 0.6: a concrete road barrier, the safety-shape profile
  - `stand`        0.5 by 1.03 by 0.3: a steel foot, a post and the bar a target's plate is hinged on, 1 m up
  - `plate`        0.4 by 0.5 by 0.03: a target's steel plate, painted yellow, its corners cut
  - `gun`          0.05 by 0.2 by 0.3: a pistol, for the player's hand

THE PIECE CONTRACT:
  - Metres, +Y up and the front facing -Z in glTF, as kyoten's coordinates are (Blender: Z up, front +Y).
  - A piece's origin is its ground contact, at the centre of its footprint, so a record standing it on the ground places
    it at y 0. The floor's is its walking surface, its slabs below it; the plate's is its hinge, the middle of its lower
    edge, so turning it about X lays it down; and the gun's is the back of its slide, above the grip.
  - A primitive a material. Each is a colour, and most a grey picture multiplied by it, so one picture serves every tone
    of concrete; the wall's concrete and the crate's boards have a normal map too, and paint and steel one of how rough
    they are. Every face is UV-mapped by a box projection, a picture as many metres wide as `PICTURES` says, the wooden
    frame's turned so its grain runs along each piece.
  - A piece is drawn and collides as the one mesh, so it is modelled closed and with no part the player should walk
    through: a wall and a pillar collide as their triangles, a crate, a drum and a barrier as their convex hull.

The file's nodes stand the pieces on the floor in a row, so the file itself is a look at the kit.

THE PICTURES are painted by this script too, from noise it makes itself, 512 texels square, and each repeats without a
seam. The kit's are inside its file. `slabs` and `planks`, each with its normal map, are written to --textures, and the
yard's records name them in a `Material`, for a box of the engine's own.

--render DIR also writes two Cycles renders there, which are not part of the file: `kit.png`, the pieces in a row,
and `yard.png`, a yard laid out from them, seen from a player's eye. They are a preview drawn by Blender, never
kyoten's frame.

Deterministic: no randomness, no clock; two runs write byte-identical files.
"""

import math
import os
import struct
import sys
import tempfile
import zlib

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

# The materials, by name: an sRGB colour, its roughness and its metalness.
MATERIALS = {
    "wood_light": ((0.70, 0.53, 0.32), 0.80, 0.0),
    "wood_dark": ((0.40, 0.27, 0.15), 0.85, 0.0),
    "paint_red": ((0.66, 0.13, 0.10), 0.45, 0.25),
    "paint_blue": ((0.14, 0.30, 0.58), 0.45, 0.25),
    "paint_yellow": ((0.92, 0.70, 0.08), 0.55, 0.0),
    "metal_dark": ((0.17, 0.17, 0.19), 0.40, 0.85),
    "concrete": ((0.60, 0.60, 0.58), 0.95, 0.0),
    "concrete_dark": ((0.43, 0.43, 0.42), 0.95, 0.0),
    "concrete_light": ((0.74, 0.73, 0.69), 0.92, 0.0),
    "slab_a": ((0.58, 0.58, 0.56), 0.95, 0.0),
    "slab_b": ((0.50, 0.50, 0.48), 0.95, 0.0),
    "joint": ((0.22, 0.22, 0.21), 1.0, 0.0),
    "gun_dark": ((0.12, 0.12, 0.13), 0.55, 0.3),
    "gun_grey": ((0.34, 0.34, 0.35), 0.40, 0.6),
}

# What each is painted with: a grey picture its colour multiplies, a normal map and a picture of how rough it is, None
# where it has none, and how many metres of it a picture covers.
PICTURES = {
    "wood_light": ("boards", "boards_normal", None, 1.0),
    "wood_dark": ("grain", None, None, 1.0),
    "paint_red": (None, None, "scuffs", 1.0),
    "paint_blue": (None, None, "scuffs", 1.0),
    "metal_dark": (None, None, "scuffs", 1.0),
    "concrete": ("concrete", "concrete_normal", None, 2.0),
    "concrete_dark": ("concrete", "concrete_normal", None, 2.0),
    "concrete_light": ("concrete", "concrete_normal", None, 2.0),
    "slab_a": ("concrete", "concrete_normal", None, 2.0),
    "slab_b": ("concrete", "concrete_normal", None, 2.0),
}

# The materials whose picture runs along each face's longest edge, as a board's grain does.
ALONG = {"wood_dark"}


def linear(c):
    """An sRGB channel as the linear value Blender and glTF store."""
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {"out": "content/models/yard_kit.glb", "textures": "content/textures", "render": None}
    i = 0
    while i < len(argv):
        key = argv[i].lstrip("-")
        if key not in opts or i + 1 >= len(argv):
            raise SystemExit(f"yard_kit: bad argument {argv[i]!r}")
        opts[key] = argv[i + 1]
        i += 2
    return opts


# ---- The pictures ----------------------------------------------------------------------------------------------------
#
# Each is painted here from sums of repeating noise, an array a number a texel, so it repeats without a seam and comes
# out the same on each run. Two kinds:
#   - in the kit's own file, read by its materials: `concrete`, `boards` and `grain`, grey, each multiplied by a
#     material's own colour, so one picture serves every tone; `scuffs`, how rough paint and steel are; and a normal
#     map for the two that stand proud of their surface;
#   - beside it in content/textures/, for the yard's boxes, which a record paints: `slabs` and `planks`, the same way.

SIDE = 512


def hashed(x, y, seed):
    """A number from 0 to 1 for each lattice point, the same on every machine: whole numbers alone."""
    h = (x.astype(np.uint32) * np.uint32(374761393) + y.astype(np.uint32) * np.uint32(668265263)
         + np.uint32(seed * 2246822519 & 0xFFFFFFFF))
    h = (h ^ (h >> np.uint32(13))) * np.uint32(1274126177)
    h = h ^ (h >> np.uint32(16))
    return (h & np.uint32(0xFFFF)).astype(np.float64) / 65535.0


def noise(across, down, seed):
    """Smooth noise from 0 to 1 over the picture, `across` by `down` cells of it, repeating at its edges."""
    u = np.arange(SIDE) * across / SIDE
    v = np.arange(SIDE) * down / SIDE
    x0, y0 = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
    fx, fy = u - x0, v - y0
    fx, fy = fx * fx * (3 - 2 * fx), (fy * fy * (3 - 2 * fy))[:, None]
    gx, gy = np.meshgrid(x0 % across, y0 % down)
    hx, hy = np.meshgrid((x0 + 1) % across, (y0 + 1) % down)
    top = hashed(gx, gy, seed) * (1 - fx) + hashed(hx, gy, seed) * fx
    low = hashed(gx, hy, seed) * (1 - fx) + hashed(hx, hy, seed) * fx
    return top * (1 - fy) + low * fy


def layered(across, down, seed, layers=5, fade=0.5):
    """`layers` of noise, each twice as fine as the one before and `fade` as strong, from 0 to 1."""
    out, strength, total = np.zeros((SIDE, SIDE)), 1.0, 0.0
    for k in range(layers):
        out += noise(across << k, down << k, seed + k) * strength
        total += strength
        strength *= fade
    return out / total


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def seams(count, width, axis):
    """1 on the lines that cut the picture into `count` along `axis`, 0 down and 1 across, `width` of a part wide; 0
    elsewhere."""
    at = (np.arange(SIDE) + 0.5) * count / SIDE
    off = np.minimum(at % 1.0, 1.0 - at % 1.0)
    line = 1.0 - step(width * 0.35, width, off)
    return np.repeat(line[:, None], SIDE, axis=1) if axis == 0 else np.repeat(line[None, :], SIDE, axis=0)


def part(count, axis, seed):
    """A number from 0 to 1 for each of the `count` parts along `axis`."""
    k = (np.arange(SIDE) * count // SIDE).astype(np.int64)
    n = hashed(k, np.zeros_like(k), seed)
    return np.repeat(n[:, None], SIDE, axis=1) if axis == 0 else np.repeat(n[None, :], SIDE, axis=0)


def concrete():
    """Cast concrete, 2 m of it: broad stains, fine sand, and pits left by air. Its tone, and its height in metres."""
    broad, sand = layered(3, 3, 11), layered(32, 32, 23, layers=4, fade=0.8)
    pits = step(0.80, 0.90, noise(40, 40, 31)) * step(0.35, 0.65, noise(7, 7, 37))
    tone = 0.90 + (broad - 0.5) * 0.22 + (sand - 0.5) * 0.14 - pits * 0.24
    return tone, (sand - 0.5) * 0.0022 - pits * 0.0040 + (broad - 0.5) * 0.004


def wooden(boards, gaps=1.0):
    """1 m of wood, its grain across the picture, in `boards` boards one under another, or one piece where that is 1, and
    how open the gaps between them are, 1 for bare boards."""
    shift = part(boards, 0, 71) if boards > 1 else np.zeros((SIDE, SIDE))
    bend = (layered(2, 4, 41, layers=3) - 0.5) * 0.5
    down = (np.arange(SIDE) / SIDE)[:, None]
    rings = 0.5 + 0.5 * np.sin(2 * math.pi * (down * 14 + bend * 3 + np.round(shift * 9)))
    fibre = layered(4, 128, 53, layers=2)
    tone = 0.86 + (rings - 0.5) * 0.16 + (fibre - 0.5) * 0.26 + (shift - 0.5) * 0.16
    high = (fibre - 0.5) * 0.0012 + (rings - 0.5) * 0.0008
    if boards > 1:
        gap = seams(boards, 0.045, 0) * gaps
        tone, high = tone * (1 - gap * 0.62), high - gap * 0.006
    return tone, high


def slabs():
    """2 m of paving, four slabs to it, each its own tone, sand in the joints."""
    tone, high = concrete()
    joint = np.maximum(seams(2, 0.022, 0), seams(2, 0.022, 1))
    each = hashed(np.repeat((np.arange(SIDE) * 2 // SIDE)[None, :], SIDE, axis=0),
                  np.repeat((np.arange(SIDE) * 2 // SIDE)[:, None], SIDE, axis=1), 97)
    return (tone + (each - 0.5) * 0.10) * (1 - joint * 0.55), high - joint * 0.008


def scuffs():
    """How rough paint and steel are, 1 m of it: worn smooth in patches, rougher where it is scratched."""
    worn = layered(4, 4, 131, layers=4)
    scratch = step(0.72, 0.86, layered(3, 96, 149, layers=2)) * step(0.45, 0.7, noise(5, 5, 151))
    return np.clip(0.62 + (worn - 0.5) * 0.5 + scratch * 0.3, 0.0, 1.0)


def bumps(high, metres):
    """The normal map of `high`, heights in metres of a picture `metres` across: glTF's, green up the picture."""
    texel = metres / SIDE
    across = (np.roll(high, -1, axis=1) - np.roll(high, 1, axis=1)) / (2 * texel)
    up = (np.roll(high, 1, axis=0) - np.roll(high, -1, axis=0)) / (2 * texel)
    n = np.stack([-across, -up, np.ones_like(high)], axis=-1)
    return n / np.sqrt((n * n).sum(axis=-1, keepdims=True)) * 0.5 + 0.5


def png(values):
    """An 8-bit PNG of `values` from 0 to 1, grey, or red, green and blue: each row's filter the one whose bytes are
    smallest, as libpng picks one."""
    px = np.floor(np.clip(values, 0.0, 1.0) * 255.0 + 0.5).astype(np.int16)
    wide = 1 if px.ndim == 2 else px.shape[2]
    px = px.reshape(px.shape[0], -1)
    left = np.pad(px, ((0, 0), (wide, 0)))[:, :-wide]
    above = np.pad(px, ((1, 0), (0, 0)))[:-1]
    corner = np.pad(above, ((0, 0), (wide, 0)))[:, :-wide]
    guess = left + above - corner
    da, db, dc = np.abs(guess - left), np.abs(guess - above), np.abs(guess - corner)
    paeth = np.where((da <= db) & (da <= dc), left, np.where(db <= dc, above, corner))
    tries = np.stack([px, px - left, px - above, px - (left + above) // 2, px - paeth]).astype(np.uint8)
    cost = np.abs(tries.astype(np.int8).astype(np.int64)).sum(axis=2).argmin(axis=0)
    rows = b"".join(bytes([k]) + tries[k, y].tobytes() for y, k in enumerate(cost))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    head = struct.pack(">IIBBBBB", px.shape[1] // wide, px.shape[0], 8, 0 if wide == 1 else 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b""))


def mean_light(tone):
    """The mean of a grey picture as light, linear, which its materials' colours are divided by."""
    c = np.floor(np.clip(tone, 0.0, 1.0) * 255.0 + 0.5) / 255.0
    return float(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).mean())


def write(folder, name, data):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name + ".png")
    with open(path, "wb") as f:
        f.write(data)
    return path


def paint_kit(folder):
    """The kit's own pictures written to `folder` and loaded, and what each grey one's colours are divided by."""
    cast, cast_high = concrete()
    wood, wood_high = wooden(5)
    grain, _ = wooden(1)
    rough = scuffs()
    # Read as glTF reads it, how rough in green and how metallic in blue: all of it, so a material's own number is it.
    packed = np.stack([np.ones_like(rough), rough, np.ones_like(rough)], axis=-1)
    images = {}
    for name, values, colours in (("concrete", cast, True), ("concrete_normal", bumps(cast_high, 2.0), False),
                                  ("boards", wood, True), ("boards_normal", bumps(wood_high, 1.0), False),
                                  ("grain", grain, True), ("scuffs", packed, False)):
        image = bpy.data.images.load(write(folder, name, png(values)))
        image.name = name
        image.colorspace_settings.name = "sRGB" if colours else "Non-Color"
        images[name] = image
    means = {"concrete": mean_light(cast), "boards": mean_light(wood), "grain": mean_light(grain),
             "scuffs": float(rough.mean())}
    return images, means


def paint_boxes(folder):
    """The pictures the yard's records name, for the engine's own boxes."""
    paved, paved_high = slabs()
    # Painted over, so its gaps are half full.
    wood, wood_high = wooden(4, gaps=0.5)
    write(folder, "slabs", png(paved))
    write(folder, "slabs_normal", png(bumps(paved_high, 2.0)))
    write(folder, "planks", png(wood))
    write(folder, "planks_normal", png(bumps(wood_high, 1.0)))


def make_materials(images, means):
    made = {}
    for name in sorted(MATERIALS):
        (r, g, b), rough, metal = MATERIALS[name]
        tone, normal, worn, _ = PICTURES.get(name, (None, None, None, 1.0))
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nodes, links = m.node_tree.nodes, m.node_tree.links
        bsdf = nodes["Principled BSDF"]
        colour = (linear(r), linear(g), linear(b), 1.0)

        def picture(of):
            node = nodes.new("ShaderNodeTexImage")
            node.image = images[of]
            return node.outputs["Color"]

        def times(value, by, into):
            node = nodes.new("ShaderNodeMath")
            node.operation = "MULTIPLY"
            links.new(value, node.inputs[0])
            node.inputs[1].default_value = by
            links.new(node.outputs[0], into)

        if tone is None:
            bsdf.inputs["Base Color"].default_value = colour
        else:
            # Multiplied as glTF's `baseColorFactor` is, and made as light, on the whole, as the colour alone.
            node = nodes.new("ShaderNodeMix")
            node.data_type, node.blend_type = "RGBA", "MULTIPLY"
            node.inputs[0].default_value = 1.0
            links.new(picture(tone), node.inputs[6])
            node.inputs[7].default_value = (*(min(1.0, c / means[tone]) for c in colour[:3]), 1.0)
            links.new(node.outputs[2], bsdf.inputs["Base Color"])
        if normal is not None:
            node = nodes.new("ShaderNodeNormalMap")
            links.new(picture(normal), node.inputs["Color"])
            links.new(node.outputs["Normal"], bsdf.inputs["Normal"])
        if worn is None:
            bsdf.inputs["Roughness"].default_value = rough
            bsdf.inputs["Metallic"].default_value = metal
        else:
            node = nodes.new("ShaderNodeSeparateColor")
            links.new(picture(worn), node.inputs[0])
            times(node.outputs[1], min(1.0, rough / means[worn]), bsdf.inputs["Roughness"])
            times(node.outputs[2], metal, bsdf.inputs["Metallic"])
        made[name] = m
    return made


def along(points):
    """The UVs `points` turned so the face's longest edge runs across the picture."""
    edges = [points[(k + 1) % len(points)] - points[k] for k in range(len(points))]
    longest = max(range(len(edges)), key=lambda k: (round(edges[k].length, 5), -k))
    d = edges[longest].normalized()
    return [Vector((p.x * d.x + p.y * d.y, p.y * d.x - p.x * d.y)) for p in points]


class Piece:
    """One mesh being built: a bmesh, and the materials its faces name, in the order they were first used."""

    def __init__(self, name):
        self.name = name
        self.bm = bmesh.new()
        self.materials = []

    def index(self, material):
        if material not in self.materials:
            self.materials.append(material)
        return self.materials.index(material)

    def paint(self, before, material, smooth=False):
        """Every face made since `before` given `material`."""
        i = self.index(material)
        for f in self.bm.faces:
            if f not in before:
                f.material_index = i
                f.smooth = smooth

    def face(self, verts, outward):
        """A face of `verts`, wound so its normal points along `outward`."""
        n = Vector((0.0, 0.0, 0.0))
        for k in range(len(verts)):
            a, b = verts[k].co, verts[(k + 1) % len(verts)].co
            n += Vector(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
        self.bm.faces.new(tuple(verts) if n.dot(outward) >= 0.0 else tuple(reversed(verts)))

    def chamfered(self, material, place, half, bevel):
        """A box of half-extents `half` placed by the matrix `place`, its edges chamfered by `bevel`: each corner three
        vertices, one on each face it meets, so the box is its six faces, twelve edge strips and eight corner
        triangles. Every vertex and face is made here, in a fixed order, and nothing is removed, so two runs give the
        same mesh."""
        before = set(self.bm.faces)
        centre = place @ Vector((0.0, 0.0, 0.0))
        corners = [(sx, sy, sz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        v = {}
        for c in corners:
            for a in range(3):
                co = [c[i] * (half[i] if i == a else half[i] - bevel) for i in range(3)]
                v[(c, a)] = self.bm.verts.new(place @ Vector(co))

        def out(vs):
            return sum((x.co for x in vs), Vector((0.0, 0.0, 0.0))) / len(vs) - centre

        def ring(vs):
            # The four vertices of a flat face, in order round it, from their two free coordinates' signs.
            return [vs[0], vs[1], vs[3], vs[2]]

        for a in range(3):
            for s in (-1, 1):
                vs = [v[(c, a)] for c in corners if c[a] == s]
                self.face(ring(vs), out(vs))
        for e in range(3):
            a, b = [i for i in range(3) if i != e]
            for sa in (-1, 1):
                for sb in (-1, 1):
                    cs = [c for c in corners if c[a] == sa and c[b] == sb]
                    vs = [v[(cs[0], a)], v[(cs[1], a)], v[(cs[1], b)], v[(cs[0], b)]]
                    self.face(vs, out(vs))
        for c in corners:
            vs = [v[(c, 0)], v[(c, 1)], v[(c, 2)]]
            self.face(vs, out(vs))
        self.paint(before, material)

    def plain(self, material, place, half):
        """A box of half-extents `half` placed by the matrix `place`, its eight corners shared by its six faces."""
        before = set(self.bm.faces)
        centre = place @ Vector((0.0, 0.0, 0.0))
        corners = [(sx, sy, sz) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        v = {c: self.bm.verts.new(place @ Vector([c[i] * half[i] for i in range(3)])) for c in corners}
        for a in range(3):
            for s in (-1, 1):
                vs = [v[c] for c in corners if c[a] == s]
                vs = [vs[0], vs[1], vs[3], vs[2]]
                self.face(vs, sum((x.co for x in vs), Vector((0.0, 0.0, 0.0))) / 4 - centre)
        self.paint(before, material)

    def box(self, material, x0, x1, y0, y1, z0, z1, bevel=0.0):
        """An axis-aligned box, Blender's axes, its edges chamfered by `bevel`."""
        place = Matrix.Translation(Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)))
        half = ((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2)
        if bevel > 0.0:
            self.chamfered(material, place, half, bevel)
        else:
            self.plain(material, place, half)

    def turned_box(self, material, centre, size, axis, angle, bevel=0.0):
        """A box of `size` turned by `angle` about `axis` ('X', 'Y' or 'Z') through `centre`."""
        place = Matrix.Translation(Vector(centre)) @ Matrix.Rotation(angle, 4, axis)
        half = tuple(s / 2 for s in size)
        if bevel > 0.0:
            self.chamfered(material, place, half, bevel)
        else:
            self.plain(material, place, half)

    def ring(self, r, z, segs):
        return [self.bm.verts.new((r * math.cos(2 * math.pi * k / segs), r * math.sin(2 * math.pi * k / segs), z))
                for k in range(segs)]

    def band(self, a, b, flip=False):
        """Quads joining two rings of the same count."""
        n = len(a)
        for k in range(n):
            q = (a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])
            self.bm.faces.new(tuple(reversed(q)) if flip else q)

    def cylinder(self, material, r, z0, z1, segs, x=0.0, y=0.0):
        """A capped cylinder about the vertical, its side smooth."""
        before = set(self.bm.faces)
        lo = self.ring(r, z0, segs)
        hi = self.ring(r, z1, segs)
        for v in lo + hi:
            v.co.x += x
            v.co.y += y
        self.band(lo, hi)
        side = set(self.bm.faces) - before
        self.bm.faces.new(tuple(reversed(lo)))
        self.bm.faces.new(tuple(hi))
        self.paint(before, material)
        for f in side:
            f.smooth = True

    def tube(self, material, r_out, r_in, z0, z1, segs):
        """A ring of steel: an outer and an inner wall, joined top and bottom, its walls smooth."""
        before = set(self.bm.faces)
        ob, ot = self.ring(r_out, z0, segs), self.ring(r_out, z1, segs)
        ib, it = self.ring(r_in, z0, segs), self.ring(r_in, z1, segs)
        self.band(ob, ot)
        self.band(ib, it, flip=True)
        walls = set(self.bm.faces) - before
        self.band(ot, it)
        self.band(ib, ob)
        self.paint(before, material)
        for f in walls:
            f.smooth = True

    def prism(self, material, profile, x0, x1):
        """A profile in Blender's (y, z) plane run along x from `x0` to `x1`, its ends capped."""
        before = set(self.bm.faces)
        a = [self.bm.verts.new((x0, y, z)) for (y, z) in profile]
        b = [self.bm.verts.new((x1, y, z)) for (y, z) in profile]
        self.band(a, b)
        self.bm.faces.new(tuple(reversed(a)))
        self.bm.faces.new(tuple(b))
        self.paint(before, material)

    def cut(self, material, outline, y0, y1):
        """An outline in Blender's (x, z) plane, cut from a sheet that runs from `y0` to `y1`, its faces flat."""
        before = set(self.bm.faces)
        a = [self.bm.verts.new((x, y0, z)) for (x, z) in outline]
        b = [self.bm.verts.new((x, y1, z)) for (x, z) in outline]
        self.band(a, b)
        self.bm.faces.new(tuple(reversed(a)))
        self.bm.faces.new(tuple(b))
        self.paint(before, material)

    def finish(self, materials):
        """The mesh, its normals pointing out and its faces box-projected, each at its picture's own size."""
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            n = f.normal
            ax = max(range(3), key=lambda i: (abs(n[i]), -i))
            points = []
            for loop in f.loops:
                co = loop.vert.co
                if ax == 0:
                    points.append(Vector((co.y if n.x > 0 else -co.y, co.z)))
                elif ax == 1:
                    points.append(Vector((-co.x if n.y > 0 else co.x, co.z)))
                else:
                    points.append(Vector((co.x, co.y if n.z > 0 else -co.y)))
            material = self.materials[f.material_index]
            if material in ALONG:
                points = along(points)
            metres = PICTURES[material][3] if material in PICTURES else 1.0
            for loop, at in zip(f.loops, points):
                loop[uv].uv = at / metres
        # In triangles, once every face has its UVs: a normal map needs tangents, which Blender makes of none larger than
        # four sides.
        bmesh.ops.triangulate(bm, faces=bm.faces)
        me = bpy.data.meshes.new(self.name)
        bm.to_mesh(me)
        bm.free()
        for m in self.materials:
            me.materials.append(materials[m])
        return me


def yard_floor(mats):
    p = Piece("yard_floor")
    p.box("joint", -10.0, 10.0, -10.0, 10.0, -0.2, -0.03)
    for i in range(10):
        for j in range(10):
            x0, y0 = -10.0 + 2.0 * i + 0.02, -10.0 + 2.0 * j + 0.02
            tone = "slab_b" if (i * 7 + j * 13) % 5 == 0 or (i + 2 * j) % 7 == 3 else "slab_a"
            p.box(tone, x0, x0 + 1.96, y0, y0 + 1.96, -0.15, 0.0, bevel=0.015)
    return p.finish(mats)


def crate(mats):
    p = Piece("crate")
    t, h = 0.09, 0.5
    p.box("wood_light", -h + 0.03, h - 0.03, -h + 0.03, h - 0.03, 0.03, 1.0 - 0.03)
    for y in (-h, h - t):
        for z in (0.0, 1.0 - t):
            p.box("wood_dark", -h, h, y, y + t, z, z + t, bevel=0.012)
    for x in (-h, h - t):
        for z in (0.0, 1.0 - t):
            p.box("wood_dark", x, x + t, -h + t, h - t, z, z + t, bevel=0.012)
    for x in (-h, h - t):
        for y in (-h, h - t):
            p.box("wood_dark", x, x + t, y, y + t, t, 1.0 - t, bevel=0.012)
    diag = math.sqrt(2.0) * (1.0 - 2 * t)
    for (cx, cy, axis, size) in ((0.0, h - 0.018, "Y", (diag, 0.025, 0.08)), (0.0, -h + 0.018, "Y", (diag, 0.025, 0.08)),
                                 (h - 0.018, 0.0, "X", (0.025, diag, 0.08)), (-h + 0.018, 0.0, "X", (0.025, diag, 0.08))):
        p.turned_box("wood_dark", (cx, cy, 0.5), size, axis, math.pi / 4, bevel=0.006)
    return p.finish(mats)


def barrel(mats, name, paint):
    p = Piece(name)
    segs = 24
    p.cylinder(paint, 0.285, 0.02, 0.86, segs)
    for (z0, z1) in ((0.0, 0.04), (0.28, 0.32), (0.56, 0.60), (0.84, 0.88)):
        p.tube("metal_dark", 0.30, 0.27, z0, z1, segs)
    p.cylinder("metal_dark", 0.035, 0.86, 0.875, 12, x=0.15)
    return p.finish(mats)


def wall(mats):
    p = Piece("wall")
    p.box("concrete", -2.0, 2.0, -0.15, 0.15, 0.0, 2.85, bevel=0.02)
    p.box("concrete_dark", -2.0, 2.0, -0.2, 0.2, 2.85, 3.0, bevel=0.02)
    for x in (-1.0, 1.0):
        for (y0, y1) in ((0.15, 0.19), (-0.19, -0.15)):
            p.box("concrete", x - 0.125, x + 0.125, y0, y1, 0.0, 2.85, bevel=0.01)
    return p.finish(mats)


def pillar(mats):
    p = Piece("pillar")
    p.box("concrete_dark", -0.4, 0.4, -0.4, 0.4, 0.0, 0.3, bevel=0.02)
    p.box("concrete", -0.3, 0.3, -0.3, 0.3, 0.3, 2.8, bevel=0.015)
    p.box("concrete_dark", -0.4, 0.4, -0.4, 0.4, 2.8, 3.0, bevel=0.02)
    p.box("metal_dark", -0.31, 0.31, -0.31, 0.31, 0.50, 0.55)
    p.box("paint_yellow", -0.31, 0.31, -0.31, 0.31, 0.55, 0.75)
    p.box("metal_dark", -0.31, 0.31, -0.31, 0.31, 0.75, 0.80)
    return p.finish(mats)


def barrier(mats):
    p = Piece("barrier")
    profile = [(-0.30, 0.0), (0.30, 0.0), (0.30, 0.08), (0.19, 0.33), (0.075, 0.80), (-0.075, 0.80), (-0.19, 0.33),
               (-0.30, 0.08)]
    p.prism("concrete_light", profile, -1.0, 1.0)
    return p.finish(mats)


def stand(mats):
    p = Piece("stand")
    p.box("metal_dark", -0.25, 0.25, -0.15, 0.15, 0.0, 0.04, bevel=0.008)
    p.box("metal_dark", -0.03, 0.03, -0.03, 0.03, 0.04, 0.97)
    p.box("metal_dark", -0.21, 0.21, -0.03, 0.03, 0.97, 1.03, bevel=0.008)
    return p.finish(mats)


def plate(mats):
    p = Piece("plate")
    w, h, c = 0.20, 0.50, 0.08
    p.cut("paint_yellow", [(-w, 0.0), (w, 0.0), (w, h - c), (w - c, h), (-w + c, h), (-w, h - c)], -0.015, 0.015)
    return p.finish(mats)


def gun(mats):
    p = Piece("gun")
    p.box("gun_grey", -0.018, 0.018, 0.0, 0.28, 0.0, 0.045, bevel=0.005)
    p.box("gun_dark", -0.016, 0.016, 0.01, 0.25, -0.03, 0.0, bevel=0.003)
    p.box("gun_dark", -0.008, 0.008, 0.28, 0.295, 0.012, 0.030, bevel=0.002)
    p.turned_box("gun_dark", (0.0, 0.025, -0.085), (0.034, 0.055, 0.12), "X", math.radians(-14), bevel=0.006)
    p.box("gun_dark", -0.005, 0.005, 0.058, 0.115, -0.060, -0.053)
    p.box("gun_dark", -0.005, 0.005, 0.108, 0.115, -0.053, -0.030)
    p.box("gun_dark", -0.003, 0.003, 0.074, 0.081, -0.050, -0.030)
    p.box("gun_dark", -0.003, 0.003, 0.262, 0.272, 0.045, 0.056)
    for x in (-0.010, 0.006):
        p.box("gun_dark", x, x + 0.004, 0.008, 0.018, 0.045, 0.056)
    return p.finish(mats)


def build(pictures):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    mats = make_materials(*paint_kit(pictures))
    meshes = {
        "yard_floor": yard_floor(mats),
        "crate": crate(mats),
        "barrel": barrel(mats, "barrel", "paint_red"),
        "barrel_blue": barrel(mats, "barrel_blue", "paint_blue"),
        "wall": wall(mats),
        "pillar": pillar(mats),
        "barrier": barrier(mats),
        "stand": stand(mats),
        "plate": plate(mats),
        "gun": gun(mats),
    }
    # The row the file stands its pieces in, on the floor, Blender's (x, y).
    row = {"yard_floor": (0.0, 0.0), "wall": (-6.0, 2.0), "pillar": (-3.0, 2.0), "barrier": (-0.5, 2.0),
           "crate": (2.0, 2.0), "barrel": (3.6, 2.0), "barrel_blue": (4.6, 2.0),
           "stand": (5.8, 2.0), "plate": (5.8, 2.0), "gun": (7.0, 2.0)}
    # Off the floor: the plate on its hinge, and the gun as high as a hand holds it.
    raised = {"plate": 1.0, "gun": 1.2}
    for name in ("yard_floor", "wall", "pillar", "barrier", "crate", "barrel", "barrel_blue", "stand", "plate", "gun"):
        ob = bpy.data.objects.new(name, meshes[name])
        ob.location = (*row[name], raised.get(name, 0.0))
        scene.collection.objects.link(ob)
    return scene, meshes


def export_glb(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=os.path.abspath(path),
        export_format="GLB",
        use_active_scene=True,
        export_yup=True,
        export_apply=True,
        export_normals=True,
        export_tangents=True,
        export_image_format="AUTO",
        export_texcoords=True,
        export_attributes=False,
        export_vertex_color="NONE",
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
        export_animations=False,
        export_extras=False,
    )


def place(scene, meshes, name, x, y, turn=0.0, tag=""):
    ob = bpy.data.objects.new(f"{name}{tag}", meshes[name])
    ob.location = (x, y, 0.0)
    ob.rotation_euler = (0.0, 0.0, turn)
    scene.collection.objects.link(ob)
    return ob


def look(scene, at, frm, lens):
    cam_data = bpy.data.cameras.new("preview")
    cam_data.lens = lens
    cam = bpy.data.objects.new("preview", cam_data)
    cam.location = frm
    d = Vector(at) - Vector(frm)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def render_setup(scene):
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.42, 0.58, 0.85, 1.0)
    bg.inputs[1].default_value = 0.9
    scene.world = world
    sun_data = bpy.data.lights.new("sun", "SUN")
    sun_data.energy = 3.5
    sun_data.angle = math.radians(2.0)
    sun = bpy.data.objects.new("sun", sun_data)
    sun.rotation_euler = (math.radians(50.0), math.radians(10.0), math.radians(35.0))
    scene.collection.objects.link(sun)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 96
    scene.cycles.seed = 0
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"


def render(scene, path):
    scene.render.filepath = os.path.abspath(path)
    bpy.ops.render.render(write_still=True)


def yard_layout(scene, meshes):
    """A yard laid out from the kit for the preview: walls round a 20 m floor, a pillar at each corner, cover inside."""
    for ob in list(scene.collection.objects):
        if ob.type == "MESH" and ob.name != "yard_floor":
            bpy.data.objects.remove(ob)
    n = 0
    for k in range(5):
        c = -8.0 + 4.0 * k
        for (x, y, turn) in ((c, 9.8, 0.0), (c, -9.8, 0.0), (9.8, c, math.pi / 2), (-9.8, c, math.pi / 2)):
            place(scene, meshes, "wall", x, y, turn, tag=f".{n}")
            n += 1
    for (x, y) in ((9.6, 9.6), (-9.6, 9.6), (9.6, -9.6), (-9.6, -9.6), (0.0, 9.6)):
        place(scene, meshes, "pillar", x, y, tag=f".{n}")
        n += 1
    cover = [("crate", 3.0, 3.0, 0.0), ("crate", 4.05, 3.0, 0.1), ("crate", 3.4, 4.1, -0.2),
             ("barrel", 2.4, 4.2, 0.0), ("barrel_blue", 2.0, 3.6, 0.0), ("barrel", 4.8, 4.4, 0.3),
             ("barrier", -3.0, 1.0, 0.0), ("barrier", -5.1, 1.4, 0.35), ("barrier", -1.0, -4.0, -0.2),
             ("crate", -5.0, -5.0, 0.4), ("barrel_blue", -4.0, -5.6, 0.0), ("crate", 6.5, -3.0, 0.0),
             ("barrel", 6.5, -1.9, 0.0), ("pillar", -2.0, 5.5, 0.0), ("pillar", 2.0, -6.0, 0.0)]
    for (name, x, y, turn) in cover:
        place(scene, meshes, name, x, y, turn, tag=f".{n}")
        n += 1
    stacked = place(scene, meshes, "crate", 3.4, 3.4, 0.25, tag=f".{n}")
    stacked.location.z = 1.0


def main():
    opts = parse_args()
    paint_boxes(opts["textures"])
    # The kit's own pictures go into its file as they are written here, and are kept nowhere else.
    with tempfile.TemporaryDirectory() as pictures:
        scene, meshes = build(pictures)
        export_glb(opts["out"])
        if opts["render"]:
            render_setup(scene)
            look(scene, at=(-0.6, 2.0, 0.7), frm=(4.5, -7.5, 4.0), lens=32)
            render(scene, os.path.join(opts["render"], "kit.png"))
            yard_layout(scene, meshes)
            bpy.data.objects.remove(scene.camera)
            look(scene, at=(1.0, 4.0, 1.0), frm=(-6.5, -8.0, 1.6), lens=24)
            render(scene, os.path.join(opts["render"], "yard.png"))


main()
