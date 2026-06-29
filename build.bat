@echo off
setlocal
echo ==========================================
echo   Brightness Controller - Build Script
echo ==========================================
echo.

:: Find Python - check common install locations
set PYTHON=
for %%P in (python py python3) do (
    where %%P >nul 2>&1 && set PYTHON=%%P && goto :found_python
)
:: Fallback: known pythoncore location
if exist "%LOCALAPPDATA%\Python\bin\python.exe" set PYTHON=%LOCALAPPDATA%\Python\bin\python.exe && goto :found_python
:: Try pythoncore subfolders
for /d %%D in ("%LOCALAPPDATA%\Python\pythoncore-*") do (
    if exist "%%D\python.exe" set PYTHON=%%D\python.exe && goto :found_python
)
echo ERROR: Python not found.
echo Install Python 3.8+ from https://python.org and try again.
pause & exit /b 1
:found_python
echo Using Python: %PYTHON%

:: Install dependencies
echo [1/3] Installing dependencies...
"%PYTHON%" -m pip install pystray pillow pyinstaller --quiet
if errorlevel 1 (
    echo ERROR: pip install failed.
    pause & exit /b 1
)
echo       Done.

:: Build
echo [2/3] Building brightness.exe ^(this takes ~30 seconds^)...
"%PYTHON%" -m PyInstaller ^
    --onefile ^
    --windowed ^
    --name brightness ^
    --clean ^
    --noconfirm ^
    brightness.py
if errorlevel 1 (
    echo ERROR: PyInstaller failed. See output above.
    pause & exit /b 1
)
echo       Done.

:: Clean up build leftovers
echo [3/3] Cleaning up build files...
if exist build   rmdir /s /q build
if exist brightness.spec del /q brightness.spec
echo       Done.

echo.
echo ==========================================
echo   SUCCESS!  dist\brightness.exe is ready.
echo   Copy it anywhere and double-click to run.
echo ==========================================
echo.
pause
