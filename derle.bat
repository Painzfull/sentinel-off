@echo off
rem SENTINEL.exe'yi kaynak koddan yeniden derler. SENTINEL acikken calistirma.
cd /d "%~dp0"
tasklist /fi "imagename eq SENTINEL.exe" | find /i "SENTINEL.exe" >nul && (echo Once SENTINEL'i kapat. & pause & exit /b 1)
".venv\Scripts\python.exe" -m pytest testler -q || (pause & exit /b 1)
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir --windowed --name SENTINEL --icon "%~dp0asistan\arayuz\sentinel.ico" --add-data "%~dp0asistan\arayuz;asistan/arayuz" --collect-all ddgs --distpath _derleme\dist --workpath _derleme\build --specpath _derleme sentinel.py || (pause & exit /b 1)
rmdir /s /q _internal 2>nul
del /q SENTINEL.exe 2>nul
move _derleme\dist\SENTINEL\_internal . >nul
move _derleme\dist\SENTINEL\SENTINEL.exe . >nul
rmdir /s /q _derleme
echo SENTINEL.exe hazir.
