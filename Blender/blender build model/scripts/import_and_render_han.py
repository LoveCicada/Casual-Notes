"""Import the user-provided Sketchfab 2023 Han DM-p and render it in a studio.

Run:
  D:\\soft\\blender\\blender.exe --background --python scripts/import_and_render_han.py

Source: Ddiaz Design / Sketchfab, 2023 BYD Han DM-p (user download).
See assets/han_dmi/ATTRIBUTION.txt.
"""

from __future__ import annotations

import math
import shutil
from pathlib import Path

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets" / "han_dmi"
ATTRIBUTION = ASSETS / "ATTRIBUTION.txt"
FBX_IN = ASSETS / "sketchfab" / "source" / "extracted" / "FINAL_MODEL.fbx"
OUTPUT = ROOT / "output" / "byd_han_dmi"
VIEWS = OUTPUT / "views"
BLEND_PATH = OUTPUT / "byd_han_dmi.blend"
GLB_PATH = OUTPUT / "byd_han_dmi.glb"
PREVIEW_PATH = OUTPUT / "preview.png"

# 2023 Han DM-p / 2024 Honor DM-i body length (metres)
TARGET_LENGTH = 4.975


def _find_node(node_tree: bpy.types.NodeTree, bl_idname: str) -> bpy.types.Node | None:
    for node in node_tree.nodes:
        if node.bl_idname == bl_idname:
            return node
    return None


def _set_input(bsdf: bpy.types.Node, name: str, value) -> None:
    sock = bsdf.inputs.get(name)
    if sock is not None:
        sock.default_value = value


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
        bpy.data.armatures,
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
    _set_input(bsdf, "Coat Weight", kwargs.get("coat", 0.0))
    _set_input(bsdf, "Coat Roughness", kwargs.get("coat_roughness", 0.05))
    mat.diffuse_color = color
    return mat


def assign_material(obj: bpy.types.Object, mat: bpy.types.Material) -> None:
    if obj.data is None:
        return
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def world_aabb(objects: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    found = False
    bpy.context.view_layer.update()
    for obj in objects:
        if obj.type != "MESH" or obj.data is None:
            continue
        for corner in obj.bound_box:
            co = obj.matrix_world @ Vector(corner)
            mins.x = min(mins.x, co.x)
            mins.y = min(mins.y, co.y)
            mins.z = min(mins.z, co.z)
            maxs.x = max(maxs.x, co.x)
            maxs.y = max(maxs.y, co.y)
            maxs.z = max(maxs.z, co.z)
            found = True
    if not found:
        raise RuntimeError("Imported FBX has no mesh objects")
    return mins, maxs


def mesh_objects(objects: list[bpy.types.Object]) -> list[bpy.types.Object]:
    return [o for o in objects if o.type == "MESH" and o.data is not None]


def all_descendants(roots: list[bpy.types.Object]) -> list[bpy.types.Object]:
    seen: set[bpy.types.Object] = set()
    stack = list(roots)
    while stack:
        obj = stack.pop()
        if obj in seen:
            continue
        seen.add(obj)
        stack.extend(obj.children)
    return list(seen)


def import_fbx(path: Path) -> list[bpy.types.Object]:
    if not path.exists():
        raise FileNotFoundError(f"Missing source FBX: {path}")
    before = set(bpy.data.objects)
    kwargs = {"filepath": str(path), "use_image_search": True}
    try:
        bpy.ops.import_scene.fbx(**kwargs)
    except TypeError:
        bpy.ops.import_scene.fbx(filepath=str(path))
    imported = [o for o in bpy.data.objects if o not in before]
    if not imported:
        raise RuntimeError(f"FBX import produced no objects: {path}")
    print(f"IMPORTED_OBJECTS {len(imported)}")
    for obj in imported[:40]:
        print(f"IMPORTED_NAME {obj.name} type={obj.type}")
    return imported


def _centroid_x(obj: bpy.types.Object) -> float:
    mins = Vector((1e9, 1e9, 1e9))
    maxs = Vector((-1e9, -1e9, -1e9))
    for corner in obj.bound_box:
        co = obj.matrix_world @ Vector(corner)
        mins.x = min(mins.x, co.x)
        maxs.x = max(maxs.x, co.x)
    return 0.5 * (mins.x + maxs.x)


def maybe_flip_to_face_negative_x(root: bpy.types.Object) -> None:
    """If named front parts sit at +X, rotate 180 so CameraFront looks at the nose."""
    front_tok = ("headlight", "headlamp", "grille", "front", "hood", "bonnet", "fengwang", "dayang")
    rear_tok = ("taillight", "tail", "exhaust", "trunk", "boot", "rear", "weideng")
    front_xs: list[float] = []
    rear_xs: list[float] = []
    for obj in mesh_objects(all_descendants([root])):
        name = obj.name.lower()
        if any(tok in name for tok in front_tok):
            front_xs.append(_centroid_x(obj))
        if any(tok in name for tok in rear_tok):
            rear_xs.append(_centroid_x(obj))
    if not front_xs and not rear_xs:
        print("FACE_HINT none (no named front/rear meshes)")
        return
    front_x = sum(front_xs) / len(front_xs) if front_xs else None
    rear_x = sum(rear_xs) / len(rear_xs) if rear_xs else None
    print(f"FACE_HINT front_x={front_x} rear_x={rear_x}")
    should_flip = False
    if front_x is not None and front_x > 0:
        should_flip = True
    if rear_x is not None and rear_x < 0:
        should_flip = True
    if should_flip:
        root.rotation_euler[2] += math.pi
        bpy.context.view_layer.update()
        print("FACE_FLIP 180 around Z")


def fit_to_real_size(imported: list[bpy.types.Object]) -> bpy.types.Object:
    """Scale to Han length, align length to X, sit on Z=0, center in XY."""
    root = bpy.data.objects.new("HanDMp_Root", None)
    bpy.context.scene.collection.objects.link(root)

    tops = [o for o in imported if o.parent is None]
    for obj in tops:
        obj.parent = root

    meshes = mesh_objects(all_descendants([root]))
    mins, maxs = world_aabb(meshes)
    size = maxs - mins
    print(f"BBOX_RAW {tuple(mins)} {tuple(maxs)} size={tuple(size)}")

    if size.y > size.x:
        root.rotation_euler[2] = -math.pi / 2.0
        bpy.context.view_layer.update()
        meshes = mesh_objects(all_descendants([root]))
        mins, maxs = world_aabb(meshes)
        size = maxs - mins
        print(f"BBOX_ROTATED {tuple(mins)} {tuple(maxs)} size={tuple(size)}")

    if size.x < 1e-6:
        raise RuntimeError("Imported model has zero length")
    scale = TARGET_LENGTH / size.x
    root.scale = (scale, scale, scale)
    bpy.context.view_layer.update()

    maybe_flip_to_face_negative_x(root)

    meshes = mesh_objects(all_descendants([root]))
    mins, maxs = world_aabb(meshes)
    cx = (mins.x + maxs.x) * 0.5
    cy = (mins.y + maxs.y) * 0.5
    root.location.x -= cx
    root.location.y -= cy
    root.location.z -= mins.z
    bpy.context.view_layer.update()

    meshes = mesh_objects(all_descendants([root]))
    mins, maxs = world_aabb(meshes)
    print(f"BBOX_FIT {tuple(mins)} {tuple(maxs)} size={tuple(maxs - mins)}")
    return root


def materials_have_pbr_textures(objects: list[bpy.types.Object]) -> bool:
    for obj in mesh_objects(objects):
        for slot in obj.material_slots:
            mat = slot.material
            if mat is None or not mat.use_nodes:
                continue
            for node in mat.node_tree.nodes:
                if node.bl_idname == "ShaderNodeTexImage" and getattr(node, "image", None):
                    return True
    return False


def maybe_tint_paint(objects: list[bpy.types.Object]) -> None:
    if materials_have_pbr_textures(objects):
        print("PAINT_KEEP original PBR textures")
        return
    print("PAINT_FALLBACK Time Gray (no image textures on imported materials)")
    paint = make_material(
        "Paint_TimeGray",
        color=(0.36, 0.38, 0.41, 1.0),
        metallic=0.55,
        roughness=0.22,
        coat=1.0,
        coat_roughness=0.04,
    )
    skip_tokens = (
        "glass",
        "window",
        "tire",
        "tyre",
        "rubber",
        "wheel",
        "rim",
        "light",
        "lamp",
        "chrome",
        "interior",
        "brake",
        "disc",
        "caliper",
        "cabin",
    )
    for obj in mesh_objects(objects):
        name = obj.name.lower()
        if any(tok in name for tok in skip_tokens):
            continue
        assign_material(obj, paint)


def relink_tree(root: bpy.types.Object, collection: bpy.types.Collection) -> None:
    for obj in all_descendants([root]):
        link_exclusive(obj, collection)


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


def add_box(
    name: str,
    size: tuple[float, float, float],
    location: tuple[float, float, float],
    collection: bpy.types.Collection,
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
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = location
    return obj


def build_studio() -> dict[str, bpy.types.Object]:
    studio = new_collection("Studio")
    ground_mat = make_material("StudioGround", color=(0.07, 0.072, 0.078, 1.0), roughness=0.9)
    ground = add_box("Ground", (24.0, 24.0, 0.04), (0.0, 0.0, -0.02), studio)
    assign_material(ground, ground_mat)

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
    target = bpy.context.object
    target.name = "CameraTarget"
    link_exclusive(target, studio)

    length = TARGET_LENGTH
    cams = {
        "beauty": _add_camera(
            studio, "CameraBeauty", (-6.4, -8.2, 1.90), (0.0, 0.0, 0.0), False, 5.0, 50.0, target
        ),
        "side": _add_camera(
            studio, "CameraSide", (0.05, -11.0, 0.75), (math.pi / 2.0, 0.0, 0.0), True, length + 0.9
        ),
        "front": _add_camera(
            studio, "CameraFront", (-length * 0.5 - 8.0, 0.0, 0.75), (math.pi / 2.0, 0.0, -math.pi / 2.0), True, 2.8
        ),
        "rear": _add_camera(
            studio, "CameraRear", (length * 0.5 + 8.0, 0.0, 0.75), (math.pi / 2.0, 0.0, math.pi / 2.0), True, 2.8
        ),
        "top": _add_camera(
            studio, "CameraTop", (0.05, 0.0, 12.0), (0.0, 0.0, 0.0), True, length + 1.2
        ),
    }
    bpy.context.scene.camera = cams["beauty"]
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
        obj.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(GLB_PATH),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
    )


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    VIEWS.mkdir(parents=True, exist_ok=True)
    if ATTRIBUTION.exists():
        shutil.copy2(ATTRIBUTION, OUTPUT / "ATTRIBUTION.txt")

    clear_scene()
    imported = import_fbx(FBX_IN)
    root = fit_to_real_size(imported)
    car = new_collection("HanDMp")
    relink_tree(root, car)
    maybe_tint_paint(all_descendants([root]))

    cams = build_studio()
    configure_render()

    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    render_view(cams["beauty"], PREVIEW_PATH, (1920, 1080))
    render_view(cams["side"], VIEWS / "side.png", (1920, 720))
    render_view(cams["front"], VIEWS / "front.png", (1400, 1100))
    render_view(cams["rear"], VIEWS / "rear.png", (1400, 1100))
    render_view(cams["top"], VIEWS / "top.png", (1920, 900))
    bpy.context.scene.camera = cams["beauty"]
    export_glb(all_descendants([root]))
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))

    print("OUTPUT_BLEND", BLEND_PATH)
    print("OUTPUT_GLB", GLB_PATH)
    print("OUTPUT_PREVIEW", PREVIEW_PATH)
    print("SOURCE Sketchfab 2023 BYD Han DM-p (Ddiaz Design)")
    print("BUILD_OK")


if __name__ == "__main__":
    main()
