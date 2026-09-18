# -*- coding: utf-8 -*-
"""Parse RenderDoc XML captures into pipeline.json for GrandShow overlay analysis."""
from __future__ import print_function

import json
import os
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES = [
    {"dir": "覆盖", "rdc": "覆盖.rdc", "mode": "cover", "opaque": False},
    {"dir": "不透明覆盖", "rdc": "不透明覆盖.rdc", "mode": "cover", "opaque": True},
    {"dir": "叠加", "rdc": "叠加.rdc", "mode": "add", "opaque": False},
    {"dir": "不透明叠加", "rdc": "不透明叠加.rdc", "mode": "add", "opaque": True},
    {"dir": "淡入淡出", "rdc": "淡入淡出.rdc", "mode": "fade", "opaque": False},
    {"dir": "抓帧分析/1", "rdc": "抓帧分析/1.rdc", "mode": "slice", "opaque": False},
    {"dir": "抓帧分析/2", "rdc": "抓帧分析/2.rdc", "mode": "slice", "opaque": False},
    {"dir": "GM/HAP-Alpha1", "rdc": "GM/HAP-Alpha1.rdc", "mode": "slice", "opaque": False},
    {"dir": "GM/HAP-Alpha2", "rdc": "GM/HAP-Alpha2.rdc", "mode": "slice", "opaque": False},
    {"dir": "GM/HAP-Alpha3", "rdc": "GM/HAP-Alpha3.rdc", "mode": "slice", "opaque": False},
]
CB_WATCH = (
    "BasicEffect.m_CBPSDrawing",
    "BasicEffect.m_CBXEffect",
    "BasicEffect.m_CBPSFrame",
    "BasicEffect.m_CBPSCellPty",
)


def child(elem, name):
    for c in list(elem):
        if c.get("name") == name:
            return c
    return None


def children_named(elem, name):
    return [c for c in list(elem) if c.get("name") == name]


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


def first_rt_blend(desc):
    """Return RT0 blend fields from D3D11_BLEND_DESC."""
    arr = child(desc, "RenderTarget")
    if arr is None:
        return {}
    structs = [c for c in list(arr) if c.tag == "struct"]
    if not structs:
        return {}
    rt0 = structs[0]
    return {
        "blendEnable": text(child(rt0, "BlendEnable")) == "true",
        "srcBlend": enum_str(child(rt0, "SrcBlend")).replace("D3D11_BLEND_", ""),
        "destBlend": enum_str(child(rt0, "DestBlend")).replace("D3D11_BLEND_", ""),
        "blendOp": enum_str(child(rt0, "BlendOp")).replace("D3D11_BLEND_OP_", ""),
        "srcBlendAlpha": enum_str(child(rt0, "SrcBlendAlpha")).replace("D3D11_BLEND_", ""),
        "destBlendAlpha": enum_str(child(rt0, "DestBlendAlpha")).replace("D3D11_BLEND_", ""),
        "blendOpAlpha": enum_str(child(rt0, "BlendOpAlpha")).replace("D3D11_BLEND_OP_", ""),
        "writeMask": enum_str(child(rt0, "RenderTargetWriteMask")),
    }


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
    if op == "ADD":
        return "out.rgb = src.rgb * %s + dst.rgb * %s" % (s, d)
    return "out.rgb = %s(src.rgb * %s, dst.rgb * %s)" % (op, s, d)


def alpha_formula(blend):
    if not blend or not blend.get("blendEnable"):
        return "out.a = src.a"
    s, d = factor_formula(blend.get("srcBlendAlpha"), blend.get("destBlendAlpha"))
    op = blend.get("blendOpAlpha") or "ADD"
    if op == "ADD":
        return "out.a = src.a * %s + dst.a * %s" % (s, d)
    return "out.a = %s(src.a * %s, dst.a * %s)" % (op, s, d)


def short_api(name):
    name = name.replace("ID3D11DeviceContext1::", "")
    name = name.replace("ID3D11DeviceContext::", "")
    name = name.replace("ID3D11Device3::", "")
    name = name.replace("ID3D11Device::", "")
    name = name.replace("IDXGISwapChain::", "")
    name = name.replace("Internal::", "")
    return name


def infer_blend_name(blend):
    if not blend:
        return ""
    if blend.get("name"):
        return blend["name"]
    src = blend.get("srcBlend") or ""
    dst = blend.get("destBlend") or ""
    if src == "SRC_ALPHA" and dst == "INV_SRC_ALPHA":
        return "CoverLike"
    if src == "ONE" and dst == "INV_SRC_ALPHA":
        return "PremulLike"
    if src == "SRC_ALPHA" and dst == "DEST_ALPHA":
        return "AddLike"
    return ""


def tex_from_desc(desc, pid, shared=False):
    return {
        "id": pid,
        "width": as_int(child(desc, "Width")) if desc is not None else 0,
        "height": as_int(child(desc, "Height")) if desc is not None else 0,
        "format": enum_str(child(desc, "Format")) if desc is not None else "",
        "usage": enum_str(child(desc, "Usage")) if desc is not None else "",
        "bindFlags": enum_str(child(desc, "BindFlags")) if desc is not None else "",
        "miscFlags": enum_str(child(desc, "MiscFlags")) if desc is not None else "",
        "name": "",
        "shared": shared,
    }


class CaptureParser(object):
    def __init__(self, xml_path, meta):
        self.xml_path = xml_path
        self.meta = meta
        self.names = {}
        self.textures = {}
        self.blend_states = {}
        self.view_to_resource = {}
        self.events = []
        self.draws = []
        self.clears = []
        self.copies = []
        self.current = {
            "rtvs": [],
            "dsv": 0,
            "blend": 0,
            "srvs": [],
            "vs": 0,
            "ps": 0,
            "viewport": {},
        }
        self.seq = 0
        self.cb_last_unmap = {}
        self.cb_since_draw = {}

    def name_of(self, rid_val):
        if not rid_val:
            return ""
        return self.names.get(rid_val, "")

    def resolve_view(self, view_id):
        tex = self.view_to_resource.get(view_id, 0)
        texinfo = self.textures.get(tex)
        return {
            "viewId": view_id,
            "resourceId": tex,
            "viewName": self.name_of(view_id),
            "resourceName": (texinfo or {}).get("name") or self.name_of(tex),
            "texture": texinfo,
        }

    def display_name(self, view_id):
        info = self.resolve_view(view_id)
        return (
            info["resourceName"]
            or info["viewName"]
            or ("ResourceId::%s" % view_id if view_id else "")
        )

    def resource_label(self, rid_val):
        if not rid_val:
            return ""
        tex = self.textures.get(rid_val) or {}
        return tex.get("name") or self.name_of(rid_val) or ("ResourceId::%s" % rid_val)

    def parse(self):
        tree = ET.parse(self.xml_path)
        root = tree.getroot()
        header = root.find("header")
        driver = "D3D11"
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
        return self.build(driver, thumb)

    def handle_chunk(self, chunk):
        name = chunk.get("name") or ""
        ts = chunk.get("timestamp")
        dur = chunk.get("duration")
        self.seq += 1
        api = short_api(name)

        if name == "ID3D11Device::CreateBlendState":
            desc = child(chunk, "Descriptor")
            pid = rid(child(chunk, "pState"))
            info = first_rt_blend(desc) if desc is not None else {}
            info["id"] = pid
            info["name"] = ""
            info["colorFormula"] = color_formula(info)
            info["alphaFormula"] = alpha_formula(info)
            self.blend_states[pid] = info
            return

        if name == "ID3D11Device::CreateTexture2D":
            desc = child(chunk, "Descriptor")
            pid = rid(child(chunk, "pTexture"))
            tex = tex_from_desc(desc, pid, shared="SHARED" in (enum_str(child(desc, "MiscFlags")) if desc is not None else ""))
            self.textures[pid] = tex
            return

        if name == "ID3D11Device::OpenSharedResource":
            desc = child(chunk, "Descriptor")
            pid = rid(child(chunk, "pResource"))
            if pid:
                tex = tex_from_desc(desc, pid, shared=True)
                existing = self.textures.get(pid) or {}
                if existing.get("name"):
                    tex["name"] = existing["name"]
                self.textures[pid] = tex
            return

        if name in (
            "ID3D11Device::CreateRenderTargetView",
            "ID3D11Device::CreateShaderResourceView",
            "ID3D11Device3::CreateShaderResourceView1",
            "ID3D11Device::CreateDepthStencilView",
        ):
            res = rid(child(chunk, "pResource"))
            view = rid(child(chunk, "pView"))
            if view:
                self.view_to_resource[view] = res
            return

        if name == "ID3D11Resource::SetDebugName":
            res = rid(child(chunk, "pResource"))
            nm = text(child(chunk, "Name"))
            if res and nm:
                self.names[res] = nm
                if res in self.textures:
                    self.textures[res]["name"] = nm
                if res in self.blend_states:
                    self.blend_states[res]["name"] = nm
            return

        if name == "ID3D11DeviceContext::RSSetViewports":
            arr = child(chunk, "pViewports")
            vp = {}
            if arr is not None:
                structs = [c for c in list(arr) if c.tag == "struct"]
                if structs:
                    s = structs[0]
                    vp = {
                        "x": as_float(child(s, "TopLeftX")),
                        "y": as_float(child(s, "TopLeftY")),
                        "width": as_float(child(s, "Width")),
                        "height": as_float(child(s, "Height")),
                    }
            self.current["viewport"] = vp
            return

        if name == "ID3D11DeviceContext::CopyResource":
            src = rid(child(chunk, "pSrcResource"))
            dst = rid(child(chunk, "pDstResource"))
            rec = {
                "seq": self.seq,
                "api": api,
                "timestamp": ts,
                "duration": dur,
                "srcId": src,
                "dstId": dst,
                "srcName": self.resource_label(src),
                "dstName": self.resource_label(dst),
            }
            self.copies.append(rec)
            self.push_event(api, ts, dur, rec)
            return

        if name == "ID3D11DeviceContext::OMSetRenderTargets":
            arr = child(chunk, "ppRenderTargetViews")
            rtvs = []
            if arr is not None:
                for c in list(arr):
                    v = rid(c)
                    if v:
                        rtvs.append(v)
            self.current["rtvs"] = rtvs
            self.current["dsv"] = rid(child(chunk, "pDepthStencilView"))
            self.push_event(api, ts, dur, {"rtvs": rtvs, "dsv": self.current["dsv"]})
            return

        if name == "ID3D11DeviceContext::OMSetBlendState":
            bid = rid(child(chunk, "pBlendState"))
            self.current["blend"] = bid
            bs = self.blend_states.get(bid, {})
            self.push_event(
                api,
                ts,
                dur,
                {"blendId": bid, "blendName": bs.get("name") or self.name_of(bid)},
            )
            return

        if name == "ID3D11DeviceContext::PSSetShaderResources":
            arr = child(chunk, "ppSRVs")
            if arr is None:
                arr = child(chunk, "ppShaderResourceViews")
            srvs = []
            if arr is not None:
                for c in list(arr):
                    v = rid(c)
                    if v:
                        srvs.append(v)
            start = as_int(child(chunk, "StartSlot"))
            # merge into slot map starting at StartSlot
            existing = list(self.current.get("srvs") or [])
            while len(existing) < start:
                existing.append(0)
            for i, v in enumerate(srvs):
                idx = start + i
                while len(existing) <= idx:
                    existing.append(0)
                existing[idx] = v
            self.current["srvs"] = [x for x in existing if x]
            # keep raw bound list for this call as well
            self.current["srvsLast"] = srvs
            self.push_event(api, ts, dur, {"srvs": srvs})
            return

        if name == "ID3D11DeviceContext::VSSetShader":
            self.current["vs"] = rid(child(chunk, "pShader"))
            return

        if name == "ID3D11DeviceContext::PSSetShader":
            self.current["ps"] = rid(child(chunk, "pShader"))
            return

        if name == "ID3D11DeviceContext::Unmap":
            res = rid(child(chunk, "pResource"))
            nbytes = as_int(child(chunk, "Byte offset to end of written data"))
            buf = child(chunk, "MapWrittenData")
            if buf is not None and buf.get("byteLength"):
                try:
                    nbytes = int(buf.get("byteLength"))
                except ValueError:
                    pass
            rec = {
                "resourceId": res,
                "name": self.name_of(res),
                "byteLength": nbytes,
            }
            self.cb_last_unmap[res] = rec
            if rec["name"] in CB_WATCH or rec["name"].startswith("BasicEffect.m_CB"):
                self.cb_since_draw[rec["name"] or ("id:%s" % res)] = rec
            return

        if name == "ID3D11DeviceContext::ClearRenderTargetView":
            rtv = rid(child(chunk, "pRenderTargetView"))
            color_arr = child(chunk, "ColorRGBA")
            color = []
            if color_arr is not None:
                for c in list(color_arr):
                    color.append(as_float(c))
            rec = {
                "seq": self.seq,
                "api": api,
                "timestamp": ts,
                "duration": dur,
                "rtv": rtv,
                "targetName": self.display_name(rtv),
                "color": color,
            }
            self.clears.append(rec)
            self.push_event(api, ts, dur, rec)
            return

        if name in (
            "ID3D11DeviceContext::DrawIndexed",
            "ID3D11DeviceContext::DrawIndexedInstanced",
            "ID3D11DeviceContext::Draw",
        ):
            instanced = "Instanced" in name
            srvs = self.current.get("srvsLast") or self.current.get("srvs") or []
            rtvs = self.current.get("rtvs") or []
            blend_id = self.current.get("blend") or 0
            blend = dict(self.blend_states.get(blend_id) or {})
            if not blend.get("name"):
                blend["name"] = infer_blend_name(blend) or self.name_of(blend_id)
            dest = [self.resolve_view(v) for v in rtvs]
            sources = [self.resolve_view(v) for v in srvs]
            vp = dict(self.current.get("viewport") or {})
            rec = {
                "seq": self.seq,
                "api": api,
                "timestamp": ts,
                "duration": dur,
                "instanced": instanced,
                "indexCount": as_int(child(chunk, "IndexCount"))
                or as_int(child(chunk, "IndexCountPerInstance")),
                "instanceCount": as_int(child(chunk, "InstanceCount"), 1 if instanced else 0),
                "blend": blend,
                "blendId": blend_id,
                "dest": dest,
                "sources": sources,
                "destName": self.display_name(rtvs[0]) if rtvs else "",
                "sourceNames": [
                    s["resourceName"] or s["viewName"] or ("id:%s" % s["resourceId"])
                    for s in sources
                ],
                "vs": self.current.get("vs"),
                "ps": self.current.get("ps"),
                "viewport": vp,
                "cbMaps": dict(self.cb_since_draw),
            }
            self.draws.append(rec)
            self.cb_since_draw = {}
            self.push_event(api, ts, dur, {"drawIndex": len(self.draws)})
            return

        if name == "IDXGISwapChain::Present":
            self.push_event(api, ts, dur, {"syncInterval": as_int(child(chunk, "SyncInterval"))})
            return

    def push_event(self, api, ts, dur, extra):
        rec = {"seq": self.seq, "api": api, "timestamp": ts, "duration": dur}
        rec.update(extra)
        self.events.append(rec)

    def _first_tex(self, items):
        if not items:
            return {}
        return (items[0] or {}).get("texture") or {}

    def classify_draws(self):
        n = 0
        premul_n = 0
        for d in self.draws:
            blend_name = (d.get("blend") or {}).get("name") or ""
            dest_name = d.get("destName") or ""
            src_names = d.get("sourceNames") or []
            src_join = " ".join(src_names)
            dest_tex = self._first_tex(d.get("dest"))
            src_tex = self._first_tex(d.get("sources"))
            vp = d.get("viewport") or {}
            work_w = dest_tex.get("width") or vp.get("width") or 0
            src_w = src_tex.get("width") or 0
            src_fmt = src_tex.get("format") or ""
            if d["instanced"]:
                d["role"] = "watermark"
                d["title"] = "D2D 未授权水印"
                d["summary"] = "Direct2D 在 backbuffer 上绘制授权水印（与覆盖/叠加业务无关）"
                continue
            n += 1
            d["drawIndex"] = n
            if self.meta.get("mode") == "slice":
                dest_l = dest_name.lower()
                is_premul = "Premul" in blend_name or blend_name == "BSPremulAlpha"
                is_cover = blend_name in ("CoverLike", "BSCover")
                is_4k_src = src_w >= 4000 or "BC3" in src_fmt or "4096" in (src_tex.get("name") or "")
                is_4k_dst = work_w >= 4000
                if "backbuffer" in dest_l or "swap chain" in dest_l:
                    d["role"] = "blit_backbuffer"
                    d["title"] = "Draw%d 提交 SwapChain" % n
                    d["summary"] = "把离屏结果绘制到 %s" % (dest_name or "backbuffer")
                elif is_premul and "sliceview" in dest_l:
                    premul_n += 1
                    layer = "4K" if is_4k_src else "1080"
                    d["role"] = "composite_premul_4k" if is_4k_src else "composite_premul_1080"
                    d["title"] = "Draw%d SliceView 预乘合成 %s 层" % (n, layer)
                    d["summary"] = (
                        "用 BSPremulAlpha（ONE / INV_SRC_ALPHA）把共享层叠到 %s"
                        % (dest_name or "SliceView")
                    )
                elif is_cover and (is_4k_src or is_4k_dst):
                    d["role"] = "sample_overlay"
                    d["title"] = "Draw%d SampleOut 4K 采样 overlay" % n
                    d["summary"] = (
                        "在 4K 工作 RT（%s）上用 %s 采样 overlay（%s）"
                        % (dest_name or "work RT", blend_name or "CoverLike", src_fmt or src_join or "src")
                    )
                elif is_cover:
                    d["role"] = "sample_down"
                    d["title"] = "Draw%d SampleOut 1080 采样" % n
                    d["summary"] = (
                        "在 1080 工作 RT（%s）上采样，blend=%s"
                        % (dest_name or "work RT", blend_name or "-")
                    )
                else:
                    d["role"] = "blit_offscreen"
                    d["title"] = "Draw%d 离屏转发" % n
                    d["summary"] = "把中间结果拷到 %s；blend=%s" % (dest_name or "offscreen", blend_name or "-")
                continue
            if n == 1:
                d["role"] = "video"
                d["title"] = "Draw1 视频底图"
                d["summary"] = "将 NV12 视频平面采样到离屏 RT（%s），使用 %s" % (
                    dest_name or "offscreen",
                    blend_name or "current blend",
                )
            elif n == 2:
                if self.meta.get("mode") == "fade":
                    d["role"] = "overlay_fade"
                    d["title"] = "Draw2 淡入淡出"
                    d["summary"] = (
                        "同一离屏 RT 上仍用 BSCover 画全屏图（如 red.png）；"
                        "透明度由像素着色器常量缓冲 m_CBPSDrawing / m_CBXEffect 每帧 Map 更新，不是新的 BlendState"
                    )
                elif blend_name == "BSAdd":
                    d["role"] = "overlay_add"
                    d["title"] = "Draw2 纹理叠加"
                    d["summary"] = "同一离屏 RT 上用 BSAdd（SRC_ALPHA, DEST_ALPHA）叠加源纹理"
                else:
                    d["role"] = "overlay_cover"
                    d["title"] = "Draw2 纹理覆盖"
                    d["summary"] = "同一离屏 RT 上用 BSCover（SRC_ALPHA, INV_SRC_ALPHA）覆盖源纹理"
            elif n == 3:
                d["role"] = "blit_offscreen"
                d["title"] = "Draw3 离屏合成"
                d["summary"] = "把 ScreenItem/中间结果拷到 %s" % (dest_name or "offscreen")
            elif n == 4:
                d["role"] = "blit_backbuffer"
                d["title"] = "Draw4 提交 SwapChain"
                d["summary"] = "把离屏结果绘制到 %s" % (dest_name or "backbuffer")
            else:
                d["role"] = "other"
                d["title"] = "Draw%d" % n
                d["summary"] = "dest=%s src=%s blend=%s" % (dest_name, src_join, blend_name)

    def build_steps(self):
        steps = []
        sid = 0
        for c in self.clears:
            sid += 1
            color = c.get("color") or [0, 0, 0, 0]
            opaque_clear = len(color) > 3 and color[3] >= 1.0
            steps.append(
                {
                    "id": sid,
                    "kind": "clear",
                    "title": "Clear %s" % (c.get("targetName") or ("RTV " + str(c.get("rtv")))),
                    "summary": "ClearRenderTargetView 颜色 RGBA = %s" % color,
                    "targetName": c.get("targetName"),
                    "color": color,
                    "opaqueClear": opaque_clear,
                    "frameHint": "clear",
                }
            )
            # only keep the meaningful clears (first two + backbuffer)
            if sid >= 4:
                break
        # rebuild: interleave clears that happen before corresponding draws
        # Better: walk original event order
        return self.build_steps_ordered()

    def build_steps_ordered(self):
        steps = []
        sid = 0
        seen_clear = set()
        draw_n = 0
        for ev in self.events:
            api = ev.get("api")
            if api == "ClearRenderTargetView":
                key = (ev.get("rtv"), tuple(ev.get("color") or []))
                # skip duplicate consecutive identical? keep all unique-ish
                sid += 1
                color = ev.get("color") or []
                steps.append(
                    {
                        "id": sid,
                        "kind": "clear",
                        "title": "Clear %s" % (ev.get("targetName") or ("RTV " + str(ev.get("rtv")))),
                        "summary": "清成 RGBA%s" % color,
                        "targetName": ev.get("targetName"),
                        "rtv": ev.get("rtv"),
                        "color": color,
                        "frameHint": "clear",
                    }
                )
            elif api == "CopyResource":
                sid += 1
                steps.append(
                    {
                        "id": sid,
                        "kind": "copy",
                        "role": "copy_shared",
                        "title": "CopyResource %s → %s" % (ev.get("srcName") or "src", ev.get("dstName") or "dst"),
                        "summary": "把工作 RT 拷到共享纹理（MISC_SHARED / OpenSharedResource）",
                        "srcName": ev.get("srcName"),
                        "dstName": ev.get("dstName"),
                        "srcId": ev.get("srcId"),
                        "dstId": ev.get("dstId"),
                        "frameHint": "copy",
                    }
                )
            elif api in ("DrawIndexed", "DrawIndexedInstanced", "Draw"):
                draw_n += 1
                d = self.draws[draw_n - 1]
                sid += 1
                blend = d.get("blend") or {}
                steps.append(
                    {
                        "id": sid,
                        "kind": "draw",
                        "role": d.get("role"),
                        "title": d.get("title"),
                        "summary": d.get("summary"),
                        "api": d.get("api"),
                        "instanced": d.get("instanced"),
                        "indexCount": d.get("indexCount"),
                        "instanceCount": d.get("instanceCount"),
                        "destName": d.get("destName"),
                        "sourceNames": d.get("sourceNames"),
                        "blend": blend,
                        "colorFormula": blend.get("colorFormula"),
                        "alphaFormula": blend.get("alphaFormula"),
                        "frameHint": d.get("role"),
                        "drawRef": draw_n - 1,
                        "cbMaps": d.get("cbMaps") or {},
                    }
                )
            elif api == "Present":
                sid += 1
                steps.append(
                    {
                        "id": sid,
                        "kind": "present",
                        "role": "present",
                        "title": "Present",
                        "summary": "IDXGISwapChain::Present，提交本帧",
                        "frameHint": "present",
                    }
                )
        return steps

    def headline(self):
        mode = self.meta["mode"]
        opaque = self.meta["opaque"]
        has_add = any((d.get("blend") or {}).get("name") == "BSAdd" for d in self.draws)
        if mode == "slice":
            indexed = [d for d in self.draws if not d.get("instanced")]
            sizes = []
            src_fmts = []
            for d in indexed:
                if d.get("role") not in ("sample_overlay", "sample_down"):
                    continue
                vp = d.get("viewport") or {}
                dest_tex = self._first_tex(d.get("dest"))
                src_tex = self._first_tex(d.get("sources"))
                w = int(dest_tex.get("width") or vp.get("width") or 0)
                h = int(dest_tex.get("height") or vp.get("height") or 0)
                if w:
                    label = "%s %d×%d" % (d.get("title") or "SampleOut", w, h)
                    if label not in sizes:
                        sizes.append(label)
                sf = src_tex.get("format") or ""
                sn = src_tex.get("name") or ""
                if sf or sn:
                    src_fmts.append("%s %s" % (sn or "src", sf))
            copies = len(self.copies)
            res = "；".join(sizes) or "未知分辨率"
            src_note = ""
            case_dir = (self.meta.get("dir") or "")
            unique_src = []
            for s in src_fmts:
                if s not in unique_src:
                    unique_src.append(s)
            if "HAP-Alpha" in case_dir:
                src_note = (
                    "源是 HAP-Alpha 路径上的 overlay（可能为 BC3 压缩面或解码后的 R8G8B8A8，"
                    "以 SampleOut 绑到的 SRV 为准：%s）。"
                    % ("；".join(unique_src) or "见 pipeline textures")
                )
            elif unique_src:
                src_note = "采样源：%s。" % "；".join(unique_src)
            return (
                "本帧是 SliceView / SampleOut 路径，不是旧的 NV12+Draw2 覆盖/叠加："
                "无 hw_tex、无 BSCover/BSAdd 名；%d 次全屏 DrawIndexed + CopyResource。"
                "SampleOut 工作：%s；CoverLike（SRC_ALPHA/INV_SRC_ALPHA）采样 overlay 后 Copy 到共享纹理（本帧 %d 次 CopyResource）；"
                "SliceView 用 BSPremulAlpha（ONE/INV_SRC_ALPHA）合成共享层。%s"
                % (len(indexed), res, copies, src_note)
            )
        if mode == "fade":
            return (
                "淡入淡出 = Draw2 仍绑定 BSCover，用 red.png 等全屏纹理做 Over；"
                "透明度来自每帧 Map 的 m_CBPSDrawing（32 字节，PS slot 3）和 m_CBXEffect，"
                "不是新的 Draw，也不是 BSAdd。本捕获只是淡入/淡出曲线上的一个时刻。"
            )
        if mode == "add" or has_add:
            core = "叠加 = 第二次全屏 Draw 绑定 BSAdd，而不是多一次 Draw。"
        else:
            core = "覆盖 = 第二次全屏 Draw 仍使用 BSCover（SrcAlpha / InvSrcAlpha）。"
        if opaque:
            extra = "不透明源纹理为 1920×1080 R8G8B8A8_UNORM。"
        else:
            extra = "带 Alpha 的源纹理为 4096×2160 BC3。"
        return core + " " + extra

    def infer_texture_name(self, tex):
        if tex.get("name"):
            return tex["name"]
        named = self.name_of(tex.get("id"))
        if named:
            return named
        fmt = tex.get("format") or ""
        bind = tex.get("bindFlags") or ""
        misc = tex.get("miscFlags") or ""
        w = tex.get("width") or 0
        shared = tex.get("shared") or ("SHARED" in misc)
        if "D24" in fmt:
            return "DepthStencil"
        if "BC3" in fmt:
            return "OverlaySource.BC3"
        if "R8G8B8A8" in fmt or "B8G8R8A8" in fmt:
            if "RENDER_TARGET" not in bind:
                if w >= 4000 and not shared:
                    return "OverlaySource.RGBA4K"
                return "SharedCopy.%s" % ("4K" if w >= 4000 else "1080") if shared else "OverlaySource.RGBA"
            if shared:
                return "SharedOutput.%s" % ("4K" if w >= 4000 else "1080")
            return "SampleOut.Work%s" % ("4K" if w >= 4000 else "1080")
        return ""

    def refresh_draw_labels(self):
        for d in self.draws:
            bid = d.get("blendId")
            if bid in self.blend_states:
                d["blend"] = dict(self.blend_states[bid])
            dests = d.get("dest") or []
            for info in dests:
                tid = info.get("resourceId")
                tex = self.textures.get(tid)
                if tex:
                    info["texture"] = tex
                    info["resourceName"] = tex.get("name") or info.get("resourceName")
            sources = d.get("sources") or []
            for info in sources:
                tid = info.get("resourceId")
                tex = self.textures.get(tid)
                if tex:
                    info["texture"] = tex
                    info["resourceName"] = tex.get("name") or info.get("resourceName")
            if dests:
                d["destName"] = (
                    dests[0].get("resourceName")
                    or dests[0].get("viewName")
                    or d.get("destName")
                    or ""
                )
            d["sourceNames"] = [
                s.get("resourceName") or s.get("viewName") or ("id:%s" % s.get("resourceId"))
                for s in sources
            ]
        for c in self.clears:
            c["targetName"] = self.display_name(c.get("rtv"))
        for ev in self.events:
            if ev.get("api") == "ClearRenderTargetView" and ev.get("rtv"):
                ev["targetName"] = self.display_name(ev.get("rtv"))
            if ev.get("api") == "CopyResource":
                ev["srcName"] = self.resource_label(ev.get("srcId"))
                ev["dstName"] = self.resource_label(ev.get("dstId"))
        for c in self.copies:
            c["srcName"] = self.resource_label(c.get("srcId"))
            c["dstName"] = self.resource_label(c.get("dstId"))

    def build(self, driver, thumb):
        # fill blend names that were assigned after create
        for bid, bs in self.blend_states.items():
            if not bs.get("name"):
                bs["name"] = self.name_of(bid)
            if not bs.get("name"):
                bs["name"] = infer_blend_name(bs)
            bs["colorFormula"] = color_formula(bs)
            bs["alphaFormula"] = alpha_formula(bs)
        for tid, tex in self.textures.items():
            tex["name"] = self.infer_texture_name(tex)
        self.refresh_draw_labels()
        self.classify_draws()
        steps = self.build_steps_ordered()
        named_tex = []
        for t in self.textures.values():
            item = dict(t)
            named_tex.append(item)
        named_tex.sort(key=lambda x: (x.get("name") or "", x.get("id") or 0))
        return {
            "case": self.meta["dir"],
            "rdc": self.meta["rdc"],
            "mode": self.meta["mode"],
            "opaque": self.meta["opaque"],
            "driver": driver,
            "thumbnail": thumb,
            "headline": self.headline(),
            "blendStates": list(self.blend_states.values()),
            "textures": named_tex,
            "draws": self.draws,
            "clears": self.clears,
            "copies": self.copies,
            "steps": steps,
            "names": {str(k): v for k, v in self.names.items()},
        }


def main():
    wanted = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    cases = [c for c in CASES if wanted is None or c["dir"] in wanted]
    if not cases:
        raise SystemExit("no matching cases: %s" % (sys.argv[1:],))
    summary_path = os.path.join(ROOT, "_tools", "summary.json")
    out_summary = []
    if wanted and os.path.isfile(summary_path):
        try:
            with open(summary_path, "r", encoding="utf-8") as f:
                out_summary = json.load(f)
        except Exception:
            out_summary = []
    by_dir = {item.get("dir"): item for item in out_summary if isinstance(item, dict)}
    for case in cases:
        folder = os.path.join(ROOT, case["dir"])
        xml_path = os.path.join(folder, "data", "capture.xml")
        if not os.path.isfile(xml_path):
            raise SystemExit("missing %s" % xml_path)
        print("parse", case["dir"])
        data = CaptureParser(xml_path, case).parse()
        out_path = os.path.join(folder, "data", "pipeline.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(
            "  draws=%d steps=%d blends=%d textures=%d -> %s"
            % (
                len(data["draws"]),
                len(data["steps"]),
                len(data["blendStates"]),
                len(data["textures"]),
                out_path,
            )
        )
        by_dir[case["dir"]] = {
            "dir": case["dir"],
            "headline": data["headline"],
            "drawRoles": [d.get("role") for d in data["draws"]],
            "blendOnDraws": [(d.get("blend") or {}).get("name") for d in data["draws"]],
        }
    ordered = []
    seen = set()
    for c in CASES:
        if c["dir"] in by_dir:
            ordered.append(by_dir[c["dir"]])
            seen.add(c["dir"])
    for k, v in by_dir.items():
        if k not in seen:
            ordered.append(v)
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(ordered, f, ensure_ascii=False, indent=2)
    print("wrote", summary_path)


if __name__ == "__main__":
    main()
