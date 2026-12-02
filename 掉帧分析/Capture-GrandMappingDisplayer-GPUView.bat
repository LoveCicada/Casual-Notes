@echo off

chcp 65001 >nul 2>&1

:: ---------------------------------------------------------------------------
:: GPUView log.cmd normal plus PresentMon. Does not start DebugView.
:: The review capture script is unchanged.
::
:: Usage, from the directory that contains PresentMon-2.6.0-x64.exe:
::   Capture-GrandMappingDisplayer-GPUView.bat
::       30 seconds
::   Capture-GrandMappingDisplayer-GPUView.bat 60
::       the given number of seconds
:: ---------------------------------------------------------------------------

if /i "%~1"=="__ELEVATED__" goto ElevatedEntry

fltmc >nul 2>&1
if %errorlevel% equ 0 goto AlreadyAdmin

echo 正在请求管理员权限，请在 UAC 对话框中点击「是」...
echo 若点击「否」，本窗口将退出且不会开始采集。
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%~f0' -Verb RunAs -WorkingDirectory '%CD%' -ArgumentList '__ELEVATED__','%CD%','%~1'"
exit /b

:AlreadyAdmin
set "REQ_SECS=%~1"
goto AdminOk

:ElevatedEntry
if not "%~2"=="" cd /d "%~2"
set "REQ_SECS=%~3"

:AdminOk
setlocal EnableExtensions EnableDelayedExpansion

set "GPUVIEW_DIR=C:\Program Files (x86)\Windows Kits\10\Windows Performance Toolkit\gpuview"
set "LOG_CMD=!GPUVIEW_DIR!\log.cmd"
set "MERGED_ETL=!GPUVIEW_DIR!\Merged.etl"
set "KERNEL_ETL=!GPUVIEW_DIR!\Kernel.etl"
set "NOCS_ETL=!GPUVIEW_DIR!\NoCaptureState.etl"
set "XPERF=!GPUVIEW_DIR!\..\xperf.exe"
set "NVIDIA_SMI=C:\Windows\system32\nvidia-smi.exe"

set "TIMED=30"
if not "!REQ_SECS!"=="" set "TIMED=!REQ_SECS!"
echo(!TIMED!| findstr /r "^[1-9][0-9]*$" >nul
if errorlevel 1 (
    echo [错误] 秒数必须是正整数: !TIMED!
    echo 用法: %~nx0
    echo       %~nx0 秒数
    pause
    exit /b 1
)

if not exist "!LOG_CMD!" (
    echo [错误] 未找到 GPUView log.cmd: "!LOG_CMD!"
    pause
    exit /b 1
)
if not exist "!XPERF!" (
    echo [错误] 未找到 xperf.exe: "!XPERF!"
    pause
    exit /b 1
)

set "PM_EXE=%CD%\PresentMon-2.6.0-x64.exe"
if not exist "!PM_EXE!" (
    echo [错误] 未找到 PresentMon: "!PM_EXE!"
    echo 请在 PresentMon-2.6.0-x64.exe 所在目录运行本脚本。
    pause
    exit /b 1
)

for /f "delims=" %%T in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMddHHmmss"') do set "TS=%%T"
set "OUT_CSV=%CD%\GrandMappingDisplayer_%TS%.csv"
set "OUT_ETL=%CD%\GrandMappingDisplayer_%TS%.etl"
set "OUT_ENV=%CD%\GrandMappingDisplayer_%TS%-env.txt"
set "EXIT_CODE=0"

echo.
echo === GrandMappingDisplayer GPUView + PresentMon 采集 ===
echo PresentMon : "!PM_EXE!"
echo 输出 CSV  : "!OUT_CSV!"
echo 输出 ETL  : "!OUT_ETL!"
echo 时长      : !TIMED! 秒
echo GPUView   : log.cmd normal
echo 环境信息  : "!OUT_ENV!"
echo.
echo normal 跟踪含 CPU 采样，ETL 可能超过 1GB。
echo 请先启动 GrandMappingDisplayer.exe 并进入待分析场景。
echo CSV 使用 QPC 时间列，记录从启动后 2 秒开始。本脚本不启动 DebugView。
echo.

call :WriteEnv

echo 正在清理残留 ETW 会话并启动 GPUView 跟踪...
call :CleanupGpuviewTrace
call :TryStartGpuviewNormal
if errorlevel 1 (
    echo 首次启动失败，正在再次清理并重试...
    call :CleanupGpuviewTrace
    call :TryStartGpuviewNormal
    if errorlevel 1 goto EtwStartFail
)

echo ETW 已启动，开始 PresentMon !TIMED! 秒采集...
"!PM_EXE!" --process_name GrandMappingDisplayer.exe --output_file "!OUT_CSV!" --qpc_time --delay 2 --track_gpu_video --write_display_metadata --timed !TIMED! --terminate_after_timed
set "PM_EXIT=!ERRORLEVEL!"
if not "!PM_EXIT!"=="0" (
    echo [警告] PresentMon 退出码: !PM_EXIT!，仍将停止 ETW 并尝试合并 ETL。
    set "EXIT_CODE=!PM_EXIT!"
)

echo 正在停止 ETW 并合并 Merged.etl（可能需要数秒）...
pushd "!GPUVIEW_DIR!"
call "!LOG_CMD!"
@echo off
popd

if exist "!MERGED_ETL!" (
    copy /y "!MERGED_ETL!" "!OUT_ETL!" >nul
    if exist "!OUT_ETL!" (
        echo ETL 已复制到: "!OUT_ETL!"
    ) else (
        echo [错误] 无法将 Merged.etl 复制到输出目录。
        set "EXIT_CODE=2"
    )
) else (
    echo [错误] 未找到合并后的跟踪文件: "!MERGED_ETL!"
    set "EXIT_CODE=3"
)
goto Report

:EtwStartFail
call :CleanupGpuviewTrace
echo.
echo [错误] GPUView ETW 未能正确启动。
echo   - TLOG=!TLOG! 期望 NORMAL
echo 常见原因: NT Kernel Logger 已被占用。请关闭 WPA/WPR 后重试。
set "EXIT_CODE=5"

:Report
echo.
echo === 采集结果 ===
if exist "!OUT_CSV!" (
    echo CSV: "!OUT_CSV!"
) else (
    echo CSV: 未生成
    if "!EXIT_CODE!"=="0" set "EXIT_CODE=4"
)
if exist "!OUT_ETL!" (
    echo ETL: "!OUT_ETL!"
) else (
    echo ETL: 未生成
    if "!EXIT_CODE!"=="0" set "EXIT_CODE=3"
)
if exist "!OUT_ENV!" echo ENV: "!OUT_ENV!"
echo.
pause
exit /b !EXIT_CODE!

:WriteEnv
(
    echo mode=gpuview+presentmon
    echo timestamp=!TS!
    echo seconds=!TIMED!
    echo csv=!OUT_CSV!
    echo etl=!OUT_ETL!
    echo time_column=CPUStartQPC  via PresentMon --qpc_time
    echo record_delay_seconds=2
    echo.
    echo --- GPU nvidia-smi ---
) > "!OUT_ENV!"
if exist "!NVIDIA_SMI!" (
    "!NVIDIA_SMI!" --query-gpu=name,driver_version --format=csv >> "!OUT_ENV!" 2>&1
) else (
    echo nvidia-smi 未找到>> "!OUT_ENV!"
)
exit /b 0

:CleanupGpuviewTrace
pushd "!GPUVIEW_DIR!"
if not "!TLOG!"=="" (
    call "!LOG_CMD!"
    @echo off
)
"!XPERF!" -stop SchedulingLog >nul 2>&1
"!XPERF!" -stop CaptureState >nul 2>&1
"!XPERF!" -stop NoCaptureState >nul 2>&1
"!XPERF!" -stop >nul 2>&1
popd
exit /b 0

:TryStartGpuviewNormal
pushd "!GPUVIEW_DIR!"
call "!LOG_CMD!" normal
@echo off
popd
if /i not "!TLOG!"=="NORMAL" exit /b 1
if not exist "!KERNEL_ETL!" if not exist "!NOCS_ETL!" exit /b 1
exit /b 0
