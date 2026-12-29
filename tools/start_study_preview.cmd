@echo off
cd /d "%~dp0.."
if exist ".venv\Scripts\pythonw.exe" (
  start "" ".venv\Scripts\pythonw.exe" -B -X utf8 tools\study_preview.py --open
) else (
  start "" pythonw.exe -B -X utf8 tools\study_preview.py --open
)
