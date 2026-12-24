"""yard_kit.py — the FPS demo's yard kit: low-poly, flat-coloured pieces, one GLB, each piece one named mesh.

    blender -b --factory-startup -P art/scripts/yard_kit.py -- [--out content/models/yard_kit.glb] [--render DIR]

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

THE PIECE CONTRACT:
  - Metres, +Y up and the front facing -Z in glTF, as kyoten's coordinates are (Blender: Z up, front +Y).
  - A piece's origin is its ground contact, at the centre of its footprint, so a record standing it on the ground places
    it at y 0. The floor's is its walking surface, its slabs below it.
  - Colours are material factors alone, a primitive a material, since kyoten draws no texture until its step 14. Every
    face is UV-mapped by a box projection, one UV unit a metre, so a texture can come later without a remodel.
  - Until kyoten builds colliders from meshes (KYR-10 part 3), each piece collides as the box BOXES gives it, glTF's
    axes: its centre above the origin and its size.

The file's nodes stand the pieces on the floor in a row, so the file itself is a look at the kit.

--render DIR also writes two Cycles renders there, which are not part of the file: `kit.png`, the pieces in a row,
and `yard.png`, a yard laid out from them, seen from a player's eye. They are a preview drawn by Blender, never
kyoten's frame.

Deterministic: no randomness, no clock; two runs write byte-identical files.
"""

import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

# Each piece's collision box until colliders come from meshes, in glTF's axes: (centre's height, size x, y, z).
BOXES = {
    "yard_floor": (-0.1, 20.0, 0.2, 20.0),
    "crate": (0.5, 1.0, 1.0, 1.0),
    "barrel": (0.44, 0.6, 0.88, 0.6),
    "barrel_blue": (0.44, 0.6, 0.88, 0.6),
    "wall": (1.5, 4.0, 3.0, 0.4),
    "pillar": (1.5, 0.8, 3.0, 0.8),
    "barrier": (0.4, 2.0, 0.8, 0.6),
}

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
}


def linear(c):
    """An sRGB channel as the linear value Blender and glTF store."""
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opts = {"out": "content/models/yard_kit.glb", "render": None}
    i = 0
    while i < len(argv):
        key = argv[i].lstrip("-")
        if key not in opts or i + 1 >= len(argv):
            raise SystemExit(f"yard_kit: bad argument {argv[i]!r}")
        opts[key] = argv[i + 1]
        i += 2
    return opts


def make_materials():
    made = {}
    for name in sorted(MATERIALS):
        (r, g, b), rough, metal = MATERIALS[name]
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        bsdf = m.node_tree.nodes["Principled BSDF"]
        bsdf.inputs["Base Color"].default_value = (linear(r), linear(g), linear(b), 1.0)
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metal
        made[name] = m
    return made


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

    def finish(self, materials):
        """The mesh, its normals pointing out and its faces box-projected at one UV unit a metre."""
        bm = self.bm
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        uv = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            n = f.normal
            ax = max(range(3), key=lambda i: (abs(n[i]), -i))
            for loop in f.loops:
                co = loop.vert.co
                if ax == 0:
                    loop[uv].uv = (co.y if n.x > 0 else -co.y, co.z)
                elif ax == 1:
                    loop[uv].uv = (-co.x if n.y > 0 else co.x, co.z)
                else:
                    loop[uv].uv = (co.x, co.y if n.z > 0 else -co.y)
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


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    mats = make_materials()
    meshes = {
        "yard_floor": yard_floor(mats),
        "crate": crate(mats),
        "barrel": barrel(mats, "barrel", "paint_red"),
        "barrel_blue": barrel(mats, "barrel_blue", "paint_blue"),
        "wall": wall(mats),
        "pillar": pillar(mats),
        "barrier": barrier(mats),
    }
    # The row the file stands its pieces in, on the floor, Blender's (x, y).
    row = {"yard_floor": (0.0, 0.0), "wall": (-6.0, 2.0), "pillar": (-3.0, 2.0), "barrier": (-0.5, 2.0),
           "crate": (2.0, 2.0), "barrel": (3.6, 2.0), "barrel_blue": (4.6, 2.0)}
    for name in ("yard_floor", "wall", "pillar", "barrier", "crate", "barrel", "barrel_blue"):
        ob = bpy.data.objects.new(name, meshes[name])
        ob.location = (*row[name], 0.0)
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
        export_tangents=False,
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
    scene, meshes = build()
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
