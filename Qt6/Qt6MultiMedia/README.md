# Qt 6.11.2 Multimedia 图文能力页

开源最新版 **Qt 6.11.2** 的 Multimedia 能力地图：单页长滚动 HTML，主体是「能做什么」，底部用 6.5–6.11 时间轴作辅助。

## 打开方式

用浏览器直接打开本目录的 [`index.html`](index.html)（无需服务器、无需构建）。

## 页面结构

1. Hero：6.11.2 基线说明  
2. 九张能力卡片（对齐官方 Multimedia Overview recipes）  
3. `QMediaCaptureSession` 架构图  
4. 六个图文用例：播放器、相机、屏幕/窗口采集、裸音频、空间音频、自定义管线  
5. 后端 / 权限  
6. 升级时间轴  
7. 来源与图片署名  

## 素材出处

官方文档截图（GFDL 1.3，版权 The Qt Company），来自 <https://doc.qt.io/qt-6.11/images/>：

| 文件 | 对应示例 |
| --- | --- |
| `images/official/camera-example.png` | Camera Example |
| `images/official/qml-camera.png` | QML declarative-camera |
| `images/official/audiooutput-example.png` | Audio Output（含 Callback Mode） |
| `images/official/audiosource-example.png` | Audio Source |
| `images/official/audiopanning-example.png` | Spatial Audio / audiopanning |

官方 QML Media Player 图标，来自 [qtmultimedia.git 6.11 mediaplayer/images](https://code.qt.io/cgit/qt/qtmultimedia.git/tree/examples/multimedia/video/mediaplayer/images?h=6.11)：

`play_symbol.svg`、`pause_symbol.svg`、`stop_symbol.svg`、`forward10.svg`、`backward10.svg`、`volume.svg`、`open_new.svg`、`ff.svg` 等。

原创示意图（本页绘制，非 Qt 官方界面）：

- `images/capture-session.svg`
- `images/player-mock.svg`
- `images/screencapture.svg`
- `images/custom-pipeline.svg`
- `images/backend-layers.svg`

`images/official/mediaplayer.png` 是文档站上一张极简 Designer 窗体，不能代表 6.11 播放器，页面未使用。Screen Capture 官方示例页没有截图，使用原创示意图并外链文档。

## 文档来源

- <https://doc.qt.io/qt-6/qtmultimedia-index.html>
- <https://doc.qt.io/qt-6/multimediaoverview.html>
- <https://doc.qt.io/qt-6/multimedia-examples.html>
- What’s New：6.5–6.11 各版 Multimedia 小节
