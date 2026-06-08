# Quick Start Guide - Pentomino Solver GUI

Get the pentomino solver GUI up and running in 5 minutes!

## Step 1: Install Python Dependencies (1 minute)

```bash
pip install -r requirements.txt
```

This installs PyQt6 and its dependencies.

## Step 2: Build the C Library (2 minutes)

### Windows
Double-click `build_windows.bat` or run:
```cmd
build_windows.bat
```

### Linux/macOS
Run the build script:
```bash
chmod +x build_unix.sh
./build_unix.sh
```

Or use Make:
```bash
make clean
make
```

**Expected output:**
- Windows: Creates `pentomino_solver.dll`
- Linux: Creates `libpentomino_solver.so`
- macOS: Creates `libpentomino_solver.dylib`

## Step 3: Run the Application (30 seconds)

```bash
python pentomino_gui.py
```

Or:
```bash
python3 pentomino_gui.py
```

That's it! The GUI should now appear.

## Verifying the Build

Check that the library was created:

**Windows (Command Prompt):**
```cmd
dir pentomino_solver.dll
```

**Linux/macOS (Terminal):**
```bash
ls -la libpentomino_solver.so
```

If the file exists and has a reasonable size (>50KB), the build succeeded.

## First Run

1. **Launch the GUI**
2. **(Optional)** Check "Single Color Mode" for faster solving
3. **Click "Solve"**
4. **Wait** for the solutions to be found
5. **Browse** using Previous/Next buttons or the solution list

## Troubleshooting

### "gcc not found" (Windows)
Install MinGW:
- Download: https://www.mingw-w64.org/
- Or use Chocolatey: `choco install mingw-w64`
- Add to PATH if not automatic

### "Python module not found" (PyQt6)
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### Library not loading in GUI
- Verify the .dll/.so file exists in the project directory
- On Linux: May need `export LD_LIBRARY_PATH=.:$LD_LIBRARY_PATH`
- Check file permissions: `chmod +x libpentomino_solver.so`

### Build fails with linker errors
Try cleaning and rebuilding:
```bash
make clean
make
```

Or manually delete object files:
- Windows: `del *.o`
- Linux/macOS: `rm -f *.o`

## What's Happening Behind the Scenes

1. **C Compilation**: `solve.c` + `solver_api.c` compiled to shared library
2. **Python Loading**: `pentomino_gui.py` uses ctypes to load the library
3. **Solving**: When you click "Solve", Python calls C functions to find solutions
4. **Display**: Solutions render in the 10×6 grid with colors for each piece

## Next Steps

- Read [README_GUI.md](README_GUI.md) for detailed feature documentation
- Customize color schemes in `pentomino_gui.py`
- Explore the C API in `solver_api.h` for advanced integration

---

**Happy solving!** 🧩
