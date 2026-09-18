"""Cinematic 60s Han demo (2.35:1) from the existing studio .blend.

Run:
  D:\\soft\\blender\\blender.exe --background --python scripts/render_han_cinematic.py
"""

from __future__ import annotations

import os
import math
import shutil
import subprocess
from pathlib import Path

import bpy
from mathutils import Vector

import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from han_look import apply_silver_glaze_white, brighten_ground  # noqa: E402


ROOT = Path(__file__).resolve().parent.parent
BLEND = ROOT / "output" / "byd_han_dmi" / "byd_han_dmi.blend"
OUTPUT = ROOT / "output" / "byd_han_dmi"
SILENT = OUTPUT / os.environ.get("HAN_SILENT", "demo_cinematic_silent.mp4")
DEMO = OUTPUT / "demo_cinematic.mp4"
FRAMES = OUTPUT / "demo_cinematic_frames"
AUDIO = ROOT / "assets" / "audio" / "HELL.mp3"

FPS = 24
FRAME_START = int(os.environ.get("HAN_FRAME_START", "1"))
FRAME_END = 1440
DURATION_SEC = FRAME_END / float(FPS)
FADE_IN_SEC = 1.5
FADE_OUT_SEC = 2.0
AUDIO_VOLUME = 0.28
RES_Y = 818
LENGTH = 4.975
ORBIT_CENTER = Vector((0.15, 0.0, 0.0))
TARGET0 = Vector((0.15, 0.0, 0.72))
BEAUTY = Vector((-6.4, -8.2, 1.90))
SUNROOF = Vector((0.15, 0.0, 3.4))
CABIN_START = Vector((-0.35, -0.25, 1.15))
REAR_FORWARD = Vector((1.20, 0.0, 1.18))
DASH_TARGET = Vector((-0.80, 0.0, 0.82))
CONSOLE_CAM = Vector((0.72, 0.0, 1.12))
CONSOLE_TARGET = Vector((-0.72, 0.0, 0.84))
TOP = Vector((0.15, 0.0, 11.5))
DARK_START = Vector((-11.5, 0.15, 0.32))
LOW_START = Vector((-9.2, -1.4, 0.28))
LOW_END = Vector((-7.4, -0.55, 0.48))
TAIL_CLOSE = Vector((LENGTH * 0.5 + 2.4, 0.0, 0.82))
TAIL_TARGET = Vector((LENGTH * 0.5 - 0.15, 0.0, 0.72))
WAIST_START = Vector((-1.6, -9.4, 0.88))
WAIST_END = Vector((2.6, -8.8, 0.90))


def get_fcurves(id_block):
    ad = getattr(id_block, "animation_data", None)
    if ad is None or ad.action is None:
        return None
    action = ad.action
    fcurves = getattr(action, "fcurves", None)
    if fcurves is not None:
        return fcurves
    layers = getattr(action, "layers", None)
    if not layers:
        return None
    try:
        slots = getattr(action, "slots", None)
        if not slots:
            return None
        return layers[0].strips[0].channelbag(slots[0]).fcurves
    except Exception:
        return None


def set_interp(id_block, data_path: str, frame: int, interp: str) -> None:
    fcurves = get_fcurves(id_block)
    if not fcurves:
        return
    for fc in fcurves:
        if fc.data_path != data_path:
            continue
        for kp in fc.keyframe_points:
            if int(kp.co.x) == frame:
                kp.interpolation = interp


def insert_loc(obj: bpy.types.Object, frame: int, loc: Vector, interp: str = "BEZIER") -> None:
    obj.location = loc
    obj.keyframe_insert(data_path="location", frame=frame)
    set_interp(obj, "location", frame, interp)


def insert_lens(cam: bpy.types.Object, frame: int, lens: float, interp: str = "BEZIER") -> None:
    cam.data.lens = lens
    cam.data.keyframe_insert(data_path="lens", frame=frame)
    set_interp(cam.data, "lens", frame, interp)


def insert_energy(obj: bpy.types.Object, frame: int, energy: float, interp: str = "BEZIER") -> None:
    obj.data.energy = energy
    obj.data.keyframe_insert(data_path="energy", frame=frame)
    set_interp(obj.data, "energy", frame, interp)


def orbit_point(angle: float, radius: float, z: float) -> Vector:
    return Vector(
        (
            ORBIT_CENTER.x + radius * math.cos(angle),
            ORBIT_CENTER.y + radius * math.sin(angle),
            z,
        )
    )


def cleanup_cine_objects() -> None:
    for name in (
        "CameraCine",
        "CabinFill",
        "DashFill",
        "BlueSweep",
        "BlueRim",
        "TitleHan",
    ):
        obj = bpy.data.objects.get(name)
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)
    cam_data = bpy.data.cameras.get("CameraCine")
    if cam_data is not None:
        bpy.data.cameras.remove(cam_data)
    for lname in ("CabinFill", "DashFill", "BlueSweep", "BlueRim"):
        light_data = bpy.data.lights.get(lname)
        if light_data is not None:
            bpy.data.lights.remove(light_data)


def background_node():
    world = bpy.context.scene.world
    if world is None or not world.use_nodes:
        return None
    for node in world.node_tree.nodes:
        if node.type == "BACKGROUND":
            return node
    return None


def dim_studio_and_world() -> None:
    # Mild dark open, then bright studio so white paint reads cleanly.
    presets = {
        "KeyLight": (90.0, 240.0),
        "FillLight": (35.0, 75.0),
        "RimLight": (45.0, 110.0),
    }
    for name, (dark, lit) in presets.items():
        obj = bpy.data.objects.get(name)
        if obj is None or obj.data is None or not hasattr(obj.data, "energy"):
            continue
        insert_energy(obj, 1, dark, "CONSTANT")
        insert_energy(obj, 96, dark, "BEZIER")
        insert_energy(obj, 240, lit)
        insert_energy(obj, FRAME_END, lit, "CONSTANT")

    brighten_ground()
    bg = background_node()
    if bg is None:
        return
    strength = bg.inputs.get("Strength") or bg.inputs[1]
    color = bg.inputs.get("Color") or bg.inputs[0]
    color.default_value = (0.42, 0.45, 0.50, 1.0)
    strength.default_value = 0.12
    strength.keyframe_insert(data_path="default_value", frame=1)
    strength.default_value = 0.12
    strength.keyframe_insert(data_path="default_value", frame=96)
    strength.default_value = 0.36
    strength.keyframe_insert(data_path="default_value", frame=240)


def add_lights() -> None:
    scene = bpy.context.scene

    sweep = bpy.data.lights.new("BlueSweep", type="AREA")
    sweep.energy = 0.0
    sweep.size = 3.2
    sweep.color = (0.28, 0.55, 1.0)
    if hasattr(sweep, "shape"):
        try:
            sweep.shape = "RECTANGLE"
            sweep.size_y = 0.18
        except TypeError:
            pass
    sweep_obj = bpy.data.objects.new("BlueSweep", sweep)
    sweep_obj.location = (-3.4, 0.0, 0.55)
    sweep_obj.rotation_euler = (math.radians(90), 0.0, 0.0)
    scene.collection.objects.link(sweep_obj)
    insert_energy(sweep_obj, 1, 0.0, "CONSTANT")
    insert_energy(sweep_obj, 8, 520.0)
    insert_energy(sweep_obj, 80, 380.0, "BEZIER")
    insert_energy(sweep_obj, 96, 0.0)
    insert_loc(sweep_obj, 1, Vector((-3.6, 0.0, 0.55)), "LINEAR")
    insert_loc(sweep_obj, 96, Vector((0.9, 0.0, 0.58)), "LINEAR")

    rim = bpy.data.lights.new("BlueRim", type="AREA")
    rim.energy = 40.0
    rim.size = 2.4
    rim.color = (0.45, 0.62, 1.0)
    rim_obj = bpy.data.objects.new("BlueRim", rim)
    rim_obj.location = (4.6, 3.2, 2.4)
    rim_obj.rotation_euler = (math.radians(55), 0.0, math.radians(120))
    scene.collection.objects.link(rim_obj)
    insert_energy(rim_obj, 1, 8.0, "CONSTANT")
    insert_energy(rim_obj, 96, 8.0, "BEZIER")
    insert_energy(rim_obj, 240, 55.0)

    cabin = bpy.data.lights.new("CabinFill", type="AREA")
    cabin.energy = 26.0
    cabin.size = 1.4
    cabin.color = (1.0, 0.93, 0.82)
    cabin_obj = bpy.data.objects.new("CabinFill", cabin)
    cabin_obj.location = (0.35, 0.0, 1.22)
    scene.collection.objects.link(cabin_obj)

    dash = bpy.data.lights.new("DashFill", type="AREA")
    dash.energy = 18.0
    dash.size = 0.8
    dash.color = (1.0, 0.94, 0.86)
    dash_obj = bpy.data.objects.new("DashFill", dash)
    dash_obj.location = (-0.15, 0.0, 1.05)
    scene.collection.objects.link(dash_obj)


def fade_glass() -> None:
    tokens = ("glass", "window", "windshield", "windscreen", "sunroof")
    found = 0
    for mat in bpy.data.materials:
        name = (mat.name or "").lower()
        if not any(tok in name for tok in tokens):
            continue
        if not mat.use_nodes:
            continue
        principled = None
        for node in mat.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                principled = node
                break
        if principled is None:
            continue
        alpha = principled.inputs.get("Alpha")
        if alpha is None:
            continue
        start = float(alpha.default_value)
        alpha.default_value = start
        alpha.keyframe_insert(data_path="default_value", frame=768)
        alpha.default_value = 0.08
        alpha.keyframe_insert(data_path="default_value", frame=860)
        alpha.default_value = start
        alpha.keyframe_insert(data_path="default_value", frame=1200)
        found += 1
        mat.blend_method = "BLEND"
    print("GLASS_FADE", found)


def add_title() -> None:
    font = None
    for path in (
        Path(r"C:\Windows\Fonts\msyh.ttc"),
        Path(r"C:\Windows\Fonts\msyhbd.ttc"),
        Path(r"C:\Windows\Fonts\simhei.ttf"),
    ):
        if path.exists():
            font = bpy.data.fonts.load(str(path))
            break
    curve = bpy.data.curves.new("TitleHan", "FONT")
    curve.body = "汉\nDM-i" if font is not None else "HAN\nDM-i"
    if font is not None:
        curve.font = font
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = 0.48
    curve.extrude = 0.02
    obj = bpy.data.objects.new("TitleHan", curve)
    obj.location = (4.15, 0.0, 0.08)
    bpy.context.scene.collection.objects.link(obj)

    mat = bpy.data.materials.new("TitleHanMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (0.92, 0.95, 1.0, 1.0)
    emission.inputs["Strength"].default_value = 6.0
    out = nodes.new("ShaderNodeOutputMaterial")
    links.new(emission.outputs["Emission"], out.inputs["Surface"])
    curve.materials.append(mat)

    obj.hide_render = True
    obj.keyframe_insert(data_path="hide_render", frame=1343)
    set_interp(obj, "hide_render", 1343, "CONSTANT")
    obj.hide_viewport = True
    obj.keyframe_insert(data_path="hide_viewport", frame=1343)
    set_interp(obj, "hide_viewport", 1343, "CONSTANT")
    obj.hide_render = False
    obj.keyframe_insert(data_path="hide_render", frame=1344)
    set_interp(obj, "hide_render", 1344, "CONSTANT")
    obj.hide_viewport = False
    obj.keyframe_insert(data_path="hide_viewport", frame=1344)
    set_interp(obj, "hide_viewport", 1344, "CONSTANT")


def enable_glare() -> None:
    scene = bpy.context.scene
    scene.use_nodes = True
    tree = scene.node_tree
    rl = None
    comp = None
    for node in tree.nodes:
        if node.type == "R_LAYERS":
            rl = node
        elif node.type == "COMPOSITE":
            comp = node
    if rl is None:
        rl = tree.nodes.new("CompositorNodeRLayers")
    if comp is None:
        comp = tree.nodes.new("CompositorNodeComposite")
    glare = tree.nodes.new("CompositorNodeGlare")
    if hasattr(glare, "glare_type"):
        try:
            glare.glare_type = "FOG_GLOW"
        except TypeError:
            pass
    elif "type" in glare.keys():
        try:
            glare.type = "FOG_GLOW"
        except Exception:
            pass
    if hasattr(glare, "mix"):
        glare.mix = 0.08
    if hasattr(glare, "threshold"):
        glare.threshold = 0.85
    glare.location = (rl.location.x + 220, rl.location.y)
    tree.links.new(rl.outputs.get("Image") or rl.outputs[0], glare.inputs[0])
    tree.links.new(glare.outputs[0], comp.inputs[0])


def build_camera() -> tuple[bpy.types.Object, bpy.types.Object]:
    scene = bpy.context.scene
    target = scene.objects.get("CameraTarget")
    if target is None:
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=TARGET0)
        target = bpy.context.object
        target.name = "CameraTarget"

    data = bpy.data.cameras.new("CameraCine")
    data.lens = 40.0
    data.clip_start = 0.05
    data.clip_end = 80.0
    data.dof.use_dof = False
    data.dof.focus_object = target
    data.dof.aperture_fstop = 2.8
    cam = bpy.data.objects.new("CameraCine", data)
    scene.collection.objects.link(cam)
    con = cam.constraints.new("TRACK_TO")
    con.target = target
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    scene.camera = cam
    return cam, target


def keyframe_shots(cam: bpy.types.Object, target: bpy.types.Object) -> None:
    r = (BEAUTY - Vector((ORBIT_CENTER.x, ORBIT_CENTER.y, BEAUTY.z))).length
    ang0 = math.atan2(BEAUTY.y - ORBIT_CENTER.y, BEAUTY.x - ORBIT_CENTER.x)

    insert_loc(cam, 1, DARK_START, "BEZIER")
    insert_loc(cam, 96, LOW_START)
    insert_loc(cam, 240, LOW_END)
    orbit_end = 468
    for f in range(240, orbit_end + 1, 12):
        t = (f - 240) / (orbit_end - 240)
        insert_loc(cam, f, orbit_point(ang0 + t * math.pi, r, 1.85), "LINEAR")
    insert_loc(cam, orbit_end, orbit_point(ang0 + math.pi, r, 1.85), "BEZIER")
    insert_loc(cam, 480, WAIST_START)
    insert_loc(cam, 624, WAIST_END)
    insert_loc(cam, 768, TAIL_CLOSE)
    insert_loc(cam, 860, SUNROOF)
    insert_loc(cam, 912, REAR_FORWARD)
    insert_loc(cam, 1008, REAR_FORWARD, "BEZIER")
    insert_loc(cam, 1128, CONSOLE_CAM)
    insert_loc(cam, 1200, CONSOLE_CAM, "BEZIER")
    insert_loc(cam, 1272, SUNROOF)
    insert_loc(cam, 1344, TOP)
    insert_loc(cam, FRAME_END, TOP, "CONSTANT")

    insert_loc(target, 1, Vector((-2.2, 0.0, 0.55)), "BEZIER")
    insert_loc(target, 96, Vector((-2.0, 0.0, 0.58)))
    insert_loc(target, 240, TARGET0)
    insert_loc(target, 480, TARGET0, "BEZIER")
    insert_loc(target, 624, Vector((1.6, 0.0, 0.70)))
    insert_loc(target, 768, TAIL_TARGET)
    insert_loc(target, 860, Vector((0.15, 0.0, 1.05)))
    insert_loc(target, 912, DASH_TARGET)
    insert_loc(target, 1008, DASH_TARGET, "BEZIER")
    insert_loc(target, 1128, CONSOLE_TARGET)
    insert_loc(target, 1200, CONSOLE_TARGET, "BEZIER")
    insert_loc(target, 1272, Vector((0.15, 0.0, 0.90)))
    insert_loc(target, 1344, TARGET0)
    insert_loc(target, FRAME_END, TARGET0, "CONSTANT")

    insert_lens(cam, 1, 35.0, "BEZIER")
    insert_lens(cam, 240, 40.0)
    insert_lens(cam, 480, 85.0)
    insert_lens(cam, 768, 70.0)
    insert_lens(cam, 860, 32.0)
    insert_lens(cam, 1008, 32.0, "BEZIER")
    insert_lens(cam, 1128, 40.0)
    insert_lens(cam, 1344, 50.0)
    insert_lens(cam, FRAME_END, 50.0, "CONSTANT")

    dof = cam.data.dof
    dof.use_dof = False
    dof.keyframe_insert(data_path="use_dof", frame=479)
    dof.use_dof = True
    dof.keyframe_insert(data_path="use_dof", frame=480)
    dof.use_dof = True
    dof.keyframe_insert(data_path="use_dof", frame=768)
    dof.use_dof = False
    dof.keyframe_insert(data_path="use_dof", frame=769)


def configure_video(path: Path, silent: bool) -> None:
    scene = bpy.context.scene
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = RES_Y
    scene.render.fps = FPS
    scene.frame_start = FRAME_START
    scene.frame_end = FRAME_END
    scene.render.filepath = str(path)
    scene.render.film_transparent = False
    if hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 24
    if hasattr(scene.view_settings, "view_transform"):
        scene.view_settings.view_transform = "AgX"
    if hasattr(scene.render, "save_output"):
        scene.render.save_output = True
    img = scene.render.image_settings
    if hasattr(img, "media_type"):
        try:
            img.media_type = "VIDEO"
        except TypeError:
            pass
    img.file_format = "FFMPEG"
    ff = scene.render.ffmpeg
    ff.format = "MPEG4"
    ff.codec = "H264"
    if hasattr(ff, "constant_rate_factor"):
        try:
            ff.constant_rate_factor = "MEDIUM"
        except TypeError:
            pass
    if silent:
        try:
            ff.audio_codec = "NONE"
        except TypeError:
            pass
    else:
        try:
            ff.audio_codec = "AAC"
        except TypeError:
            pass


def mux_audio(video: Path, audio: Path, dest: Path) -> None:
    extra = [
        Path(r"D:\soft\ffmpeg\bin\ffmpeg.exe"),
        Path(r"D:\soft\blender\ffmpeg.exe"),
    ]
    cmd_bin = None
    for p in extra:
        if p.exists():
            cmd_bin = str(p)
            break
    if not cmd_bin:
        cmd_bin = shutil.which("ffmpeg")
    if not cmd_bin:
        raise RuntimeError("ffmpeg not found")
    cmd = [
        cmd_bin,
        "-y",
        "-i",
        str(video),
        "-i",
        str(audio),
        "-filter:a",
        (
            f"volume={AUDIO_VOLUME},"
            f"afade=t=in:st=0:d={FADE_IN_SEC},"
            f"afade=t=out:st={DURATION_SEC - FADE_OUT_SEC}:d={FADE_OUT_SEC}"
        ),
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-shortest",
        str(dest),
    ]
    print("MUX", " ".join(cmd))
    subprocess.check_call(cmd)


def encode_fallback(silent: Path) -> None:
    FRAMES.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.image_settings.file_format = "PNG"
    if hasattr(scene.render.image_settings, "media_type"):
        try:
            scene.render.image_settings.media_type = "IMAGE"
        except TypeError:
            pass
    scene.render.filepath = str(FRAMES / "frame_")
    bpy.ops.render.render(animation=True)
    ffmpeg = str(Path(r"D:\soft\ffmpeg\bin\ffmpeg.exe"))
    subprocess.check_call(
        [
            ffmpeg,
            "-y",
            "-framerate",
            str(FPS),
            "-i",
            str(FRAMES / "frame_%04d.png"),
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(silent),
        ]
    )


def main() -> None:
    if not BLEND.exists():
        raise FileNotFoundError(BLEND)
    if not AUDIO.exists():
        raise FileNotFoundError(AUDIO)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(BLEND))
    apply_silver_glaze_white()
    cleanup_cine_objects()
    dim_studio_and_world()
    add_lights()
    fade_glass()
    add_title()
    cam, target = build_camera()
    keyframe_shots(cam, target)
    try:
        enable_glare()
    except Exception as exc:
        print("WARN glare skipped:", exc)
    configure_video(SILENT, silent=True)
    print("RENDER_ANIMATION", SILENT)
    try:
        bpy.ops.render.render(animation=True)
    except Exception as exc:
        print("WARN video encode failed, falling back to PNG sequence:", exc)
        encode_fallback(SILENT)
    if os.environ.get("HAN_SKIP_MUX") == "1":
        print("OUTPUT_SILENT", SILENT)
        print("BUILD_OK")
        return
    mux_audio(SILENT, AUDIO, DEMO)
    print("OUTPUT_DEMO", DEMO)
    print("BUILD_OK")


if __name__ == "__main__":
    main()
