# -*- coding: utf-8 -*-
"""Generate 分析报告.md and interactive index.html for each capture folder."""
from __future__ import print_function

import json
import os
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES = [
    "覆盖", "不透明覆盖", "叠加", "不透明叠加", "淡入淡出",
    "抓帧分析/1", "抓帧分析/2",
    "GM/HAP-Alpha1", "GM/HAP-Alpha2", "GM/HAP-Alpha3",
]


def png_rgba(path, w, h, pixels):
    """pixels: bytes length w*h*4"""

    def chunk(tag, data):
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw = b"".join(b"\x00" + pixels[y * w * 4 : (y + 1) * w * 4] for y in range(h))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(data)


def checker_png(path, w=480, h=270, c0=(40, 42, 48, 255), c1=(28, 30, 36, 255), cell=16):
    buf = bytearray(w * h * 4)
    for y in range(h):
        for x in range(w):
            c = c0 if ((x // cell) + (y // cell)) % 2 == 0 else c1
            i = (y * w + x) * 4
            buf[i : i + 4] = bytes(c)
    png_rgba(path, w, h, bytes(buf))


def solid_png(path, rgb, w=480, h=270, a=255):
    pix = bytes([rgb[0], rgb[1], rgb[2], a]) * (w * h)
    png_rgba(path, w, h, pix)


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ · 渲染过程</title>
<style>
:root {
  --bg: #12141a;
  --panel: #1b1e27;
  --line: #2c3140;
  --text: #e8eaef;
  --muted: #9aa3b5;
  --accent: #6ea8fe;
  --cover: #c084fc;
  --add: #fb923c;
  --video: #38bdf8;
  --ok: #4ade80;
}
* { box-sizing: border-box; }
html, body { margin: 0; background: var(--bg); color: var(--text); font: 14px/1.55 "Segoe UI", "Microsoft YaHei", sans-serif; }
a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
header {
  padding: 18px 24px 12px;
  border-bottom: 1px solid var(--line);
  background: var(--panel);
}
header h1 { margin: 0 0 6px; font-size: 22px; font-weight: 650; }
.headline { color: var(--muted); max-width: 980px; }
.nav { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 12px; }
.nav a {
  padding: 4px 10px; border: 1px solid var(--line); border-radius: 4px;
  color: var(--text); background: #151821;
}
.nav a.here { border-color: var(--accent); color: var(--accent); }
.layout { display: grid; grid-template-columns: 280px 1fr 320px; gap: 16px; padding: 16px 24px 32px; }
@media (max-width: 1100px) { .layout { grid-template-columns: 1fr; } }
.panel { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 14px; }
h2 { margin: 0 0 10px; font-size: 13px; letter-spacing: .04em; text-transform: uppercase; color: var(--muted); font-weight: 650; }
.steps { list-style: none; margin: 0; padding: 0; }
.steps li {
  padding: 8px 10px; margin: 0 0 6px; border: 1px solid transparent; border-radius: 6px;
  cursor: pointer; color: var(--muted);
}
.steps li:hover { background: #222632; }
.steps li.active { border-color: var(--accent); color: var(--text); background: #1a2438; }
.steps .k { font-size: 11px; color: var(--accent); margin-right: 6px; }
.controls { display: flex; gap: 8px; margin: 12px 0 4px; }
button {
  background: #151821; color: var(--text); border: 1px solid var(--line);
  border-radius: 4px; padding: 6px 12px; cursor: pointer;
}
button:hover { border-color: var(--accent); }
.stage-img {
  width: 100%; aspect-ratio: 16/9; object-fit: contain; background: #0b0d12;
  border: 1px solid var(--line); border-radius: 6px;
}
.stage-canvas { width: 100%; height: auto; display: block; background: #0b0d12; border: 1px solid var(--line); border-radius: 6px; }
.caption { color: var(--muted); font-size: 12px; margin-top: 8px; }
svg.graph { width: 100%; height: 220px; }
.formula {
  font-family: Consolas, "Cascadia Mono", monospace; font-size: 12px;
  background: #10131a; border: 1px solid var(--line); border-radius: 6px;
  padding: 10px; white-space: pre-wrap;
}
.kv { display: grid; grid-template-columns: 92px 1fr; gap: 4px 8px; font-size: 13px; }
.kv span { color: var(--muted); }
.seq { width: 100%; overflow-x: auto; }
.seq svg { min-width: 720px; }
footer { padding: 8px 24px 24px; color: var(--muted); font-size: 12px; }
.badge { display: inline-block; padding: 1px 7px; border-radius: 99px; font-size: 11px; margin-left: 6px; }
.badge.cover { background: #3b2a55; color: var(--cover); }
.badge.add { background: #4a2e16; color: var(--add); }
.badge.fade { background: #14332a; color: var(--ok); }
.badge.slice { background: #1a2740; color: var(--accent); }
</style>
</head>
<body>
<header>
  <h1>__TITLE__<span class="badge __BADGECLASS__">__BADGELABEL__</span></h1>
  <div class="headline">__HEADLINE__</div>
  <nav class="nav">
    <a href="__NAV_PREFIX__覆盖/index.html" class="__NAV_COVER__">覆盖</a>
    <a href="__NAV_PREFIX__不透明覆盖/index.html" class="__NAV_OPAQUE_COVER__">不透明覆盖</a>
    <a href="__NAV_PREFIX__叠加/index.html" class="__NAV_ADD__">叠加</a>
    <a href="__NAV_PREFIX__不透明叠加/index.html" class="__NAV_OPAQUE_ADD__">不透明叠加</a>
    <a href="__NAV_PREFIX__淡入淡出/index.html" class="__NAV_FADE__">淡入淡出</a>
    <a href="__NAV_PREFIX__抓帧分析/1/index.html" class="__NAV_SLICE1__">抓帧1</a>
    <a href="__NAV_PREFIX__抓帧分析/2/index.html" class="__NAV_SLICE2__">抓帧2</a>
    <a href="__NAV_PREFIX__GM/HAP-Alpha1/index.html" class="__NAV_HAP1__">HAP1</a>
    <a href="__NAV_PREFIX__GM/HAP-Alpha2/index.html" class="__NAV_HAP2__">HAP2</a>
    <a href="__NAV_PREFIX__GM/HAP-Alpha3/index.html" class="__NAV_HAP3__">HAP3</a>
__LEARN_NAV__
    <a href="./分析报告.md">分析报告.md</a>
  </nav>
</header>
<div class="layout">
  <aside class="panel">
    <h2>时序步进</h2>
    <ul class="steps" id="steps"></ul>
    <div class="controls">
      <button id="prev">上一步</button>
      <button id="play">播放</button>
      <button id="next">下一步</button>
    </div>
    <div class="caption">快捷键：← → 空格。自动播放约 1.2s / 步。</div>
  </aside>
  <main>
    <div class="panel" style="margin-bottom:16px">
      <h2>本阶段画面</h2>
      <canvas id="demo" class="stage-canvas" width="960" height="540"></canvas>
      <img id="thumb" class="stage-img" alt="present thumbnail" style="display:none;margin-top:8px">
      <div class="caption" id="stageCap"></div>
    </div>
    <div class="panel">
      <h2>运行图 · 纹理 / RT 数据流</h2>
      <svg class="graph" id="graph" viewBox="0 0 640 220"></svg>
    </div>
  </main>
  <aside>
    <div class="panel" style="margin-bottom:16px">
      <h2>透明度 / Blend</h2>
      <div class="kv" id="blendkv"></div>
      <div class="formula" id="formula"></div>
    </div>
__SLICE_FAQ__
    <div class="panel">
      <h2>CPU 时序（本步）</h2>
      <div class="seq"><svg id="seq" viewBox="0 0 720 140"></svg></div>
    </div>
  </aside>
</div>
<footer>
  数据来自 RenderDoc 1.20 XML 导出（D3D11）。Present 缩略图为捕获内嵌图。分阶段画面由管线状态按 BSCover / BSAdd 公式重建；qrenderdoc 回放在本环境未能导出逐 Draw RT。
</footer>
<script>
const DATA = __DATA__;
const STEPS = DATA.steps || [];
const MODE = DATA.mode;
const OPAQUE = !!DATA.opaque;
let idx = 0, timer = null, fadeT = 0, fadeRaf = 0;

function $(id){ return document.getElementById(id); }

function renderSteps(){
  const ul = $("steps");
  ul.innerHTML = STEPS.map((s,i) => {
    const k = s.kind === "draw" ? (s.role || "draw") : s.kind;
    return `<li data-i="${i}" class="${i===idx?"active":""}"><span class="k">${k}</span>${s.title}</li>`;
  }).join("");
  ul.querySelectorAll("li").forEach(li => li.onclick = () => { idx = +li.dataset.i; refresh(); });
}

function blendOf(step){
  return (step && step.blend) || {};
}

function renderBlend(step){
  const b = blendOf(step);
  const kv = $("blendkv");
  if (step.kind !== "draw") {
    kv.innerHTML = `<span>阶段</span><div>${step.title}</div><span>说明</span><div>${step.summary||""}</div>`;
    if (step.kind === "clear") $("formula").textContent = "RT = clearColor  (alpha 写入 Clear 指定值)";
    else if (step.kind === "copy") $("formula").textContent = "dst = src  (CopyResource，无 Blend，整张拷到 SHARED)";
    else $("formula").textContent = "提交交换链，无新的混合计算";
    return;
  }
  kv.innerHTML = [
    ["BlendState", b.name || ("id "+(b.id||""))],
    ["BlendEnable", String(!!b.blendEnable)],
    ["SrcBlend", b.srcBlend || "-"],
    ["DestBlend", b.destBlend || "-"],
    ["SrcAlpha", b.srcBlendAlpha || "-"],
    ["DestAlpha", b.destBlendAlpha || "-"],
    ["目标 RT", step.destName || "-"],
    ["源 SRV", (step.sourceNames||[]).join(", ") || "-"]
  ].map(([k,v]) => `<span>${k}</span><div>${v}</div>`).join("");
  const cbs = step.cbMaps || {};
  const cbLines = Object.keys(cbs).map(k => k + "  Map " + (cbs[k].byteLength||"?") + "B");
  $("formula").textContent = (b.colorFormula||"") + "\n" + (b.alphaFormula||"")
    + (cbLines.length ? "\n\n本 Draw 前更新的 CB:\n" + cbLines.join("\n") : "");
}

function node(svg, x, y, w, h, label, on){
  const col = on ? "#6ea8fe" : "#2c3140";
  const fill = on ? "#1a2438" : "#151821";
  return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="6" fill="${fill}" stroke="${col}"/>
    <text x="${x+w/2}" y="${y+h/2+4}" text-anchor="middle" fill="#e8eaef" font-size="11">${label}</text>`;
}
function edge(x1,y1,x2,y2, on, label){
  const col = on ? "#fb923c" : "#3d4456";
  const mid = (x1+x2)/2;
  return `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${col}" stroke-width="${on?2.4:1}"/>
    <text x="${mid}" y="${(y1+y2)/2-6}" text-anchor="middle" fill="${on?"#fb923c":"#9aa3b5"}" font-size="10">${label||""}</text>`;
}

function renderGraph(step){
  const role = step.role || step.kind;
  if (MODE === "slice") {
    const on = (name) => {
      if (role === "sample_overlay" || (role==="copy_shared" && (step.title||"").indexOf("4K")>=0)) return name==="ov"||name==="w4k"||name==="s4k";
      if (role === "sample_down" || (role==="copy_shared" && (step.title||"").indexOf("1080")>=0)) return name==="w1080"||name==="s1080";
      if (role === "composite_premul_4k") return name==="s4k"||name==="slice";
      if (role === "composite_premul_1080") return name==="s1080"||name==="slice";
      if (role === "blit_offscreen") return name==="slice"||name==="off";
      if (role === "blit_backbuffer" || role === "watermark" || role === "present") return name==="off"||name==="bb";
      if (step.kind === "clear") return true;
      if (role === "copy_shared") return name==="w4k"||name==="s4k"||name==="w1080"||name==="s1080";
      return false;
    };
    $("graph").innerHTML =
      node(null, 10, 20, 90, 34, "4K BC3", on("ov")) +
      node(null, 130, 20, 100, 34, "Work4K", on("w4k")) +
      node(null, 260, 20, 100, 34, "Shared4K", on("s4k")) +
      node(null, 10, 90, 90, 34, "Work1080", on("w1080")) +
      node(null, 130, 90, 100, 34, "Shared1080", on("s1080")) +
      node(null, 370, 50, 110, 40, "SliceView", on("slice")) +
      node(null, 500, 20, 90, 34, "Offscreen", on("off")) +
      node(null, 500, 90, 90, 34, "Backbuffer", on("bb")) +
      edge(100,37, 130,37, on("ov")&&on("w4k"), "CoverLike") +
      edge(230,37, 260,37, on("w4k")&&on("s4k"), "Copy") +
      edge(360,37, 370,70, on("s4k")&&on("slice"), "Premul") +
      edge(230,107, 370,80, on("s1080")&&on("slice"), "Premul") +
      edge(100,107, 130,107, on("w1080"), "CoverLike") +
      edge(480,70, 500,37, on("slice")&&on("off"), "Draw5") +
      edge(545,54, 545,90, on("off")&&on("bb"), "Draw6");
    return;
  }
  const on = (name) => {
    if (role === "video" && name === "nv12") return true;
    if ((role||"").indexOf("overlay")>=0 && name === "ov") return true;
    if (role === "video" || (role||"").indexOf("overlay")>=0) return name === "rtA";
    if (role === "blit_offscreen") return name === "rtA" || name === "rtB";
    if (role === "blit_backbuffer" || role === "watermark" || role === "present") return name === "bb" || name === "rtB";
    if (step.kind === "clear") return name === "rtA" || name === "rtB" || name === "bb";
    return false;
  };
  const e = (a,b) => on(a) && on(b);
  $("graph").innerHTML =
    node(null, 20, 30, 110, 40, "NV12 视频", on("nv12")) +
    node(null, 20, 140, 110, 40, MODE==="fade" ? "red.png" : (OPAQUE ? "1080p RGBA" : "4K BC3 图"), on("ov")) +
    node(null, 200, 80, 150, 44, "Offscreen RT", on("rtA")) +
    node(null, 400, 80, 110, 44, "CustomOff", on("rtB")) +
    node(null, 540, 80, 90, 44, "Backbuffer", on("bb")) +
    edge(130,50, 200,100, e("nv12","rtA") || role==="video", "Draw1") +
    edge(130,160, 200,110, e("ov","rtA") || (role||"").indexOf("overlay")>=0, MODE==="add"?"Draw2 BSAdd":(MODE==="fade"?"Draw2 fade×Cover":"Draw2 BSCover")) +
    edge(350,102, 400,102, role==="blit_offscreen", "Draw3") +
    edge(510,102, 540,102, role==="blit_backbuffer"||role==="watermark"||role==="present", "Draw4");
}

function renderSeq(step){
  const items = MODE==="slice"
    ? ["Clear","SampleOut","CopyShared","Premul","Present"]
    : ["Clear","OMSetBlend","PSSetSRV","Draw","Present"];
  let hi = 0;
  if (step.kind === "clear") hi = 0;
  else if (step.kind === "present") hi = 4;
  else if (step.kind === "copy" || step.role === "copy_shared") hi = 2;
  else if ((step.role||"").indexOf("sample")>=0) hi = 1;
  else if ((step.role||"").indexOf("premul")>=0 || step.role==="blit_offscreen") hi = 3;
  else if ((step.role||"").indexOf("overlay")>=0) hi = 1;
  else hi = 3;
  let x = 30;
  let html = `<text x="16" y="24" fill="#9aa3b5" font-size="11">D3D11 Immediate Context</text>`;
  items.forEach((name,i) => {
    const on = i === hi;
    html += `<rect x="${x}" y="50" width="120" height="36" rx="4" fill="${on?"#1a2438":"#151821"}" stroke="${on?"#6ea8fe":"#2c3140"}"/>
      <text x="${x+60}" y="73" text-anchor="middle" fill="#e8eaef" font-size="12">${name}</text>`;
    if (i < items.length-1) html += `<line x1="${x+120}" y1="68" x2="${x+140}" y2="68" stroke="#3d4456"/>`;
    x += 140;
  });
  $("seq").innerHTML = html;
}

function drawDemo(step){
  const cv = $("demo");
  const ctx = cv.getContext("2d");
  const W = cv.width, H = cv.height;
  ctx.clearRect(0,0,W,H);
  // checker
  for (let y=0;y<H;y+=16) for (let x=0;x<W;x+=16) {
    ctx.fillStyle = ((x+y)/16)%2 ? "#1c1f27" : "#151821";
    ctx.fillRect(x,y,16,16);
  }
  const role = step.role || step.kind;
  const videoColor = MODE==="fade" ? "#7c2d12" : ((MODE==="cover" && !OPAQUE) ? "#1d4ed8" : (OPAQUE && MODE==="cover" ? "#111827" : "#312e81"));
  function video(){
    ctx.fillStyle = videoColor;
    ctx.fillRect(0,0,W,H);
    if (!(MODE==="cover" && OPAQUE)) {
      ctx.fillStyle = "rgba(255,255,255,0.12)";
      ctx.beginPath(); ctx.ellipse(W*0.38, H*0.52, 90, 120, 0, 0, Math.PI*2); ctx.fill();
      ctx.fillStyle = "rgba(226,232,240,0.35)";
      ctx.fillRect(W*0.62, H*0.42, 70, 16);
    }
  }
  function overlay(op){
    // magenta circle + photo blob, matching captures
    const circleA = OPAQUE ? 1 : (MODE==="add" ? 0.45 : 1);
    const blobA = OPAQUE ? 1 : (MODE==="add" ? 0.35 : 1);
    if (op === "cover") {
      ctx.globalCompositeOperation = "source-over";
      ctx.fillStyle = OPAQUE ? "rgb(220,20,20)" : `rgba(192,38,211,${circleA})`;
      if (OPAQUE) { ctx.fillRect(0,0,W,H); return; }
      ctx.beginPath(); ctx.arc(W*0.22, H*0.48, 120, 0, Math.PI*2); ctx.fill();
      ctx.fillStyle = "rgba(30,30,40,1)";
      ctx.beginPath();
      ctx.moveTo(W*0.58, H*0.18); ctx.bezierCurveTo(W*0.9,H*0.1, W*0.95,H*0.55, W*0.7,H*0.62);
      ctx.bezierCurveTo(W*0.52,H*0.68, W*0.5,H*0.3, W*0.58,H*0.18); ctx.fill();
    } else {
      ctx.globalCompositeOperation = "source-over";
      ctx.save();
      ctx.globalAlpha = 1;
      // approximate BSAdd: src*srcA + dst*dstA, dest is opaque video so dstA=1
      // => dst + src*srcA  (additive)
      ctx.globalCompositeOperation = "lighter";
      ctx.fillStyle = OPAQUE ? "rgba(220,0,0,0.85)" : `rgba(244,114,182,${circleA})`;
      if (OPAQUE) { ctx.fillRect(0,0,W,H); ctx.restore(); ctx.globalCompositeOperation="source-over"; return; }
      ctx.beginPath(); ctx.arc(W*0.22, H*0.48, 120, 0, Math.PI*2); ctx.fill();
      ctx.fillStyle = `rgba(15,15,20,${blobA})`;
      ctx.beginPath();
      ctx.moveTo(W*0.58, H*0.18); ctx.bezierCurveTo(W*0.9,H*0.1, W*0.95,H*0.55, W*0.7,H*0.62);
      ctx.bezierCurveTo(W*0.52,H*0.68, W*0.5,H*0.3, W*0.58,H*0.18); ctx.fill();
      ctx.restore();
      ctx.globalCompositeOperation = "source-over";
    }
  }
  function overlayFade(alpha){
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.globalCompositeOperation = "source-over";
    ctx.fillStyle = "rgba(248,250,252,0.92)";
    ctx.font = "bold 54px Georgia, serif";
    ctx.textAlign = "center";
    ctx.strokeStyle = "rgba(20,20,24,0.85)";
    ctx.lineWidth = 3;
    ctx.strokeText("Shape Of You", W*0.5, H*0.82);
    ctx.fillText("Shape Of You", W*0.5, H*0.82);
    ctx.restore();
  }
  function watermark(){
    ctx.fillStyle = "rgba(200,200,210,0.55)";
    ctx.font = "20px Microsoft YaHei, sans-serif";
    ctx.fillText("GrandShow EE 未授权", W*0.52, H*0.78);
    ctx.font = "16px Microsoft YaHei, sans-serif";
    ctx.fillText("仅供个人学习、研究", W*0.52, H*0.84);
  }

  if (MODE==="slice") {
    function sliceOverlay(alpha){
      ctx.save();
      ctx.globalAlpha = alpha == null ? 1 : alpha;
      ctx.fillStyle = "rgba(192,38,211,0.92)";
      ctx.beginPath(); ctx.arc(W*0.22, H*0.48, 120, 0, Math.PI*2); ctx.fill();
      ctx.fillStyle = "rgba(30,30,40,0.95)";
      ctx.beginPath();
      ctx.moveTo(W*0.58, H*0.18); ctx.bezierCurveTo(W*0.9,H*0.1, W*0.95,H*0.55, W*0.7,H*0.62);
      ctx.bezierCurveTo(W*0.52,H*0.68, W*0.5,H*0.3, W*0.58,H*0.18); ctx.fill();
      ctx.restore();
    }
    if (role === "clear") {
      const col = (step.color||[0,0,0,0]);
      if (col[3] > 0.5) {
        ctx.fillStyle = `rgba(${col[0]*255},${col[1]*255},${col[2]*255},${col[3]})`;
        ctx.fillRect(0,0,W,H);
      }
    } else if (role === "sample_overlay" || role === "sample_down") {
      ctx.fillStyle = "#0f172a";
      ctx.fillRect(0,0,W,H);
      sliceOverlay(role === "sample_down" ? 0.85 : 1);
    } else if (role === "copy_shared") {
      ctx.fillStyle = "#0f172a";
      ctx.fillRect(0,0,W,H);
      sliceOverlay(1);
      ctx.fillStyle = "rgba(110,168,254,0.9)";
      ctx.font = "22px Segoe UI, Microsoft YaHei, sans-serif";
      ctx.fillText("CopyResource → SHARED", W*0.08, H*0.12);
    } else if (role !== "clear") {
      ctx.fillStyle = "#111827";
      ctx.fillRect(0,0,W,H);
      sliceOverlay(1);
      if (role === "watermark" || role === "present") watermark();
    }
  } else if (role === "clear") {
    // leave checker / or black
    const col = (step.color||[0,0,0,0]);
    if (col[3] > 0.5) {
      ctx.fillStyle = `rgba(${col[0]*255},${col[1]*255},${col[2]*255},${col[3]})`;
      ctx.fillRect(0,0,W,H);
    }
  } else if (role === "video") {
    video();
  } else if (role === "overlay_cover") {
    video(); overlay("cover");
  } else if (role === "overlay_add") {
    video(); overlay("add");
  } else if (role === "overlay_fade") {
    video();
    overlayFade(0.5 - 0.5 * Math.cos(fadeT));
  } else if (role === "blit_offscreen" || role === "blit_backbuffer") {
    video();
    if (MODE==="fade") overlayFade(0.85);
    else overlay(MODE==="add"?"add":"cover");
  } else if (role === "watermark" || role === "present") {
    video();
    if (MODE==="fade") overlayFade(0.85);
    else overlay(MODE==="add"?"add":"cover");
    watermark();
  }

  const thumb = $("thumb");
  if (role === "present" || role === "watermark") {
    thumb.src = "frames/thumbnail.png";
    thumb.style.display = "block";
  } else {
    thumb.style.display = "none";
  }
  $("stageCap").textContent = (step.summary || step.title) +
    (role==="present" || role==="watermark" ? "  下方为捕获缩略图实拍。" : "  上方为按 Blend 公式重建的阶段示意。");
}

function refresh(){
  const step = STEPS[idx] || {title:"", kind:"present"};
  renderSteps();
  renderBlend(step);
  renderGraph(step);
  renderSeq(step);
  drawDemo(step);
  if (fadeRaf) { cancelAnimationFrame(fadeRaf); fadeRaf = 0; }
  if ((step.role||"") === "overlay_fade") {
    const tick = () => {
      fadeT += 0.04;
      drawDemo(STEPS[idx]);
      fadeRaf = requestAnimationFrame(tick);
    };
    fadeRaf = requestAnimationFrame(tick);
  }
}

$("prev").onclick = () => { idx = (idx+STEPS.length-1)%STEPS.length; refresh(); };
$("next").onclick = () => { idx = (idx+1)%STEPS.length; refresh(); };
$("play").onclick = () => {
  if (timer) { clearInterval(timer); timer=null; $("play").textContent="播放"; return; }
  $("play").textContent="暂停";
  timer = setInterval(() => { idx = (idx+1)%STEPS.length; refresh(); }, 1200);
};
document.addEventListener("keydown", e => {
  if (e.key==="ArrowRight" || e.key===" ") { e.preventDefault(); $("next").click(); }
  if (e.key==="ArrowLeft") { e.preventDefault(); $("prev").click(); }
});
refresh();
</script>
</body>
</html>
"""

REPORT_TEMPLATE = """# {title} · 渲染分析

> 捕获：`{rdc}` · API：{driver} · 分辨率：1920×1080 · 工具：RenderDoc 1.20（`renderdoccmd convert/thumb` + XML 解析）

## 一句话结论

**{headline}**

四种模式走同一条 D3D11 管线，Draw 次数相同。差异只发生在 **Draw2（全屏四边形把叠加图打到离屏 RT）** 的 `OMSetBlendState`，以及叠加源纹理是否带 Alpha。

## 覆盖 / 叠加 / 透明度 分别怎么做

### 覆盖（BSCover）

- Debug name：`BSCover`（本捕获中 ResourceId `{cover_id}`）
- 颜色：`SrcBlend = SRC_ALPHA`，`DestBlend = INV_SRC_ALPHA`
- 公式：`out.rgb = src.rgb * src.a + dst.rgb * (1 - src.a)`
- Alpha：`out.a = src.a + dst.a`（SrcBlendAlpha=ONE, DestBlendAlpha=ONE）
- 语义：Porter-Duff **Src Over Dst**。源不透明处完全替换目标（视频被挡住）；源透明处露出视频。
- 本模式 Draw2 是否使用它：**{cover_used}**

### 叠加（BSAdd）

- Debug name：`BSAdd`（本捕获中 ResourceId `{add_id}`）
- 颜色：`SrcBlend = SRC_ALPHA`，`DestBlend = DEST_ALPHA`
- 公式：`out.rgb = src.rgb * src.a + dst.rgb * dst.a`
- 语义：结果同时吃源 alpha 和**目标 alpha**。Draw1 把视频画进已 Clear 为 `(0,0,0,0)` 的 RT 后，视频像素 `dst.a ≈ 1`，于是 Draw2 近似变成 `video + overlay * src.a`（加性），半透明图形会透出底图，而不是切掉底图。
- 本模式 Draw2 是否使用它：**{add_used}**

### 不透明源 vs 带 Alpha 源

- 不透明捕获：叠加源为 **1920×1080 `R8G8B8A8_UNORM`**（整屏色块，alpha 视为 1）
  - 覆盖：`out = red`，视频完全消失（本目录若为不透明覆盖，缩略图即整屏红 + 水印）
  - 叠加：`out = red + video`，整帧被染红但仍能看见人物
- 带 Alpha 捕获：叠加源为 **4096×2160 `BC3`**（品红圆 + 照片挖空等，含 mask）
  - 覆盖：不透明 glyph 实心盖住蓝底视频
  - 叠加：同一套图形变成半透明叠色

## 运行过程（与时序图对应）

```mermaid
sequenceDiagram
    participant App as GrandShowPEDisplayer
    participant Ctx as ID3D11DeviceContext
    participant RT as Offscreen RT
    participant BB as Dx11_BackBuffer

    App->>Ctx: ClearRenderTargetView (0,0,0,0)
    App->>Ctx: OMSetBlendState(BSCover)
    App->>Ctx: PSSetShaderResources(NV12 Y + UV)
    App->>RT: DrawIndexed(6)  Draw1 视频
    App->>Ctx: OMSetBlendState({draw2_blend})
    App->>Ctx: PSSetShaderResources(叠加纹理)
    App->>RT: DrawIndexed(6)  Draw2 覆盖或叠加
    App->>Ctx: DrawIndexed(6)  Draw3 离屏转发
    App->>BB: DrawIndexed(6)  Draw4 blit
    App->>BB: DrawIndexedInstanced(23)  D2D 水印
    App->>BB: Present
```

逐步说明：

{step_list}

## 纹理清单

{tex_table}

说明：

- `hw_tex.pTextureY`：1280×720 **NV12** 视频面，Draw1 绑两个 SRV（Y 平面 `R8`、UV 平面 `R8G8`）。
- `OverlaySource.BC3` / `OverlaySource.RGBA`：Draw2 的覆盖/叠加源图。
- `CustomOffScreenRendererVec.Texture` / `ScreenItemRenderer.Texture` / `CustomOffScreenRenderer.Texture`：业务离屏链。
- `Dx11_BackBuffer`：交换链。256×80 灰度表属于 D2D 文字，不是业务叠加图。

## Draw 级混合状态

{draw_table}

叠加捕获里 Draw3 往往**不会**重新 `OMSetBlendState`，因此会短暂残留 `BSAdd`；Draw4 在提交 backbuffer 前会切回 `BSCover`。这不影响 Draw2 的模式差异。

## 与缩略图的对应

- **覆盖**：蓝底视频上实心品红圆 + 照片形 mask，符合 Over：不透明源盖住目标。
- **不透明覆盖**：整屏红，视频不可见，符合 `src.a=1` 的 Over。
- **叠加**：同一套圆/色块变成透底叠色，符合 `video + src*src.a`。
- **不透明叠加**：整帧红调但人物仍在，符合不透明红的加性叠加。
- 半透明灰字「GrandShow EE 未授权」是 **最后一次 D2D `DrawIndexedInstanced`（23 个 glyph）**，与 `BSCover`/`BSAdd` 业务层无关。

## 交互页

打开同目录 [`index.html`](index.html)，可步进/自动播放 Clear → Draw1 → Draw2 → Draw3 → Draw4 → 水印 → Present，并对照混合公式与运行图。Present 步骤会显示本捕获内嵌缩略图。

## 数据文件

- `data/capture.xml`：`renderdoccmd convert -c xml`
- `data/timeline.chrome.json`：Chrome trace 时间线
- `data/pipeline.json`：本脚本抽出的管线快照
- `frames/thumbnail.png`：捕获缩略图

若要在本机导出逐 Draw 的 RT 截图，可运行 `_tools/dump_one.cmd 覆盖`（或另外三个目录名）。脚本通过 `qrenderdoc --python` 在每个 Draw 上 `SaveTexture`。本分析会话中 Qt UI 会挂起，因此 HTML 用 Canvas 按 Blend 公式重建阶段画面，Present 仍使用实拍缩略图。
"""

FADE_REPORT_TEMPLATE = """# {title} · 渲染分析

> 捕获：`{rdc}` · API：{driver} · 分辨率：1920×1080 · 工具：RenderDoc 1.20（`renderdoccmd convert/thumb` + XML 解析）

## 一句话结论

**{headline}**

淡入淡出和覆盖/叠加走**同一条** D3D11 管线（4 次全屏 `DrawIndexed` + D2D 水印）。它**没有**新的 Draw，也**没有** `BSAdd`。变化在 Draw2：全屏纹理（本帧为 `red.png`）仍用 `BSCover` 做 Over，透明度由像素着色器常量缓冲每帧 `Map` 写入。

## 覆盖 / 叠加 / 透明度 分别怎么做

### 覆盖（BSCover）— 本捕获 Draw2 用的就是它

- Debug name：`BSCover`（ResourceId `{cover_id}`）
- 公式：`out.rgb = src.rgb * src.a + dst.rgb * (1 - src.a)`
- 本模式 Draw2 是否使用它：**是**

### 叠加（BSAdd）— 本捕获未使用

- 本捕获**未创建**名为 `BSAdd` 的 BlendState。
- 本模式 Draw2 是否使用它：**否**

### 淡入淡出（着色器常量 × 纹理 Alpha）

- Draw2 源：`red.png`，1920×1080 `R8G8B8A8_UNORM`，只绑 SRV。带 alpha 的全屏层（标题「Shape Of You」等）叠在 NV12 视频上。
- 每帧 Draw 前 `Map` **`BasicEffect.m_CBPSDrawing`**（32 字节，PS slot 3）和绑定 **`BasicEffect.m_CBXEffect`**（432 字节，PS slot 6）。
- 有效 alpha ≈ 纹理 alpha × CB 里的不透明度。时间轴在 CPU 上推进，GPU 每帧只看到一个常数。
- XML-only 导出里 `MapWrittenData` 只有 buffer 索引、没有 float 原文（`zip.xml` 在本机 RenderDoc 1.20 未打出二进制包），因此报告记录 **Map 字节数**，不虚构具体 0~1 采样值。
- 单帧 `.rdc` 只是淡入/淡出曲线上的**一个时刻**；交互页用 Canvas 把 overlay 的 `globalAlpha` 从 0→1→0 循环，用来示意设计，不是把整段动画重建出来。

## 运行过程（与时序图对应）

```mermaid
sequenceDiagram
    participant App as GrandShowPEDisplayer
    participant Ctx as ID3D11DeviceContext
    participant RT as Offscreen RT
    participant BB as Dx11_BackBuffer

    App->>Ctx: ClearRenderTargetView (0,0,0,0)
    App->>Ctx: OMSetBlendState(BSCover)
    App->>Ctx: PSSetShaderResources(NV12 Y + UV)
    App->>RT: DrawIndexed(6)  Draw1 视频
    App->>Ctx: Map m_CBPSDrawing 32B
    App->>Ctx: PSSetShaderResources(red.png)
    App->>RT: DrawIndexed(6)  Draw2 淡入淡出 Over
    App->>Ctx: DrawIndexed(6)  Draw3 离屏转发
    App->>BB: DrawIndexed(6)  Draw4 blit
    App->>BB: DrawIndexedInstanced  D2D 水印
    App->>BB: Present
```

逐步说明：

{step_list}

## 纹理清单

{tex_table}

说明：

- `hw_tex.pTextureY`：1280×720 **NV12** 视频面，Draw1 的底图。
- `red.png`：Draw2 淡入淡出层（全屏 RGBA + alpha）。
- `CustomOffScreenRendererVec.Texture` / `ScreenItemRenderer.Texture` / `CustomOffScreenRenderer.Texture`：离屏链。
- `Dx11_BackBuffer`：交换链。D2D 256×80 灰度表只服务水印，与淡入淡出无关。

## Draw 级混合状态

{draw_table}

Draw2 前更新的常量缓冲见上表各 Draw 的 `cbMaps`（`pipeline.json`）。Draw3/Draw4 仍是 blit，不负责淡入淡出。

## 与缩略图的对应

- 演播室人物 + 底部「Shape Of You」：视频底图上的标题层，处于某一不透明度。
- 半透明「GrandShow EE 未授权」是最后一次 D2D `DrawIndexedInstanced`，与淡入淡出无关。

## 交互页

打开同目录 [`index.html`](index.html)。停在 Draw2 时 Canvas 会循环淡入淡出；Present / 水印步骤显示本捕获内嵌缩略图。

## 数据文件

- `data/capture.xml`：`renderdoccmd convert -c xml`
- `data/timeline.chrome.json`：Chrome trace 时间线
- `data/pipeline.json`：管线快照（含各 Draw 的 `cbMaps`）
- `frames/thumbnail.png`：捕获缩略图
"""

SLICE_REPORT_TEMPLATE = """# {title} · 渲染分析

> 捕获：`{rdc}` · API：{driver} · 分辨率：1920×1080 · 工具：RenderDoc 1.20（`renderdoccmd convert/thumb` + XML 解析）

## 一句话结论

**{headline}**

这两帧走的是 **SliceView / SampleOut** 路径，不是根目录五个捕获里的「NV12 视频 + Draw2 覆盖/叠加」。证据：没有 `hw_tex` / NV12，没有 debug 名 `BSCover` / `BSAdd`，全屏 `DrawIndexed` 是 **6 次**（外加 D2D 水印），并且用 `CopyResource` / `OpenSharedResource` 把工作 RT 送进共享纹理。

## 覆盖 / 叠加 / 预乘 分别怎么做

### CoverLike（未命名 BlendState，ResourceId `{cover_id}`）

- 公式与旧 `BSCover` 相同：`SrcBlend = SRC_ALPHA`，`DestBlend = INV_SRC_ALPHA`
- `out.rgb = src.rgb * src.a + dst.rgb * (1 - src.a)`
- 用在 SampleOut 的 4K / 1080 工作 RT 上，把 overlay（4K BC3 或共享拷贝）采进去。本捕获**没有**把这个 state 命名为 `BSCover`。

### BSPremulAlpha（ResourceId `{premul_id}`）

- `SrcBlend = ONE`，`DestBlend = INV_SRC_ALPHA`
- `out.rgb = src.rgb + dst.rgb * (1 - src.a)`（预乘 Over）
- 用在 SliceViewOutput 上，把 Shared4K / Shared1080 两层叠进去。不是 `BSAdd`（`SRC_ALPHA / DEST_ALPHA`）。

### 为什么不是旧的四步覆盖/叠加

- 无 NV12 视频底图；第一刀业务 Draw 是 SampleOut 采 overlay。
- 多出 `CopyResource`：工作 RT → `MISC_SHARED` 纹理，再 `OpenSharedResource` 给另一条合成链。
- Draw 次数 6+1，不是 4+1。

## 运行过程（与时序图对应）

```mermaid
sequenceDiagram
    participant App as GrandShowPEDisplayer
    participant Ctx as ID3D11DeviceContext
    participant Work as SampleOutWorkRT
    participant Shared as SharedCopy
    participant Slice as SliceViewOutput
    participant BB as Dx11_BackBuffer

    App->>Ctx: CopyResource OverlaySource.BC3
    App->>Work: Clear 0,0,0,1
    App->>Work: DrawIndexed CoverLike 采样 overlay
    App->>Shared: CopyResource 工作RT到 SHARED
    App->>Slice: Clear 后 Draw BSPremulAlpha 合成 4K/1080 共享层
    App->>BB: Draw 离屏转发 + blit
    App->>BB: DrawIndexedInstanced D2D 水印
    App->>BB: Present
```

逐步说明：

{step_list}

## 纹理清单

{tex_table}

说明：

- `OverlaySource.BC3`：4096×2160 BC3 overlay，`MISC_SHARED`。
- `SampleOut.Work4K` / `SampleOut.Work1080`：SampleOut 工作 RT。
- `SharedOutput.*` / `SharedCopy.*`：`CopyResource` / `OpenSharedResource` 之后的共享面。
- `SliceViewOutputBk0{{...}}.Texture`：切片合成目标。
- `Dx11_BackBuffer`：交换链。D2D 256×80 灰度表只服务水印。

## Draw 级混合状态

{draw_table}

{compare_section}

## 与缩略图的对应

- 业务画面来自 SampleOut 采到的 overlay + SliceView 预乘合成，不是 NV12 演播室底图。
- 半透明「GrandShow EE 未授权」仍是最后一次 D2D `DrawIndexedInstanced`，与 SliceView 业务无关。

{slice_faq}

## 交互页

- 零基础学习：同目录 [`learn.html`](learn.html)（大白话 + 分步小动画）
- 技术复盘：[`index.html`](index.html)（Clear / SampleOut / Copy / Premul / blit / 水印 / Present）

## 数据文件

- `data/capture.xml`：`renderdoccmd convert -c xml`
- `data/timeline.chrome.json`：Chrome trace 时间线
- `data/pipeline.json`：管线快照（含 CopyResource、viewport、cbMaps）
- `frames/thumbnail.png`：捕获缩略图
"""


LEARN_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__ · 小白教程</title>
<style>
:root {
  --bg: #0f1419;
  --card: #1a2332;
  --line: #2d3a4f;
  --text: #f0f4f8;
  --muted: #94a3b8;
  --accent: #38bdf8;
  --warm: #f472b6;
  --ok: #4ade80;
  --warn: #fbbf24;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--text); font: 16px/1.65 "Segoe UI", "Microsoft YaHei", sans-serif; }
a { color: var(--accent); }
header { padding: 20px 24px; background: linear-gradient(135deg, #1a2332 0%, #0f172a 100%); border-bottom: 1px solid var(--line); }
header h1 { margin: 0 0 8px; font-size: 26px; font-weight: 700; }
.tag { display: inline-block; background: #164e63; color: var(--accent); font-size: 12px; padding: 2px 10px; border-radius: 99px; margin-left: 8px; vertical-align: middle; }
.intro { color: var(--muted); max-width: 720px; margin: 8px 0; }
.compare { background: #1e293b; border-left: 4px solid var(--warn); padding: 10px 14px; margin: 12px 0; border-radius: 0 8px 8px 0; font-size: 14px; }
.nav { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }
.nav a { padding: 6px 12px; border: 1px solid var(--line); border-radius: 6px; color: var(--text); text-decoration: none; font-size: 13px; background: #151c28; }
.nav a.here { border-color: var(--accent); color: var(--accent); }
.wrap { max-width: 1200px; margin: 0 auto; padding: 20px 24px 40px; display: grid; grid-template-columns: 1fr 340px; gap: 20px; }
@media (max-width: 900px) { .wrap { grid-template-columns: 1fr; } }
.panel { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 16px; }
.panel h2 { margin: 0 0 12px; font-size: 13px; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); }
.progress { display: flex; gap: 4px; margin-bottom: 14px; flex-wrap: wrap; }
.progress button {
  flex: 1; min-width: 28px; height: 8px; padding: 0; border: none; border-radius: 4px;
  background: #334155; cursor: pointer; transition: background .2s, transform .15s;
}
.progress button.done { background: #475569; }
.progress button.active { background: var(--accent); transform: scaleY(1.4); }
.stage-canvas { width: 100%; height: auto; display: block; background: #0b0f14; border-radius: 10px; border: 2px solid var(--line); }
.mini-anim { margin-top: 12px; height: 56px; position: relative; background: #0b0f14; border-radius: 8px; overflow: hidden; border: 1px dashed var(--line); }
.mini-anim .box { position: absolute; width: 48px; height: 36px; border-radius: 6px; top: 10px; display: flex; align-items: center; justify-content: center; font-size: 11px; font-weight: 600; }
.mini-anim .src { left: 12px; background: #7c3aed; }
.mini-anim .dst { right: 12px; background: #0369a1; opacity: 0.5; }
.mini-anim.copying .fly { animation: flycopy 1.2s ease-in-out infinite; }
@keyframes flycopy { 0%,100% { left: 12px; opacity: 1; } 50% { left: calc(100% - 60px); opacity: 0.85; } }
.mini-anim .fly { position: absolute; width: 48px; height: 36px; top: 10px; border-radius: 6px; background: #7c3aed; }
.mini-anim.sample .sticker { animation: popin .5s ease-out; }
@keyframes popin { from { transform: scale(0) rotate(-20deg); opacity: 0; } to { transform: scale(1); opacity: 1; } }
.mini-anim .sticker { position: absolute; left: 50%; top: 50%; width: 40px; height: 40px; margin: -20px 0 0 -20px; border-radius: 50%; background: var(--warm); }
.mini-anim.composite .layer { position: absolute; left: 50%; width: 70px; height: 28px; margin-left: -35px; border-radius: 4px; animation: stack .8s ease-out infinite alternate; }
.mini-anim.composite .l1 { bottom: 8px; background: #6366f1; }
.mini-anim.composite .l2 { bottom: 28px; background: var(--warm); animation-delay: .2s; }
@keyframes stack { from { transform: translateY(6px); opacity: .6; } to { transform: translateY(0); opacity: 1; } }
.controls { display: flex; gap: 10px; margin-top: 14px; flex-wrap: wrap; }
.controls button {
  flex: 1; min-width: 80px; padding: 10px 16px; border-radius: 8px; border: 1px solid var(--line);
  background: #151c28; color: var(--text); cursor: pointer; font-size: 14px;
}
.controls button:hover { border-color: var(--accent); }
.controls button.primary { background: #0c4a6e; border-color: var(--accent); }
.beat-title { font-size: 22px; font-weight: 700; margin: 0 0 10px; color: var(--accent); }
.beat-block { margin-bottom: 16px; }
.beat-block .label { font-size: 12px; color: var(--muted); margin-bottom: 4px; }
.beat-block p { margin: 0; }
details { margin-top: 16px; font-size: 13px; color: var(--muted); }
details summary { cursor: pointer; color: var(--accent); }
.thumb-show { width: 100%; border-radius: 10px; margin-top: 10px; display: none; border: 2px solid var(--ok); }
.thumb-show.show { display: block; }
.step-num { font-size: 13px; color: var(--muted); margin-bottom: 6px; }
.faq-wrap { max-width: 1200px; margin: 0 auto; padding: 0 24px 40px; }
.faq-panel { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 20px; margin-top: 8px; }
.faq-panel h2 { margin: 0 0 16px; font-size: 18px; color: var(--text); }
.faq-panel details { margin-bottom: 12px; border: 1px solid var(--line); border-radius: 8px; padding: 10px 14px; background: #121820; }
.faq-panel details[open] { border-color: var(--accent); }
.faq-panel summary { font-weight: 600; color: var(--accent); }
.faq-panel .faq-body { margin-top: 10px; color: var(--muted); font-size: 14px; }
.faq-panel table { width: 100%; border-collapse: collapse; margin: 10px 0; font-size: 13px; }
.faq-panel th, .faq-panel td { border: 1px solid var(--line); padding: 6px 10px; text-align: left; }
.faq-panel th { color: var(--text); background: #151c28; }
.faq-compare { display: flex; gap: 16px; flex-wrap: wrap; margin-top: 14px; align-items: flex-start; }
.faq-compare-item { flex: 1; min-width: 200px; }
.faq-compare-item canvas { width: 100%; max-width: 320px; height: auto; display: block; border-radius: 8px; border: 1px solid var(--line); background: #0b0f14; }
.faq-compare-item .cap { font-size: 12px; color: var(--muted); margin-top: 6px; }
</style>
</head>
<body>
<header>
  <h1>__CASE_LABEL__ 一帧画面是怎么拼出来的？<span class="tag">小白教程</span></h1>
  <p class="intro">这里没有 NV12 演播室视频，也没有「覆盖/叠加」那四步老流程。GPU 像工厂流水线：先在不同尺寸画布上贴装饰图，复印给共享仓库，再两层透明胶片叠到 SliceView，最后贴到屏幕。</p>
  <div class="compare">__COMPARE__</div>
  <nav class="nav">
    <a href="./learn.html" class="here">小白教程</a>
    <a href="./index.html">技术页 index</a>
    <a href="./分析报告.md">分析报告</a>
    <a href="__OTHER_LEARN__">对比：__OTHER_LABEL__</a>
  </nav>
</header>
<div class="wrap">
  <div>
    <div class="panel">
      <h2>分步动画 · 当前第 <span id="stepNum">1</span> / <span id="stepTotal">10</span> 步</h2>
      <div class="progress" id="progress"></div>
      <canvas id="main" class="stage-canvas" width="960" height="540"></canvas>
      <div class="mini-anim" id="miniAnim"></div>
      <div class="controls">
        <button id="prev">上一步</button>
        <button id="play" class="primary">自动播放</button>
        <button id="next">下一步</button>
      </div>
    </div>
  </div>
  <aside class="panel">
    <div class="step-num" id="stepTag">步骤 1</div>
    <h3 class="beat-title" id="beatTitle">加载中…</h3>
    <div class="beat-block">
      <div class="label">这一步在干什么（大白话）</div>
      <p id="beatPlain"></p>
    </div>
    <div class="beat-block">
      <div class="label">生活比喻</div>
      <p id="beatAnalogy"></p>
    </div>
    <div class="beat-block">
      <div class="label">画面上你会看到</div>
      <p id="beatSee"></p>
    </div>
    <details>
      <summary>进阶：对应真实 GPU 调用</summary>
      <p id="beatTech" style="margin-top:8px;font-family:Consolas,monospace;font-size:12px"></p>
    </details>
    <img id="thumb" class="thumb-show" src="frames/thumbnail.png" alt="捕获实拍">
  </aside>
</div>
<section class="faq-wrap">
__FAQ_HTML__
</section>
<script>
const STORY = __STORY_JSON__;
let idx = 0, timer = null, animT = 0, raf = 0;
const W = 960, H = 540;
function $(id){ return document.getElementById(id); }

function buildProgress(){
  const bar = $("progress");
  bar.innerHTML = STORY.map((s,i) =>
    `<button type="button" data-i="${i}" title="${s.title}"></button>`
  ).join("");
  bar.querySelectorAll("button").forEach(b => b.onclick = () => { idx = +b.dataset.i; refresh(); });
  $("stepTotal").textContent = STORY.length;
}

function drawOverlay(ctx, popAlpha, scale, edgeAlpha){
  edgeAlpha = edgeAlpha == null ? 0.92 : edgeAlpha;
  ctx.save();
  ctx.globalAlpha = popAlpha == null ? 1 : popAlpha;
  ctx.scale(scale || 1, scale || 1);
  ctx.fillStyle = "rgba(192,38,211," + edgeAlpha + ")";
  ctx.beginPath(); ctx.arc(W*0.22, H*0.48, 120, 0, Math.PI*2); ctx.fill();
  ctx.fillStyle = "rgba(25,25,35," + Math.min(1, edgeAlpha + 0.35) + ")";
  ctx.beginPath();
  ctx.moveTo(W*0.58, H*0.18); ctx.bezierCurveTo(W*0.9,H*0.1, W*0.95,H*0.55, W*0.7,H*0.62);
  ctx.bezierCurveTo(W*0.52,H*0.68, W*0.5,H*0.3, W*0.58,H*0.18); ctx.fill();
  ctx.restore();
}

function drawWatermark(ctx){
  ctx.fillStyle = "rgba(200,200,210,0.55)";
  ctx.font = "22px Microsoft YaHei, sans-serif";
  ctx.fillText("GrandShow EE 未授权", W*0.48, H*0.78);
}

function renderMain(beat, t){
  const cv = $("main");
  const ctx = cv.getContext("2d");
  ctx.clearRect(0,0,W,H);
  for (let y=0;y<H;y+=20) for (let x=0;x<W;x+=20) {
    ctx.fillStyle = ((x+y)/20)%2 ? "#141a22" : "#0f1419";
    ctx.fillRect(x,y,20,20);
  }
  const anim = beat.anim || "";
  const bi = beat.id || (idx+1);

  if (bi >= 1) {
    ctx.fillStyle = "rgba(56,189,248,0.15)";
    ctx.fillRect(20, 20, 140, 36);
    ctx.fillStyle = "#94a3b8";
    ctx.font = "14px Microsoft YaHei";
    ctx.fillText("素材已在 GPU", 32, 44);
  }
  if (bi >= 2) {
    const sc = beat.res === "4k" && beat.id===2 ? 1 : (bi>=4 ? 0.55 : 1);
    const isSampleStep = beat.anim === "sample";
    ctx.save();
    if (sc < 1) { ctx.translate(W*0.15, H*0.1); ctx.scale(sc, sc); }
    if (!isSampleStep) {
      ctx.fillStyle = "#0f172a";
      ctx.fillRect(0,0,W,H);
    }
    const pop = isSampleStep ? Math.min(1, t*2) : 1;
    const edgeA = isSampleStep ? 0.55 : 0.92;
    drawOverlay(ctx, pop, 1, edgeA);
    ctx.restore();
    ctx.fillStyle = "rgba(251,191,36,0.9)";
    ctx.font = "13px Microsoft YaHei";
    ctx.fillText(bi===2 ? "工作画布 · 第一刀" : "工作画布 · 第二刀", 24, H-24);
    if (isSampleStep) {
      ctx.fillStyle = "rgba(56,189,248,0.85)";
      ctx.font = "12px Microsoft YaHei";
      ctx.fillText("示意：棋盘格=若有底色可透视；本帧 Clear 实际是不透明黑", 24, H-48);
    }
  }
  if (bi >= 3 && bi <= 5) {
    ctx.fillStyle = "rgba(14,165,233,0.2)";
    ctx.strokeStyle = "#38bdf8";
    ctx.lineWidth = 2;
    ctx.strokeRect(W-170, 20, 150, 50);
    ctx.fillStyle = "#7dd3fc";
    ctx.font="13px Microsoft YaHei";
    ctx.fillText("Shared 副本 +1", W-158, 52);
  }
  if (bi >= 6) {
    ctx.fillStyle = "#111827";
    ctx.fillRect(0,0,W,H);
    const slide = anim==="composite" ? Math.min(1, t*1.5) : 1;
    drawOverlay(ctx, 0.85, 1);
    ctx.save();
    ctx.globalAlpha = slide;
    ctx.translate(0, (1-slide)*40);
    drawOverlay(ctx, 0.7, 0.85);
    ctx.restore();
    ctx.fillStyle = "rgba(74,222,128,0.25)";
    ctx.fillRect(12, H-40, 200, 28);
    ctx.fillStyle = "#4ade80";
    ctx.font="13px Microsoft YaHei";
    ctx.fillText("SliceView 两层已合成", 20, H-20);
  }
  if (bi >= 7) {
    ctx.fillStyle = "rgba(99,102,241,0.12)";
    ctx.strokeRect(W/2-80, H/2-30, 160, 60);
    ctx.fillStyle="#a5b4fc";
    ctx.font="12px Microsoft YaHei";
    ctx.fillText("中转离屏", W/2-30, H/2+4);
  }
  if (bi >= 8) {
    ctx.strokeStyle = "#f472b6";
    ctx.lineWidth = 3;
    ctx.strokeRect(8,8,W-16,H-16);
    ctx.fillStyle="#fbcfe8";
    ctx.font="14px Microsoft YaHei";
    ctx.fillText("已贴到显示器 Backbuffer", 24, 36);
  }
  if (bi >= 9) drawWatermark(ctx);
}

function renderMini(beat){
  const el = $("miniAnim");
  const a = beat.anim || "";
  el.className = "mini-anim " + a;
  if (a === "prep_copy" || a === "copy_shared") {
    el.innerHTML = '<div class="box src">原图</div><div class="fly"></div><div class="box dst">共享</div>';
  } else if (a === "sample") {
    el.innerHTML = '<div class="sticker"></div>';
  } else if (a === "composite") {
    el.innerHTML = '<div class="layer l1"></div><div class="layer l2"></div>';
  } else if (a === "present") {
    el.innerHTML = '<span style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);color:#4ade80;font-size:13px">这就是你看到的画面</span>';
  } else if (a === "watermark") {
    el.innerHTML = '<span style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);color:#94a3b8;font-size:12px">盖章 · 授权提示</span>';
  } else if (a === "blit") {
    el.innerHTML = '<span style="position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);color:#a5b4fc;font-size:12px">搬到屏幕 →</span>';
  } else {
    el.innerHTML = '';
  }
}

function refresh(){
  const beat = STORY[idx] || STORY[0];
  $("stepNum").textContent = idx + 1;
  $("stepTag").textContent = "步骤 " + (idx+1);
  $("beatTitle").textContent = beat.title;
  $("beatPlain").textContent = beat.plain;
  $("beatAnalogy").textContent = beat.analogy;
  $("beatSee").textContent = beat.see;
  $("beatTech").textContent = beat.technical || "";
  document.querySelectorAll(".progress button").forEach((b,i) => {
    b.classList.toggle("active", i===idx);
    b.classList.toggle("done", i<idx);
  });
  const showThumb = beat.anim === "present" || beat.anim === "watermark";
  $("thumb").classList.toggle("show", showThumb);
  renderMini(beat);
  if (raf) cancelAnimationFrame(raf);
  animT = 0;
  const tick = () => {
    animT += 0.016;
    renderMain(beat, animT);
    if (beat.anim === "sample" || beat.anim === "composite") {
      if (animT < 1.2) raf = requestAnimationFrame(tick);
    }
  };
  renderMain(beat, 0);
  if (beat.anim === "sample" || beat.anim === "composite") raf = requestAnimationFrame(tick);
}

$("prev").onclick = () => { idx = (idx + STORY.length - 1) % STORY.length; refresh(); };
$("next").onclick = () => { idx = (idx + 1) % STORY.length; refresh(); };
$("play").onclick = () => {
  if (timer) { clearInterval(timer); timer = null; $("play").textContent = "自动播放"; return; }
  $("play").textContent = "暂停";
  timer = setInterval(() => { idx = (idx + 1) % STORY.length; refresh(); }, 2500);
};
document.addEventListener("keydown", e => {
  if (e.key === "ArrowRight" || e.key === " ") { e.preventDefault(); $("next").click(); }
  if (e.key === "ArrowLeft") { e.preventDefault(); $("prev").click(); }
});
buildProgress();
refresh();

function faqChecker(ctx, w, h, cell){
  cell = cell || 16;
  for (let y=0;y<h;y+=cell) for (let x=0;x<w;x+=cell) {
    ctx.fillStyle = ((x+y)/cell)%2 ? "#141a22" : "#0f1419";
    ctx.fillRect(x,y,cell,cell);
  }
}
function faqSticker(ctx, w, h, edgeAlpha){
  edgeAlpha = edgeAlpha || 0.55;
  ctx.fillStyle = "rgba(192,38,211," + edgeAlpha + ")";
  ctx.beginPath(); ctx.arc(w*0.35, h*0.5, h*0.28, 0, Math.PI*2); ctx.fill();
}
function drawFaqCompare(){
  [["faqBlack","black"],["faqGrid","grid"]].forEach(([id, mode]) => {
    const cv = document.getElementById(id);
    if (!cv) return;
    const w = cv.width, h = cv.height;
    const ctx = cv.getContext("2d");
    ctx.clearRect(0,0,w,h);
    if (mode === "black") {
      ctx.fillStyle = "#0f172a";
      ctx.fillRect(0,0,w,h);
    } else faqChecker(ctx, w, h, 16);
    faqSticker(ctx, w, h, 0.55);
  });
}
drawFaqCompare();
</script>
</body>
</html>
"""


def md_escape(s):
    return (s or "").replace("|", "\\|")


def build_step_list(data):
    lines = []
    for s in data.get("steps") or []:
        extra = ""
        if s.get("kind") == "draw":
            b = s.get("blend") or {}
            extra = "；blend=`{name}` `{src}`/`{dst}`".format(
                name=b.get("name") or "-",
                src=b.get("srcBlend") or "-",
                dst=b.get("destBlend") or "-",
            )
        lines.append("{n}. **{title}** — {summary}{extra}".format(
            n=len(lines) + 1,
            title=s.get("title") or "",
            summary=s.get("summary") or "",
            extra=extra,
        ))
    return "\n".join(lines)


def build_tex_table(data):
    lines = ["| 名称 | 尺寸 | 格式 | Bind |", "| --- | --- | --- | --- |"]
    for t in data.get("textures") or []:
        name = t.get("name") or ("ResourceId::%s" % t.get("id"))
        lines.append("| {n} | {w}×{h} | `{f}` | {b} |".format(
            n=md_escape(name),
            w=t.get("width"),
            h=t.get("height"),
            f=t.get("format") or "",
            b=md_escape(t.get("bindFlags") or ""),
        ))
    return "\n".join(lines)


def build_draw_table(data):
    lines = ["| # | 角色 | 目标 RT | 源 | BlendState | 公式 |", "| --- | --- | --- | --- | --- | --- |"]
    n = 0
    for d in data.get("draws") or []:
        n += 1
        b = d.get("blend") or {}
        src = ", ".join(d.get("sourceNames") or []) or "-"
        lines.append(
            "| {n} | {role} | `{dest}` | {src} | {bn} | `{fm}` |".format(
                n=n,
                role=d.get("title") or d.get("role"),
                dest=md_escape(d.get("destName") or ""),
                src=md_escape(src),
                bn=b.get("name") or ("id %s" % b.get("id")),
                fm=md_escape(b.get("colorFormula") or ""),
            )
        )
    return "\n".join(lines)


def nav_class(case, name):
    return "here" if case == name else ""


def nav_prefix(case):
    depth = len((case or "").replace("\\", "/").split("/"))
    return "../" * depth


def _sample_res_label(step):
    title = step.get("title") or ""
    if "4K" in title or "4096" in title:
        return "4k", "4K 超大画布"
    if "1080" in title or "1920" in title:
        return "1080", "1080 电视尺寸画布"
    role = step.get("role") or ""
    if role == "sample_overlay":
        return "4k", "4K 超大画布"
    return "1080", "1080 电视尺寸画布"


def _sample_order(data):
    order = []
    for s in data.get("steps") or []:
        if s.get("kind") == "draw" and s.get("role") in ("sample_overlay", "sample_down"):
            lab, _ = _sample_res_label(s)
            order.append("4K" if lab == "4k" else "1080")
    return order


def build_slice_compare(data, case):
    order = _sample_order(data)
    norm = case.replace("\\", "/")
    mine = " → ".join(order) if order else "—"
    if norm.startswith("GM/HAP-Alpha"):
        return (
            "本帧只做 4K SampleOut（没有第二刀 1080），再 Premul 一层到 SliceView。"
            "HAP-Alpha1 / 2 / 3 是同一条管线的不同时刻；差别在画面内容，不在 Blend / Copy 顺序。"
            "SampleOut 顺序：%s。"
        ) % mine
    other = "抓帧分析/2" if norm.endswith("/1") else "抓帧分析/1"
    other_path = os.path.join(ROOT, other, "data", "pipeline.json")
    other_order = []
    if os.path.isfile(other_path):
        with open(other_path, encoding="utf-8") as f:
            other_order = _sample_order(json.load(f))
    label = norm.split("/")[-1]
    other_label = other.split("/")[-1]
    theirs = " → ".join(other_order) if other_order else "—"
    if order == other_order:
        return "本帧 SampleOut 顺序：%s（与抓帧%s相同）。" % (mine, other_label)
    return (
        "抓帧%s 先画 %s；抓帧%s 顺序是 %s。"
        "差别只在「先大图还是先小图」，后面的复印与叠层规则相同。"
    ) % (label, mine, other_label, theirs)


def build_compare_section(data, case):
    norm = case.replace("\\", "/")
    if norm.startswith("GM/HAP-Alpha"):
        return """## HAP-Alpha1 / 2 / 3

- **同一套 API 骨架**：Copy BC3 → Clear 4K 工作 RT `(0,0,0,1)` → CoverLike 采样 overlay → Copy 到 Shared4K → BSPremulAlpha 合成 SliceView → blit → D2D → Present。
- **没有 1080 SampleOut 第二刀**（与抓帧分析/1、/2 不同）。
- 三帧差异主要是 **HAP 视频的不同时刻**（缩略图体积不同），不是 Blend 或分辨率顺序。
- SampleOut 绑定的源 SRV 在本捕获里是 `OverlaySource.BC3`（`DXGI_FORMAT_BC3_TYPELESS`，4096×2160）。工作 RT 是 `SampleOut.Work4K`（`R8G8B8A8_UNORM`）。"""
    return """## 1.rdc 与 2.rdc

- **同一套 API 骨架**：CoverLike 采样 → Copy 共享 → BSPremulAlpha 合成 SliceView → blit → D2D → Present。
- **1.rdc**：先在 **4096×2160** 采 BC3，再 1080 采样；Copy 顺序是 4K 工作 RT → Shared4K，然后 1080 → Shared1080。
- **2.rdc**：先 **1920×1080** 采样共享拷贝，再 4K 采 BC3；Copy 顺序对调。缩略图体积不同，画面不是同一时刻。"""


def _find_overlay_tex(data):
    for t in data.get("textures") or []:
        name = t.get("name") or ""
        fmt = t.get("format") or ""
        if "Overlay" in name or "BC3" in fmt:
            return t
    return {}


def _sample_clear_step(data):
    steps = data.get("steps") or []
    for i, s in enumerate(steps):
        if s.get("kind") == "draw" and s.get("role") in ("sample_overlay", "sample_down"):
            for j in range(i - 1, -1, -1):
                if steps[j].get("kind") == "clear":
                    return steps[j]
            break
    return {}


def _fmt_clear(color):
    c = color or [0, 0, 0, 1]
    return "RGBA(%s, %s, %s, %s)" % (
        c[0] if len(c) > 0 else 0,
        c[1] if len(c) > 1 else 0,
        c[2] if len(c) > 2 else 0,
        c[3] if len(c) > 3 else 1,
    )


def build_slice_faq(data):
    overlay = _find_overlay_tex(data)
    blends = {(b.get("name") or ""): b for b in data.get("blendStates") or []}
    cover = blends.get("CoverLike") or blends.get("BSCover") or {}
    clear_step = _sample_clear_step(data)
    clear_color = clear_step.get("color") or [0, 0, 0, 1]
    slice_clear = next(
        (
            s
            for s in data.get("steps") or []
            if s.get("kind") == "clear" and "SliceView" in (s.get("title") or "")
        ),
        {},
    )
    bb_clear = next(
        (
            s
            for s in data.get("steps") or []
            if s.get("kind") == "clear" and "BackBuffer" in (s.get("title") or "")
        ),
        {},
    )
    has_nv12 = any(
        "NV12" in (t.get("format") or "") or "hw_tex" in (t.get("name") or "").lower()
        for t in data.get("textures") or []
    )
    return {
        "overlayName": overlay.get("name") or "OverlaySource.BC3",
        "overlayFormat": overlay.get("format") or "DXGI_FORMAT_BC3_TYPELESS",
        "overlayW": overlay.get("width") or 4096,
        "overlayH": overlay.get("height") or 2160,
        "coverName": cover.get("name") or "CoverLike",
        "coverId": cover.get("id", 53),
        "coverFormula": cover.get("colorFormula")
        or "out.rgb = src.rgb * src.a + dst.rgb * (1-src.a)",
        "coverSrcBlend": cover.get("srcBlend") or "SRC_ALPHA",
        "coverDestBlend": cover.get("destBlend") or "INV_SRC_ALPHA",
        "clearSampleTitle": clear_step.get("title") or "Clear SampleOut",
        "clearSampleColor": clear_color,
        "clearSampleStr": _fmt_clear(clear_color),
        "clearSliceTitle": slice_clear.get("title") or "Clear SliceView",
        "clearSliceStr": _fmt_clear(slice_clear.get("color") or [0, 0, 0, 1]),
        "clearBbTitle": bb_clear.get("title") or "Clear Dx11_BackBuffer",
        "clearBbStr": _fmt_clear(bb_clear.get("color") or [0, 0, 0, 0]),
        "coverAlphaFormula": cover.get("alphaFormula")
        or "out.a = src.a * 1 + dst.a * 1",
        "hasNv12": has_nv12,
    }


def build_slice_faq_markdown(data):
    f = build_slice_faq(data)
    nv12_note = (
        "本帧**没有** NV12 / `hw_tex` 视频底图。"
        if not f["hasNv12"]
        else "本帧含 NV12 底图。"
    )
    return """## 常见疑问

### 1. 如何知道某张纹理带有透明度？

| 依据 | 本帧数据 |
| --- | --- |
| **像素格式** | `{overlayName}` · `{overlayFormat}` · {overlayW}×{overlayH}。BC3（DXT5）压缩格式**必含 Alpha 通道**；工作 RT 为 `R8G8B8A8_UNORM` 也有 A 通道，但是否有「透明像素」还要看 alpha 值 |
| **混合状态** | SampleOut Draw 使用 `{coverName}`（id `{coverId}`）：`{coverSrcBlend}` / `{coverDestBlend}` → GPU **会读取 src.a** |
| **RenderDoc 实操** | 纹理查看器 → 通道选 **A**；或选中 Draw → Pipeline → OM → Blend State 是否引用 alpha |
| **命名线索** | 资源名 `{overlayName}` 表示 BC3 overlay 源 |

若 `SrcBlend` 为 `SRC_ALPHA` 但纹理 alpha 恒为 1，混合在视觉上等价于直接覆盖。

### 2. 为何带透明度的纹理在合成时看不出透明混合？

GPU **其实在做** CoverLike / BSPremulAlpha 混合；「看不出透明」多半是**底下没有可透视的内容**或**示意/缩略图局限**：

1. **Clear 为不透明底色** — `{clearSampleTitle}` 清成 `{clearSampleStr}`（alpha=1 的不透明黑）；`{clearSliceTitle}` 亦为 `{clearSliceStr}`。透明区公式 `src.rgb*src.a + dst.rgb*(1-src.a)` 在 dst=黑且 dst.a=1 时，结果仍是黑，不会像旧「覆盖」案例那样露出 NV12 视频。{nv12_note}
2. **overlay 可见区 alpha 偏高** — 品红圆/深色块主体接近不透明，半透明主要在边缘，缩略图不易察觉。
3. **网页 Canvas 是示意** — `learn.html` / `index.html` 未加载真实 BC3 贴图；SampleOut 步骤若用纯色黑底垫底，透明混合效果与 RenderDoc 一致地「看不见」。
4. **CopyResource 不混合** — 复印只拷贝 RT 像素；透明区若已烘焙成黑，后续 Premul 也透不出别的内容。
5. **RenderDoc 验证** — 对比 Draw 前后 RT 像素；或查看纹理 Alpha 通道是否有小于 1 的区域。

`learn.html` 底部 FAQ 对比小图演示：**同样 CoverLike + 半透明贴纸，底是黑 vs 棋盘格，视觉效果完全不同**。""".format(
        nv12_note=nv12_note, **f
    ) + hap_screenshot_faq_md(data) + hap_clear_faq_md(data) + hap_eid50_faq_md(data) + hap_clear0_faq_md(data)


def hap_screenshot_faq_md(data):
    if "HAP-Alpha3" not in (data.get("case") or ""):
        return ""
    return """

### 3. 附件图能否判断加载纹理此时 alpha 为 1？

**不能。** 图里标红的 `1.00` 是 **目标 RT 上某像素** 的 A，不是 HAP 源纹理整张图的 alpha。

| 图中事实 | 含义 |
| --- | --- |
| 状态栏 `R8G8B8A8_UNORM` | 当前查看的是工作 RT（`2D Render Target 255` / Copy 后的 `260`），格式**有** A 通道 |
| 右键读数 `(0.00, 0.00, 0.00, 1.00)` | 只说明 **该坐标**（黑团附近）RT 像素 A=1 |
| 下半区棋盘格 | 同一张 RT **另有大片 A≈0**，整张绝不是「全不透明」 |
| EID 20 `DrawIndexed` + `OMSetBlendState(53)` | Blend 53 = CoverLike；混合写的是 **输出**，不能反推源 texel 的 A |
| EID 53 `CopyResource` | 位拷贝，**不读 alpha、不做混合** |

黑团 `(0,0,0,1)` 在 Clear 成不透明黑时是歧义的：源是不透明黑（A=1）或源完全透明（A=0、留下 dest）都会得到这个读数。

要看加载纹理的 alpha：在 Texture Viewer 打开 **Draw 的 Inputs SRV**（本帧是 `OverlaySource.BC3`），点工具栏 **A**，或对源图右键取点。附件两张都停在 Outputs RT 上，没有打开源 SRV。

截图副本：[`frames/rdc_draw_rt.png`](frames/rdc_draw_rt.png)（DrawIndexed 后 RT）、[`frames/rdc_copy_rt.png`](frames/rdc_copy_rt.png)（CopyResource 后 RT）。
"""


def hap_clear_faq_md(data):
    if "HAP-Alpha" not in (data.get("case") or ""):
        return ""
    f = build_slice_faq(data)
    return """

### {n}. Clear(0,0,0,1) 会不会让画出来的透明丢了？

假定源图 **有 alpha**（粉圆/蓝底实心，黑区该透）：

**会。画出来的透明效果会丢。实心部分不会丢。源文件本身没被改。**

| 区域 | 画完后 |
| --- | --- |
| 实心（粉圆、蓝底） | 还是实心，颜色还在 |
| 该透的洞（黑区） | 变成不透明黑，后面再也透不出底下 |

Clear **不会**把源 BC3 的 alpha 抹掉。丢的是 **这一笔画到工作 RT 上的结果**。

进阶：先清成不透明黑 `(0,0,0,1)`，再 CoverLike `{coverAlphaFormula}`。洞 `src.a=0` + 底 `dst.a=1` → 写出 `A=1`。若源图本来就全不透明，Clear 几乎看不出差别。

附图：[`frames/rdc_clear_compare.png`](frames/rdc_clear_compare.png)
""".format(n=4 if "HAP-Alpha3" in (data.get("case") or "") else 3, **f)


def hap_eid50_faq_md(data):
    if "HAP-Alpha" not in (data.get("case") or ""):
        return ""
    f = build_slice_faq(data)
    n = 5 if "HAP-Alpha3" in (data.get("case") or "") else 4
    return """

### {n}. EID50 黑团 A=1 能说明源纹理丢了 alpha 吗？

假定源图有 alpha：

**不能说明源丢了。能说明画出来的洞丢了透明。**

| 区域 | 画完后 |
| --- | --- |
| 实心（粉圆、蓝底） | 还在 |
| 该透的洞 | 变成不透明黑 `(0,0,0,1)` —— 和附图读数一样 |

源文件没被改。Texture Viewer 看的是画完的 RT，不是源 BC3。

进阶：Clear 不管源、管画完的 RT。`{coverAlphaFormula}`，洞 `src.a=0` + 底 `dst.a=1` 也会写出 `(0,0,0,1)`。要看源：同一 EID 打开 Inputs SRV 的 **A**。A≈0 = 源还在；A=1 = 加载时就丢了。

附图：[`frames/rdc_eid50_rt.png`](frames/rdc_eid50_rt.png)
""".format(n=n, **f)


def hap_clear0_faq_md(data):
    if "HAP-Alpha" not in (data.get("case") or ""):
        return ""
    f = build_slice_faq(data)
    n = 6 if "HAP-Alpha3" in (data.get("case") or "") else 5
    return """

### {n}. 第12步改 Clear A=0，第50步黑区透不透？

第12步是 `ClearRenderTargetView(SampleOut.Work4K, …)`，第50步的 `6` 是 `DrawIndexed(IndexCount=6)`（CoverLike，源 `OverlaySource.BC3` → 目标 Work4K）。

假定源图 **有 alpha**（粉圆/蓝底实心，黑区该透）：

**会。第50步画完，该透的黑区应该是透明的。实心部分还是实心。**

| 区域 | 第50步画完后 |
| --- | --- |
| 实心（粉圆、蓝底） | 还是实心，颜色还在 |
| 该透的洞（黑区） | 写出 `(0,0,0,0)`，A=0，是透明的 |

RGB 仍是黑，要看 **A 通道 / 棋盘格** 才看得出透。若源黑区本来就是不透明黑（`A=1`），改 Clear 也透不了。

进阶：底先是 `dst.a=0`，CoverLike `{coverAlphaFormula}`。洞 `src.a=0` + `0` → `A=0`。后面 SliceView 仍会 `Clear(0,0,0,1)` 再 Premul，**最终 Present 另说**。本题只问第50步这一笔的工作 RT。
""".format(n=n, **f)


def build_slice_faq_html_learn(data):
    f = build_slice_faq(data)
    body = (
        '<div class="faq-panel">'
        "<h2>常见疑问</h2>"
        '<details open>'
        "<summary>1. 如何知道某张纹理带有透明度？</summary>"
        '<div class="faq-body">'
        "<p>看三样东西：<strong>格式</strong>、<strong>混合状态</strong>、<strong>RenderDoc 里 Alpha 通道</strong>。</p>"
        "<table><tr><th>依据</th><th>本帧</th></tr>"
        "<tr><td>格式</td><td>`%(overlayName)s` · %(overlayFormat)s · %(overlayW)s×%(overlayH)s（BC3 必含 Alpha）</td></tr>"
        "<tr><td>Blend</td><td>%(coverName)s（id %(coverId)s）：%(coverSrcBlend)s / %(coverDestBlend)s</td></tr>"
        "<tr><td>RenderDoc</td><td>纹理查看器 → 通道 A；或看 Draw 的 Blend State</td></tr>"
        "</table>"
        "<p>有 Alpha 通道 ≠ 一定有半透明像素；若 alpha 全是 1，CoverLike 看起来就像硬贴图。</p>"
        "</div></details>"
        "<details open>"
        "<summary>2. 为何合成时看不出透明混合效果？</summary>"
        '<div class="faq-body">'
        "<p><strong>混合其实在发生</strong>，但本帧 SampleOut 前 Clear 为 <code>%(clearSampleStr)s</code>（不透明黑），"
        "SliceView 也 Clear 为 <code>%(clearSliceStr)s</code>。透明像素混上去还是黑，"
        "不像旧「覆盖」案例能露出 NV12 视频。</p>"
        "<ul>"
        "<li>overlay 可见区域 alpha 接近 1，边缘半透明不易察觉</li>"
        "<li>网页 Canvas 是示意，不是真实 BC3 贴图</li>"
        "<li>CopyResource 只拷贝已烘焙 RT，不再混合</li>"
        "</ul>"
        '<div class="faq-compare">'
        '<div class="faq-compare-item"><canvas id="faqBlack" width="320" height="180"></canvas>'
        '<div class="cap">左：不透明黑底 + 半透明贴纸（≈本帧 SampleOut）</div></div>'
        '<div class="faq-compare-item"><canvas id="faqGrid" width="320" height="180"></canvas>'
        '<div class="cap">右：棋盘格底 + 同样贴纸（CoverLike 才能「看出透明」）</div></div>'
        "</div></div></details></div>"
    ) % f
    extra = (
        hap_screenshot_faq_html_learn(data)
        + hap_clear_faq_html_learn(data)
        + hap_eid50_faq_html_learn(data)
        + hap_clear0_faq_html_learn(data)
    )
    if extra:
        return body[:-6] + extra + "</div>"
    return body


def hap_screenshot_faq_html_learn(data):
    if "HAP-Alpha3" not in (data.get("case") or ""):
        return ""
    return (
        '<details open>'
        "<summary>3. 附件图能否判断加载纹理此时 alpha 为 1？</summary>"
        '<div class="faq-body">'
        "<p><strong>不能。</strong>图里标红的 <code>1.00</code> 是目标 RT 上某像素的 A，不是 HAP 源纹理整张 alpha。</p>"
        "<ul>"
        "<li>状态栏 <code>R8G8B8A8_UNORM</code> 说的是工作 RT（255 / Copy 后 260），不是源 SRV</li>"
        "<li>右键 <code>(0,0,0,1.00)</code> 只说明黑团那一点 A=1</li>"
        "<li>下半区棋盘格说明同一张 RT 另有大片 A≈0</li>"
        "<li>黑底 Clear 后，不透明黑源 与 全透明源 都会写出 <code>(0,0,0,1)</code>，读数有歧义</li>"
        "<li>CopyResource 是位拷贝，不混合</li>"
        "</ul>"
        "<p>正确做法：打开 Draw 的 <strong>Inputs SRV</strong>（<code>OverlaySource.BC3</code>），点工具栏 <strong>A</strong> 通道。</p>"
        '<div class="faq-compare">'
        '<div class="faq-compare-item"><img src="frames/rdc_draw_rt.png" alt="Draw 后 RT" style="width:100%;border-radius:8px;border:1px solid var(--line)">'
        '<div class="cap">附件：DrawIndexed 后看的是 RT255，不是源纹理</div></div>'
        '<div class="faq-compare-item"><img src="frames/rdc_copy_rt.png" alt="Copy 后 RT" style="width:100%;border-radius:8px;border:1px solid var(--line)">'
        '<div class="cap">附件：CopyResource 后仍是 RT，读数 A=1 不能代表源图</div></div>'
        "</div></div></details>"
    )


def hap_clear_faq_html_learn(data):
    if "HAP-Alpha" not in (data.get("case") or ""):
        return ""
    f = build_slice_faq(data)
    n = 4 if "HAP-Alpha3" in (data.get("case") or "") else 3
    return (
        '<details open>'
        "<summary>{n}. Clear(0,0,0,1) 会不会让画出来的透明丢了？</summary>"
        '<div class="faq-body">'
        "<p>假定源图 <strong>有 alpha</strong>（粉圆/蓝底实心，黑区该透）：</p>"
        "<p><strong>会。画出来的透明效果会丢。实心部分不会丢。源文件本身没被改。</strong></p>"
        "<table><tr><th>区域</th><th>画完后</th></tr>"
        "<tr><td>实心（粉圆、蓝底）</td><td>还是实心，颜色还在</td></tr>"
        "<tr><td>该透的洞（黑区）</td><td>变成不透明黑，后面再也透不出底下</td></tr>"
        "</table>"
        "<p>Clear <strong>不会</strong>把源 BC3 的 alpha 抹掉。丢的是 <strong>这一笔画到工作 RT 上的结果</strong>。</p>"
        "<p>进阶：先清成不透明黑 <code>(0,0,0,1)</code>，再 CoverLike <code>{coverAlphaFormula}</code>。"
        "洞 <code>src.a=0</code> + 底 <code>dst.a=1</code> → 写出 <code>A=1</code>。"
        "若源图本来就全不透明，Clear 几乎看不出差别。</p>"
        '<p><img src="frames/rdc_clear_compare.png" alt="Clear A=1 vs A=0" '
        'style="width:100%;max-width:720px;border-radius:8px;border:1px solid var(--line)"></p>'
        "</div></details>"
    ).format(n=n, **f)


def hap_eid50_faq_html_learn(data):
    if "HAP-Alpha" not in (data.get("case") or ""):
        return ""
    f = build_slice_faq(data)
    n = 5 if "HAP-Alpha3" in (data.get("case") or "") else 4
    return (
        '<details open>'
        "<summary>{n}. EID50 黑团 A=1 能说明源纹理丢了 alpha 吗？</summary>"
        '<div class="faq-body">'
        "<p>假定源图有 alpha：</p>"
        "<p><strong>不能说明源丢了。能说明画出来的洞丢了透明。</strong></p>"
        "<table><tr><th>区域</th><th>画完后</th></tr>"
        "<tr><td>实心（粉圆、蓝底）</td><td>还在</td></tr>"
        "<tr><td>该透的洞</td><td>变成不透明黑 <code>(0,0,0,1)</code> —— 和附图读数一样</td></tr>"
        "</table>"
        "<p>源文件没被改。Texture Viewer 看的是画完的 RT，不是源 BC3。</p>"
        "<p>进阶：Clear 不管源、管画完的 RT。<code>{coverAlphaFormula}</code>，"
        "洞 <code>src.a=0</code> + 底 <code>dst.a=1</code> 也会写出 <code>(0,0,0,1)</code>。"
        "要看源：同一 EID 打开 Inputs SRV 的 <strong>A</strong>。"
        "A≈0 = 源还在；A=1 = 加载时就丢了。</p>"
        '<p><img src="frames/rdc_eid50_rt.png" alt="EID50 RT 黑团 A=1" '
        'style="width:100%;max-width:720px;border-radius:8px;border:1px solid var(--line)"></p>'
        "</div></details>"
    ).format(n=n, **f)


def hap_clear0_faq_html_learn(data):
    if "HAP-Alpha" not in (data.get("case") or ""):
        return ""
    f = build_slice_faq(data)
    n = 6 if "HAP-Alpha3" in (data.get("case") or "") else 5
    return (
        '<details open>'
        "<summary>{n}. 第12步改 Clear A=0，第50步黑区透不透？</summary>"
        '<div class="faq-body">'
        "<p>第12步是 <code>ClearRenderTargetView(SampleOut.Work4K, …)</code>，"
        "第50步的 <code>6</code> 是 <code>DrawIndexed(IndexCount=6)</code>"
        "（CoverLike，源 <code>OverlaySource.BC3</code> → 目标 Work4K）。</p>"
        "<p>假定源图 <strong>有 alpha</strong>（粉圆/蓝底实心，黑区该透）：</p>"
        "<p><strong>会。第50步画完，该透的黑区应该是透明的。实心部分还是实心。</strong></p>"
        "<table><tr><th>区域</th><th>第50步画完后</th></tr>"
        "<tr><td>实心（粉圆、蓝底）</td><td>还是实心，颜色还在</td></tr>"
        "<tr><td>该透的洞（黑区）</td><td>写出 <code>(0,0,0,0)</code>，A=0，是透明的</td></tr>"
        "</table>"
        "<p>RGB 仍是黑，要看 <strong>A 通道 / 棋盘格</strong> 才看得出透。"
        "若源黑区本来就是不透明黑（<code>A=1</code>），改 Clear 也透不了。</p>"
        "<p>进阶：底先是 <code>dst.a=0</code>，CoverLike <code>{coverAlphaFormula}</code>。"
        "洞 <code>src.a=0</code> + <code>0</code> → <code>A=0</code>。"
        "后面 SliceView 仍会 <code>Clear(0,0,0,1)</code> 再 Premul，"
        "<strong>最终 Present 另说</strong>。本题只问第50步这一笔的工作 RT。</p>"
        "</div></details>"
    ).format(n=n, **f)


def build_slice_faq_html_index(data):
    f = build_slice_faq(data)
    body = (
        '<div class="panel" style="margin-bottom:16px">'
        "<h2>常见疑问 · 透明纹理</h2>"
        '<details style="margin-bottom:10px">'
        "<summary>1. 如何知道纹理带透明？</summary>"
        '<div style="margin-top:8px;font-size:13px;color:var(--muted)">'
        "<p>`%(overlayName)s` · `%(overlayFormat)s` · %(overlayW)s×%(overlayH)s</p>"
        "<p>CoverLike id %(coverId)s：%(coverSrcBlend)s / %(coverDestBlend)s</p>"
        "<p class=\"formula\" style=\"margin-top:6px\">%(coverFormula)s</p>"
        "</div></details>"
        "<details>"
        "<summary>2. 为何看不出透明混合？</summary>"
        '<div style="margin-top:8px;font-size:13px;color:var(--muted)">'
        "<p>%(clearSampleTitle)s → %(clearSampleStr)s</p>"
        "<p>%(clearSliceTitle)s → %(clearSliceStr)s</p>"
        "<p>dst 为不透明黑时透明区仍为黑；无 NV12 底图；CopyResource 烘焙后 Premul 也透不出底层内容。</p>"
        "<p>详见 <a href=\"./learn.html\">learn.html</a> FAQ 对比图。</p>"
        "</div></details></div>"
    ) % f
    return (
        body[:-6]
        + hap_screenshot_faq_html_index(data)
        + hap_clear_faq_html_index(data)
        + hap_eid50_faq_html_index(data)
        + hap_clear0_faq_html_index(data)
        + "</div>"
    )


def hap_screenshot_faq_html_index(data):
    if "HAP-Alpha3" not in (data.get("case") or ""):
        return ""
    return (
        '<details open style="margin-top:10px">'
        "<summary>3. 附件图：源纹理 alpha 是 1 吗？</summary>"
        '<div style="margin-top:8px;font-size:13px;color:var(--muted)">'
        "<p><strong>不能据此判断。</strong>读数在 Outputs RT（255/260），不是 Inputs SRV。</p>"
        "<p>黑团 <code>(0,0,0,1)</code> 在 Clear(0,0,0,1) 后有歧义；棋盘格说明 RT 并非全不透明。</p>"
        "<p>应打开源 <code>OverlaySource.BC3</code> 的 A 通道。</p>"
        "</div></details>"
    )


def hap_clear_faq_html_index(data):
    if "HAP-Alpha" not in (data.get("case") or ""):
        return ""
    f = build_slice_faq(data)
    n = 4 if "HAP-Alpha3" in (data.get("case") or "") else 3
    return (
        '<details open style="margin-top:10px">'
        "<summary>{n}. Clear(0,0,0,1) 会不会让画出来的透明丢了？</summary>"
        '<div style="margin-top:8px;font-size:13px;color:var(--muted)">'
        "<p>假定源图有 alpha：<strong>会。画出来的透明会丢。实心不会丢。源文件没被改。</strong></p>"
        "<p>实心还在；该透的洞变成不透明黑。</p>"
        "</div></details>"
    ).format(n=n, **f)


def hap_eid50_faq_html_index(data):
    if "HAP-Alpha" not in (data.get("case") or ""):
        return ""
    n = 5 if "HAP-Alpha3" in (data.get("case") or "") else 4
    return (
        '<details open style="margin-top:10px">'
        "<summary>{n}. EID50 黑团 A=1 能说明源纹理丢了 alpha 吗？</summary>"
        '<div style="margin-top:8px;font-size:13px;color:var(--muted)">'
        "<p>假定源图有 alpha：<strong>不能说明源丢了。能说明画出来的洞丢了透明。</strong></p>"
        "<p>实心还在；洞变成不透明黑 <code>(0,0,0,1)</code>。源文件没被改。</p>"
        "</div></details>"
    ).format(n=n)


def hap_clear0_faq_html_index(data):
    if "HAP-Alpha" not in (data.get("case") or ""):
        return ""
    n = 6 if "HAP-Alpha3" in (data.get("case") or "") else 5
    return (
        '<details open style="margin-top:10px">'
        "<summary>{n}. 第12步改 Clear A=0，第50步黑区透不透？</summary>"
        '<div style="margin-top:8px;font-size:13px;color:var(--muted)">'
        "<p>假定源图有 alpha：<strong>会。第50步画完，该透的黑区应该是透明的。实心还是实心。</strong></p>"
        "<p>实心还在；洞写出 <code>(0,0,0,0)</code>。最终 Present 另说。</p>"
        "</div></details>"
    ).format(n=n)


def build_learn_story(data):
    steps = data.get("steps") or []
    copies = [s for s in steps if s.get("kind") == "copy"]
    sample_steps = [
        s for s in steps
        if s.get("kind") == "draw" and s.get("role") in ("sample_overlay", "sample_down")
    ]
    composites = [
        s for s in steps
        if s.get("kind") == "draw" and "premul" in (s.get("role") or "")
    ]
    blit_off = next((s for s in steps if s.get("role") == "blit_offscreen"), None)
    blit_bb = next((s for s in steps if s.get("role") == "blit_backbuffer"), None)
    wm = next((s for s in steps if s.get("role") == "watermark"), None)
    pres = next((s for s in steps if s.get("kind") == "present"), None)

    beats = []
    bid = 0

    def add(beat):
        nonlocal bid
        bid += 1
        beat["id"] = bid
        beats.append(beat)

    if copies:
        c0 = copies[0]
        add({
            "anim": "prep_copy",
            "title": "把装饰图搬进 GPU",
            "plain": "程序先把一张带透明通道的装饰图（4096×2160 压缩 BC3 图）拷进显存，后面各道工序都要用到它。",
            "analogy": "就像把 PNG 贴纸从硬盘文件夹拖进 Photoshop，还没贴到画布上。",
            "see": "主画面仍是空白棋盘格，旁边亮起「素材已在 GPU」。",
            "technical": c0.get("title") or "CopyResource · OverlaySource.BC3",
        })

    copy_i = 1
    for si, sd in enumerate(sample_steps[:2]):
        res, lab = _sample_res_label(sd)
        is_first = si == 0
        add({
            "anim": "sample",
            "res": res,
            "title": "在「%s」上贴装饰" % lab if is_first else "换到「%s」再画一遍" % lab,
            "plain": (
                "先清空工作画布，再用「透明贴纸」方式叠装饰：不透明处盖住底，透明处还看得见底色。"
                if is_first
                else "换一块不同分辨率的工作画布，用同样的透明贴纸规则再画一次（本帧可能是放大版或缩小版）。"
            ),
            "analogy": "像在不透明度混合的图层上贴一张 PNG 贴纸（CoverLike）。",
            "see": (
                "画布上出现半透明品红圆（示意）；若底是无透明黑则透明区仍是黑——这就是本帧「看不出透明」的原因。"
                "本步动画用棋盘格演示「若有底色可透视」。"
            ),
            "technical": (sd.get("title") or "") + "；混合 CoverLike（SrcAlpha / InvSrcAlpha）",
        })
        if copy_i < len(copies):
            cp = copies[copy_i]
            copy_i += 1
            dst = cp.get("dstName") or cp.get("title") or "Shared"
            add({
                "anim": "copy_shared",
                "title": "复印一份给下一道工序",
                "plain": "画好的工作画布整页拷贝到「共享纹理」，别的渲染线程也能读这份结果。",
                "analogy": "复印机：原件留着自己用，复印件放进公共文件夹。",
                "see": "右上角亮起「Shared 副本 +1」，主画面保持上一步的贴纸效果。",
                "technical": cp.get("title") or ("CopyResource → %s" % dst),
            })

    if composites:
        titles = "；".join(c.get("title") or "" for c in composites)
        add({
            "anim": "composite",
            "title": "两层透明胶片叠在 SliceView 上",
            "plain": (
                "在 SliceView 画布上，先把一层共享结果贴上去，再贴第二层。"
                "用的是「预乘透明」规则：上层颜色已乘过 alpha，贴上去时底下还能微微透出来。"
            ),
            "analogy": "两张硫酸纸叠在灯箱上：先铺大的一层，再铺小的一层。",
            "see": "两层装饰逐步合成到同一张画布，比单步 SampleOut 更接近最终画面。",
            "technical": titles + "；BSPremulAlpha（ONE / InvSrcAlpha）",
        })

    if blit_off:
        add({
            "anim": "blit",
            "title": "成品搬到「中转站」",
            "plain": "把 SliceView 合成结果拷贝到一块离屏缓冲，准备最后贴到显示器。",
            "analogy": "把拼好的海报从工作台移到传送带，等着上墙。",
            "see": "画面中央标出「中转离屏」，内容仍是合成后的装饰。",
            "technical": blit_off.get("title") or "blit_offscreen",
        })

    if blit_bb:
        add({
            "anim": "blit",
            "title": "贴到显示器",
            "plain": "离屏缓冲全屏贴到 SwapChain Backbuffer，也就是操作系统即将显示的那块屏幕内存。",
            "analogy": "把海报贴到橱窗玻璃上，路人马上能看见。",
            "see": "画面外框高亮，提示「已贴到 Backbuffer」。",
            "technical": blit_bb.get("title") or "blit_backbuffer",
        })

    if wm:
        add({
            "anim": "watermark",
            "title": "右下角盖章（与业务无关）",
            "plain": "Direct2D 在右下角绘制授权水印文字，和 SliceView 合成无关，只是产品提示。",
            "analogy": "照片冲印后在角落盖「样片」章。",
            "see": "右下角出现半透明「GrandShow EE 未授权」字样；右侧可对照真实缩略图。",
            "technical": wm.get("title") or "D2D watermark",
        })

    if pres:
        add({
            "anim": "present",
            "title": "这就是你眼睛看到的",
            "plain": "Present 把 Backbuffer 交给显示器——本教程右侧展示的是 RenderDoc 捕获时的真实缩略图。",
            "analogy": "按下放映键，观众看到的就是这一帧。",
            "see": "右侧显示 frames/thumbnail.png 实拍；与上面 Canvas 示意应大体一致。",
            "technical": pres.get("title") or "Present / SwapChain",
        })

    return beats


def generate_learn_page(case):
    folder = os.path.join(ROOT, case)
    pipe_path = os.path.join(folder, "data", "pipeline.json")
    with open(pipe_path, encoding="utf-8") as f:
        data = json.load(f)
    story = build_learn_story(data)
    compare = build_slice_compare(data, case)
    norm = case.replace("\\", "/")
    if norm.startswith("GM/HAP-Alpha"):
        label = norm.split("/")[-1]
        siblings = [n for n in ("HAP-Alpha1", "HAP-Alpha2", "HAP-Alpha3") if n != label]
        other_learn = "../%s/learn.html" % siblings[0]
        other_label = siblings[0]
        case_label = label
    else:
        num = norm.split("/")[-1]
        other_learn = "../%s/learn.html" % ("2" if num == "1" else "1")
        other_label = "抓帧%s" % ("2" if num == "1" else "1")
        case_label = "抓帧%s" % num
    html = (
        LEARN_HTML_TEMPLATE.replace("__TITLE__", case)
        .replace("__CASE_LABEL__", case_label)
        .replace("__COMPARE__", compare)
        .replace("__OTHER_LEARN__", other_learn)
        .replace("__OTHER_LABEL__", other_label)
        .replace("__FAQ_HTML__", build_slice_faq_html_learn(data))
        .replace("__STORY_JSON__", json.dumps(story, ensure_ascii=False))
    )
    out = os.path.join(folder, "learn.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print("wrote learn", case)


def generate_case(case):
    folder = os.path.join(ROOT, case)
    pipe_path = os.path.join(folder, "data", "pipeline.json")
    with open(pipe_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    frames = os.path.join(folder, "frames")
    checker_png(os.path.join(frames, "stage_clear.png"))
    if data.get("opaque") and data.get("mode") == "cover":
        solid_png(os.path.join(frames, "stage_overlay.png"), (220, 24, 24))
    elif data.get("mode") == "cover":
        solid_png(os.path.join(frames, "stage_video.png"), (29, 78, 216))
    else:
        solid_png(os.path.join(frames, "stage_video.png"), (49, 46, 129))

    blends = { (b.get("name") or ""): b for b in data.get("blendStates") or [] }
    cover = blends.get("BSCover") or blends.get("CoverLike") or {}
    add = blends.get("BSAdd") or {}
    premul = blends.get("BSPremulAlpha") or blends.get("PremulLike") or {}
    draw2 = None
    for d in data.get("draws") or []:
        if d.get("drawIndex") == 2 or d.get("role") in ("overlay_cover", "overlay_add", "overlay_fade"):
            draw2 = d
            break
    draw2_blend = ((draw2 or {}).get("blend") or {}).get("name") or "BSCover"

    if data.get("mode") == "slice":
        report = SLICE_REPORT_TEMPLATE.format(
            title=case,
            rdc=data.get("rdc"),
            driver=data.get("driver"),
            headline=data.get("headline"),
            cover_id=cover.get("id", "53"),
            premul_id=premul.get("id", "55"),
            step_list=build_step_list(data),
            tex_table=build_tex_table(data),
            draw_table=build_draw_table(data),
            slice_faq=build_slice_faq_markdown(data),
            compare_section=build_compare_section(data, case),
        )
    elif data.get("mode") == "fade":
        report = FADE_REPORT_TEMPLATE.format(
            title=case,
            rdc=data.get("rdc"),
            driver=data.get("driver"),
            headline=data.get("headline"),
            cover_id=cover.get("id", "47"),
            step_list=build_step_list(data),
            tex_table=build_tex_table(data),
            draw_table=build_draw_table(data),
        )
    else:
        report = REPORT_TEMPLATE.format(
            title=case,
            rdc=data.get("rdc"),
            driver=data.get("driver"),
            headline=data.get("headline"),
            cover_id=cover.get("id", "47"),
            add_id=add.get("id", "无（本捕获未创建 BSAdd）"),
            cover_used="是" if draw2_blend == "BSCover" else "否（Draw2 用 BSAdd）",
            add_used="是" if draw2_blend == "BSAdd" else "否",
            draw2_blend=draw2_blend,
            step_list=build_step_list(data),
            tex_table=build_tex_table(data),
            draw_table=build_draw_table(data),
        )
    with open(os.path.join(folder, "分析报告.md"), "w", encoding="utf-8") as f:
        f.write(report)

    if data.get("mode") == "slice":
        badge_class = "slice"
        badge_label = "SliceView / SampleOut"
    elif data.get("mode") == "fade":
        badge_class = "fade"
        badge_label = "淡入淡出 × BSCover"
    elif data.get("mode") == "add":
        badge_class = "add"
        badge_label = "叠加 BSAdd"
    else:
        badge_class = "cover"
        badge_label = "覆盖 BSCover"
    html = (
        HTML_TEMPLATE.replace("__TITLE__", case)
        .replace("__HEADLINE__", data.get("headline") or "")
        .replace("__BADGECLASS__", badge_class)
        .replace("__BADGELABEL__", badge_label)
        .replace("__NAV_PREFIX__", nav_prefix(case))
        .replace("__NAV_COVER__", nav_class(case, "覆盖"))
        .replace("__NAV_OPAQUE_COVER__", nav_class(case, "不透明覆盖"))
        .replace("__NAV_ADD__", nav_class(case, "叠加"))
        .replace("__NAV_OPAQUE_ADD__", nav_class(case, "不透明叠加"))
        .replace("__NAV_FADE__", nav_class(case, "淡入淡出"))
        .replace("__NAV_SLICE1__", nav_class(case, "抓帧分析/1"))
        .replace("__NAV_SLICE2__", nav_class(case, "抓帧分析/2"))
        .replace("__NAV_HAP1__", nav_class(case, "GM/HAP-Alpha1"))
        .replace("__NAV_HAP2__", nav_class(case, "GM/HAP-Alpha2"))
        .replace("__NAV_HAP3__", nav_class(case, "GM/HAP-Alpha3"))
        .replace(
            "__LEARN_NAV__",
            '<a href="./learn.html">小白教程</a>' if data.get("mode") == "slice" else "",
        )
        .replace(
            "__SLICE_FAQ__",
            build_slice_faq_html_index(data) if data.get("mode") == "slice" else "",
        )
        .replace("__DATA__", json.dumps(data, ensure_ascii=False))
    )
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)

    if data.get("mode") == "slice":
        generate_learn_page(case)

    man = {
        "replay": "unavailable",
        "reason": "qrenderdoc.exe --python 在本环境会启动 Qt UI 后挂起，未能 SetFrameEvent/SaveTexture。阶段画面由 pipeline.json 按 Blend 公式在 HTML Canvas 重建；Present 使用捕获内嵌 thumbnail。",
        "present": "frames/thumbnail.png",
    }
    with open(os.path.join(folder, "data", "frames_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=2)
    print("wrote", case)


def main():
    wanted = sys.argv[1:] if len(sys.argv) > 1 else CASES
    for case in wanted:
        if case not in CASES:
            raise SystemExit("unknown case %s" % case)
        generate_case(case)


if __name__ == "__main__":
    main()
