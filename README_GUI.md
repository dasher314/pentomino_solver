# Pentomino Solver GUI

A modern Python + PyQt6 graphical interface for a high-performance C pentomino solver. Visualize, explore, and step through all possible solutions for arranging 12 pentomino pieces on a 10×6 board.

## Features

- **Visual Board Display**: Interactive 10×6 grid with color-coded pentomino pieces
- **Solution Discovery**: Find all 9,356 two-color solutions or 146 single-color solutions
- **Solution Navigation**: 
  - Browse solutions through an indexed list
  - Step forward/backward through solutions with buttons
  - Click to select specific solutions
  - Live solution counter
- **Multiple Color Themes**: Choose between Default, Pastel, and Vibrant color schemes
- **Single/Two-Color Modes**: Toggle between single-color and two-color puzzle variants
- **Stop Control**: Stop the solver during execution and keep collected solutions
- **Performance**: C implementation using bit manipulation for efficient solving
- **Cross-Platform**: Runs on Windows, Linux, and macOS

## Project Structure

```
pentomino_solver/
├── solve.c                  # Original C solver (unchanged)
├── shapes.h                 # Shape definitions and board layout
├── solver_api.h             # Clean C API header for ctypes integration
├── solver_api.c             # C API implementation (wraps solve.c)
├── pentomino_gui.py         # PyQt6 GUI application
├── requirements.txt         # Python dependencies
├── Makefile                 # Build configuration (Unix/Linux/macOS)
├── build_windows.bat        # Windows build script
├── build_unix.sh            # Unix/Linux/macOS build script
└── README.md                # This file
```

## Prerequisites

### System Requirements
- **Python**: 3.8+
- **C Compiler**: GCC (or MinGW on Windows)
- **Build Tools**: Make (on Unix/Linux) or batch commands (Windows)

### Installation

#### 1. Clone or Extract the Project
```bash
cd pentomino_solver
```

#### 2. Install Python Dependencies
```bash
pip install -r requirements.txt
```

#### 3. Build the C Library

**On Windows:**
```cmd
build_windows.bat
```

**On Linux/macOS:**
```bash
chmod +x build_unix.sh
./build_unix.sh
```

Or use the Makefile (all platforms):
```bash
make clean
make
```

This produces:
- **Windows**: `pentomino_solver.dll`
- **Linux**: `libpentomino_solver.so`
- **macOS**: `libpentomino_solver.dylib`

## Usage

### Running the GUI

```bash
python pentomino_gui.py
```

Or on systems with both Python 2 and 3:
```bash
python3 pentomino_gui.py
```

### GUI Controls

| Control | Function |
|---------|----------|
| **Solve** | Start the solver to find all solutions |
| **Stop** | Stop the solving process early and keep collected solutions |
| **Clear** | Clear the board and reset the solution list |
| **Single Color Mode** | Toggle between two-color and single-color puzzle variants |
| **Previous/Next** | Navigate between solutions |
| **Solution List** | Click any solution to jump directly to it |
| **Color Theme** | Choose visual color scheme for pieces |

### Typical Workflow

1. **Choose Mode**: Check "Single Color Mode" if desired (optional)
2. **Click Solve**: Begin the solving process
3. **Wait**: The solver finds all solutions (timing depends on hardware and selected color mode)
4. **Browse Results**: Use Previous/Next buttons or click the solution list to view different solutions
5. **View Details**: Each solution displays the complete puzzle arrangement with colored pieces

## Architecture

### C API (solver_api.h / solver_api.c)

The C API provides a clean interface to the pentomino solver:

```c
/* Create and run solver */
SolverContext* ctx = solver_init();
int count = solver_run(ctx, use_single_color);

/* Access solutions */
SolverSolution* sol = solver_get_solution(ctx, index);
char letter = solver_get_shape_letter(shape_id);

/* Cleanup */
solver_cleanup(ctx);
```

Key data structures:
- **SolverBoard**: 64-bit integer representing the 60-cell board state
- **SolverSolution**: Contains board state and piece positions/rotations
- **SolverContext**: Manages solving state and solution storage

### Python GUI (pentomino_gui.py)

Built with PyQt6, the GUI provides:

- **SolverAPI**: ctypes wrapper for C library integration
- **SolverThread**: Background thread for non-blocking solver execution
- **BoardWidget**: Visual 10×6 grid display
- **BoardCell**: Individual cells with color/shape rendering
- **PentominoSolverGUI**: Main application window

The GUI uses ctypes to call C functions directly, ensuring high performance while maintaining Python's ease of use.

## Solving Algorithm

The underlying C solver uses:

1. **Backtracking**: Recursively tries shape placements and backtracks on failure
2. **Bit Manipulation**: 64-bit board representation for efficient collision detection
3. **Greedy Placement**: Places shapes at the first available empty cell
4. **Constraint Checking**: Validates board boundaries and shape overlaps

The algorithm explores the solution space efficiently, finding 9,356 solutions in two-color mode and 146 solutions in single-color mode.

## Troubleshooting

### Library not found
**Error**: "Could not find pentomino_solver.dll/so"
- **Solution**: Ensure the library was built successfully in the project directory
- Check that the correct compiler (gcc) is installed
- Try rebuilding: `make clean && make`

### Python import errors
**Error**: "No module named 'PyQt6'"
- **Solution**: Install dependencies: `pip install -r requirements.txt`

### Build fails on Windows
**Error**: "gcc not found"
- **Solution**: Install MinGW:
  - Download from https://www.mingw-w64.org/
  - Or use: `choco install mingw-w64` (with Chocolatey)
  - Ensure gcc is in your PATH

### Application won't start
**Error**: "Failed to load solver"
- **Solution**: 
  - Verify the library file exists in the project directory
  - Check file permissions (especially on Unix-like systems)
  - Run with verbose error output: check the console message

## Performance Characteristics

| Mode | Solutions | Typical Time |
|------|-----------|--------------|
| Two-Color | 9,356 | Varies by hardware |
| Single-Color | 146 | Varies by hardware |

Performance varies by system hardware. The C implementation is CPU-limited; performance depends on processor speed.

## Extensions and Customization

### Adding Manual Piece Placement
Extend `BoardCell` click handlers to enable manual piece placement mode:
```python
def on_cell_clicked(self):
    # Implement drag-and-drop or click-to-place logic
    pass
```

### Custom Color Schemes
Add new color palettes by extending `SolverAPI.SHAPE_COLORS`:
```python
SHAPE_COLORS_PASTEL = [
    QColor(255, 179, 179),  # Soft red
    # ... more colors
]
```

### Animation
Add animation between solutions using QPropertyAnimation or QTimer

### Export Features
Add solution export to:
- SVG/PNG image files
- PDF documents
- Mathematical notation

## Technical Details

### Board Representation
- **Linear Indexing**: Cells 0-59 map left-to-right, top-to-bottom on 10×6 grid
- **Bit Representation**: Each bit in a 64-bit integer represents cell occupancy
- **Position Calculation**: `pos = y * 10 + x`

### Pentomino Pieces
The 12 standard pentominoes (IPENTOMINOES):
- A-L: Each consists of 5 unit squares (called "cells")
- Rotations: Each piece can be rotated 1-8 times (some have fewer unique rotations)
- Board fit: All 12 pieces cover exactly 60 cells, perfectly filling a 10×6 board

### ctypes Integration
Python's ctypes library provides FFI (Foreign Function Interface):
- Automatic type marshaling for C data types
- No compiled Python extensions needed
- Direct performance without interpreter overhead

## License

This project wraps and extends an existing C pentomino solver. Ensure compliance with any applicable licenses.

## Support

For issues or questions:
1. Check this README's Troubleshooting section
2. Verify build output for compilation errors
3. Ensure all dependencies are correctly installed
4. Check system PATH for compiler availability

## Future Enhancements

- [ ] Fine-grained progress reporting during solve
- [ ] Drag-and-drop manual piece placement
- [ ] Solution validation and verification
- [ ] Save/load puzzle states
- [ ] Interactive solver visualization
- [ ] Undo/redo functionality
- [ ] 3D visualization mode
- [ ] Mobile app version

---

**Created**: 2026
**Language**: Python 3 + C
**Framework**: PyQt6
**Architecture**: C backend with Python GUI
