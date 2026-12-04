@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    where py >nul 2>&1 && (py -3 -m venv .venv) || (python -m venv .venv)
)
if not exist ".venv\Scripts\python.exe" goto fail
".venv\Scripts\python.exe" -c "import flask, cv2; assert hasattr(cv2.face,'LBPHFaceRecognizer_create')" >nul 2>&1
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
)
".venv\Scripts\python.exe" app.py || goto fail
exit /b 0
:fail
echo Read the error above. Keep this window open to see startup details.
pause
exit /b 1
