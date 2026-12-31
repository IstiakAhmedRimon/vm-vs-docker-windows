@echo off
title Official benchmark run
cd /d D:\vm-vs-docker-windows
echo OFFICIAL RUN: VirtualBox VM against Docker Desktop, 5 rounds.
echo Keep Docker Desktop open. Close everything else, also from the tray next to the clock.
echo Do not use the PC until you see FINISHED or STOPPED.
:wait_apps
echo.
echo %time%
python windows\scripts\run_benchmarks.py --apps
if %errorlevel%==0 goto closed
if not %errorlevel%==4 goto failed
timeout /t 10 /nobreak
goto wait_apps
:closed
echo.
echo All blocking apps are closed. Waiting 5 minutes so Windows can settle.
timeout /t 300 /nobreak
python windows\scripts\run_benchmarks.py --run
echo.
echo Exit code %errorlevel% (0 finished, 1 stopped or error, 3 start limit reached, 4 refused because an app is open)
goto end
:failed
echo The app check itself failed. Nothing was started.
:end
echo This window stays open.
pause
