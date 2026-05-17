@echo off
title Reddit Video Studio Launcher
echo ===================================================
echo           REDDIT VIDEO STUDIO LAUNCHER
echo ===================================================
echo.
echo [1/3] Kich hoat Virtual Environment (.venv)...
if not exist .venv (
    echo LOI: Khong tim thay thu muc .venv!
    echo Vui long chay thiet lap thu muc hoac python -m venv .venv truoc.
    pause
    exit /b
)

echo [2/3] Kich hoat trinh duyet va mo ung dung...
start "" "http://127.0.0.1:8000"

echo [3/3] Dang khoi chay FastAPI Server o cong 8000...
echo.
echo ===================================================
echo  MAY CHU SE CHAY O DIA CHI: http://127.0.0.1:8000
echo  Vui long giu cua so nay mo de duy tri ung dung!
echo  Bam Ctrl+C de dung may chu bat cu luc nao.
echo ===================================================
echo.

.venv\Scripts\python -m uvicorn server:app --host 127.0.0.1 --port 8000

pause
