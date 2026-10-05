@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo Ilk kurulum: Python ortami hazirlaniyor...
  python -m venv .venv || (echo Python bulunamadi. python.org'dan Python 3.12 kur. & pause & exit /b 1)
  ".venv\Scripts\python.exe" -m pip install -q --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || (pause & exit /b 1)
)
if not exist "ollama\ollama.exe" (
  echo Ollama indiriliyor, 1.4 GB, yalnizca bir kez...
  powershell -NoProfile -Command "$ProgressPreference='SilentlyContinue'; Invoke-WebRequest https://github.com/ollama/ollama/releases/download/v0.35.1/ollama-windows-amd64.zip -OutFile ollama.zip; Expand-Archive ollama.zip -DestinationPath ollama -Force; Remove-Item ollama.zip"
)
start "" ".venv\Scripts\pythonw.exe" -m asistan.uygulama
