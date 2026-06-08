#!/bin/bash

# Pentomino Solver - Unix/Linux Build Script
# Compiles C code into shared library

set -e  # Exit on error

echo "Building pentomino_solver library..."

UNAME_S=$(uname -s)

# Determine target library name and compiler flags
if [ "$UNAME_S" = "Linux" ]; then
    TARGET="libpentomino_solver.so"
    LDFLAGS="-shared -Wl,-soname,libpentomino_solver.so"
    echo "Building for Linux: $TARGET"
elif [ "$UNAME_S" = "Darwin" ]; then
    TARGET="libpentomino_solver.dylib"
    LDFLAGS="-dynamiclib -fPIC"
    echo "Building for macOS: $TARGET"
else
    echo "Unsupported system: $UNAME_S"
    exit 1
fi

# Compiler flags
CC="gcc"
CFLAGS="-O2 -Wall -Wextra -fPIC"

# Check if gcc is available
if ! command -v $CC &> /dev/null; then
    echo "Error: $CC not found. Please install GCC."
    exit 1
fi

# Compile source files
echo "Compiling source files..."
$CC $CFLAGS -c solver_api.c -o solver_api.o

# Link into shared library
echo "Linking library..."
$CC $LDFLAGS -o $TARGET solver_api.o

# Clean up object files
rm -f solver_api.o

echo ""
echo "Build successful: $TARGET"
echo ""
echo "Next steps:"
echo "  1. Install Python requirements: pip install -r requirements.txt"
echo "  2. Run the GUI: python3 pentomino_gui.py"
echo ""
