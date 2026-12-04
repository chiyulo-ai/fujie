@echo off
setlocal
rem  review.bat - open the periodic whole-folder review session. Pure ASCII, CRLF.
rem  Plain Claude Code: only user-level settings are loaded (--setting-sources user),
rem  so this folder's hooks and project settings do not apply. Fable 5.2, effort high.
rem  Auto mode and extra permissions come from the user-level settings file.
rem  review.settings.json (next to this file) adds only restrictions: it denies reading the
rem  credential folder and git push, and turns auto-compact off (hand off at 400k instead).
chcp 65001 >nul
for /f "delims==" %%V in ('set CLAUDE 2^>nul') do set "%%V="
rem  repo root = three levels up from this file (20_shared\60_review\launch\); found from this file's own location
cd /d "%~dp0..\..\.."
if not exist "10_rulebook\" goto noroot
if not exist "20_shared\" goto noroot
goto haveroot
:noroot
(
  echo [review.bat] repo root not found: %CD%
  pause
  exit /b 1
)
:haveroot
claude --model claude-fable-5-2 --effort high --setting-sources user --settings "%~dp0review.settings.json" -n folder-review --remote-control folder-review "You are the periodic whole-folder review session for this folder. Read 20_shared\60_review\README.md and follow it. You are outside the folder's own rules except the boundaries listed in that README. Reply to the user in Traditional Chinese." %*
if errorlevel 1 pause
