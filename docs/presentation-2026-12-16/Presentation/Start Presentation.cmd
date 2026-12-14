@echo off
cd /d "%~dp0..\..\.."
title PSU Volunteer Hub - Presentation
echo Starting Presentation. Please leave this window open.
echo Open Presentation guide.pdf when all four addresses appear.
".venv\Scripts\python.exe" "docs\presentation-2026-12-16\serve.py" --presentation
pause
