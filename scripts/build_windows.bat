@echo off
rem Builds BEE.exe and the installer on Windows 10/11.
rem Needs Python 3.11+ (python.org) and, for the installer, Inno Setup 6 (jrsoftware.org).
setlocal
cd /d "%~dp0\.."
python -m venv .venv || goto :fail
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -e ".[dev]" || goto :fail
python scripts\build.py || goto :fail
echo.
echo Built dist\bee.exe
set ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe
if not exist "%ISCC%" set ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe
if not exist "%ISCC%" (
  echo Inno Setup 6 not found - skipping the installer. Install it and run this again.
  goto :done
)
for /f "tokens=2 delims==" %%v in ('findstr /b /c:"version = " pyproject.toml') do set VER=%%~v
set VER=%VER: =%
"%ISCC%" /DVersion=%VER% "/DSource=%CD%\dist\bee.exe" packaging\windows\bee.iss || goto :fail
echo Built dist\bee-%VER%-setup.exe
:done
endlocal
exit /b 0
:fail
echo Build failed.
endlocal
exit /b 1
