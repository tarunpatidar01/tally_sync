@echo off
REM ==================================================
REM Tally Auto Fetch - Package Creator
REM ==================================================
REM This script prepares the application for distribution
REM It copies all required files to the dist folder

echo.
echo Creating distribution package...
echo.

REM Copy credential files to dist folder
echo Copying credential files...
copy "service_account.json" "dist\service_account.json" /Y >nul
copy "sheet_id.txt" "dist\sheet_id.txt" /Y >nul

REM Create a shortcut on Desktop
echo.
echo Creating desktop shortcut...
powershell -Command "$WshShell = New-Object -ComObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\Tally Auto Fetch.lnk'); $Shortcut.TargetPath = '%CD%\dist\TallyAutoFetch.exe'; $Shortcut.WorkingDirectory = '%CD%\dist'; $Shortcut.IconLocation = '%CD%\dist\TallyAutoFetch.exe'; $Shortcut.Save()" 2>nul

echo.
echo ✓ Distribution package ready!
echo.
echo Files prepared:
echo  - dist\TallyAutoFetch.exe
echo  - dist\service_account.json
echo  - dist\sheet_id.txt
echo.
echo A shortcut has been created on your Desktop.
echo.
echo You can now:
echo  1. Share the entire "dist" folder with others
echo  2. They can run TallyAutoFetch.exe directly
echo.
pause
