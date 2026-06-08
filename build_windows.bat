@echo off
REM Pentomino Solver - Windows Build Script
REM Compiles C code into pentomino_solver.dll

echo Building pentomino_solver.dll...

REM Check if gcc is available
where gcc >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo Error: gcc not found. Please install MinGW or similar.
    exit /b 1
)

REM Compile source files
echo Compiling source files...
gcc -O2 -Wall -Wextra -fPIC -c solver_api.c -o solver_api.o

if %ERRORLEVEL% NEQ 0 (
    echo Error: Compilation failed
    exit /b 1
)

REM Link into shared library
echo Linking library...
gcc -shared -o pentomino_solver.dll solver_api.o

if %ERRORLEVEL% NEQ 0 (
    echo Error: Linking failed
    exit /b 1
)

REM Clean up object files
del solver_api.o

echo.
echo Build successful: pentomino_solver.dll
echo.
echo Next steps:
echo   1. Install Python requirements: pip install -r requirements.txt
echo   2. Run the GUI: python pentomino_gui.py
echo.
