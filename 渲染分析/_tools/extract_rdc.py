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
]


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
    name = name.replace("ID3D11Device::", "")
    name = name.replace("IDXGISwapChain::", "")
    name = name.replace("Internal::", "")
    return name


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
        self.current = {
            "rtvs": [],
            "dsv": 0,
            "blend": 0,
            "srvs": [],
            "vs": 0,
            "ps": 0,
        }
        self.seq = 0

    def name_of(self, rid_val):
        if not rid_val:
            return ""
        return self.names.get(rid_val, "")

    def resolve_view(self, view_id):
        tex = self.view_to_resource.get(view_id, 0)
        return {
            "viewId": view_id,
            "resourceId": tex,
            "viewName": self.name_of(view_id),
            "resourceName": self.name_of(tex),
            "texture": self.textures.get(tex),
        }

    def display_name(self, view_id):
        info = self.resolve_view(view_id)
        return (
            info["resourceName"]
            or info["viewName"]
            or ("ResourceId::%s" % view_id if view_id else "")
        )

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
            tex = {
                "id": pid,
                "width": as_int(child(desc, "Width")) if desc is not None else 0,
                "height": as_int(child(desc, "Height")) if desc is not None else 0,
                "format": enum_str(child(desc, "Format")) if desc is not None else "",
                "usage": enum_str(child(desc, "Usage")) if desc is not None else "",
                "bindFlags": enum_str(child(desc, "BindFlags")) if desc is not None else "",
                "name": "",
            }
            self.textures[pid] = tex
            return

        if name in (
            "ID3D11Device::CreateRenderTargetView",
            "ID3D11Device::CreateShaderResourceView",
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
                blend["name"] = self.name_of(blend_id)
            dest = [self.resolve_view(v) for v in rtvs]
            sources = [self.resolve_view(v) for v in srvs]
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
            }
            self.draws.append(rec)
            self.push_event(api, ts, dur, {"drawIndex": len(self.draws)})
            return

        if name == "IDXGISwapChain::Present":
            self.push_event(api, ts, dur, {"syncInterval": as_int(child(chunk, "SyncInterval"))})
            return

    def push_event(self, api, ts, dur, extra):
        rec = {"seq": self.seq, "api": api, "timestamp": ts, "duration": dur}
        rec.update(extra)
        self.events.append(rec)

    def classify_draws(self):
        indexed = [d for d in self.draws if not d["instanced"]]
        n = 0
        for d in self.draws:
            blend_name = (d.get("blend") or {}).get("name") or ""
            dest_name = d.get("destName") or ""
            src_names = d.get("sourceNames") or []
            src_join = " ".join(src_names)
            if d["instanced"]:
                d["role"] = "watermark"
                d["title"] = "D2D 未授权水印"
                d["summary"] = "Direct2D 在 backbuffer 上绘制授权水印（与覆盖/叠加业务无关）"
                continue
            n += 1
            d["drawIndex"] = n
            if n == 1:
                d["role"] = "video"
                d["title"] = "Draw1 视频底图"
                d["summary"] = "将 NV12 视频平面采样到离屏 RT（%s），使用 %s" % (
                    dest_name or "offscreen",
                    blend_name or "current blend",
                )
            elif n == 2:
                if blend_name == "BSAdd":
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
        src_tex = None
        for t in self.textures.values():
            fmt = t.get("format") or ""
            if "BC3" in fmt:
                src_tex = t
                break
            if t.get("width") == 1920 and t.get("height") == 1080 and "R8G8B8A8" in fmt and "RENDER_TARGET" not in (t.get("bindFlags") or ""):
                src_tex = t
        if mode == "add" or has_add:
            core = "叠加 = 第二次全屏 Draw 绑定 BSAdd，而不是多一次 Draw。"
        else:
            core = "覆盖 = 第二次全屏 Draw 仍使用 BSCover（SrcAlpha / InvSrcAlpha）。"
        if opaque:
            extra = "不透明源纹理为 1920×1080 R8G8B8A8_UNORM。"
        else:
            extra = "带 Alpha 的源纹理为 4096×2160 BC3。"
        return core + " " + extra

    def build(self, driver, thumb):
        # fill blend names that were assigned after create
        for bid, bs in self.blend_states.items():
            if not bs.get("name"):
                bs["name"] = self.name_of(bid)
            bs["colorFormula"] = color_formula(bs)
            bs["alphaFormula"] = alpha_formula(bs)
        for tid, tex in self.textures.items():
            if not tex.get("name"):
                tex["name"] = self.name_of(tid)
            if not tex.get("name"):
                fmt = tex.get("format") or ""
                bind = tex.get("bindFlags") or ""
                if "BC3" in fmt:
                    tex["name"] = "OverlaySource.BC3"
                elif "R8G8B8A8" in fmt and "RENDER_TARGET" not in bind:
                    tex["name"] = "OverlaySource.RGBA"
                elif "D24" in fmt:
                    tex["name"] = "DepthStencil"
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
            "steps": steps,
            "names": {str(k): v for k, v in self.names.items()},
        }


def main():
    out_summary = []
    for case in CASES:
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
        out_summary.append(
            {
                "dir": case["dir"],
                "headline": data["headline"],
                "drawRoles": [d.get("role") for d in data["draws"]],
                "blendOnDraws": [(d.get("blend") or {}).get("name") for d in data["draws"]],
            }
        )
    summary_path = os.path.join(ROOT, "_tools", "summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(out_summary, f, ensure_ascii=False, indent=2)
    print("wrote", summary_path)


if __name__ == "__main__":
    main()
