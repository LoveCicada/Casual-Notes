"""Build a mid-poly 2024 Han DM-i Honor sedan in Blender 5.2 from official dimensions.

Run:
  D:\\soft\\blender\\blender.exe --background --python scripts/build_byd_han_dmi.py

Reference photos live in references/han_dmi/ (local proportion study only, not exported).
This is a lofted study of the 2022-facelift / 2024 Honor body, not factory CAD.
"""

from __future__ import annotations

import math
from pathlib import Path

import bpy


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output" / "byd_han_dmi"
VIEWS = OUTPUT / "views"
REFS = ROOT / "references" / "han_dmi"
BLEND_PATH = OUTPUT / "byd_han_dmi.blend"
GLB_PATH = OUTPUT / "byd_han_dmi.glb"
PREVIEW_PATH = OUTPUT / "preview.png"

# 2024 Han DM-i Honor — manufacturer specs (metres)
LENGTH = 4.975
WHEELBASE = 2.920
WIDTH = 1.910
HEIGHT = 1.495
FRONT_TRACK = 1.640
REAR_TRACK = 1.640
FRONT_OVERHANG = 0.930
REAR_OVERHANG = LENGTH - WHEELBASE - FRONT_OVERHANG  # 1.125
HALF_W = WIDTH * 0.5  # 0.955
AXLE_F = -WHEELBASE * 0.5  # -1.460
AXLE_R = WHEELBASE * 0.5  # 1.460
NOSE = AXLE_F - FRONT_OVERHANG  # -2.390
TAIL = AXLE_R + REAR_OVERHANG  # 2.585

# 245/45 R19
TIRE_R = (19 * 25.4 + 2 * 245 * 0.45) / 2000.0  # ~0.352
TIRE_W = 0.245
RIM_R = 19 * 0.0254 * 0.5


def clear_scene() -> None:
    if bpy.ops.object.mode_set.poll():
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for coll in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.cameras,
        bpy.data.lights,
        bpy.data.curves,
        bpy.data.images,
    ):
        for block in list(coll):
            if block.users == 0:
                coll.remove(block)


def new_collection(name: str, parent: bpy.types.Collection | None = None) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(col)
    return col


def link_exclusive(obj: bpy.types.Object, collection: bpy.types.Collection) -> None:
    for col in list(obj.users_collection):
        col.objects.unlink(obj)
    collection.objects.link(obj)


def add_mesh(
    name: str,
    verts: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
    collection: bpy.types.Collection,
    smooth: bool = True,
) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
    return obj


def add_box(
    name: str,
    size: tuple[float, float, float],
    location: tuple[float, float, float],
    collection: bpy.types.Collection,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    sx, sy, sz = (size[0] * 0.5, size[1] * 0.5, size[2] * 0.5)
    verts = [
        (-sx, -sy, -sz),
        (sx, -sy, -sz),
        (sx, sy, -sz),
        (-sx, sy, -sz),
        (-sx, -sy, sz),
        (sx, -sy, sz),
        (sx, sy, sz),
        (-sx, sy, sz),
    ]
    faces = [
        (0, 1, 2, 3),
        (4, 7, 6, 5),
        (0, 4, 5, 1),
        (1, 5, 6, 2),
        (2, 6, 7, 3),
        (3, 7, 4, 0),
    ]
    obj = add_mesh(name, verts, faces, collection)
    obj.location = location
    obj.rotation_euler = rotation
    return obj


def primitive_to_collection(obj: bpy.types.Object, collection: bpy.types.Collection, name: str) -> bpy.types.Object:
    obj.name = name
    if obj.data is not None:
        obj.data.name = name
    link_exclusive(obj, collection)
    return obj


def shade_smooth(obj: bpy.types.Object, angle_deg: float = 40.0) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    try:
        bpy.ops.object.shade_auto_smooth(angle=math.radians(angle_deg))
    except Exception:
        bpy.ops.object.shade_smooth()


def apply_all_modifiers(obj: bpy.types.Object) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if bpy.ops.object.mode_set.poll():
        bpy.ops.object.mode_set(mode="OBJECT")
    for mod in list(obj.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception as exc:
            print(f"WARN: could not apply modifier {mod.name} on {obj.name}: {exc}")


def _find_node(node_tree: bpy.types.NodeTree, bl_idname: str) -> bpy.types.Node | None:
    for node in node_tree.nodes:
        if node.bl_idname == bl_idname:
            return node
    return None


def _set_input(bsdf: bpy.types.Node, name: str, value) -> None:
    sock = bsdf.inputs.get(name)
    if sock is not None:
        sock.default_value = value


def make_material(name: str, **kwargs) -> bpy.types.Material:
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = _find_node(nt, "ShaderNodeBsdfPrincipled")
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        out = _find_node(nt, "ShaderNodeOutputMaterial")
        if out is not None:
            nt.links.new(bsdf.outputs[0], out.inputs[0])
    color = kwargs.get("color", (0.8, 0.8, 0.8, 1.0))
    if len(color) == 3:
        color = (*color, 1.0)
    _set_input(bsdf, "Base Color", color)
    _set_input(bsdf, "Metallic", kwargs.get("metallic", 0.0))
    _set_input(bsdf, "Roughness", kwargs.get("roughness", 0.4))
    _set_input(bsdf, "Specular IOR Level", kwargs.get("specular", 0.5))
    _set_input(bsdf, "Coat Weight", kwargs.get("coat", 0.0))
    _set_input(bsdf, "Coat Roughness", kwargs.get("coat_roughness", 0.05))
    _set_input(bsdf, "Transmission Weight", kwargs.get("transmission", 0.0))
    _set_input(bsdf, "IOR", kwargs.get("ior", 1.45))
    _set_input(bsdf, "Alpha", kwargs.get("alpha", 1.0))
    emission = kwargs.get("emission")
    emission_strength = kwargs.get("emission_strength", 0.0)
    if emission is not None:
        if len(emission) == 3:
            emission = (*emission, 1.0)
        _set_input(bsdf, "Emission Color", emission)
        _set_input(bsdf, "Emission Strength", emission_strength)
    if kwargs.get("alpha", 1.0) < 1.0 or kwargs.get("transmission", 0.0) > 0.0:
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
        if hasattr(mat, "use_screen_refraction"):
            mat.use_screen_refraction = True
        _set_input(bsdf, "Alpha", kwargs.get("alpha", 0.35))
    mat.diffuse_color = color
    return mat


def assign_material(obj: bpy.types.Object, mat: bpy.types.Material) -> None:
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def build_materials() -> dict[str, bpy.types.Material]:
    return {
        "paint": make_material(
            "Paint_TimeGray",
            color=(0.36, 0.38, 0.41, 1.0),
            metallic=0.55,
            roughness=0.22,
            coat=1.0,
            coat_roughness=0.04,
        ),
        "trim": make_material("Trim_Black", color=(0.012, 0.012, 0.014, 1.0), metallic=0.18, roughness=0.36),
        "glass": make_material(
            "Glass_Tint",
            color=(0.03, 0.04, 0.055, 1.0),
            metallic=0.0,
            roughness=0.04,
            transmission=0.88,
            alpha=0.42,
            ior=1.45,
        ),
        "rubber": make_material("Rubber", color=(0.016, 0.016, 0.018, 1.0), metallic=0.0, roughness=0.74),
        "rim": make_material("Rim_Silver", color=(0.48, 0.49, 0.51, 1.0), metallic=1.0, roughness=0.24),
        "chrome": make_material("Chrome", color=(0.82, 0.83, 0.85, 1.0), metallic=1.0, roughness=0.10),
        "disc": make_material("BrakeDisc", color=(0.30, 0.30, 0.31, 1.0), metallic=0.85, roughness=0.35),
        "headlight": make_material(
            "Headlight",
            color=(0.90, 0.94, 1.0, 1.0),
            roughness=0.05,
            transmission=0.22,
            alpha=0.90,
            emission=(0.90, 0.94, 1.0),
            emission_strength=8.0,
        ),
        "drl": make_material(
            "DRL",
            color=(0.85, 0.90, 1.0, 1.0),
            roughness=0.08,
            emission=(0.85, 0.92, 1.0),
            emission_strength=12.0,
        ),
        "tail": make_material(
            "Taillight",
            color=(0.50, 0.0, 0.02, 1.0),
            roughness=0.16,
            emission=(1.0, 0.04, 0.05),
            emission_strength=14.0,
        ),
        "interior": make_material("Interior", color=(0.04, 0.038, 0.036, 1.0), roughness=0.72),
        "ground": make_material("StudioGround", color=(0.07, 0.072, 0.078, 1.0), roughness=0.9),
        "plate": make_material("Plate", color=(0.55, 0.85, 0.42, 1.0), roughness=0.45),
        "grille": make_material("GrilleMesh", color=(0.03, 0.03, 0.035, 1.0), metallic=0.55, roughness=0.32),
    }


def _half_profile(
    z_floor: float,
    z_sill: float,
    z_fender_lo: float,
    z_fender: float,
    z_belt: float,
    z_glass: float,
    z_roof: float,
    w_sill: float,
    w_fender_lo: float,
    w_fender: float,
    w_belt: float,
    w_glass: float,
    w_roof: float,
) -> list[tuple[float, float]]:
    return [
        (0.00, z_floor),
        (w_sill * 0.45, z_floor + 0.01),
        (w_sill, z_sill),
        (w_fender_lo, z_fender_lo),
        (w_fender, z_fender),
        (w_belt, z_belt),
        (w_glass, z_glass),
        (w_roof, z_roof),
        (0.00, z_roof),
    ]


def _ring(x: float, half: list[tuple[float, float]]) -> list[tuple[float, float, float]]:
    pts = [(x, y, z) for y, z in half]
    for y, z in reversed(half[1:-1]):
        pts.append((x, -y, z))
    return pts


def _loft(rings: list[list[tuple[float, float, float]]]) -> tuple[list[tuple[float, float, float]], list[tuple[int, ...]]]:
    n = len(rings[0])
    verts: list[tuple[float, float, float]] = []
    for ring in rings:
        if len(ring) != n:
            raise ValueError("All loft rings must have the same vertex count")
        verts.extend(ring)
    faces: list[tuple[int, ...]] = []
    for i in range(len(rings) - 1):
        for j in range(n):
            j2 = (j + 1) % n
            a = i * n + j
            b = i * n + j2
            c = (i + 1) * n + j2
            d = (i + 1) * n + j
            faces.append((a, b, c, d))
    faces.append(tuple(range(n - 1, -1, -1)))
    start = (len(rings) - 1) * n
    faces.append(tuple(range(start, start + n)))
    return verts, faces


def build_body(collection: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> bpy.types.Object:
    p = _half_profile
    hw = HALF_W
    # Fastback sedan: long low hood, greenhouse only from A-pillar, long roof, short deck.
    stations = [
        (NOSE, p(0.16, 0.22, 0.40, 0.58, 0.66, 0.68, 0.70, 0.70, 0.78, 0.82, 0.78, 0.28, 0.12)),
        (NOSE + 0.10, p(0.15, 0.22, 0.46, 0.70, 0.72, 0.74, 0.76, 0.78, 0.86, 0.90, 0.84, 0.32, 0.14)),
        (NOSE + 0.22, p(0.14, 0.20, 0.52, 0.78, 0.76, 0.76, 0.78, 0.82, 0.90, 0.93, 0.86, 0.34, 0.16)),
        (AXLE_F - 0.38, p(0.14, 0.19, 0.50, 0.88, 0.80, 0.80, 0.82, 0.84, 0.92, hw, 0.88, 0.36, 0.16)),
        (AXLE_F, p(0.14, 0.19, 0.48, 0.90, 0.82, 0.82, 0.83, 0.86, 0.93, hw, 0.88, 0.34, 0.16)),
        (AXLE_F + 0.38, p(0.14, 0.19, 0.46, 0.88, 0.84, 0.84, 0.85, 0.84, 0.92, 0.94, 0.88, 0.36, 0.18)),
        (AXLE_F + 0.62, p(0.14, 0.19, 0.44, 0.86, 0.88, 0.96, 1.08, 0.82, 0.90, 0.92, 0.88, 0.50, 0.30)),
        (AXLE_F + 0.92, p(0.14, 0.19, 0.40, 0.84, 0.90, 1.18, 1.38, 0.80, 0.88, 0.90, 0.86, 0.62, 0.46)),
        (-0.20, p(0.14, 0.19, 0.38, 0.82, 0.92, 1.26, HEIGHT - 0.02, 0.80, 0.88, 0.90, 0.86, 0.66, 0.52)),
        (0.40, p(0.14, 0.19, 0.38, 0.82, 0.93, 1.28, HEIGHT, 0.80, 0.88, 0.90, 0.86, 0.66, 0.52)),
        (0.95, p(0.14, 0.19, 0.40, 0.84, 0.94, 1.24, 1.44, 0.82, 0.90, 0.92, 0.88, 0.62, 0.48)),
        (AXLE_R, p(0.14, 0.19, 0.46, 0.88, 0.94, 1.14, 1.26, 0.84, 0.92, hw, 0.90, 0.54, 0.38)),
        (AXLE_R + 0.38, p(0.15, 0.20, 0.46, 0.86, 0.96, 1.06, 1.12, 0.82, 0.90, 0.93, 0.90, 0.44, 0.28)),
        (2.10, p(0.16, 0.22, 0.44, 0.82, 0.96, 1.02, 1.06, 0.80, 0.88, 0.90, 0.88, 0.36, 0.20)),
        (TAIL - 0.10, p(0.17, 0.24, 0.40, 0.74, 0.90, 0.94, 0.98, 0.76, 0.84, 0.86, 0.84, 0.30, 0.16)),
        (TAIL, p(0.18, 0.26, 0.36, 0.62, 0.84, 0.88, 0.92, 0.70, 0.78, 0.80, 0.78, 0.26, 0.12)),
    ]
    rings = [_ring(x, half) for x, half in stations]
    verts, faces = _loft(rings)
    body = add_mesh("Body", verts, faces, collection)
    sub = body.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 2
    assign_material(body, mats["paint"])
    shade_smooth(body, 32.0)
    return body


def cut_wheel_wells(body: bpy.types.Object, collection: bpy.types.Collection) -> None:
    cutters: list[bpy.types.Object] = []
    specs = [
        (AXLE_F, FRONT_TRACK * 0.5, TIRE_R + 0.012, TIRE_W + 0.16),
        (AXLE_R, REAR_TRACK * 0.5, TIRE_R + 0.012, TIRE_W + 0.16),
    ]
    n = 0
    for x, y_abs, radius, depth in specs:
        for y in (y_abs, -y_abs):
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=64,
                radius=radius,
                depth=depth,
                location=(x, y, 0.04),
                rotation=(math.pi / 2.0, 0.0, 0.0),
            )
            cutter = primitive_to_collection(bpy.context.object, collection, f"WheelWellCutter_{n}")
            cutters.append(cutter)
            mod = body.modifiers.new(f"WheelWell_{n}", "BOOLEAN")
            mod.operation = "DIFFERENCE"
            mod.object = cutter
            if hasattr(mod, "solver"):
                try:
                    mod.solver = "EXACT"
                except TypeError:
                    mod.solver = "FLOAT"
            n += 1
    bpy.context.view_layer.update()
    apply_all_modifiers(body)
    bpy.ops.object.select_all(action="DESELECT")
    for cutter in cutters:
        cutter.select_set(True)
    bpy.ops.object.delete()


def build_glass(collection: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    windshield = add_mesh(
        "Windshield",
        [
            (AXLE_F + 0.58, 0.70, 0.90),
            (AXLE_F + 0.58, -0.70, 0.90),
            (-0.18, -0.54, HEIGHT - 0.06),
            (-0.18, 0.54, HEIGHT - 0.06),
        ],
        [(0, 1, 2, 3)],
        collection,
    )
    assign_material(windshield, mats["glass"])

    rear = add_mesh(
        "RearWindow",
        [
            (0.92, 0.50, 1.36),
            (0.92, -0.50, 1.36),
            (1.92, -0.34, 1.06),
            (1.92, 0.34, 1.06),
        ],
        [(0, 3, 2, 1)],
        collection,
    )
    assign_material(rear, mats["glass"])

    side_l = [
        (AXLE_F + 0.68, 0.88, 0.92),
        (0.88, 0.90, 0.96),
        (0.78, 0.64, 1.34),
        (-0.10, 0.62, 1.38),
    ]
    sl = add_mesh("SideWindow_L", side_l, [(0, 1, 2, 3)], collection)
    assign_material(sl, mats["glass"])
    sr = add_mesh("SideWindow_R", [(x, -y, z) for x, y, z in side_l], [(0, 3, 2, 1)], collection)
    assign_material(sr, mats["glass"])

    q_l = [
        (0.92, 0.88, 0.98),
        (1.38, 0.84, 1.00),
        (1.18, 0.62, 1.28),
        (0.82, 0.64, 1.32),
    ]
    ql = add_mesh("QuarterWindow_L", q_l, [(0, 1, 2, 3)], collection)
    assign_material(ql, mats["glass"])
    qr = add_mesh("QuarterWindow_R", [(x, -y, z) for x, y, z in q_l], [(0, 3, 2, 1)], collection)
    assign_material(qr, mats["glass"])


def build_details(collection: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    grille = add_box("Grille", (0.12, 1.18, 0.42), (NOSE + 0.02, 0.0, 0.42), collection)
    assign_material(grille, mats["grille"])
    bar = add_box("GrilleBar", (0.05, 1.22, 0.035), (NOSE + 0.08, 0.0, 0.66), collection)
    assign_material(bar, mats["chrome"])

    splitter = add_box("FrontSplitter", (0.10, 1.46, 0.03), (NOSE + 0.06, 0.0, 0.155), collection)
    assign_material(splitter, mats["trim"])
    for i, y in enumerate((0.62, -0.62)):
        fog = add_box(f"FogBezel_{i}", (0.08, 0.22, 0.08), (NOSE + 0.10, y, 0.28), collection)
        assign_material(fog, mats["trim"])

    skirt_len = WHEELBASE - 0.95
    skirt = add_box("SideSkirt", (skirt_len, WIDTH - 0.08, 0.04), (0.0, 0.0, 0.16), collection)
    assign_material(skirt, mats["trim"])

    diffuser = add_box("RearDiffuser", (0.18, 1.48, 0.16), (TAIL - 0.08, 0.0, 0.24), collection)
    assign_material(diffuser, mats["trim"])
    lip = add_box("DeckLip", (0.10, 1.28, 0.018), (TAIL - 0.42, 0.0, 1.04), collection)
    assign_material(lip, mats["paint"])

    for side, y in (("L", 0.90), ("R", -0.90)):
        arm = add_box(f"MirrorArm_{side}", (0.08, 0.05, 0.035), (AXLE_F + 0.72, y * 0.94, 0.98), collection)
        assign_material(arm, mats["trim"])
        mirror = add_box(f"Mirror_{side}", (0.12, 0.18, 0.085), (AXLE_F + 0.74, y, 1.00), collection)
        assign_material(mirror, mats["paint"])

    for i, x in enumerate((AXLE_F + 1.05, 0.22)):
        for j, y in enumerate((0.91, -0.91)):
            handle = add_box(f"Handle_{i}_{j}", (0.14, 0.018, 0.028), (x, y, 0.92), collection)
            assign_material(handle, mats["chrome"])

    for i, y in enumerate((0.88, -0.88)):
        accent = add_box(f"FenderAccent_{i}", (0.22, 0.012, 0.018), (AXLE_F + 0.55, y, 0.78), collection)
        assign_material(accent, mats["chrome"])

    plate_r = add_box("LicenseRear", (0.02, 0.42, 0.12), (TAIL - 0.01, 0.0, 0.50), collection)
    assign_material(plate_r, mats["plate"])
    plate_f = add_box("LicenseFront", (0.02, 0.42, 0.12), (NOSE + 0.02, 0.0, 0.36), collection)
    assign_material(plate_f, mats["plate"])


def build_lights(collection: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    for side, y in (("L", 0.62), ("R", -0.62)):
        lamp = add_box(f"Headlight_{side}", (0.10, 0.46, 0.09), (NOSE + 0.10, y, 0.70), collection)
        assign_material(lamp, mats["headlight"])
        shade_smooth(lamp, 70.0)
    drl = add_box("FrontDRL", (0.03, 1.36, 0.018), (NOSE + 0.14, 0.0, 0.76), collection)
    assign_material(drl, mats["drl"])

    housing = add_box("TailHousing", (0.04, 1.66, 0.08), (TAIL - 0.02, 0.0, 0.90), collection)
    assign_material(housing, mats["trim"])
    bar = add_box("TailBar", (0.03, 1.62, 0.05), (TAIL + 0.012, 0.0, 0.90), collection)
    assign_material(bar, mats["tail"])
    for i, y in enumerate((0.58, -0.58)):
        reflector = add_box(f"RearReflector_{i}", (0.03, 0.28, 0.04), (TAIL - 0.04, y, 0.38), collection)
        assign_material(reflector, mats["tail"])


def build_interior(collection: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    dash = add_box("Dashboard", (0.30, 1.28, 0.16), (AXLE_F + 0.70, 0.0, 0.78), collection)
    assign_material(dash, mats["interior"])
    for i, y in enumerate((0.34, -0.34)):
        seat = add_box(f"Seat_{i}", (0.50, 0.42, 0.10), (0.05, y, 0.46), collection)
        assign_material(seat, mats["interior"])
        back = add_box(
            f"SeatBack_{i}",
            (0.10, 0.42, 0.44),
            (0.28, y, 0.70),
            collection,
            rotation=(0.0, math.radians(-8.0), 0.0),
        )
        assign_material(back, mats["interior"])
    rear_bench = add_box("RearBench", (0.42, 1.20, 0.10), (1.05, 0.0, 0.48), collection)
    assign_material(rear_bench, mats["interior"])


def _parent_keep(child: bpy.types.Object, root: bpy.types.Object) -> None:
    mw = child.matrix_world.copy()
    child.parent = root
    child.matrix_world = mw


def _make_one_wheel(
    name: str,
    location: tuple[float, float, float],
    collection: bpy.types.Collection,
    mats: dict[str, bpy.types.Material],
) -> bpy.types.Object:
    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.0, 0.0, 0.0))
    root = primitive_to_collection(bpy.context.object, collection, name)
    major = (TIRE_R + RIM_R) * 0.52
    minor = max(0.048, (TIRE_R - RIM_R) * 0.55)
    bpy.ops.mesh.primitive_torus_add(
        major_segments=56,
        minor_segments=16,
        major_radius=major,
        minor_radius=minor,
        location=(0.0, 0.0, 0.0),
        rotation=(math.pi / 2.0, 0.0, 0.0),
    )
    tire = primitive_to_collection(bpy.context.object, collection, f"{name}_Tire")
    bpy.ops.object.select_all(action="DESELECT")
    tire.select_set(True)
    bpy.context.view_layer.objects.active = tire
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    tire.scale = (1.0, TIRE_W / (minor * 2.4), 1.0)
    assign_material(tire, mats["rubber"])
    shade_smooth(tire, 40.0)
    _parent_keep(tire, root)

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32,
        radius=RIM_R * 0.92,
        depth=TIRE_W * 0.42,
        location=(0.0, 0.0, 0.0),
        rotation=(math.pi / 2.0, 0.0, 0.0),
    )
    rim = primitive_to_collection(bpy.context.object, collection, f"{name}_Rim")
    assign_material(rim, mats["rim"])
    shade_smooth(rim, 30.0)
    _parent_keep(rim, root)

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32,
        radius=RIM_R * 0.55,
        depth=0.02,
        location=(0.0, 0.0, 0.0),
        rotation=(math.pi / 2.0, 0.0, 0.0),
    )
    disc = primitive_to_collection(bpy.context.object, collection, f"{name}_Disc")
    assign_material(disc, mats["disc"])
    _parent_keep(disc, root)

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=24,
        radius=0.045,
        depth=TIRE_W * 0.5,
        location=(0.0, 0.0, 0.0),
        rotation=(math.pi / 2.0, 0.0, 0.0),
    )
    hub = primitive_to_collection(bpy.context.object, collection, f"{name}_Hub")
    assign_material(hub, mats["chrome"])
    _parent_keep(hub, root)

    spoke_len = RIM_R * 0.62
    for i in range(10):
        ang = math.radians(i * 36 + 6)
        spoke = add_box(
            f"{name}_Spoke_{i}",
            (spoke_len, 0.014, 0.022),
            (math.cos(ang) * spoke_len * 0.48, 0.0, math.sin(ang) * spoke_len * 0.48),
            collection,
            rotation=(0.0, ang, 0.0),
        )
        assign_material(spoke, mats["rim"])
        _parent_keep(spoke, root)

    root.location = location
    return root


def build_wheels(collection: bpy.types.Collection, mats: dict[str, bpy.types.Material]) -> None:
    y = FRONT_TRACK * 0.5
    _make_one_wheel("Wheel_FL", (AXLE_F, y, TIRE_R), collection, mats)
    _make_one_wheel("Wheel_FR", (AXLE_F, -y, TIRE_R), collection, mats)
    _make_one_wheel("Wheel_RL", (AXLE_R, y, TIRE_R), collection, mats)
    _make_one_wheel("Wheel_RR", (AXLE_R, -y, TIRE_R), collection, mats)


def _add_area(studio: bpy.types.Collection, name: str, energy: float, size: float, loc, rot) -> None:
    data = bpy.data.lights.new(name, type="AREA")
    data.energy = energy
    data.size = size
    data.color = (1.0, 0.98, 0.95)
    obj = bpy.data.objects.new(name, data)
    obj.location = loc
    obj.rotation_euler = rot
    studio.objects.link(obj)


def _add_camera(
    studio: bpy.types.Collection,
    name: str,
    location: tuple[float, float, float],
    rotation: tuple[float, float, float],
    ortho: bool,
    scale: float,
    lens: float = 50.0,
    target: bpy.types.Object | None = None,
) -> bpy.types.Object:
    data = bpy.data.cameras.new(name)
    if ortho:
        data.type = "ORTHO"
        data.ortho_scale = scale
    else:
        data.type = "PERSP"
        data.lens = lens
    data.clip_start = 0.05
    data.clip_end = 80
    obj = bpy.data.objects.new(name, data)
    obj.location = location
    obj.rotation_euler = rotation
    studio.objects.link(obj)
    if target is not None:
        con = obj.constraints.new("TRACK_TO")
        con.target = target
        con.track_axis = "TRACK_NEGATIVE_Z"
        con.up_axis = "UP_Y"
    return obj


def add_reference_empties(studio: bpy.types.Collection) -> None:
    mapping = [
        ("side_crop.jpg", LENGTH, (0.0, -3.4, HEIGHT * 0.5), (math.pi / 2.0, 0.0, 0.0), "Ref_Side"),
        ("front.jpg", WIDTH * 1.7, (NOSE - 1.7, 0.0, HEIGHT * 0.5), (math.pi / 2.0, 0.0, -math.pi / 2.0), "Ref_Front"),
        ("rear.jpg", WIDTH * 1.7, (TAIL + 1.7, 0.0, HEIGHT * 0.5), (math.pi / 2.0, 0.0, math.pi / 2.0), "Ref_Rear"),
        ("front_34_a.jpg", LENGTH * 0.9, (-4.2, -3.6, HEIGHT * 0.5), (math.pi / 2.0, 0.0, math.radians(-40)), "Ref_34"),
    ]
    for filename, size, loc, rot, name in mapping:
        path = REFS / filename
        if not path.exists():
            continue
        img = bpy.data.images.load(str(path))
        bpy.ops.object.empty_add(type="IMAGE", location=loc, rotation=rot)
        emp = bpy.context.object
        emp.name = name
        emp.data = img
        emp.empty_display_size = size
        emp.hide_render = True
        link_exclusive(emp, studio)


def build_studio(mats: dict[str, bpy.types.Material]) -> dict[str, bpy.types.Object]:
    studio = new_collection("Studio")
    ground = add_box("Ground", (24.0, 24.0, 0.04), (0.0, 0.0, -0.02), studio)
    assign_material(ground, mats["ground"])
    _add_area(studio, "KeyLight", 260, 4.6, (-4.6, -6.2, 5.4), (math.radians(52), 0, math.radians(-32)))
    _add_area(studio, "FillLight", 70, 5.4, (3.6, 5.6, 3.2), (math.radians(62), 0, math.radians(140)))
    _add_area(studio, "RimLight", 110, 3.4, (5.4, -1.6, 3.8), (math.radians(68), 0, math.radians(95)))

    world = bpy.data.worlds.get("World") or bpy.data.worlds.new("World")
    bpy.context.scene.world = world
    world.use_nodes = True
    bg = _find_node(world.node_tree, "ShaderNodeBackground")
    if bg:
        bg.inputs["Color"].default_value = (0.40, 0.44, 0.50, 1.0)
        bg.inputs["Strength"].default_value = 0.24

    bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0.15, 0.0, 0.72))
    target = primitive_to_collection(bpy.context.object, studio, "CameraTarget")

    cams = {
        "beauty": _add_camera(
            studio, "CameraBeauty", (-6.4, -8.2, 1.90), (0.0, 0.0, 0.0), False, 5.0, 50.0, target
        ),
        "side": _add_camera(
            studio, "CameraSide", (0.05, -11.0, 0.75), (math.pi / 2.0, 0.0, 0.0), True, LENGTH + 0.9
        ),
        "front": _add_camera(
            studio, "CameraFront", (NOSE - 8.0, 0.0, 0.75), (math.pi / 2.0, 0.0, -math.pi / 2.0), True, 2.8
        ),
        "rear": _add_camera(
            studio, "CameraRear", (TAIL + 8.0, 0.0, 0.75), (math.pi / 2.0, 0.0, math.pi / 2.0), True, 2.8
        ),
        "top": _add_camera(
            studio, "CameraTop", (0.05, 0.0, 12.0), (0.0, 0.0, 0.0), True, LENGTH + 1.2
        ),
    }
    bpy.context.scene.camera = cams["beauty"]
    add_reference_empties(studio)
    return cams


def configure_render() -> None:
    scene = bpy.context.scene
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE"
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 48
    if hasattr(scene.eevee, "use_shadows"):
        scene.eevee.use_shadows = True
    if hasattr(scene.eevee, "use_raytracing"):
        scene.eevee.use_raytracing = True
    if hasattr(scene.view_settings, "view_transform"):
        scene.view_settings.view_transform = "AgX"
        try:
            scene.view_settings.look = "AgX - Medium High Contrast"
        except TypeError:
            pass


def render_view(cam: bpy.types.Object, path: Path, res: tuple[int, int]) -> None:
    scene = bpy.context.scene
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    print("RENDERED", path)


def export_glb(car_objects: list[bpy.types.Object]) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for obj in car_objects:
        if obj.type in {"MESH", "EMPTY"} and not obj.name.startswith("Ref_"):
            obj.select_set(True)
            for child in obj.children_recursive:
                child.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(GLB_PATH),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
    )


def gather_meshes(collection: bpy.types.Collection) -> list[bpy.types.Object]:
    objs = list(collection.objects)
    for child in collection.children:
        objs.extend(gather_meshes(child))
    return objs


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    VIEWS.mkdir(parents=True, exist_ok=True)
    clear_scene()
    mats = build_materials()
    car = new_collection("HanDMi")
    body_col = new_collection("Body", car)
    glass_col = new_collection("Glass", car)
    light_col = new_collection("Lights", car)
    wheel_col = new_collection("Wheels", car)
    detail_col = new_collection("Details", car)
    interior_col = new_collection("Interior", car)

    body = build_body(body_col, mats)
    cut_wheel_wells(body, body_col)
    shade_smooth(body, 32.0)
    build_glass(glass_col, mats)
    build_details(detail_col, mats)
    build_lights(light_col, mats)
    build_interior(interior_col, mats)
    build_wheels(wheel_col, mats)
    cams = build_studio(mats)
    configure_render()

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    render_view(cams["beauty"], PREVIEW_PATH, (1920, 1080))
    render_view(cams["side"], VIEWS / "side.png", (1920, 720))
    render_view(cams["front"], VIEWS / "front.png", (1400, 1100))
    render_view(cams["rear"], VIEWS / "rear.png", (1400, 1100))
    render_view(cams["top"], VIEWS / "top.png", (1920, 900))
    bpy.context.scene.camera = cams["beauty"]
    export_glb(gather_meshes(car))
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    print("OUTPUT_BLEND", BLEND_PATH)
    print("OUTPUT_GLB", GLB_PATH)
    print("OUTPUT_PREVIEW", PREVIEW_PATH)
    print("BUILD_OK")


if __name__ == "__main__":
    main()
