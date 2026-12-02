# Casual-Notes

日常学习与实验积累的笔记仓库，主题集中在图形、媒体与相关工具链：3D 变换、Blender、Qt Multimedia、AV1 推拉流、GPU/渲染分析等。

多数条目以可在浏览器中打开的 `index.html` 或 Markdown 文档形式存放，直接双击或拖入浏览器即可阅读。

## 目录索引

| 目录 | 说明 |
|------|------|
| [3DEdit](3DEdit/) | Qt + DX11 编辑器 UI 设计稿与 mockup |
| [3D变换](3D变换/) | 交互式 4×4 矩阵 / 3D 变换教程 |
| [AV1编码推拉流](AV1编码推拉流/) | OBS × ZLMediaKit AV1 推拉流教程与设计文档 |
| [Blender](Blender/) | Blender 建模脚本与资产、抓帧分析、入门页、AI 控 Blender 调研 |
| [Qt6](Qt6/) | Qt Multimedia 架构笔记与研究报告 |
| [渲染分析](渲染分析/) | RenderDoc 捕获与混合模式（叠加 / 覆盖等）分析 |
| [掉帧分析](掉帧分析/) | GPUView + PresentMon 采集目标进程 GPU/Present 数据，定位渲染帧率不稳与卡顿 |
| [显卡驱动](显卡驱动/) | 显卡拼屏卡顿相关分析页 |
| [毫秒-时码换算](毫秒-时码换算/) | 毫秒与时码换算小工具 |

## 使用说明

- HTML 笔记：用浏览器打开对应目录下的 `index.html`。
- Blender 相关资产中含第三方模型，请查阅各目录下的 `ATTRIBUTION.txt` 并遵守原授权。
- `AV1编码推拉流/tutorial/config.ini` 为范例配置，请自行填写密钥等敏感项后再用于本地服务。
- **掉帧分析**：需已安装 Windows SDK Performance Toolkit（GPUView / xperf）。在 `掉帧分析` 目录以管理员运行 `Capture-GrandMappingDisplayer-GPUView.bat`（默认采集 30 秒，可传入秒数）；生成 CSV/ETL 后可用 `analyze_dual_swapchain_csv.py` 按 SwapChain 做统计。
