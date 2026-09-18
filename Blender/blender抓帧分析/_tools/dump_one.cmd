@echo off
REM Replay one capture inside RenderDoc UI python and dump per-draw PNGs.
REM Usage: dump_one.cmd 覆盖
setlocal
set CASE=%~1
if "%CASE%"=="" (
  echo Usage: dump_one.cmd [覆盖^|不透明覆盖^|叠加^|不透明叠加]
  exit /b 1
)
set ROOT=E:\work\WorkNote\2026\08\0821
set DUMP_OUT=%ROOT%\%CASE%
set DUMP_RDC=%ROOT%\%CASE%.rdc
echo {"DUMP_OUT":"%DUMP_OUT:\=\\%","DUMP_RDC":"%DUMP_RDC:\=\\%"} > "%ROOT%\_tools\dump_config.json"
cd /d D:\soft\renderdoc
qrenderdoc.exe --python "%ROOT%\_tools\dump_frames.py"
endlocal
