# -*- coding: utf-8 -*-
"""Dump per-draw render targets from a capture. Run inside qrenderdoc."""
from __future__ import print_function

import json
import os
import sys
import traceback

# This script is Python 3.6 (RenderDoc 1.20 bundled interpreter).


_LOG_PATHS = [
    os.environ.get("DUMP_LOG") or "",
    r"C:\Users\clt\AppData\Local\Temp\rdc_dump.log",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "dump_frames.log"),
]


def _log(msg):
    line = str(msg)
    try:
        sys.stderr.write(line + "\n")
    except Exception:
        pass
    for path in _LOG_PATHS:
        if not path:
            continue
        try:
            f = open(path, "a")
            f.write(line + "\n")
            f.close()
        except Exception:
            continue


def _event_id(draw):
    for attr in ("eventId", "eventID", "EID"):
        if hasattr(draw, attr):
            v = getattr(draw, attr)
            if v is not None:
                return int(v)
    return 0


def _draw_name(draw, controller):
    if hasattr(draw, "GetName"):
        try:
            sf = controller.GetStructuredFile() if hasattr(controller, "GetStructuredFile") else None
            if sf is not None:
                return str(draw.GetName(sf))
            return str(draw.GetName())
        except Exception:
            pass
    n = getattr(draw, "name", None)
    if n:
        return str(n)
    return "event_%s" % _event_id(draw)


def _children(draw):
    ch = getattr(draw, "children", None)
    if ch is None:
        return []
    return list(ch)


def _walk(draw, acc):
    acc.append(draw)
    for c in _children(draw):
        _walk(c, acc)


def _root_draws(controller):
    if hasattr(controller, "GetRootActions"):
        return list(controller.GetRootActions())
    if hasattr(controller, "GetDrawcalls"):
        return list(controller.GetDrawcalls())
    return []


def _outputs(draw):
    outs = getattr(draw, "outputs", None)
    if outs is None:
        return []
    result = []
    try:
        for o in outs:
            result.append(o)
    except TypeError:
        # fixed array
        for i in range(8):
            try:
                result.append(outs[i])
            except Exception:
                break
    return result


def _is_null(res):
    if res is None:
        return True
    try:
        if int(res) == 0:
            return True
    except Exception:
        pass
    s = str(res)
    if s in ("ResourceId::0", "0", "Null"):
        return True
    return False


def _rid_int(res):
    try:
        return int(res)
    except Exception:
        s = str(res)
        if "::" in s:
            try:
                return int(s.split("::")[-1])
            except Exception:
                return 0
        return 0


def _safe_name(text):
    out = []
    for ch in str(text):
        if ch.isalnum() or ch in "._-":
            out.append(ch)
        else:
            out.append("_")
    s = "".join(out).strip("_")
    return s[:80] or "unnamed"


def _mkdir(path):
    if not os.path.isdir(path):
        os.makedirs(path)


def _save_tex(controller, rd, resource, path, preserve_alpha):
    if _is_null(resource):
        return False
    texsave = rd.TextureSave()
    texsave.resourceId = resource
    texsave.mip = 0
    try:
        texsave.slice.sliceIndex = 0
    except Exception:
        pass
    if preserve_alpha:
        texsave.alpha = rd.AlphaMapping.Preserve
    else:
        texsave.alpha = rd.AlphaMapping.BlendToCheckerboard
    texsave.destType = rd.FileType.PNG
    try:
        ok = controller.SaveTexture(texsave, path)
        if ok is False:
            return False
        return os.path.isfile(path)
    except Exception as ex:
        _log("SaveTexture failed %s: %s" % (path, ex))
        return False


def _load_config():
    cfg = {
        "DUMP_OUT": os.environ.get("DUMP_OUT") or "",
        "DUMP_RDC": os.environ.get("DUMP_RDC") or "",
    }
    cfg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dump_config.json")
    if os.path.isfile(cfg_path):
        f = open(cfg_path, "r")
        try:
            data = json.load(f)
        finally:
            f.close()
        if isinstance(data, dict):
            cfg.update(data)
    return cfg


def dump(controller):
    import renderdoc as rd

    cfg = _load_config()
    out_dir = cfg.get("DUMP_OUT") or os.environ.get("DUMP_OUT")
    if not out_dir:
        raise RuntimeError("DUMP_OUT is not set")
    frames_dir = os.path.join(out_dir, "frames")
    tex_dir = os.path.join(out_dir, "textures")
    _mkdir(frames_dir)
    _mkdir(tex_dir)

    roots = _root_draws(controller)
    all_draws = []
    for r in roots:
        _walk(r, all_draws)
    _log("nodes=%d" % len(all_draws))

    manifest = {"draws": [], "textures": []}
    draw_i = 0
    for d in all_draws:
        name = _draw_name(d, controller)
        eid = _event_id(d)
        is_draw = ("Draw" in name) or ("Present" in name)
        flags = getattr(d, "flags", None)
        if flags is not None:
            fs = str(flags)
            if "Draw" in fs or "Present" in fs or "Clear" in fs:
                is_draw = True
        if not is_draw and "Clear" not in name:
            continue
        controller.SetFrameEvent(eid, True)
        outs = [o for o in _outputs(d) if not _is_null(o)]
        saved = []
        for oi, o in enumerate(outs[:2]):
            base = "e%04d_%s_rt%d" % (eid, _safe_name(name), oi)
            checker = os.path.join(frames_dir, base + "_checker.png")
            alpha = os.path.join(frames_dir, base + "_alpha.png")
            rec = {"eventId": eid, "name": name, "rt": oi, "resourceId": _rid_int(o)}
            if _save_tex(controller, rd, o, checker, False):
                rec["checker"] = "frames/" + os.path.basename(checker)
            if _save_tex(controller, rd, o, alpha, True):
                rec["alpha"] = "frames/" + os.path.basename(alpha)
            saved.append(rec)
        if saved:
            draw_i += 1
            manifest["draws"].append(
                {
                    "index": draw_i,
                    "eventId": eid,
                    "name": name,
                    "outputs": saved,
                }
            )
            _log("saved %s eid=%s outs=%d" % (name, eid, len(saved)))

    # Dump notable textures at last event
    textures = []
    if hasattr(controller, "GetTextures"):
        textures = list(controller.GetTextures())
    interesting = (
        "ScreenItem",
        "CustomOffScreen",
        "BackBuffer",
        "hw_tex",
        "Swap Chain",
    )
    dumped_ids = set()
    for tex in textures:
        tname = str(getattr(tex, "name", "") or "")
        rid = getattr(tex, "resourceId", None)
        if rid is None:
            rid = getattr(tex, "ID", None)
        width = int(getattr(tex, "width", 0) or 0)
        height = int(getattr(tex, "height", 0) or 0)
        keep = False
        for key in interesting:
            if key.lower() in tname.lower():
                keep = True
        fmt = str(getattr(tex, "format", "") or "")
        if "BC3" in fmt or "NV12" in fmt:
            keep = True
        if width * height >= 1920 * 1080 and "D24" not in fmt:
            keep = True
        if not keep or _is_null(rid):
            continue
        iid = _rid_int(rid)
        if iid in dumped_ids:
            continue
        dumped_ids.add(iid)
        base = "tex_%s_%s" % (iid, _safe_name(tname or "texture"))
        checker = os.path.join(tex_dir, base + "_checker.png")
        alpha = os.path.join(tex_dir, base + "_alpha.png")
        rec = {
            "resourceId": iid,
            "name": tname,
            "width": width,
            "height": height,
            "format": fmt,
        }
        if _save_tex(controller, rd, rid, checker, False):
            rec["checker"] = "textures/" + os.path.basename(checker)
        if _save_tex(controller, rd, rid, alpha, True):
            rec["alpha"] = "textures/" + os.path.basename(alpha)
        if "checker" in rec or "alpha" in rec:
            manifest["textures"].append(rec)
            _log("tex %s %sx%s" % (tname, width, height))

    man_path = os.path.join(out_dir, "data", "frames_manifest.json")
    _mkdir(os.path.dirname(man_path))
    f = open(man_path, "w")
    try:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    finally:
        f.close()
    _log("wrote " + man_path)


def _run_ui():
    import renderdoc as rd

    cfg = _load_config()
    filename = cfg.get("DUMP_RDC") or os.environ.get("DUMP_RDC") or ""
    out_dir = cfg.get("DUMP_OUT") or os.environ.get("DUMP_OUT") or ""
    _log("ui dump rdc=%s out=%s argv=%s" % (filename, out_dir, sys.argv))

    cap = ""
    try:
        if hasattr(pyrenderdoc, "GetCaptureFilename"):
            cap = pyrenderdoc.GetCaptureFilename()
        elif hasattr(pyrenderdoc, "GetCaptureFileName"):
            cap = pyrenderdoc.GetCaptureFileName()
    except Exception as ex:
        _log("GetCaptureFilename: %s" % ex)
        cap = ""
    _log("open capture=%s" % cap)
    if filename and (not cap or os.path.normpath(str(cap)).lower() != os.path.normpath(filename).lower()):
        opts = rd.ReplayOptions()
        _log("LoadCapture " + filename)
        pyrenderdoc.LoadCapture(filename, opts, filename, False, True)
    pyrenderdoc.Replay().BlockInvoke(dump)


def main():
    _log("dump_frames start argv=%s" % (sys.argv,))
    try:
        has_ui = False
        try:
            has_ui = pyrenderdoc is not None  # noqa: F821
        except Exception:
            has_ui = "pyrenderdoc" in globals()
        if has_ui:
            _run_ui()
        else:
            import renderdoc as rd

            rd.InitialiseReplay(rd.GlobalEnvironment(), [])
            cfg = _load_config()
            filename = cfg.get("DUMP_RDC") or os.environ.get("DUMP_RDC")
            cap = rd.OpenCaptureFile()
            result = cap.OpenFile(filename, "", None)
            if int(result) != 0 and str(result) not in ("Succeeded", "ResultCode.Succeeded"):
                raise RuntimeError("OpenFile %s" % result)
            result, controller = cap.OpenCapture(rd.ReplayOptions(), None)
            if controller is None:
                raise RuntimeError("OpenCapture %s" % result)
            dump(controller)
            controller.Shutdown()
            cap.Shutdown()
            rd.ShutdownReplay()
        _log("dump_frames done")
    except Exception:
        _log(traceback.format_exc())
    os._exit(0)


main()
