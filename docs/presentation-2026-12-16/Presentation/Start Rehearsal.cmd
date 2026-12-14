@echo off
cd /d "%~dp0..\..\.."
title PSU Volunteer Hub - Rehearsal
echo Starting Rehearsal. Please leave this window open.
echo Open Rehearsal guide.pdf when all four addresses appear.
".venv\Scripts\python.exe" "docs\presentation-2026-12-16\serve.py" 
pause
