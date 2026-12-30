@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
where py.exe >nul 2>&1
if errorlevel 1 goto python
py -3 -I -B -X utf8 launch.py
goto done
:python
python -I -B -X utf8 launch.py
:done
if errorlevel 1 (
  echo.
  echo 启动失败。请安装带 Tcl/Tk 的 Python 3.10 或更高版本，并查看 README.md。
  echo https://www.python.org/downloads/windows/
  pause
)
popd
endlocal
