"""Render a multi-shot Han demo MP4 from the existing studio .blend.

Run:
  D:\\soft\\blender\\blender.exe --background --python scripts/render_han_demo.py
"""

from __future__ import annotations

import os
import math
import shutil
import subprocess
from pathlib import Path

import bpy
from mathutils import Vector

# Allow `blender --python scripts/render_han_demo.py` to find sibling modules.
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from han_look import apply_silver_glaze_white, brighten_demo_studio  # noqa: E402


ROOT = Path(__file__).resolve().parent.parent
BLEND = ROOT / "output" / "byd_han_dmi" / "byd_han_dmi.blend"
OUTPUT = ROOT / "output" / "byd_han_dmi"
SILENT = OUTPUT / os.environ.get("HAN_SILENT", "demo_silent.mp4")
DEMO = OUTPUT / "demo.mp4"
FRAMES = OUTPUT / "demo_frames"
AUDIO = ROOT / "assets" / "audio" / "HELL.mp3"
ATTRIB_SRC = ROOT / "assets" / "han_dmi" / "ATTRIBUTION.txt"

FPS = 24
FRAME_START = int(os.environ.get("HAN_FRAME_START", "1"))
FRAME_END = 1440
DURATION_SEC = FRAME_END / float(FPS)
FADE_IN_SEC = 1.5
FADE_OUT_SEC = 2.0
AUDIO_VOLUME = 0.28
LENGTH = 4.975
TARGET0 = Vector((0.15, 0.0, 0.72))
FRONT = Vector((-LENGTH * 0.5 - 8.0, 0.0, 0.75))
BEAUTY = Vector((-6.4, -8.2, 1.90))
SIDE = Vector((0.05, -11.0, 0.75))
REAR = Vector((LENGTH * 0.5 + 8.0, 0.0, 0.75))
SUNROOF = Vector((0.15, 0.0, 3.4))
CABIN_START = Vector((-0.35, -0.25, 1.15))
CABIN_END = Vector((1.15, -0.25, 1.15))
REAR_FORWARD = Vector((1.20, 0.0, 1.18))
DASH_TARGET = Vector((-0.80, 0.0, 0.82))
CONSOLE_CAM = Vector((0.72, 0.0, 1.12))
CONSOLE_TARGET = Vector((-0.72, 0.0, 0.84))
ORBIT_CENTER = Vector((0.15, 0.0, 0.0))
CABIN_REAR_FRAME = 1080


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


def orbit_point(angle: float, radius: float, z: float) -> Vector:
    return Vector(
        (
            ORBIT_CENTER.x + radius * math.cos(angle),
            ORBIT_CENTER.y + radius * math.sin(angle),
            z,
        )
    )


def cleanup_demo_objects() -> None:
    for name in ("CameraDemo", "CabinFill", "DashFill"):
        obj = bpy.data.objects.get(name)
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)
    cam_data = bpy.data.cameras.get("CameraDemo")
    if cam_data is not None:
        bpy.data.cameras.remove(cam_data)
    for lname in ("CabinFill", "DashFill"):
        light_data = bpy.data.lights.get(lname)
        if light_data is not None:
            bpy.data.lights.remove(light_data)


def build_camera() -> tuple[bpy.types.Object, bpy.types.Object]:
    scene = bpy.context.scene
    target = scene.objects.get("CameraTarget")
    if target is None:
        bpy.ops.object.empty_add(type="PLAIN_AXES", location=TARGET0)
        target = bpy.context.object
        target.name = "CameraTarget"

    data = bpy.data.cameras.new("CameraDemo")
    data.lens = 40.0
    data.clip_start = 0.05
    data.clip_end = 80.0
    cam = bpy.data.objects.new("CameraDemo", data)
    scene.collection.objects.link(cam)
    con = cam.constraints.new("TRACK_TO")
    con.target = target
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    scene.camera = cam
    return cam, target


def add_cabin_lights() -> None:
    scene = bpy.context.scene
    cabin = bpy.data.lights.new("CabinFill", type="AREA")
    cabin.energy = 28.0
    cabin.size = 1.4
    cabin.color = (1.0, 0.96, 0.90)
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


def keyframe_shots(cam: bpy.types.Object, target: bpy.types.Object) -> None:
    r = (BEAUTY - Vector((ORBIT_CENTER.x, ORBIT_CENTER.y, BEAUTY.z))).length
    ang0 = math.atan2(BEAUTY.y - ORBIT_CENTER.y, BEAUTY.x - ORBIT_CENTER.x)

    insert_loc(cam, 1, FRONT, "CONSTANT")
    insert_loc(cam, 72, FRONT, "BEZIER")
    insert_loc(cam, 120, BEAUTY)

    orbit_start, orbit_end = 120, 504
    for f in range(orbit_start, orbit_end + 1, 12):
        t = (f - orbit_start) / (orbit_end - orbit_start)
        insert_loc(cam, f, orbit_point(ang0 + t * 2.0 * math.pi, r, 1.90), "LINEAR")
    insert_loc(cam, orbit_end, orbit_point(ang0 + 2.0 * math.pi, r, 1.90), "LINEAR")

    insert_loc(cam, 528, SIDE, "CONSTANT")
    insert_loc(cam, 576, SIDE, "BEZIER")
    insert_loc(cam, 600, REAR, "CONSTANT")
    insert_loc(cam, 648, REAR, "BEZIER")
    insert_loc(cam, 696, SUNROOF)
    insert_loc(cam, 744, CABIN_START)
    insert_loc(cam, CABIN_REAR_FRAME, CABIN_END)
    insert_loc(cam, 1140, REAR_FORWARD)
    insert_loc(cam, 1224, REAR_FORWARD, "BEZIER")
    insert_loc(cam, 1320, CONSOLE_CAM)
    insert_loc(cam, FRAME_END, CONSOLE_CAM, "CONSTANT")

    insert_loc(target, 1, TARGET0, "CONSTANT")
    insert_loc(target, 648, TARGET0, "BEZIER")
    insert_loc(target, 696, Vector((0.15, 0.0, 1.05)))
    insert_loc(target, 744, Vector((0.35, -0.25, 1.05)))
    insert_loc(target, CABIN_REAR_FRAME, Vector((1.75, -0.25, 1.05)))
    insert_loc(target, 1140, DASH_TARGET)
    insert_loc(target, 1224, DASH_TARGET, "BEZIER")
    insert_loc(target, 1320, CONSOLE_TARGET)
    insert_loc(target, FRAME_END, CONSOLE_TARGET, "CONSTANT")

    insert_lens(cam, 1, 40.0, "CONSTANT")
    insert_lens(cam, CABIN_REAR_FRAME, 40.0, "BEZIER")
    insert_lens(cam, 1140, 32.0)
    insert_lens(cam, 1224, 32.0, "BEZIER")
    insert_lens(cam, 1320, 40.0)
    insert_lens(cam, FRAME_END, 40.0, "CONSTANT")


def configure_video(path: Path, silent: bool, res_y: int = 1080) -> None:
    scene = bpy.context.scene
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1920
    scene.render.resolution_y = res_y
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
    if cmd_bin:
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
        return

    scene = bpy.context.scene
    scene.sequence_editor_clear()
    se = scene.sequence_editor_create()
    se.sequences.new_movie("demo_video", str(video), 1, 1)
    sound = se.sequences.new_sound("demo_audio", str(audio), 2, 1)
    if hasattr(sound, "volume"):
        sound.volume = AUDIO_VOLUME
    scene.render.use_sequencer = True
    configure_video(dest, silent=False)
    bpy.ops.render.render(animation=True)
    scene.render.use_sequencer = False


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
    ffmpeg = shutil.which("ffmpeg") or str(Path(r"D:\soft\ffmpeg\bin\ffmpeg.exe"))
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
    brighten_demo_studio()
    cleanup_demo_objects()
    add_cabin_lights()
    cam, target = build_camera()
    keyframe_shots(cam, target)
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
    if ATTRIB_SRC.exists():
        shutil.copy2(ATTRIB_SRC, OUTPUT / "ATTRIBUTION.txt")
    print("OUTPUT_DEMO", DEMO)
    print("BUILD_OK")


if __name__ == "__main__":
    main()
