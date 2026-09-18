# OBS AV1 × ZLMediaKit 环境搭建教程 — 设计规格

**日期:** 2026-09-17  
**范围策略:** B — 以 AV1 端到端为目标；协议不兼容时提供可验证备用路径与根因说明  
**交付形态:** 单页可视化 HTML 教程（无构建、无后端）

## 目标

产出一份可双击打开的环境搭建教程页，覆盖：

1. ZLMediaKit 本地启动与服务器地址说明  
2. OBS NVENC AV1 推流配置步骤（含用户实拍截图）  
3. 对用户 6 个问题的排查结论  
4. 主路径（Enhanced RTMP + AV1）与保底路径（H.264 验证链路）  
5. 明确写出 **OBS 无法向 MediaServer 推 AV1 SRT**（三层限制）；H.264 SRT 地址可测

成功标准（用户自测）：按教程能完成服务器启动、OBS 配置理解、断连根因对照；H.264 保底路径可推拉通；AV1 路径按配置尝试并对照日志判断是否仍有兼容问题。

## 本机验证状态（2026-09-17）

- **路径 B 已通过：** OBS `NVIDIA NVENC H.264` + AAC → `rtmp://127.0.0.1:1935/live/test` → MediaServer → ffplay 可播  
- **路径 A 仍失败：** 同地址换 `NVIDIA NVENC AV1` 后 OBS 断连重连；根因仍为 ZLM AV1 E-RTMP 解析断言（`VpxRtmpDecoder` / OBU / `aom_av1_color_config`）  
- **含义：** 推流地址、端口、`enhanced=1`、网络、新版 OBS 均正常；问题隔离在 AV1 封装/解析

## 非目标

- 不修改 ZLMediaKit / OBS 源码  
- 不保证本次一定推通 AV1（已知 E-RTMP 解析断言风险）  
- 不另建在线播放器工程

## 信息架构

1. 封面：标题 + 方案 B 一句话目标 + **本机验证结果条** + CTA  
2. 结论速览：六问可折叠详解  
3. 环境清单：路径、端口、OBS 版本  
4. 分步搭建：启动 ZLM → 配 OBS → 推流 → 排错 → 验证  
5. 协议说明：传统 RTMP / E-RTMP / SRT  
6. 验证路径 A/B（含已通过 / 仍断连标记）  
7. **AV1 仍失败时固定四步**  
8. 验证清单：勾选自测

## 技术结论（写入正文）

| # | 问题 | 结论 |
|---|------|------|
| 1 | 安装路径 | `D:\soft\ZLMediaKit\ZLMediaKit\MediaServer.exe` |
| 2 | 服务器地址 | 本机 RTMP `rtmp://127.0.0.1:1935/<app>/<stream>`；HTTP `:80`；RTSP `:554` |
| 2b | config.ini | 与 exe 同目录时双击自动加载，无需 `-c`；`-c` 仅用于其它路径。本机 `[rtmp] enhanced=1` 已开启 |
| 3 | RTMP + NVENC AV1 | 传统 RTMP 不支持；Enhanced RTMP 支持；OBS 选 AV1 推 rtmp 即走 E-RTMP |
| 4 | SRT + NVENC AV1 | OBS→ZLM AV1 SRT 不可行。H.264 SRT：ffmpeg 用未编码 `streamid=#!::r=live/test,m=publish` 本机已通；OBS 百分号编码会「连接失败」，未编码可能被 `#` 截断致 ZLM `stream id not vaild`。OBS 稳妥仍用 RTMP |
| 5 | 编码器置灰 | 输出活跃会锁；未开播也可能因旧安装/配置异常置灰。实机：卸载后装最新 OBS 可恢复 |
| 6 | 断连重连 | H.264 通、AV1 断 → ZLM 侧 AV1 解析断言踢断（与 enhanced 未开无关） |

### 验证路径

- **路径 A（目标）:** OBS NVENC AV1 → 本机 **仍断连**（服务端断言）  
- **路径 B（保底）:** H.264 + AAC → **已通过**（含 ffplay）

### AV1 仍失败时（固定四步）

1. 收紧 OBS AV1：关键帧 `2s`、B 帧 `0`、关 Look-ahead、更快预设、码率 `4000`  
2. 对照推 NVENC HEVC（区分 AV1 专用问题 vs E-RTMP 整体问题）  
3. 升级 ZLMediaKit（新于 2026-03-09 的 Windows 构建）后重试 AV1  
4. 仍失败则生产用 H.264，AV1 记为已知服务端兼容缺陷

### SRT（与 AV1）

- **OBS → MediaServer 推 AV1 SRT：不可行**（OBS=MPEG-TS 无 AV1；ZLM SRT 只收 TS；AV1-in-TS 未成熟）  
- H.264 SRT 本机结论：`ffmpeg` + 未编码 `srt://127.0.0.1:9000?streamid=#!::r=live/test,m=publish` → ZLM `srt_push` 成功；OBS 用百分号编码会 `Failed to open the url`（连接失败）；OBS 未编码时易出现 ZLM `stream id not vaild`  
- OBS 稳妥方案：继续 RTMP H.264；SRT 用 ffmpeg 或试「自定义 FFmpeg」录制输出  
- 拉流：`ffplay -i "srt://127.0.0.1:9000?streamid=#!::r=live/test"`

## 视觉

深色控制台风；青绿强调 + 琥珀警告；标题 Syne、正文 DM Sans、等宽 JetBrains Mono；侧栏步骤导航；截图带图注；轻微滚动高亮动效。避免紫白渐变与奶油衬线风。

## 交付文件

```
docs/superpowers/specs/2026-09-17-obs-av1-zlmediakit-setup-design.md
docs/superpowers/plans/2026-09-17-obs-av1-zlmediakit-tutorial.md
tutorial/index.html
tutorial/styles.css
tutorial/app.js
tutorial/assets/01…13-*.png
```

## 截图映射

| 文件 | 用途 |
|------|------|
| 01-zlmediakit-install-dir.png | 安装目录 / MediaServer.exe |
| 02-mediaserver-startup.png | 启动日志、端口、AV1 codec |
| 03-obs-stream-settings.png | OBS 直播地址 |
| 04-obs-output-encoder-locked.png | 推流中编码器置灰 |
| 05-zlm-av1-rtmp-errors.png | 服务器断言错误 |
| 06-obs-reconnect-and-errors.png | 断连重连 |
| 07-obs-streaming-active.png | 推流进行中 |
| 08-config-ini-rtmp-enhanced.png | [rtmp] enhanced=1 |
| 09-config-ini-sample-header.png | 范例注释与 -c 说明 |
| 10-obs-encoder-grayed-idle.png | 未开播仍置灰 |
| 11-obs-stream-idle-multitrack.png | 未推流 / 多轨未开 |
| 12-obs-nvenc-h264-working.png | H.264 可用配置 |
| 13-obs-encoder-list-av1.png | 编码器列表含 NVENC AV1 |
