@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ====================================================
echo   CAP NHAT YT-DLP - SUA LOI TAI YOUTUBE (403)
echo ====================================================
echo.
if not exist ".venv\Scripts\python.exe" (
    echo [LOI] Khong tim thay .venv. Hay chay CaiDat_Windows.bat truoc.
    pause
    exit /b 1
)
echo ==^> Dang cap nhat yt-dlp len kenh NIGHTLY va bo ho tro YouTube...
".venv\Scripts\python.exe" -m pip install --upgrade --pre "yt-dlp[default]" yt-dlp-ejs
if errorlevel 1 (
    echo.
    echo [LOI] Cap nhat that bai. Kiem tra ket noi mang va gui lai loi.
    pause
    exit /b 1
)
echo.
echo ==^> Phien ban yt-dlp:
".venv\Scripts\python.exe" -m yt_dlp --version
echo.
echo ==^> Kiem tra goi EJS:
".venv\Scripts\python.exe" -c "import importlib.metadata as m; print('yt-dlp-ejs:', m.version('yt-dlp-ejs'))"
echo.
echo Cap nhat xong. Hay mo lai Chay_Media2MD_Studio.bat va thu link YouTube.
echo Neu van gap 403, co the YouTube dang yeu cau PO Token/cookies; can xu ly them theo cau hinh may cua ban.
pause
