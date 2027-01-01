@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ====================================================
echo   SUA LOI WHISPER - PYAV 19
echo ====================================================
echo.
if not exist ".venv\Scripts\python.exe" (
    echo [LOI] Khong tim thay moi truong .venv.
    echo Hay chay CaiDat_Windows.bat truoc.
    pause
    exit /b 1
)
echo ==^> Dang cai ban PyAV tuong thich voi faster-whisper...
".venv\Scripts\python.exe" -m pip install --upgrade "av>=11,<19"
if errorlevel 1 (
    echo.
    echo [LOI] Khong cai duoc PyAV. Hay gui lai noi dung loi ben tren.
    pause
    exit /b 1
)
echo.
echo ==^> Kiem tra phien ban...
".venv\Scripts\python.exe" -c "import av; print('PyAV:', av.__version__)"
echo.
echo Da sua xong. Hay dong va mo lai Chay_Media2MD_Studio.bat.
pause
