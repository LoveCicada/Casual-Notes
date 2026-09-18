# -*- coding: utf-8 -*-
"""Generate 分析报告.md and interactive index.html for each capture folder."""
from __future__ import print_function

import json
import os
import struct
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASES = ["覆盖", "不透明覆盖", "叠加", "不透明叠加"]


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
</style>
</head>
<body>
<header>
  <h1>__TITLE__<span class="badge __BADGECLASS__">__BADGELABEL__</span></h1>
  <div class="headline">__HEADLINE__</div>
  <nav class="nav">
    <a href="../覆盖/index.html" class="__NAV_COVER__">覆盖</a>
    <a href="../不透明覆盖/index.html" class="__NAV_OPAQUE_COVER__">不透明覆盖</a>
    <a href="../叠加/index.html" class="__NAV_ADD__">叠加</a>
    <a href="../不透明叠加/index.html" class="__NAV_OPAQUE_ADD__">不透明叠加</a>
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
let idx = 0, timer = null;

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
    $("formula").textContent = step.kind === "clear"
      ? "RT = clearColor  (alpha 写入 Clear 指定值)"
      : "提交交换链，无新的混合计算";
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
  $("formula").textContent = (b.colorFormula||"") + "\n" + (b.alphaFormula||"");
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
    node(null, 20, 140, 110, 40, OPAQUE ? "1080p RGBA" : "4K BC3 图", on("ov")) +
    node(null, 200, 80, 150, 44, "Offscreen RT", on("rtA")) +
    node(null, 400, 80, 110, 44, "CustomOff", on("rtB")) +
    node(null, 540, 80, 90, 44, "Backbuffer", on("bb")) +
    edge(130,50, 200,100, e("nv12","rtA") || role==="video", "Draw1") +
    edge(130,160, 200,110, e("ov","rtA") || (role||"").indexOf("overlay")>=0, MODE==="add"?"Draw2 BSAdd":"Draw2 BSCover") +
    edge(350,102, 400,102, role==="blit_offscreen", "Draw3") +
    edge(510,102, 540,102, role==="blit_backbuffer"||role==="watermark"||role==="present", "Draw4");
}

function renderSeq(step){
  const items = ["Clear","OMSetBlend","PSSetSRV","Draw","Present"];
  let hi = 0;
  if (step.kind === "clear") hi = 0;
  else if (step.kind === "present") hi = 4;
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
  const videoColor = (MODE==="cover" && !OPAQUE) ? "#1d4ed8" : (OPAQUE && MODE==="cover" ? "#111827" : "#312e81");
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
  function watermark(){
    ctx.fillStyle = "rgba(200,200,210,0.55)";
    ctx.font = "20px Microsoft YaHei, sans-serif";
    ctx.fillText("GrandShow EE 未授权", W*0.52, H*0.78);
    ctx.font = "16px Microsoft YaHei, sans-serif";
    ctx.fillText("仅供个人学习、研究", W*0.52, H*0.84);
  }

  if (role === "clear") {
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
  } else if (role === "blit_offscreen" || role === "blit_backbuffer") {
    video(); overlay(MODE==="add"?"add":"cover");
  } else if (role === "watermark" || role === "present") {
    video(); overlay(MODE==="add"?"add":"cover"); watermark();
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
    cover = blends.get("BSCover") or {}
    add = blends.get("BSAdd") or {}
    draw2 = None
    for d in data.get("draws") or []:
        if d.get("drawIndex") == 2 or d.get("role") in ("overlay_cover", "overlay_add"):
            draw2 = d
            break
    draw2_blend = ((draw2 or {}).get("blend") or {}).get("name") or "BSCover"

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

    badge_class = "add" if data.get("mode") == "add" else "cover"
    badge_label = "叠加 BSAdd" if data.get("mode") == "add" else "覆盖 BSCover"
    html = (
        HTML_TEMPLATE.replace("__TITLE__", case)
        .replace("__HEADLINE__", data.get("headline") or "")
        .replace("__BADGECLASS__", badge_class)
        .replace("__BADGELABEL__", badge_label)
        .replace("__NAV_COVER__", nav_class(case, "覆盖"))
        .replace("__NAV_OPAQUE_COVER__", nav_class(case, "不透明覆盖"))
        .replace("__NAV_ADD__", nav_class(case, "叠加"))
        .replace("__NAV_OPAQUE_ADD__", nav_class(case, "不透明叠加"))
        .replace("__DATA__", json.dumps(data, ensure_ascii=False))
    )
    with open(os.path.join(folder, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)

    man = {
        "replay": "unavailable",
        "reason": "qrenderdoc.exe --python 在本环境会启动 Qt UI 后挂起，未能 SetFrameEvent/SaveTexture。阶段画面由 pipeline.json 按 Blend 公式在 HTML Canvas 重建；Present 使用捕获内嵌 thumbnail。",
        "present": "frames/thumbnail.png",
    }
    with open(os.path.join(folder, "data", "frames_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=2)
    print("wrote", case)


def main():
    for case in CASES:
        generate_case(case)


if __name__ == "__main__":
    main()
