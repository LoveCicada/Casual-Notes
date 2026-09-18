# -*- coding: utf-8 -*-
"""Parse Blender OpenGL RenderDoc XML into pipeline.json for the tech viewer."""
from __future__ import print_function

import json
import os
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# RenderDoc sometimes mis-labels enum value 1 as GL_LINES; treat as GL_ONE.
ENUM_FIX = {
    "GL_LINES": "GL_ONE",  # only when used as blend factor (value==1)
}

BLEND_FACTOR_SHORT = {
    "GL_ZERO": "ZERO",
    "GL_ONE": "ONE",
    "GL_SRC_COLOR": "SRC_COLOR",
    "GL_ONE_MINUS_SRC_COLOR": "INV_SRC_COLOR",
    "GL_DST_COLOR": "DEST_COLOR",
    "GL_ONE_MINUS_DST_COLOR": "INV_DEST_COLOR",
    "GL_SRC_ALPHA": "SRC_ALPHA",
    "GL_ONE_MINUS_SRC_ALPHA": "INV_SRC_ALPHA",
    "GL_DST_ALPHA": "DEST_ALPHA",
    "GL_ONE_MINUS_DST_ALPHA": "INV_DEST_ALPHA",
    "GL_SRC_ALPHA_SATURATE": "SRC_ALPHA_SAT",
    "GL_CONSTANT_COLOR": "BLEND_FACTOR",
    "GL_ONE_MINUS_CONSTANT_COLOR": "INV_BLEND_FACTOR",
}


def child(elem, name):
    for c in list(elem):
        if c.get("name") == name:
            return c
    return None


def text(elem):
    if elem is None or elem.text is None:
        return ""
    return elem.text.strip()


def as_int(elem, default=0):
    t = text(elem)
    if t == "":
        return default
    try:
        return int(t)
    except ValueError:
        try:
            return int(float(t))
        except ValueError:
            return default


def as_float(elem, default=0.0):
    t = text(elem)
    if t == "":
        return default
    try:
        return float(t)
    except ValueError:
        return default


def enum_str(elem):
    if elem is None:
        return ""
    return elem.get("string") or text(elem)


def rid(elem):
    return as_int(elem, 0)


def short_factor(name):
    name = name or ""
    if name in ENUM_FIX and name == "GL_LINES":
        # value 1 is GL_ONE in blend context
        return "ONE"
    return BLEND_FACTOR_SHORT.get(name, name.replace("GL_", ""))


def factor_formula(src, dst):
    mapping = {
        "ZERO": "0",
        "ONE": "1",
        "SRC_COLOR": "src.rgb",
        "INV_SRC_COLOR": "(1-src.rgb)",
        "SRC_ALPHA": "src.a",
        "INV_SRC_ALPHA": "(1-src.a)",
        "DEST_COLOR": "dst.rgb",
        "INV_DEST_COLOR": "(1-dst.rgb)",
        "DEST_ALPHA": "dst.a",
        "INV_DEST_ALPHA": "(1-dst.a)",
        "SRC_ALPHA_SAT": "sat(src.a)",
        "BLEND_FACTOR": "blendFactor",
        "INV_BLEND_FACTOR": "(1-blendFactor)",
    }
    return mapping.get(src, src), mapping.get(dst, dst)


def color_formula(blend):
    if not blend or not blend.get("blendEnable"):
        return "out = src  (blend disabled, replace)"
    s, d = factor_formula(blend.get("srcBlend"), blend.get("destBlend"))
    op = blend.get("blendOp") or "ADD"
    if op == "ADD" or op == "GL_FUNC_ADD":
        return "out.rgb = src.rgb * %s + dst.rgb * %s" % (s, d)
    return "out.rgb = %s(src.rgb * %s, dst.rgb * %s)" % (op, s, d)


def alpha_formula(blend):
    if not blend or not blend.get("blendEnable"):
        return "out.a = src.a"
    s, d = factor_formula(blend.get("srcBlendAlpha"), blend.get("destBlendAlpha"))
    op = blend.get("blendOpAlpha") or blend.get("blendOp") or "ADD"
    if op == "ADD" or op == "GL_FUNC_ADD":
        return "out.a = src.a * %s + dst.a * %s" % (s, d)
    return "out.a = %s(src.a * %s, dst.a * %s)" % (op, s, d)


def infer_blend_name(blend):
    if not blend:
        return ""
    if not blend.get("blendEnable"):
        return "Replace"
    src = blend.get("srcBlend") or ""
    dst = blend.get("destBlend") or ""
    if src == "SRC_ALPHA" and dst == "INV_SRC_ALPHA":
        return "SrcOver"
    if src == "ONE" and dst == "INV_SRC_ALPHA":
        return "PremulOver"
    if src == "ONE" and dst == "ONE":
        return "Additive"
    return "Custom"


def fix_blend_enum(raw):
    """Normalize mis-decoded blend enums (GL_LINES for value 1)."""
    if raw == "GL_LINES":
        return "GL_ONE"
    return raw or ""


class GLCaptureParser(object):
    def __init__(self, xml_path):
        self.xml_path = xml_path
        self.names = {}
        self.textures = {}
        self.fbo_attach = {}  # fbo -> {attachment: texId}
        self.events = []
        self.draws = []
        self.clears = []
        self.blits = []
        self.passes = []
        self.current = {
            "fboDraw": 0,
            "fboRead": 0,
            "program": 0,
            "blendEnable": False,
            "srcRGB": "GL_ONE",
            "dstRGB": "GL_ZERO",
            "srcA": "GL_ONE",
            "dstA": "GL_ZERO",
            "blendEq": "GL_FUNC_ADD",
            "viewport": {},
            "boundTex": 0,
            "textures": [],
        }
        self.seq = 0
        self._pass = None

    def name_of(self, rid_val):
        if not rid_val:
            return "Backbuffer" if rid_val == 0 else ""
        return self.names.get(rid_val, "")

    def fbo_label(self, fbo):
        if fbo == 0:
            return "Backbuffer"
        named = self.name_of(fbo)
        if named:
            return named
        atts = self.fbo_attach.get(fbo) or {}
        tex = atts.get("GL_COLOR_ATTACHMENT0") or next(iter(atts.values()), 0)
        if tex:
            t = self.textures.get(tex) or {}
            if t.get("name"):
                return "FBO%d(%s)" % (fbo, t["name"])
            if t.get("width"):
                return "FBO%d(%dx%d)" % (fbo, t.get("width") or 0, t.get("height") or 0)
        return "FBO%d" % fbo

    def tex_label(self, tid):
        if not tid:
            return ""
        t = self.textures.get(tid) or {}
        return t.get("name") or self.name_of(tid) or ("Texture::%s" % tid)

    def current_blend(self):
        src = short_factor(fix_blend_enum(self.current["srcRGB"]))
        dst = short_factor(fix_blend_enum(self.current["dstRGB"]))
        src_a = short_factor(fix_blend_enum(self.current["srcA"]))
        dst_a = short_factor(fix_blend_enum(self.current["dstA"]))
        eq = (self.current["blendEq"] or "GL_FUNC_ADD").replace("GL_FUNC_", "")
        blend = {
            "blendEnable": bool(self.current["blendEnable"]),
            "srcBlend": src,
            "destBlend": dst,
            "srcBlendAlpha": src_a,
            "destBlendAlpha": dst_a,
            "blendOp": eq,
            "blendOpAlpha": eq,
            "name": "",
        }
        blend["name"] = infer_blend_name(blend)
        blend["colorFormula"] = color_formula(blend)
        blend["alphaFormula"] = alpha_formula(blend)
        return blend

    def push_event(self, api, ts, dur, extra):
        rec = {"seq": self.seq, "api": api, "timestamp": ts, "duration": dur}
        rec.update(extra)
        self.events.append(rec)

    def ensure_pass(self, kind_hint="draw"):
        fbo = self.current["fboDraw"]
        vp = dict(self.current.get("viewport") or {})
        if self._pass is None or self._pass.get("fbo") != fbo or self._pass.get("closed"):
            self._pass = {
                "fbo": fbo,
                "fboName": self.fbo_label(fbo),
                "viewport": vp,
                "draws": [],
                "clears": [],
                "closed": False,
                "kindHint": kind_hint,
            }
            self.passes.append(self._pass)
        return self._pass

    def close_pass(self):
        if self._pass is not None:
            self._pass["closed"] = True
            self._pass = None

    def classify_region(self, w, h, fbo):
        w = int(w or 0)
        h = int(h or 0)
        if fbo == 0:
            if w >= 1920 and h >= 1000:
                return "backbuffer"
            return "backbuffer_partial"
        if h > 0 and h <= 40 and w >= 1000:
            return "ui_header"
        if h > 0 and h <= 40 and w >= 400:
            return "ui_toolbar"
        if w > 0 and w <= 60 and h >= 400:
            return "ui_sidebar_edge"
        if w >= 350 and w <= 520 and h >= 150 and h <= 400:
            return "ui_panel"
        if w >= 350 and w <= 520 and h >= 800:
            return "ui_panel"
        if w >= 70 and w <= 120 and h >= 800:
            return "ui_sidebar_edge"
        if w >= 350 and w <= 520 and h <= 50:
            return "ui_panel_header"
        if w >= 1800 and h >= 50 and h <= 80:
            return "viewport_header"
        if w >= 1800 and h >= 800:
            return "viewport_color"
        if w >= 2000 and h <= 40:
            return "ui_menubar"
        return "ui_offscreen"

    def role_title(self, role, n=None):
        titles = {
            "ui_header": "UI 顶栏 / 菜单条",
            "ui_toolbar": "UI 工具条",
            "ui_menubar": "UI 菜单区域",
            "ui_sidebar_edge": "UI 侧栏边缘",
            "ui_panel": "UI 面板（属性/大纲等）",
            "ui_panel_header": "UI 面板标题条",
            "viewport_header": "3D 视口标题条",
            "viewport_color": "3D 视口颜色缓冲",
            "ui_offscreen": "UI 离屏 FBO",
            "backbuffer": "Backbuffer 合成",
            "backbuffer_partial": "Backbuffer 局部绘制",
            "blit_backbuffer": "Blit → Backbuffer",
            "clear": "Clear",
            "present": "Present / SwapBuffers",
            "ui_overlay": "UI Overlay（光标/装饰）",
            "viewport_composite": "视口色缓冲合成（3D 画面）",
            "composite": "全屏合成",
        }
        base = titles.get(role, role or "draw")
        if n is not None:
            return "Pass%d %s" % (n, base)
        return base

    def parse(self):
        tree = ET.parse(self.xml_path)
        root = tree.getroot()
        header = root.find("header")
        driver = "OpenGL"
        thumb = {}
        if header is not None:
            d = header.find("driver")
            if d is not None:
                driver = d.text or driver
            th = header.find("thumbnail")
            if th is not None:
                thumb = {
                    "width": int(th.get("width") or 0),
                    "height": int(th.get("height") or 0),
                }
        chunks = root.find("chunks")
        if chunks is None:
            raise RuntimeError("no chunks in %s" % self.xml_path)
        for chunk in list(chunks):
            if chunk.tag != "chunk":
                continue
            self.handle_chunk(chunk)
        self.close_pass()
        self.classify_draws()
        return self.build(driver, thumb)

    def handle_chunk(self, chunk):
        name = chunk.get("name") or ""
        ts = chunk.get("timestamp")
        dur = chunk.get("duration")
        self.seq += 1

        if name == "glObjectLabel":
            res = rid(child(chunk, "Resource"))
            label = text(child(chunk, "Label"))
            if res and label:
                self.names[res] = label
                if res in self.textures:
                    self.textures[res]["name"] = label
            return

        if name == "glBindTexture":
            self.current["boundTex"] = rid(child(chunk, "texture"))
            return

        if name == "glTexStorage2D":
            tid = self.current.get("boundTex") or 0
            if tid:
                self.textures[tid] = {
                    "id": tid,
                    "width": as_int(child(chunk, "width")),
                    "height": as_int(child(chunk, "height")),
                    "format": enum_str(child(chunk, "internalformat")),
                    "name": self.names.get(tid, ""),
                    "usage": "texture",
                }
            return

        if name == "glFramebufferTexture":
            fbo = rid(child(chunk, "framebuffer"))
            att = enum_str(child(chunk, "attachment"))
            tex = rid(child(chunk, "texture"))
            if fbo and att:
                self.fbo_attach.setdefault(fbo, {})
                if tex:
                    self.fbo_attach[fbo][att] = tex
                elif att in self.fbo_attach[fbo]:
                    del self.fbo_attach[fbo][att]
            return

        if name == "glBindFramebuffer":
            target = enum_str(child(chunk, "target"))
            fbo = rid(child(chunk, "framebuffer"))
            if "READ" in target:
                self.current["fboRead"] = fbo
            elif "DRAW" in target:
                if self.current["fboDraw"] != fbo:
                    self.close_pass()
                self.current["fboDraw"] = fbo
            else:
                if self.current["fboDraw"] != fbo:
                    self.close_pass()
                self.current["fboDraw"] = fbo
                self.current["fboRead"] = fbo
            self.push_event(
                "glBindFramebuffer",
                ts,
                dur,
                {"target": target, "fbo": fbo, "fboName": self.fbo_label(fbo)},
            )
            return

        if name == "glUseProgram":
            self.current["program"] = rid(child(chunk, "program"))
            return

        if name == "glViewport":
            self.current["viewport"] = {
                "x": as_float(child(chunk, "x")),
                "y": as_float(child(chunk, "y")),
                "width": as_float(child(chunk, "width")),
                "height": as_float(child(chunk, "height")),
            }
            return

        if name == "glEnable":
            cap = enum_str(child(chunk, "cap"))
            if "BLEND" in cap:
                self.current["blendEnable"] = True
            return

        if name == "glDisable":
            cap = enum_str(child(chunk, "cap"))
            if "BLEND" in cap:
                self.current["blendEnable"] = False
            return

        if name == "glBlendEquation":
            self.current["blendEq"] = enum_str(child(chunk, "mode"))
            return

        if name == "glBlendFuncSeparate":
            self.current["srcRGB"] = fix_blend_enum(enum_str(child(chunk, "sfactorRGB")))
            self.current["dstRGB"] = fix_blend_enum(enum_str(child(chunk, "dfactorRGB")))
            self.current["srcA"] = fix_blend_enum(enum_str(child(chunk, "sfactorAlpha")))
            self.current["dstA"] = fix_blend_enum(enum_str(child(chunk, "dfactorAlpha")))
            return

        if name == "glBindTextures":
            arr = child(chunk, "textures")
            texs = []
            if arr is not None:
                for c in list(arr):
                    v = rid(c)
                    if v:
                        texs.append(v)
            self.current["textures"] = texs
            return

        if name in ("glClearBufferfv", "glClear"):
            fbo = rid(child(chunk, "framebuffer"))
            if not fbo:
                fbo = self.current["fboDraw"]
            color = []
            val = child(chunk, "value")
            if val is not None:
                for c in list(val):
                    if c.tag == "float":
                        color.append(as_float(c))
            buffer_kind = enum_str(child(chunk, "buffer")) or enum_str(child(chunk, "mask"))
            # skip empty glClear with mask 0
            if name == "glClear" and not color and (
                "0)" in buffer_kind or buffer_kind.endswith("(0)")
            ):
                return
            if self.current["fboDraw"] != fbo and fbo:
                self.close_pass()
                self.current["fboDraw"] = fbo
            p = self.ensure_pass("clear")
            rec = {
                "seq": self.seq,
                "api": name,
                "timestamp": ts,
                "duration": dur,
                "fbo": fbo,
                "targetName": self.fbo_label(fbo),
                "color": color,
                "buffer": buffer_kind,
            }
            self.clears.append(rec)
            p["clears"].append(rec)
            self.push_event(name, ts, dur, rec)
            return

        if name.startswith("glDraw") and "Buffer" not in name and "Buffers" not in name:
            blend = self.current_blend()
            fbo = self.current["fboDraw"]
            vp = dict(self.current.get("viewport") or {})
            sources = list(self.current.get("textures") or [])
            p = self.ensure_pass("draw")
            count = as_int(child(chunk, "count"))
            inst = as_int(child(chunk, "instancecount"), 1)
            mode = enum_str(child(chunk, "mode"))
            region = self.classify_region(vp.get("width"), vp.get("height"), fbo)
            rec = {
                "seq": self.seq,
                "api": name,
                "timestamp": ts,
                "duration": dur,
                "mode": mode,
                "count": count,
                "instanceCount": inst,
                "indexCount": count,
                "instanced": inst > 1,
                "fbo": fbo,
                "destName": self.fbo_label(fbo),
                "program": self.current.get("program") or 0,
                "viewport": vp,
                "blend": blend,
                "blendId": 0,
                "sources": [{"resourceId": t, "resourceName": self.tex_label(t)} for t in sources],
                "sourceNames": [self.tex_label(t) for t in sources],
                "region": region,
                "role": region,
                "title": "",
                "summary": "",
            }
            self.draws.append(rec)
            p["draws"].append(rec)
            self.push_event(name, ts, dur, {"drawIndex": len(self.draws)})
            return

        if name == "glBlitFramebuffer":
            self.close_pass()
            src_fbo = rid(child(chunk, "readFramebuffer"))
            dst_fbo = rid(child(chunk, "drawFramebuffer"))
            src_w = as_int(child(chunk, "srcX1")) - as_int(child(chunk, "srcX0"))
            src_h = as_int(child(chunk, "srcY1")) - as_int(child(chunk, "srcY0"))
            dst = {
                "x0": as_int(child(chunk, "dstX0")),
                "y0": as_int(child(chunk, "dstY0")),
                "x1": as_int(child(chunk, "dstX1")),
                "y1": as_int(child(chunk, "dstY1")),
            }
            rec = {
                "seq": self.seq,
                "api": name,
                "timestamp": ts,
                "duration": dur,
                "srcId": src_fbo,
                "dstId": dst_fbo,
                "srcName": self.fbo_label(src_fbo),
                "dstName": self.fbo_label(dst_fbo),
                "srcW": abs(src_w),
                "srcH": abs(src_h),
                "dst": dst,
                "mask": enum_str(child(chunk, "mask")),
                "filter": enum_str(child(chunk, "filter")),
                "role": "blit_backbuffer" if dst_fbo == 0 else "blit",
            }
            self.blits.append(rec)
            self.push_event(name, ts, dur, rec)
            return

        if name == "SwapBuffers":
            self.close_pass()
            self.push_event("SwapBuffers", ts, dur, {})
            return

    def _is_viewport_color_tex(self, tid):
        tex = self.textures.get(tid) or {}
        w = tex.get("width") or 0
        h = tex.get("height") or 0
        name = tex.get("name") or ""
        fmt = tex.get("format") or ""
        if "Viewport.Color" in name:
            return True
        if w >= 1800 and h >= 800 and ("16F" in fmt or "SRGB" in fmt or "RGBA" in fmt):
            return True
        return False

    def classify_draws(self):
        # Name textures first so source labels resolve
        for tid, tex in self.textures.items():
            if tex.get("name"):
                continue
            w = tex.get("width") or 0
            h = tex.get("height") or 0
            fmt = tex.get("format") or ""
            region = self.classify_region(w, h, 1)
            if "16F" in fmt and w >= 1800:
                tex["name"] = "Viewport.Color16F"
            elif "SRGB" in fmt and w >= 1800:
                tex["name"] = "Viewport.ColorSRGB"
            elif region == "ui_header" or region == "ui_menubar":
                tex["name"] = "UI.Header.%dx%d" % (w, h)
            elif region == "ui_panel":
                tex["name"] = "UI.Panel.%dx%d" % (w, h)
            elif region == "viewport_header":
                tex["name"] = "Viewport.Header.%dx%d" % (w, h)
            elif region == "ui_sidebar_edge":
                tex["name"] = "UI.Sidebar.%dx%d" % (w, h)
            elif "R8" in fmt and w >= 10000:
                tex["name"] = "GlyphAtlas.R8"
            else:
                tex["name"] = "Tex.%dx%d" % (w, h)

        # Refine roles for draws on backbuffer after blits
        for d in self.draws:
            role = d.get("region") or "ui_offscreen"
            fbo = d.get("fbo") or 0
            vp = d.get("viewport") or {}
            w = int(vp.get("width") or 0)
            h = int(vp.get("height") or 0)
            prog = d.get("program") or 0
            sources = d.get("sources") or []
            for info in sources:
                tid = info.get("resourceId")
                if tid:
                    info["resourceName"] = self.tex_label(tid)
            d["sourceNames"] = [
                s.get("resourceName") or ("id:%s" % s.get("resourceId"))
                for s in sources
            ]
            src_ids = [s.get("resourceId") for s in sources if s.get("resourceId")]
            has_vp = any(self._is_viewport_color_tex(tid) for tid in src_ids)
            if fbo == 0 and has_vp:
                role = "viewport_composite"
            elif fbo == 0 and w >= 1920 and h >= 1000:
                if prog and d.get("count") in (4, 26) and d.get("instanceCount", 1) == 1:
                    role = "ui_overlay"
                else:
                    role = "composite"
            d["role"] = role
            d["title"] = self.role_title(role)
            blend = d.get("blend") or {}
            if role == "viewport_composite":
                vp_names = [
                    self.tex_label(tid)
                    for tid in src_ids
                    if self._is_viewport_color_tex(tid)
                ]
                d["summary"] = (
                    "采样视口色缓冲 %s → Backbuffer（program=%s，TRIANGLE_STRIP×%s）；"
                    "Blend 关闭（Replace）。本帧不画 mesh，3D 画面来自抓帧前 Initial Contents。"
                    % (
                        " + ".join(vp_names) or "Viewport.Color*",
                        prog,
                        d.get("count"),
                    )
                )
            else:
                d["summary"] = (
                    "FBO=%s program=%s %s count=%s inst=%s；blend=%s (%s/%s)"
                    % (
                        d.get("destName"),
                        prog,
                        (d.get("api") or "").replace("gl", ""),
                        d.get("count"),
                        d.get("instanceCount"),
                        blend.get("name") or "-",
                        blend.get("srcBlend") or "-",
                        blend.get("destBlend") or "-",
                    )
                )

    def build_steps(self):
        """Build viewer steps in chronological order (Clear/Pass → Blit → Overlay → Present)."""
        steps = []
        sid = 0
        pass_n = 0

        # Index clears/draws by seq for ordered reconstruction
        clear_by_seq = {c["seq"]: c for c in self.clears}
        draw_by_seq = {d["seq"]: d for d in self.draws}
        blit_by_seq = {b["seq"]: b for b in self.blits}

        # Walk events; aggregate consecutive draws that share the same FBO into one step.
        pending_draws = []
        pending_fbo = None
        emitted_clears = set()

        def flush_draws():
            nonlocal sid, pass_n, pending_draws, pending_fbo
            if not pending_draws:
                return
            pass_n += 1
            d0 = pending_draws[0]
            vp = d0.get("viewport") or {}
            fbo = d0.get("fbo")
            roles = [d.get("role") for d in pending_draws]
            # Prefer viewport_composite over majority (car/3D content is the key story)
            if "viewport_composite" in roles:
                role = "viewport_composite"
                d0 = next(d for d in pending_draws if d.get("role") == "viewport_composite")
                blend = d0.get("blend") or {}
                vp = d0.get("viewport") or vp
            else:
                role = max(set(roles), key=roles.count) if roles else "ui_offscreen"
                blend = d0.get("blend") or {}
            src_names = []
            for d in pending_draws:
                for s in d.get("sourceNames") or []:
                    if s and s not in src_names:
                        src_names.append(s)
            if role == "viewport_composite":
                vp_src = [
                    s
                    for s in src_names
                    if "Viewport.Color" in s or s.startswith("Viewport.")
                ]
                summary = (
                    "关键：采样 %s 贴到 Backbuffer（program=%s，全屏 TRIANGLE_STRIP）；"
                    "本帧不画轿车 mesh。其后还有 %d 次 Overlay/控件 Draw。Blend=%s。"
                    % (
                        " + ".join(vp_src) or "Viewport.Color16F/SRGB",
                        d0.get("program") or 0,
                        max(0, len(pending_draws) - 1),
                        blend.get("name") or "-",
                    )
                )
            else:
                summary = (
                    "在 %s（%dx%d）上 %d 次 Draw；典型 blend=%s；program 示例=%s"
                    % (
                        self.fbo_label(fbo),
                        int(vp.get("width") or 0),
                        int(vp.get("height") or 0),
                        len(pending_draws),
                        blend.get("name") or "-",
                        d0.get("program") or 0,
                    )
                )
            sid += 1
            steps.append(
                {
                    "id": sid,
                    "kind": "draw",
                    "role": role,
                    "title": self.role_title(role, pass_n),
                    "summary": summary,
                    "api": "glDraw*",
                    "drawCount": len(pending_draws),
                    "destName": self.fbo_label(fbo),
                    "sourceNames": src_names,
                    "blend": blend,
                    "colorFormula": blend.get("colorFormula"),
                    "alphaFormula": blend.get("alphaFormula"),
                    "viewport": vp,
                    "fbo": fbo,
                    "frameHint": role,
                    "drawRef": None,
                }
            )
            pending_draws = []
            pending_fbo = None

        for ev in self.events:
            api = ev.get("api") or ""
            seq = ev.get("seq")

            if api in ("glClearBufferfv", "glClear") and seq in clear_by_seq:
                if seq in emitted_clears:
                    continue
                # Only emit meaningful ClearBufferfv (has color)
                c0 = clear_by_seq[seq]
                if not c0.get("color") and api == "glClear":
                    continue
                flush_draws()
                emitted_clears.add(seq)
                sid += 1
                steps.append(
                    {
                        "id": sid,
                        "kind": "clear",
                        "role": "clear",
                        "title": "Clear %s" % (c0.get("targetName") or self.fbo_label(c0.get("fbo"))),
                        "summary": "清成 RGBA%s" % (c0.get("color") or []),
                        "targetName": c0.get("targetName"),
                        "fbo": c0.get("fbo"),
                        "color": c0.get("color") or [],
                        "viewport": {},
                        "frameHint": "clear",
                    }
                )
                continue

            if api.startswith("glDraw") and seq in draw_by_seq:
                d = draw_by_seq[seq]
                fbo = d.get("fbo")
                if pending_draws and pending_fbo != fbo:
                    flush_draws()
                pending_fbo = fbo
                pending_draws.append(d)
                continue

            if api == "glBlitFramebuffer" and seq in blit_by_seq:
                flush_draws()
                b = blit_by_seq[seq]
                dst = b.get("dst") or {}
                sid += 1
                steps.append(
                    {
                        "id": sid,
                        "kind": "copy",
                        "role": b.get("role") or "blit_backbuffer",
                        "title": "Blit %s → %s" % (b.get("srcName"), b.get("dstName")),
                        "summary": (
                            "glBlitFramebuffer %dx%d → dst(%d,%d)-(%d,%d)；%s %s"
                            % (
                                b.get("srcW") or 0,
                                b.get("srcH") or 0,
                                dst.get("x0") or 0,
                                dst.get("y0") or 0,
                                dst.get("x1") or 0,
                                dst.get("y1") or 0,
                                b.get("mask") or "",
                                b.get("filter") or "",
                            )
                        ),
                        "srcName": b.get("srcName"),
                        "dstName": b.get("dstName"),
                        "srcId": b.get("srcId"),
                        "dstId": b.get("dstId"),
                        "dst": dst,
                        "srcW": b.get("srcW"),
                        "srcH": b.get("srcH"),
                        "frameHint": "blit",
                    }
                )
                continue

            if api == "SwapBuffers":
                flush_draws()
                sid += 1
                steps.append(
                    {
                        "id": sid,
                        "kind": "present",
                        "role": "present",
                        "title": "Present / SwapBuffers",
                        "summary": "提交 backbuffer 到窗口（Blender 主窗口）",
                        "frameHint": "present",
                    }
                )
                continue

            # FBO bind that switches target: flush pending draws
            if api == "glBindFramebuffer":
                fbo = ev.get("fbo")
                target = ev.get("target") or ""
                if "READ" not in target and pending_draws and pending_fbo != fbo:
                    flush_draws()

        flush_draws()
        return steps

    def headline(self):
        n_draw = len(self.draws)
        n_blit = len(self.blits)
        n_pass = len([p for p in self.passes if p.get("draws")])
        vp_tex = [
            t
            for t in self.textures.values()
            if (t.get("width") or 0) >= 1800 and (t.get("height") or 0) >= 800
        ]
        has_composite = any(d.get("role") == "viewport_composite" for d in self.draws)
        if vp_tex and has_composite:
            names = ", ".join(t.get("name") or str(t.get("id")) for t in vp_tex[:3])
            thumb_note = (
                "缩略图里的 3D 轿车来自 **Pass「视口色缓冲合成」**：采样 %s（抓帧前 Initial Contents）"
                "用 TRIANGLE_STRIP 贴到 Backbuffer，本帧不画 mesh。"
                "其余步骤是 UI 离屏 Draw + Blit；Present 只提交。"
                % names
            )
        elif vp_tex:
            names = ", ".join(t.get("name") or str(t.get("id")) for t in vp_tex[:3])
            thumb_note = (
                "本捕获里存在 3D 视口色缓冲（%s）；本帧 Draw 以 GPUBatch UI + Blit 为主。"
                % names
            )
        else:
            thumb_note = "本帧录到的 Draw 主要是 GPUBatch UI 离屏绘制 + Blit 合成。"
        return (
            "Blender OpenGL UI 合成帧：%d 个离屏 Pass、%d 次 Draw、%d 次 Blit → SwapBuffers。"
            "%s 混合几乎全是 SrcOver（SRC_ALPHA / ONE_MINUS_SRC_ALPHA）。"
            % (n_pass, n_draw, n_blit, thumb_note)
        )

    def build(self, driver, thumb):
        steps = self.build_steps()
        # Unique blend states seen on draws
        blends = {}
        for d in self.draws:
            b = d.get("blend") or {}
            key = (
                b.get("blendEnable"),
                b.get("srcBlend"),
                b.get("destBlend"),
                b.get("srcBlendAlpha"),
                b.get("destBlendAlpha"),
                b.get("name"),
            )
            if key not in blends:
                item = dict(b)
                item["id"] = len(blends) + 1
                blends[key] = item

        named_tex = sorted(
            [dict(t) for t in self.textures.values()],
            key=lambda x: (x.get("name") or "", x.get("id") or 0),
        )

        fbos = []
        for fbo, atts in sorted(self.fbo_attach.items()):
            color = atts.get("GL_COLOR_ATTACHMENT0")
            tex = self.textures.get(color) or {}
            fbos.append(
                {
                    "id": fbo,
                    "name": self.fbo_label(fbo),
                    "colorTex": color,
                    "width": tex.get("width") or 0,
                    "height": tex.get("height") or 0,
                    "format": tex.get("format") or "",
                    "texName": tex.get("name") or "",
                }
            )

        return {
            "case": "dmi",
            "rdc": "dmi.rdc",
            "mode": "blender_gl",
            "opaque": False,
            "driver": driver,
            "app": "Blender",
            "thumbnail": thumb,
            "headline": self.headline(),
            "blendStates": list(blends.values()),
            "textures": named_tex,
            "fbos": fbos,
            "draws": self.draws,
            "clears": self.clears,
            "copies": self.blits,
            "blits": self.blits,
            "passes": [
                {
                    "fbo": p.get("fbo"),
                    "fboName": p.get("fboName"),
                    "viewport": p.get("viewport"),
                    "drawCount": len(p.get("draws") or []),
                    "clearCount": len(p.get("clears") or []),
                }
                for p in self.passes
                if (p.get("draws") or p.get("clears"))
            ],
            "steps": steps,
            "names": {str(k): v for k, v in self.names.items()},
            "stats": {
                "draws": len(self.draws),
                "clears": len(self.clears),
                "blits": len(self.blits),
                "passes": len([p for p in self.passes if p.get("draws")]),
                "textures": len(self.textures),
            },
        }


def main():
    xml_path = os.path.join(ROOT, "data", "capture.xml")
    if len(sys.argv) > 1:
        xml_path = sys.argv[1]
    if not os.path.isfile(xml_path):
        raise SystemExit("missing %s" % xml_path)
    print("parse", xml_path)
    data = GLCaptureParser(xml_path).parse()
    out_dir = os.path.join(ROOT, "data")
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)
    out_path = os.path.join(out_dir, "pipeline.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(
        "  draws=%d steps=%d blits=%d textures=%d -> %s"
        % (
            len(data["draws"]),
            len(data["steps"]),
            len(data["blits"]),
            len(data["textures"]),
            out_path,
        )
    )
    print("  headline:", data["headline"][:120], "...")


if __name__ == "__main__":
    main()
