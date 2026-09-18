"""Shared look helpers for Han demo renders (paint + studio brightness)."""

from __future__ import annotations

import bpy


def _set_input(bsdf, name: str, value) -> None:
    sock = bsdf.inputs.get(name)
    if sock is None:
        return
    try:
        sock.default_value = value
    except Exception:
        pass


def apply_silver_glaze_white() -> None:
    """Retint body paint BYD_CARP to cool silver-glaze white (in-memory only)."""
    mat = bpy.data.materials.get("BYD_CARP")
    if mat is None or not mat.use_nodes:
        print("PAINT_WHITE skip (BYD_CARP missing)")
        return
    bsdf = None
    for node in mat.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            bsdf = node
            break
    if bsdf is None:
        print("PAINT_WHITE skip (no Principled)")
        return
    _set_input(bsdf, "Base Color", (0.86, 0.88, 0.90, 1.0))
    _set_input(bsdf, "Metallic", 0.42)
    _set_input(bsdf, "Roughness", 0.20)
    _set_input(bsdf, "Coat Weight", 1.0)
    _set_input(bsdf, "Coat Roughness", 0.04)
    # Blender 4.x used "Clearcoat"; 5.x uses Coat Weight — try both.
    _set_input(bsdf, "Clearcoat", 1.0)
    _set_input(bsdf, "Clearcoat Roughness", 0.04)
    mat.diffuse_color = (0.86, 0.88, 0.90, 1.0)
    print("PAINT_WHITE BYD_CARP silver glaze")


def brighten_ground(color=(0.14, 0.145, 0.155, 1.0)) -> None:
    mat = bpy.data.materials.get("StudioGround")
    if mat is None or not mat.use_nodes:
        return
    for node in mat.node_tree.nodes:
        if node.type == "BSDF_PRINCIPLED":
            _set_input(node, "Base Color", color)
            mat.diffuse_color = color
            print("GROUND_BRIGHT", color[:3])
            return


def set_area_energy(name: str, energy: float) -> None:
    obj = bpy.data.objects.get(name)
    if obj is None or obj.data is None or not hasattr(obj.data, "energy"):
        return
    obj.data.energy = energy


def brighten_demo_studio() -> None:
    """Lift Key/Fill/Rim and world for the 16:9 demo."""
    set_area_energy("KeyLight", 300.0)
    set_area_energy("FillLight", 90.0)
    set_area_energy("RimLight", 130.0)
    brighten_ground()
    world = bpy.context.scene.world
    if world is None:
        return
    if not world.use_nodes:
        return
    for node in world.node_tree.nodes:
        if node.type != "BACKGROUND":
            continue
        color = node.inputs.get("Color") or node.inputs[0]
        strength = node.inputs.get("Strength") or node.inputs[1]
        color.default_value = (0.42, 0.45, 0.50, 1.0)
        strength.default_value = 0.36
        print("WORLD_BRIGHT demo strength=0.36")
        return
