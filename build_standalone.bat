@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo === BoberInSpire standalone build ===

REM 1) Python sidecar -> single .exe (PyInstaller)
echo.
echo [1/3] Building Python sidecar (PyInstaller)...
python -m pip install --upgrade pip pyinstaller websockets 1>nul
if errorlevel 1 (
    echo pip install failed.
    exit /b 1
)

if exist build rmdir /s /q build
if exist dist\bober-advisor-sidecar.exe del /q dist\bober-advisor-sidecar.exe

python -m PyInstaller ^
    --noconfirm --clean --onefile --console=false ^
    --name bober-advisor-sidecar ^
    --add-data "data;data" ^
    --collect-submodules websockets ^
    --paths . ^
    python_app\main.py

if errorlevel 1 (
    echo PyInstaller build failed.
    exit /b 1
)

REM 2) Tauri overlay shell
echo.
echo [2/3] Building Tauri overlay shell...
pushd overlay-ui
call npm install
if errorlevel 1 (
    popd
    echo npm install failed.
    exit /b 1
)
REM Force Tauri CLI v2 explicitly so a stale global "tauri" v1 on PATH cannot hijack the build.
call npx --yes -p @tauri-apps/cli@^2 tauri build
if errorlevel 1 (
    popd
    echo Tauri build failed (need Rust + Cargo on PATH; install from https://rustup.rs).
    exit /b 1
)
popd

REM 3) Stage dist\BoberInSpire\
echo.
echo [3/3] Staging release directory dist\BoberInSpire\...
if exist dist\BoberInSpire rmdir /s /q dist\BoberInSpire
mkdir dist\BoberInSpire

copy /Y dist\bober-advisor-sidecar.exe dist\BoberInSpire\bober-advisor-sidecar.exe 1>nul
copy /Y overlay-ui\src-tauri\target\release\bober-inspire-overlay.exe dist\BoberInSpire\BoberInSpireOverlay.exe 1>nul
copy /Y run_overlay.bat dist\BoberInSpire\run_overlay.bat 1>nul

echo.
echo Build complete: dist\BoberInSpire\
dir /b dist\BoberInSpire
exit /b 0
