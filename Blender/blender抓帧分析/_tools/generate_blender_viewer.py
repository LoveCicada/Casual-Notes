# -*- coding: utf-8 -*-
"""Generate index.html + 分析报告.md for Blender OpenGL dmi.rdc capture."""
from __future__ import print_function

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Blender dmi.rdc · 渲染过程</title>
<style>
:root {
  --bg: #12141a;
  --panel: #1b1e27;
  --line: #2c3140;
  --text: #e8eaef;
  --muted: #9aa3b5;
  --accent: #6ea8fe;
  --ui: #38bdf8;
  --blit: #fb923c;
  --ok: #4ade80;
  --vp: #c084fc;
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
.headline { color: var(--muted); max-width: 1100px; }
.nav { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 12px; }
.nav a {
  padding: 4px 10px; border: 1px solid var(--line); border-radius: 4px;
  color: var(--text); background: #151821;
}
.badge { display: inline-block; padding: 1px 7px; border-radius: 99px; font-size: 11px; margin-left: 6px; background: #1a2740; color: var(--accent); }
.layout { display: grid; grid-template-columns: 300px 1fr 320px; gap: 16px; padding: 16px 24px 32px; }
@media (max-width: 1100px) { .layout { grid-template-columns: 1fr; } }
.panel { background: var(--panel); border: 1px solid var(--line); border-radius: 8px; padding: 14px; }
h2 { margin: 0 0 10px; font-size: 13px; letter-spacing: .04em; text-transform: uppercase; color: var(--muted); font-weight: 650; }
.steps { list-style: none; margin: 0; padding: 0; max-height: 62vh; overflow: auto; }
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
.stage-canvas { width: 100%; height: auto; display: block; background: #0b0d12; border: 1px solid var(--line); border-radius: 6px; }
.stage-img { width: 100%; aspect-ratio: 16/9; object-fit: contain; background: #0b0d12; border: 1px solid var(--line); border-radius: 6px; margin-top: 8px; }
.caption { color: var(--muted); font-size: 12px; margin-top: 8px; }
svg.graph { width: 100%; height: 240px; }
.formula {
  font-family: Consolas, "Cascadia Mono", monospace; font-size: 12px;
  background: #10131a; border: 1px solid var(--line); border-radius: 6px;
  padding: 10px; white-space: pre-wrap;
}
.kv { display: grid; grid-template-columns: 100px 1fr; gap: 4px 8px; font-size: 13px; }
.kv span { color: var(--muted); }
.seq { width: 100%; overflow-x: auto; }
.seq svg { min-width: 720px; }
footer { padding: 8px 24px 24px; color: var(--muted); font-size: 12px; }
.stats { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 10px; }
.stat {
  background: #151821; border: 1px solid var(--line); border-radius: 6px;
  padding: 6px 10px; font-size: 12px; color: var(--muted);
}
.stat b { color: var(--text); font-weight: 650; margin-left: 4px; }
.explainer { margin-top: 16px; }
.explainer .lead { color: var(--text); font-size: 14px; margin: 0 0 10px; line-height: 1.6; }
.explainer ol { margin: 0; padding-left: 18px; color: var(--muted); font-size: 13px; }
.explainer ol li { margin-bottom: 6px; }
.explainer .flow {
  display: flex; flex-wrap: wrap; gap: 6px; align-items: center;
  margin: 12px 0; font-size: 12px;
}
.explainer .flow span {
  background: #151821; border: 1px solid var(--line); border-radius: 4px;
  padding: 4px 8px; color: var(--muted);
}
.explainer .flow span.on { border-color: var(--vp); color: var(--vp); background: #1a1430; }
.explainer .flow .arrow { color: var(--muted); border: none; background: transparent; padding: 0; }
.explainer .hint {
  margin-top: 10px; padding: 8px 10px; border-left: 3px solid var(--vp);
  background: #151821; color: var(--muted); font-size: 12px;
}
.explainer .hint strong { color: var(--text); }
.jump {
  margin-top: 10px; display: inline-block; padding: 6px 10px;
  border: 1px solid var(--vp); border-radius: 4px; color: var(--vp);
  background: #1a1430; cursor: pointer; font-size: 12px;
}
.jump:hover { background: #241a40; }
.steps li.mark-vp { border-color: rgba(192,132,252,0.35); }
</style>
</head>
<body>
<header>
  <h1>Blender · dmi.rdc<span class="badge">OpenGL UI Composite</span></h1>
  <div class="headline">__HEADLINE__</div>
  <div class="stats" id="stats"></div>
  <nav class="nav">
    <a href="./分析报告.md">分析报告.md</a>
    <a href="./data/pipeline.json">pipeline.json</a>
    <a href="./frames/thumbnail.png">thumbnail.png</a>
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
    <div class="caption">快捷键：← → 空格。自动播放约 1.4s / 步。Draw 已按 FBO Pass 聚合。</div>
  </aside>
  <main>
    <div class="panel" style="margin-bottom:16px">
      <h2>本阶段画面（示意）</h2>
      <canvas id="demo" class="stage-canvas" width="1280" height="752"></canvas>
      <img id="thumb" class="stage-img" alt="present thumbnail" style="display:none">
      <div class="caption" id="stageCap"></div>
    </div>
    <div class="panel explainer" id="carExplainer">
      <h2>3D 视口轿车从哪来</h2>
      <p class="lead">缩略图里的轿车<strong>不是</strong> Present 画的，也<strong>不是</strong>本帧 mesh Draw。本帧落地是在「视口色缓冲合成」步骤：把已有的视口纹理贴到 Backbuffer。</p>
      <div class="flow" id="carFlow">
        <span data-k="init">Initial Contents</span><span class="arrow">→</span>
        <span data-k="tex">Tex1388/1389 视口色缓冲</span><span class="arrow">→</span>
        <span data-k="pass4">Pass 视口合成 Draw</span><span class="arrow">→</span>
        <span data-k="bb">Backbuffer</span><span class="arrow">→</span>
        <span data-k="present">SwapBuffers</span>
      </div>
      <ol>
        <li><strong>关键一步</strong>：左侧步进里的「视口色缓冲合成（3D 画面）」——第一笔 <code>glDrawArraysInstancedBaseInstance</code>（program 1204，TRIANGLE_STRIP×4），采样 <code>Viewport.Color16F</code> + <code>Viewport.ColorSRGB</code>（2098×1325），Blend 关闭（Replace）。</li>
        <li><strong>像素从哪来</strong>：这两张纹理在捕获开头就有 <code>Internal::Initial Contents</code>，内容来自<strong>抓帧前</strong>的 3D 视口绘制；本 <code>.rdc</code> 没有往视口 FBO 画车身网格。</li>
        <li><strong>Blit 不负责车</strong>：前面的 Blit 只拼顶栏/侧栏/面板等 UI 小块，没有 2098×1325 区域拷贝。</li>
        <li><strong>Present</strong>：只把拼好的 Backbuffer 提交给窗口，不再画车。</li>
      </ol>
      <div class="hint" id="carHint">选中不同步骤时，上方流程节点会高亮对应阶段。</div>
      <button type="button" class="jump" id="jumpCar">跳到视口合成步骤</button>
    </div>
    <div class="panel">
      <h2>运行图 · FBO / Blit 数据流</h2>
      <svg class="graph" id="graph" viewBox="0 0 720 240"></svg>
    </div>
  </main>
  <aside>
    <div class="panel" style="margin-bottom:16px">
      <h2>Blend / 绑定</h2>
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
  数据来自 RenderDoc 1.20 XML 导出（OpenGL / Blender）。Present 缩略图为捕获内嵌图。
  阶段画面按 FBO Pass / Blit 区域在 Canvas 上重建示意；未使用 qrenderdoc 逐 Draw RT 导出。
</footer>
<script>
const DATA = __DATA__;
const STEPS = DATA.steps || [];
const STATS = DATA.stats || {};
const FBOS = DATA.fbos || [];
const BLITS = DATA.blits || DATA.copies || [];
let idx = 0, timer = null;

function $(id){ return document.getElementById(id); }

function renderStats(){
  const items = [
    ["Pass", STATS.passes || 0],
    ["Draw", STATS.draws || 0],
    ["Blit", STATS.blits || 0],
    ["Texture", STATS.textures || 0],
    ["Thumb", (DATA.thumbnail&&DATA.thumbnail.width)||0]
  ];
  $("stats").innerHTML = items.map(([k,v]) =>
    `<div class="stat">${k}<b>${v}</b></div>`
  ).join("");
}

function renderSteps(){
  const ul = $("steps");
  ul.innerHTML = STEPS.map((s,i) => {
    const k = s.kind === "draw" ? (s.role || "draw") : s.kind;
    const mark = s.role === "viewport_composite" ? " mark-vp" : "";
    return `<li data-i="${i}" class="${i===idx?"active":""}${mark}"><span class="k">${k}</span>${s.title}</li>`;
  }).join("");
  ul.querySelectorAll("li").forEach(li => li.onclick = () => { idx = +li.dataset.i; refresh(); });
}

function findViewportStep(){
  for (let i=0;i<STEPS.length;i++) {
    if (STEPS[i].role === "viewport_composite") return i;
  }
  return -1;
}

function renderCarExplainer(step){
  const role = step.role || step.kind;
  let key = "init";
  let hint = "前面是 UI Clear / Draw / Blit；轿车像素此时还只在视口纹理里（Initial Contents）。";
  if (step.kind === "copy") {
    key = "bb";
    hint = "Blit 只拼 UI 条与面板到 Backbuffer，<strong>不包含</strong> 2098×1325 视口区，因此 Blit 不会「画出」轿车。";
  } else if (role === "viewport_composite") {
    key = "pass4";
    hint = "<strong>就是这一步</strong>：program 1204 采样 Viewport.Color16F + ColorSRGB，全屏 TRIANGLE_STRIP 贴到 Backbuffer。轿车画面在此进入窗口缓冲。";
  } else if (role === "ui_overlay" || role === "composite") {
    key = "bb";
    hint = "视口大图已经贴上；本步是光标/装饰等 Overlay，叠在 Backbuffer 之上。";
  } else if (step.kind === "present") {
    key = "present";
    hint = "Present / SwapBuffers <strong>不再画车</strong>，只把拼好的 Backbuffer 提交给显示器。下方缩略图是整窗实拍。";
  } else if (step.kind === "draw" || step.kind === "clear") {
    key = "tex";
    hint = "本步在画 UI 离屏 FBO，与轿车 mesh 无关。视口色缓冲纹理已在捕获中就绪。";
  }
  document.querySelectorAll("#carFlow span[data-k]").forEach(el => {
    el.classList.toggle("on", el.getAttribute("data-k") === key
      || (key === "pass4" && (el.getAttribute("data-k")==="tex" || el.getAttribute("data-k")==="pass4" || el.getAttribute("data-k")==="bb"))
      || (key === "present" && el.getAttribute("data-k")==="present"));
  });
  $("carHint").innerHTML = hint;
}

function blendOf(step){
  return (step && step.blend) || {};
}

function renderBlend(step){
  const b = blendOf(step);
  const kv = $("blendkv");
  if (step.kind !== "draw") {
    kv.innerHTML = `<span>阶段</span><div>${step.title}</div><span>说明</span><div>${step.summary||""}</div>`;
    if (step.kind === "clear") $("formula").textContent = "FBO = clearColor";
    else if (step.kind === "copy") $("formula").textContent = "glBlitFramebuffer：dst = src（无 Blend，区域拷贝到 Backbuffer）";
    else $("formula").textContent = "SwapBuffers：提交本帧";
    return;
  }
  kv.innerHTML = [
    ["Blend", b.name || "-"],
    ["Enable", String(!!b.blendEnable)],
    ["Src/Dst", (b.srcBlend||"-") + " / " + (b.destBlend||"-")],
    ["SrcA/DstA", (b.srcBlendAlpha||"-") + " / " + (b.destBlendAlpha||"-")],
    ["目标 FBO", step.destName || "-"],
    ["Draw 次数", String(step.drawCount || 1)],
    ["Viewport", step.viewport ? Math.round(step.viewport.width||0)+"×"+Math.round(step.viewport.height||0) : "-"],
    ["源纹理", (step.sourceNames||[]).join(", ") || "-"]
  ].map(([k,v]) => `<span>${k}</span><div>${v}</div>`).join("");
  $("formula").textContent = (b.colorFormula||"") + "\n" + (b.alphaFormula||"");
}

function node(x, y, w, h, label, on){
  const col = on ? "#6ea8fe" : "#2c3140";
  const fill = on ? "#1a2438" : "#151821";
  return `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="6" fill="${fill}" stroke="${col}"/>
    <text x="${x+w/2}" y="${y+h/2+4}" text-anchor="middle" fill="#e8eaef" font-size="11">${label}</text>`;
}
function edge(x1,y1,x2,y2, on, label){
  const col = on ? "#fb923c" : "#3d4456";
  return `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${col}" stroke-width="${on?2.4:1}"/>
    <text x="${(x1+x2)/2}" y="${(y1+y2)/2-6}" text-anchor="middle" fill="${on?"#fb923c":"#9aa3b5"}" font-size="10">${label||""}</text>`;
}

function renderGraph(step){
  const role = step.role || step.kind;
  const onPass = step.kind === "draw" || step.kind === "clear";
  const onBlit = step.kind === "copy";
  const onVp = role === "viewport_composite";
  const onPresent = step.kind === "present" || role === "ui_overlay" || role === "composite" || onVp;
  let hi = "panel";
  if ((role||"").indexOf("header")>=0 || (role||"").indexOf("toolbar")>=0 || (role||"").indexOf("menubar")>=0) hi = "header";
  if ((role||"").indexOf("panel")>=0) hi = "panel";
  if ((role||"").indexOf("sidebar")>=0) hi = "side";
  if (onVp || (role||"").indexOf("viewport")>=0) hi = "vp";
  if (onBlit) hi = "blit";
  if (step.kind === "present") hi = "bb";
  $("graph").innerHTML =
    node(20, 20, 110, 36, "UI Header FBO", onPass && hi==="header") +
    node(20, 70, 110, 36, "UI Panel FBO", onPass && hi==="panel") +
    node(20, 120, 110, 36, "Sidebar FBO", onPass && hi==="side") +
    node(20, 170, 110, 36, "Viewport Tex", hi==="vp" || onVp) +
    node(200, 80, 130, 44, onVp ? "Sample VP" : "Active Pass", onPass) +
    node(400, 80, 120, 44, "Blit Regions", onBlit) +
    node(580, 80, 120, 44, "Backbuffer", onBlit || onPresent || onVp) +
    edge(130,38, 200,95, onPass && hi==="header", "Draw") +
    edge(130,88, 200,102, onPass && hi==="panel", "Draw") +
    edge(130,138, 200,110, onPass && hi==="side", "Draw") +
    edge(130,188, 200,118, onVp || hi==="vp", onVp ? "1388/1389" : "sample") +
    edge(330,102, 400,102, onPass || onBlit, "ready") +
    edge(520,102, 580,102, onBlit || onPresent || onVp, onVp ? "composite" : "compose") +
    `<text x="360" y="220" text-anchor="middle" fill="#9aa3b5" font-size="11">当前：${(step.title||"").slice(0,42)}</text>`;
}

function renderSeq(step){
  const items = ["Clear FBO", "GPUBatch Draw", "Blit→BB", "视口合成", "SwapBuffers"];
  let hi = 1;
  if (step.kind === "clear") hi = 0;
  else if (step.kind === "copy") hi = 2;
  else if (step.role === "viewport_composite") hi = 3;
  else if (step.role === "ui_overlay" || step.role === "composite") hi = 3;
  else if (step.kind === "present") hi = 4;
  else if (step.kind === "draw") hi = 1;
  let x = 20;
  let html = `<text x="16" y="24" fill="#9aa3b5" font-size="11">OpenGL Immediate Context · Blender</text>`;
  items.forEach((name,i) => {
    const on = i === hi;
    html += `<rect x="${x}" y="50" width="120" height="36" rx="4" fill="${on?"#1a2438":"#151821"}" stroke="${on?"#6ea8fe":"#2c3140"}"/>
      <text x="${x+60}" y="73" text-anchor="middle" fill="#e8eaef" font-size="12">${name}</text>`;
    if (i < items.length-1) html += `<line x1="${x+120}" y1="68" x2="${x+140}" y2="68" stroke="#3d4456"/>`;
    x += 140;
  });
  $("seq").innerHTML = html;
}

function winSize(){
  // Prefer largest blit destination or thumbnail aspect
  let W = 2560, H = 1506;
  for (const b of BLITS) {
    const d = b.dst || {};
    W = Math.max(W, d.x1 || 0);
    H = Math.max(H, d.y1 || 0);
  }
  if (!W) { W = 2560; H = 1506; }
  return {W, H};
}

function drawDemo(step){
  const cv = $("demo");
  const ctx = cv.getContext("2d");
  const CW = cv.width, CH = cv.height;
  ctx.clearRect(0,0,CW,CH);
  for (let y=0;y<CH;y+=16) for (let x=0;x<CW;x+=16) {
    ctx.fillStyle = ((x+y)/16)%2 ? "#1c1f27" : "#151821";
    ctx.fillRect(x,y,16,16);
  }
  const {W, H} = winSize();
  const sx = CW / W, sy = CH / H;
  const role = step.role || step.kind;

  // Always draw assembled blit layout as ghost
  ctx.save();
  BLITS.forEach((b, i) => {
    const d = b.dst || {};
    const x = (d.x0||0)*sx, y = (H - (d.y1||0))*sy;
    const w = ((d.x1||0)-(d.x0||0))*sx;
    const h = ((d.y1||0)-(d.y0||0))*sy;
    ctx.fillStyle = "rgba(56,189,248,0.12)";
    ctx.strokeStyle = "rgba(56,189,248,0.35)";
    ctx.lineWidth = 1;
    ctx.fillRect(x, y, w, h);
    ctx.strokeRect(x, y, w, h);
  });
  ctx.restore();

  if (role === "clear") {
    const col = step.color || [0.15,0.15,0.15,1];
    const vp = step.viewport || {};
    const tw = (vp.width || 400) * sx;
    const th = (vp.height || 40) * sy;
    ctx.fillStyle = `rgba(${Math.round(col[0]*255)},${Math.round(col[1]*255)},${Math.round(col[2]*255)},${col[3]==null?1:col[3]})`;
    ctx.fillRect(CW*0.35, CH*0.35, Math.min(tw, CW*0.4), Math.min(th, CH*0.4));
    ctx.fillStyle = "#94a3b8";
    ctx.font = "14px Segoe UI, Microsoft YaHei";
    ctx.fillText("Clear → " + (step.targetName || "FBO"), CW*0.35, CH*0.32);
  } else if (step.kind === "draw") {
    const vp = step.viewport || {};
    if (role === "viewport_composite") {
      // Large viewport region (approx center-left of Blender layout)
      const vx = 3 * sx, vy = (H - 1468) * sy;
      const vw = 2098 * sx, vh = 1325 * sy;
      ctx.fillStyle = "rgba(192,132,252,0.35)";
      ctx.fillRect(vx, CH * 0.18, Math.min(vw, CW * 0.72), Math.min(vh, CH * 0.72));
      ctx.strokeStyle = "#c084fc";
      ctx.lineWidth = 3;
      ctx.strokeRect(vx, CH * 0.18, Math.min(vw, CW * 0.72), Math.min(vh, CH * 0.72));
      ctx.fillStyle = "#e9d5ff";
      ctx.font = "bold 16px Segoe UI, Microsoft YaHei";
      ctx.fillText("采样 Viewport.Color16F / SRGB → Backbuffer", 24, 32);
      ctx.font = "13px Segoe UI, Microsoft YaHei";
      ctx.fillStyle = "#c084fc";
      ctx.fillText("轿车在此纹理中（本帧不画 mesh）· program 1204 · TRIANGLE_STRIP×4", 24, 54);
    } else {
      const tw = Math.max(40, (vp.width || 400) * sx);
      const th = Math.max(20, (vp.height || 40) * sy);
      ctx.fillStyle = "rgba(192,38,211,0.55)";
      if ((role||"").indexOf("panel")>=0) ctx.fillStyle = "rgba(56,189,248,0.45)";
      if ((role||"").indexOf("header")>=0 || (role||"").indexOf("toolbar")>=0) ctx.fillStyle = "rgba(251,146,60,0.5)";
      if ((role||"").indexOf("overlay")>=0) ctx.fillStyle = "rgba(74,222,128,0.45)";
      ctx.fillRect(CW*0.5 - tw/2, CH*0.5 - th/2, tw, th);
      ctx.strokeStyle = "#e8eaef";
      ctx.strokeRect(CW*0.5 - tw/2, CH*0.5 - th/2, tw, th);
      ctx.fillStyle = "#e8eaef";
      ctx.font = "13px Segoe UI, Microsoft YaHei";
      ctx.fillText((step.drawCount||1) + "× Draw · " + (step.destName||""), 24, 28);
    }
  } else if (step.kind === "copy") {
    const d = step.dst || {};
    const x = (d.x0||0)*sx, y = (H - (d.y1||0))*sy;
    const w = ((d.x1||0)-(d.x0||0))*sx;
    const h = ((d.y1||0)-(d.y0||0))*sy;
    ctx.fillStyle = "rgba(251,146,60,0.55)";
    ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = "#fb923c";
    ctx.lineWidth = 2;
    ctx.strokeRect(x, y, w, h);
    ctx.fillStyle = "#fb923c";
    ctx.font = "13px Segoe UI, Microsoft YaHei";
    ctx.fillText("Blit " + (step.srcName||"") + " → Backbuffer", 24, 28);
  } else if (step.kind === "present") {
    ctx.fillStyle = "rgba(74,222,128,0.15)";
    ctx.fillRect(0,0,CW,CH);
    ctx.strokeStyle = "#4ade80";
    ctx.lineWidth = 3;
    ctx.strokeRect(8,8,CW-16,CH-16);
    ctx.fillStyle = "#4ade80";
    ctx.font = "16px Segoe UI, Microsoft YaHei";
    ctx.fillText("SwapBuffers · 下方为捕获缩略图", 24, 36);
  }

  const thumb = $("thumb");
  if (step.kind === "present") {
    thumb.src = "frames/thumbnail.png";
    thumb.style.display = "block";
  } else {
    thumb.style.display = "none";
  }
  $("stageCap").textContent = (step.summary || step.title) +
    (step.kind === "present" ? "  下方为捕获缩略图实拍。" : "  上方为按 Pass/Blit 区域重建的示意。");
}

function refresh(){
  const step = STEPS[idx] || {title:"", kind:"present"};
  renderSteps();
  renderBlend(step);
  renderGraph(step);
  renderSeq(step);
  drawDemo(step);
  renderCarExplainer(step);
}

$("prev").onclick = () => { idx = (idx+STEPS.length-1)%STEPS.length; refresh(); };
$("next").onclick = () => { idx = (idx+1)%STEPS.length; refresh(); };
$("play").onclick = () => {
  if (timer) { clearInterval(timer); timer=null; $("play").textContent="播放"; return; }
  $("play").textContent="暂停";
  timer = setInterval(() => { idx = (idx+1)%STEPS.length; refresh(); }, 1400);
};
$("jumpCar").onclick = () => {
  const i = findViewportStep();
  if (i >= 0) { idx = i; refresh(); }
};
document.addEventListener("keydown", e => {
  if (e.key==="ArrowRight" || e.key===" ") { e.preventDefault(); $("next").click(); }
  if (e.key==="ArrowLeft") { e.preventDefault(); $("prev").click(); }
});
renderStats();
refresh();
</script>
</body>
</html>
"""

REPORT_TEMPLATE = """# Blender dmi.rdc · 渲染分析

> 捕获：`{rdc}` · API：{driver} · 应用：Blender · 缩略图：{tw}×{th} · 工具：RenderDoc 1.20（`renderdoccmd convert/thumb` + OpenGL XML 解析）

## 一句话结论

**{headline}**

本帧**不是**完整的 EEVEE/Cycles 3D 场景重绘录像；录到的 GPU 工作以 **GPUBatch UI** 为主：各编辑器区域先画到离屏 FBO，再 `glBlitFramebuffer` 拼到窗口 Backbuffer，最后 `SwapBuffers`。

## 3D 视口轿车从哪来

缩略图里的轿车**不是** Present 画的，也**不是**本帧 mesh Draw。

| 问题 | 答案 |
| --- | --- |
| 在哪一步进入画面？ | 步进 **「视口色缓冲合成（3D 画面）」**（Pass4 聚合步的第一笔 Draw） |
| 怎么画的？ | `glDrawArraysInstancedBaseInstance`，program **1204**，`GL_TRIANGLE_STRIP`×4；采样 **Viewport.Color16F（1388）** + **Viewport.ColorSRGB（1389）**（2098×1325）写到 Backbuffer；**Blend 关闭**（Replace） |
| 车像素从哪来？ | 捕获开头对 1388/1389 有 `Internal::Initial Contents` → 来自**抓帧前**的 3D 视口绘制 |
| Blit 负责车吗？ | **否**。Blit 只拼 UI 条/面板，没有 2098×1325 区域拷贝 |
| Present 负责车吗？ | **否**。`SwapBuffers` 只提交已拼好的 Backbuffer |

```mermaid
flowchart LR
  prior["抓帧前 Initial Contents"] --> tex["Tex1388/1389 视口色缓冲"]
  tex --> pass4["视口合成 Draw program1204"]
  pass4 --> bb["Backbuffer"]
  uiBlit["UI FBO Blit"] --> bb
  bb --> present["SwapBuffers"]
```

交互页同目录 [`index.html`](index.html) 有「3D 视口轿车从哪来」讲解面板，可一键跳到该步骤。

## 管线骨架

```mermaid
sequenceDiagram
    participant BL as Blender UI
    participant GL as OpenGL
    participant FBO as Offscreen FBO
    participant BB as Backbuffer

    BL->>FBO: ClearBufferfv（面板底色）
    BL->>FBO: glDraw* GPUBatch（文字/控件 SrcOver）
    Note over FBO: 多个区域 Pass 重复
    BL->>BB: glBlitFramebuffer 各区域
    BL->>BB: Overlay Draw（光标等）
    BL->>BB: SwapBuffers
```

## 统计

| 项 | 数量 |
| --- | --- |
| 离屏 Draw Pass | {n_pass} |
| glDraw* | {n_draw} |
| glBlitFramebuffer | {n_blit} |
| Clear（有效） | {n_clear} |
| 纹理（本帧创建） | {n_tex} |
| 步进（聚合后） | {n_step} |

## 逐步说明

{step_list}

## FBO / 纹理清单

### FBO

{fbo_table}

### 纹理

{tex_table}

说明：

- `Viewport.Color16F` / `Viewport.ColorSRGB`（约 2098×1325）：3D 视口色缓冲纹理在本捕获中**已存在**，但本帧录到的 Draw 几乎不往它们上面画（内容多半来自抓帧前的 Initial Contents / 上一帧）。
- 其余 `GL_RGBA8` 小尺寸纹理对应 Outliner、Properties、顶栏、侧栏等 **UI 离屏表面**。
- `GlyphAtlas.R8`（32768×N）：文字字形图集。

## Blend 状态

{blend_table}

UI 控件绘制几乎都是 **SrcOver**：`SRC_ALPHA / ONE_MINUS_SRC_ALPHA`。个别 Overlay 使用 **PremulOver**（`ONE / ONE_MINUS_SRC_ALPHA`）。

## 交互页

打开同目录 [`index.html`](index.html)，可步进 Clear → UI Pass → Blit → **视口色缓冲合成** → Overlay → Present。Present 步骤显示捕获内嵌缩略图；讲解面板说明轿车来源。

## 数据文件

- `data/capture.xml`：`renderdoccmd convert -c xml`
- `data/timeline.chrome.json`：Chrome trace 时间线
- `data/pipeline.json`：本脚本抽出的管线快照（Pass 聚合）
- `frames/thumbnail.png`：捕获缩略图

重新生成：

```bat
_tools\\run_dmi.cmd
```
"""


def md_escape(s):
    return (s or "").replace("|", "\\|")


def build_step_list(data):
    lines = []
    for s in data.get("steps") or []:
        extra = ""
        if s.get("kind") == "draw":
            b = s.get("blend") or {}
            extra = "；blend=`{name}` `{src}`/`{dst}`；draws={n}".format(
                name=b.get("name") or "-",
                src=b.get("srcBlend") or "-",
                dst=b.get("destBlend") or "-",
                n=s.get("drawCount") or 1,
            )
        lines.append(
            "{n}. **{title}** — {summary}{extra}".format(
                n=len(lines) + 1,
                title=s.get("title") or "",
                summary=s.get("summary") or "",
                extra=extra,
            )
        )
    return "\n".join(lines)


def build_tex_table(data):
    lines = ["| 名称 | 尺寸 | 格式 |", "| --- | --- | --- |"]
    for t in data.get("textures") or []:
        name = t.get("name") or ("Texture::%s" % t.get("id"))
        lines.append(
            "| {n} | {w}×{h} | `{f}` |".format(
                n=md_escape(name),
                w=t.get("width"),
                h=t.get("height"),
                f=t.get("format") or "",
            )
        )
    return "\n".join(lines)


def build_fbo_table(data):
    lines = ["| FBO | 名称 | Color 纹理 | 尺寸 | 格式 |", "| --- | --- | --- | --- | --- |"]
    for f in data.get("fbos") or []:
        lines.append(
            "| {id} | {n} | {tex} | {w}×{h} | `{fmt}` |".format(
                id=f.get("id"),
                n=md_escape(f.get("name") or ""),
                tex=md_escape(f.get("texName") or str(f.get("colorTex") or "")),
                w=f.get("width"),
                h=f.get("height"),
                fmt=f.get("format") or "",
            )
        )
    return "\n".join(lines)


def build_blend_table(data):
    lines = ["| 名称 | Enable | Src / Dst | 公式 |", "| --- | --- | --- | --- |"]
    for b in data.get("blendStates") or []:
        lines.append(
            "| {n} | {e} | `{s}` / `{d}` | `{f}` |".format(
                n=md_escape(b.get("name") or "-"),
                e="是" if b.get("blendEnable") else "否",
                s=b.get("srcBlend") or "-",
                d=b.get("destBlend") or "-",
                f=md_escape(b.get("colorFormula") or ""),
            )
        )
    return "\n".join(lines)


def main():
    pipe_path = os.path.join(ROOT, "data", "pipeline.json")
    if len(sys.argv) > 1:
        pipe_path = sys.argv[1]
    with open(pipe_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    thumb = data.get("thumbnail") or {}
    stats = data.get("stats") or {}
    report = REPORT_TEMPLATE.format(
        rdc=data.get("rdc") or "dmi.rdc",
        driver=data.get("driver") or "OpenGL",
        tw=thumb.get("width") or 0,
        th=thumb.get("height") or 0,
        headline=data.get("headline") or "",
        n_pass=stats.get("passes") or 0,
        n_draw=stats.get("draws") or 0,
        n_blit=stats.get("blits") or 0,
        n_clear=stats.get("clears") or len(data.get("clears") or []),
        n_tex=stats.get("textures") or 0,
        n_step=len(data.get("steps") or []),
        step_list=build_step_list(data),
        fbo_table=build_fbo_table(data),
        tex_table=build_tex_table(data),
        blend_table=build_blend_table(data),
    )
    report_path = os.path.join(ROOT, "分析报告.md")
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report)

    html = HTML_TEMPLATE.replace("__HEADLINE__", data.get("headline") or "").replace(
        "__DATA__", json.dumps(data, ensure_ascii=False)
    )
    html_path = os.path.join(ROOT, "index.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html)

    print("wrote", html_path)
    print("wrote", report_path)


if __name__ == "__main__":
    main()
