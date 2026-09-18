@echo off
REM One-shot: export dmi.rdc → parse OpenGL XML → generate index.html
setlocal
set ROOT=%~dp0..
set RDCMD=D:\soft\renderdoc\renderdoccmd.exe
set PY=C:\Users\clt\.local\bin\python3.14.exe

if not exist "%RDCMD%" (
  echo ERROR: renderdoccmd not found: %RDCMD%
  exit /b 1
)
if not exist "%PY%" (
  echo ERROR: python not found: %PY%
  exit /b 1
)
if not exist "%ROOT%\dmi.rdc" (
  echo ERROR: missing %ROOT%\dmi.rdc
  exit /b 1
)

if not exist "%ROOT%\data" mkdir "%ROOT%\data"
if not exist "%ROOT%\frames" mkdir "%ROOT%\frames"

echo [1/4] convert xml
"%RDCMD%" convert -f "%ROOT%\dmi.rdc" -c xml -o "%ROOT%\data\capture.xml"
if errorlevel 1 exit /b 1

echo [2/4] convert chrome.json + thumb
"%RDCMD%" convert -f "%ROOT%\dmi.rdc" -c chrome.json -o "%ROOT%\data\timeline.chrome.json"
"%RDCMD%" thumb --out "%ROOT%\frames\thumbnail.png" "%ROOT%\dmi.rdc"

echo [3/4] extract_gl_rdc.py
"%PY%" "%ROOT%\_tools\extract_gl_rdc.py"
if errorlevel 1 exit /b 1

echo [4/4] generate_blender_viewer.py
"%PY%" "%ROOT%\_tools\generate_blender_viewer.py"
if errorlevel 1 exit /b 1

echo Done: %ROOT%\index.html
endlocal
