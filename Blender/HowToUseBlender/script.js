/* =========================================================
   Blender 快速入门 · 交互脚本
   ========================================================= */
(function () {
  "use strict";

  /* ---------- 主题切换（记忆用户选择） ---------- */
  const themeBtn = document.getElementById("themeToggle");
  function applyTheme(light) {
    document.body.classList.toggle("light", light);
    themeBtn.textContent = light ? "☀️" : "🌙";
  }
  let savedTheme = null;
  try { savedTheme = localStorage.getItem("blender-guide-theme"); } catch (e) {}
  applyTheme(savedTheme === "light");
  themeBtn.addEventListener("click", () => {
    const light = !document.body.classList.contains("light");
    applyTheme(light);
    try { localStorage.setItem("blender-guide-theme", light ? "light" : "dark"); } catch (e) {}
  });

  /* ---------- 返回顶部 ---------- */
  const toTop = document.getElementById("toTop");
  window.addEventListener("scroll", () => {
    toTop.classList.toggle("show", window.scrollY > 600);
  });
  toTop.addEventListener("click", () => window.scrollTo({ top: 0, behavior: "smooth" }));

  /* ---------- 滚动进入动画 ---------- */
  const revealEls = document.querySelectorAll(".card, .section-head, .svg-panel, .pipeline, .roadmap, .try-box, .numpad-panel, .iface-wrap, .modes-wrap, .cheat-controls");
  revealEls.forEach((el) => el.classList.add("reveal"));
  const io = new IntersectionObserver(
    (entries) => entries.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }),
    { threshold: 0.12 }
  );
  revealEls.forEach((el) => io.observe(el));

  /* ---------- 界面区域说明 ---------- */
  const regionData = {
    menu: { t: "顶部菜单栏 & 工作区标签", d: "包含 File / Edit / Render 等所有功能入口；右侧一排标签可切换预设工作区（Layout、Modeling、Sculpting、UV、Shading、Animation），Blender 会为不同任务自动优化界面布局。", tips: ["新手先用预设工作区，别急着自定义", "F4 打开文件上下文菜单", "顶部标签决定左侧工具栏内容"] },
    toolbar: { t: "工具栏 Toolbar (T)", d: "位于 3D 视口左侧，提供选择、移动、旋转、缩放、测量、注释等常用工具。按 T 可显示 / 隐藏。", tips: ["按 T 切换显示", "工具会随当前模式变化", "变换类工具建议直接用 G/R/S 快捷键"] },
    viewport: { t: "3D 视口 · 主工作区", d: "屏幕中央最大的区域，所有建模、观察、操作都在这里进行。左上角是坐标轴 gizmo，可用于快速切换视角。", tips: ["中键拖动旋转视角", "右上角 gizmo 点击轴可切视图", "按住 Z 切换着色 / 线框 / 渲染预览"] },
    sidebar: { t: "侧栏 Sidebar (N)", d: "按 N 键在视口右侧弹出，包含物体变换数值（位置 / 旋转 / 缩放）、视图设置、工具参数等，可精确输入数值。", tips: ["按 N 显示 / 隐藏", "Item 页可直接改坐标数值", "View 页可对齐摄像机到视图"] },
    outliner: { t: "大纲视图 Outliner", d: "以层级列表显示场景中所有对象（立方体、摄像机、灯光、集合等），用于管理、选择、重命名和组织场景结构。", tips: ["点击眼睛图标可隐藏对象", "F2 重命名选中项", "拖拽可整理集合层级"] },
    properties: { t: "属性面板 Properties", d: "右侧的控制中心，通过顶部一排图标切换：物体属性、修改器、材质、纹理、渲染设置、输出、物理等都在这里调整。", tips: ["扳手图标 = 修改器", "球形图标 = 材质", "相机图标 = 渲染设置"] },
    timeline: { t: "时间轴 Timeline", d: "位于底部，用于动画制作：设置关键帧、播放控制、调整帧范围。纯建模时可暂时忽略。", tips: ["I 键打关键帧", "空格播放 / 暂停动画", "可拖拽拆分为其它编辑器"] },
  };
  const ifaceInfo = document.getElementById("ifaceInfo");
  const iTitle = document.getElementById("ifaceTitle");
  const iDesc = document.getElementById("ifaceDesc");
  const iTips = document.getElementById("ifaceTips");
  const defaultTitle = iTitle.textContent, defaultDesc = iDesc.textContent;
  document.querySelectorAll("#ifaceSvg [data-region]").forEach((el) => {
    const show = () => {
      const r = regionData[el.dataset.region];
      if (!r) return;
      document.querySelectorAll("#ifaceSvg [data-region]").forEach((x) => x.classList.remove("active"));
      el.classList.add("active");
      iTitle.textContent = r.t; iDesc.textContent = r.d;
      iTips.innerHTML = r.tips.map((x) => "<li>" + x + "</li>").join("");
    };
    el.addEventListener("mouseenter", show);
    el.addEventListener("click", show);
  });
  ifaceInfo.addEventListener("mouseleave", () => {
    document.querySelectorAll("#ifaceSvg [data-region]").forEach((x) => x.classList.remove("active"));
    iTitle.textContent = defaultTitle; iDesc.textContent = defaultDesc; iTips.innerHTML = "";
  });

  /* ---------- 数字小键盘视角 ---------- */
  const npOut = document.getElementById("npOut");
  document.querySelectorAll("#numpad button").forEach((b) => {
    b.addEventListener("click", () => { npOut.textContent = "→ " + b.dataset.view; });
  });

  /* ---------- 变换卡片点击高亮 ---------- */
  document.querySelectorAll(".transform-card").forEach((c) => {
    c.addEventListener("click", () => {
      document.querySelectorAll(".transform-card").forEach((x) => x.classList.remove("active"));
      c.classList.add("active");
    });
  });

  /* ---------- 对象 / 编辑模式演示 ---------- */
  const V = { top:[200,40], right:[280,85], left:[120,85], bottom:[200,130], lb:[120,160], rb:[280,160], bb:[200,205] };
  const EDGES = [["top","right"],["right","bottom"],["bottom","left"],["left","top"],["left","lb"],["bottom","bb"],["right","rb"],["lb","bb"],["rb","bb"]];
  const FACES = { top:["top","right","bottom","left"], left:["left","bottom","bb","lb"], right:["bottom","right","rb","bb"] };
  const modeSvg = document.getElementById("modeSvg");
  const modeDesc = document.getElementById("modeDesc");
  const submodes = document.getElementById("submodes");
  let curMode = "object", curSub = "1";
  const P = (k) => V[k][0] + "," + V[k][1];

  function drawCube(base) {
    return `<polygon points="${FACES.top.map(P).join(" ")}" fill="#6f6f6f" ${base}/>
            <polygon points="${FACES.left.map(P).join(" ")}" fill="#4a4a4a" ${base}/>
            <polygon points="${FACES.right.map(P).join(" ")}" fill="#5a5a5a" ${base}/>`;
  }
  function edgesSvg(color, w) {
    return EDGES.map((e) => `<line x1="${V[e[0]][0]}" y1="${V[e[0]][1]}" x2="${V[e[1]][0]}" y2="${V[e[1]][1]}" stroke="${color}" stroke-width="${w}"/>`).join("");
  }
  function vertsSvg() {
    return Object.keys(V).map((k) => `<circle cx="${V[k][0]}" cy="${V[k][1]}" r="6" fill="#F5A623" stroke="#161616" stroke-width="2"/>`).join("");
  }
  function render() {
    let inner = "";
    if (curMode === "object") {
      inner = drawCube('stroke="#F5A623" stroke-width="2.5"') +
        `<text x="200" y="228" fill="#F5A623" font-size="13" text-anchor="middle" font-weight="bold">整个物体被选中</text>`;
      modeDesc.innerHTML = `<h4>对象模式 Object Mode</h4>
        <p>操作的对象是<b>整个物体</b>：移动、旋转、缩放、复制、添加修改器等。</p>
        <p>选中时物体显示<b>橙色轮廓</b>。这是进入 Blender 的默认模式。</p>
        <p>快捷键：<code>Tab</code> 切换到编辑模式。</p>`;
      submodes.style.opacity = ".4"; submodes.style.pointerEvents = "none";
    } else {
      const base = 'stroke="#444" stroke-width="1.5"';
      inner = drawCube(base);
      if (curSub === "3") {
        inner += Object.keys(FACES).map((f, i) => `<polygon points="${FACES[f].map(P).join(" ")}" fill="#F5A623" opacity="${i === 0 ? 0.75 : 0.28}"/>`).join("");
      }
      inner += edgesSvg(curSub === "2" ? "#F5A623" : "#666", curSub === "2" ? 3.5 : 1.5);
      if (curSub === "1") inner += vertsSvg();
      const names = { "1": "顶点 Vertex", "2": "边 Edge", "3": "面 Face" };
      inner += `<text x="200" y="228" fill="#F5A623" font-size="13" text-anchor="middle" font-weight="bold">选择模式：${names[curSub]}</text>`;
      modeDesc.innerHTML = `<h4>编辑模式 Edit Mode</h4>
        <p>深入到物体的<b>顶点 / 边 / 面</b>层级进行塑形，是建模的核心战场。</p>
        <p>当前高亮的是 <b>${names[curSub]}</b>。按数字键 <code>1</code>/<code>2</code>/<code>3</code> 可快速切换。</p>
        <p>常用：<code>E</code> 挤出 · <code>Ctrl+R</code> 环切 · <code>Ctrl+B</code> 倒角 · <code>F</code> 填充。</p>`;
      submodes.style.opacity = "1"; submodes.style.pointerEvents = "auto";
    }
    modeSvg.innerHTML = inner;
  }
  document.querySelectorAll(".mode-btn").forEach((b) => {
    b.addEventListener("click", () => {
      document.querySelectorAll(".mode-btn").forEach((x) => x.classList.remove("active"));
      b.classList.add("active"); curMode = b.dataset.mode; render();
    });
  });
  submodes.querySelectorAll(".chip").forEach((c) => {
    c.addEventListener("click", () => {
      submodes.querySelectorAll(".chip").forEach((x) => x.classList.remove("active"));
      c.classList.add("active"); curSub = c.dataset.sub; render();
    });
  });
  render();

  /* ---------- 建模操作卡片 ---------- */
  const modeling = [
    { i: "⬆️", n: "挤出 Extrude", k: "E", d: "从面/边拉出新几何，建模最核心操作。" },
    { i: "⬜", n: "内插面 Inset", k: "I", d: "在面内缩出一个新面。" },
    { i: "➰", n: "环切 Loop Cut", k: "Ctrl+R", d: "添加一圈循环边，增加细节。" },
    { i: "🔲", n: "倒角 Bevel", k: "Ctrl+B", d: "把锐利边缘磨圆滑。" },
    { i: "🔗", n: "合并 Merge", k: "M", d: "把多个顶点合并为一个。" },
    { i: "🔪", n: "切刀 Knife", k: "K", d: "自由切割网格表面。" },
    { i: "🧱", n: "填充 Fill", k: "F", d: "用选中元素生成面。" },
    { i: "🌉", n: "桥接 Bridge", k: "Ctrl+E", d: "连接两组边/面成通道。" },
    { i: "✂️", n: "分离 Separate", k: "P", d: "把选中部分拆成独立物体。" },
    { i: "↔️", n: "断开 Rip", k: "V", d: "撕开顶点，制造缝隙。" },
  ];
  document.getElementById("modelingGrid").innerHTML = modeling.map((m) =>
    `<div class="card"><div class="m-icon">${m.i}</div><h3>${m.n}</h3><p>${m.d}</p><span class="m-key">${m.k}</span></div>`
  ).join("");

  /* ---------- 快捷键速查表 ---------- */
  const catName = { nav: "视图导航", obj: "对象操作", edit: "编辑建模", sys: "系统通用" };
  const cheats = [
    { c:"nav", k:["中键拖动"], t:"旋转视图", d:"环绕物体观察" },
    { c:"nav", k:["Shift","中键"], t:"平移视图", d:"移动画面" },
    { c:"nav", k:["滚轮"], t:"缩放视图", d:"拉近推远" },
    { c:"nav", k:["Num","1"], t:"前视图", d:"正交视角" },
    { c:"nav", k:["Num","3"], t:"右视图", d:"侧视角" },
    { c:"nav", k:["Num","7"], t:"顶视图", d:"俯视视角" },
    { c:"nav", k:["Num","0"], t:"摄像机视角", d:"通过相机预览" },
    { c:"nav", k:["Num","5"], t:"透视/正交", d:"切换投影方式" },
    { c:"nav", k:["Num","."], t:"聚焦选中物体", d:"视图对准目标" },
    { c:"nav", k:["~"], t:"视图导航饼菜单", d:"快速切换各视角" },
    { c:"obj", k:["Shift","A"], t:"新建物体", d:"添加网格/曲线/灯光等" },
    { c:"obj", k:["G"], t:"移动 Grab", d:"+X/Y/Z 锁定轴向" },
    { c:"obj", k:["R"], t:"旋转 Rotate", d:"绕轴旋转物体" },
    { c:"obj", k:["S"], t:"缩放 Scale", d:"放大缩小" },
    { c:"obj", k:["X"], t:"删除", d:"或按 Delete" },
    { c:"obj", k:["Shift","D"], t:"复制物体", d:"独立副本" },
    { c:"obj", k:["Alt","D"], t:"关联复制", d:"共享数据/材质" },
    { c:"obj", k:["Ctrl","J"], t:"合并物体", d:"多个物体合成一个" },
    { c:"obj", k:["Alt","G"], t:"复位位置", d:"R/S 复位旋转缩放" },
    { c:"obj", k:["Ctrl","A"], t:"应用变换", d:"把当前变换归零固化" },
    { c:"obj", k:["H"], t:"隐藏选中", d:"Alt+H 显示全部" },
    { c:"edit", k:["Tab"], t:"对象/编辑模式", d:"核心模式切换" },
    { c:"edit", k:["1"], t:"顶点选择", d:"编辑模式下" },
    { c:"edit", k:["2"], t:"边选择", d:"编辑模式下" },
    { c:"edit", k:["3"], t:"面选择", d:"编辑模式下" },
    { c:"edit", k:["A"], t:"全选", d:"Alt+A 取消选择" },
    { c:"edit", k:["Ctrl","I"], t:"反选", d:"反转当前选择" },
    { c:"edit", k:["E"], t:"挤出", d:"拉出新几何" },
    { c:"edit", k:["I"], t:"内插面", d:"面内缩新面" },
    { c:"edit", k:["Ctrl","R"], t:"环切", d:"添加循环边" },
    { c:"edit", k:["Ctrl","B"], t:"倒角", d:"边缘圆滑" },
    { c:"edit", k:["F"], t:"填充/建面", d:"生成面" },
    { c:"edit", k:["M"], t:"合并顶点", d:"多点合一点" },
    { c:"edit", k:["K"], t:"切刀", d:"自由切割" },
    { c:"edit", k:["P"], t:"分离", d:"拆成独立物体" },
    { c:"sys", k:["Ctrl","S"], t:"保存", d:"随手保存好习惯" },
    { c:"sys", k:["Ctrl","Z"], t:"撤销", d:"Ctrl+Shift+Z 重做" },
    { c:"sys", k:["F3"], t:"搜索命令", d:"快速查找任意功能" },
    { c:"sys", k:["F12"], t:"渲染当前帧", d:"输出画面" },
    { c:"sys", k:["T"], t:"工具栏开关", d:"显示/隐藏左侧" },
    { c:"sys", k:["N"], t:"侧栏开关", d:"显示/隐藏右侧" },
    { c:"sys", k:["Ctrl","Space"], t:"最大化区域", d:"当前窗口全屏" },
    { c:"sys", k:["Q"], t:"快速收藏", d:"自定义常用命令" },
    { c:"sys", k:["F2"], t:"重命名", d:"改活动项名称" },
    { c:"sys", k:["Z"], t:"着色饼菜单", d:"线框/实体/材质/渲染" },
  ];
  const cheatTable = document.getElementById("cheatTable");
  const cheatCount = document.getElementById("cheatCount");
  const searchBox = document.getElementById("cheatSearch");
  let curCat = "all";

  function rowHtml(x) {
    return `<div class="cheat-row">
      <div class="cheat-keys">${x.k.map((k) => "<kbd>" + k + "</kbd>").join("")}</div>
      <div class="cheat-desc"><b>${x.t}</b><span>${x.d}</span></div>
      <span class="cheat-cat">${catName[x.c]}</span>
    </div>`;
  }
  function renderCheat() {
    const q = searchBox.value.trim().toLowerCase();
    const list = cheats.filter((x) => {
      const okCat = curCat === "all" || x.c === curCat;
      const okQ = !q || (x.t + x.d + x.k.join(" ") + catName[x.c]).toLowerCase().includes(q);
      return okCat && okQ;
    });
    cheatTable.innerHTML = list.length ? list.map(rowHtml).join("")
      : `<p style="color:var(--text-mute);padding:20px">没有匹配的快捷键，换个关键词试试～</p>`;
    cheatCount.textContent = `共显示 ${list.length} / ${cheats.length} 条快捷键`;
  }
  searchBox.addEventListener("input", renderCheat);
  document.querySelectorAll("#cheatFilters .chip").forEach((c) => {
    c.addEventListener("click", () => {
      document.querySelectorAll("#cheatFilters .chip").forEach((x) => x.classList.remove("active"));
      c.classList.add("active"); curCat = c.dataset.cat; renderCheat();
    });
  });
  renderCheat();
})();
