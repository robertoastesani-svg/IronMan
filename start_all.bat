@echo off
REM ============================================================
REM  Avvio IronMan Training Manager (con FitManager PT integrato)
REM  Porta 8000 — una sola finestra
REM  %~dp0 = cartella di questo .bat: funziona su qualsiasi PC
REM ============================================================

echo Avvio IronMan Training Manager...
start "IronMan" cmd /k "cd /d "%~dp0" && py -3.12 -m uvicorn main:app --reload --host 0.0.0.0 --port 8000"

timeout /t 3 /nobreak >nul

echo Apertura browser...
start "" "http://localhost:8000"

echo.
echo ============================================================
echo  App:       http://localhost:8000
echo  API docs:  http://localhost:8000/docs
echo  PT:        http://localhost:8000/pt/clienti/
echo ============================================================
echo  Chiudi la finestra "IronMan" per fermare il server.
echo ============================================================
