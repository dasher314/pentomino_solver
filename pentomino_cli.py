#!/usr/bin/env python3
"""
Command-line interface for the pentomino solver
Useful for testing and comparing results
"""

import sys
import argparse
import time
from pathlib import Path

# Add current directory to path to find solver
sys.path.insert(0, str(Path(__file__).parent))

import ctypes
import platform


def load_library():
    """Load the compiled C library"""
    try:
        if platform.system() == "Windows":
            lib_name = "pentomino_solver.dll"
        else:
            lib_name = "libpentomino_solver.so" if platform.system() != "Darwin" else "libpentomino_solver.dylib"
        
        for path in [lib_name, str(Path(__file__).parent / lib_name)]:
            try:
                return ctypes.CDLL(path)
            except OSError:
                continue
        
        raise RuntimeError(f"Could not find {lib_name}")
    except Exception as e:
        print(f"Error: {e}")
        return None


def setup_ctypes(lib):
    """Setup ctypes structures and function signatures"""
    if not lib:
        return None
    
    # Define SolverSolution struct
    class SolverSolution(ctypes.Structure):
        pass
    
    SolverSolution._fields_ = [
        ("board", ctypes.c_ulonglong),
        ("shape_pos", ctypes.c_int * 12),
        ("shape_rot", ctypes.c_int * 12),
    ]
    
    # Define SolverContext struct
    class SolverContext(ctypes.Structure):
        pass
    
    SolverContext._fields_ = [
        ("solution_count", ctypes.c_int),
        ("solutions", ctypes.POINTER(SolverSolution)),
        ("max_solutions", ctypes.c_int),
        ("use_single_color", ctypes.c_int),
        ("stop_requested", ctypes.c_int),
    ]
    
    # Setup function signatures
    lib.solver_init.restype = ctypes.POINTER(SolverContext)
    lib.solver_init.argtypes = []
    
    lib.solver_run.restype = ctypes.c_int
    lib.solver_run.argtypes = [ctypes.POINTER(SolverContext), ctypes.c_int]
    
    lib.solver_get_solution_count.restype = ctypes.c_int
    lib.solver_get_solution_count.argtypes = [ctypes.POINTER(SolverContext)]
    
    lib.solver_get_solution.restype = ctypes.POINTER(SolverSolution)
    lib.solver_get_solution.argtypes = [ctypes.POINTER(SolverContext), ctypes.c_int]
    
    lib.solver_get_shape_letter.restype = ctypes.c_char
    lib.solver_get_shape_letter.argtypes = [ctypes.c_int]

    lib.solver_get_solution_cell_shape.restype = ctypes.c_int
    lib.solver_get_solution_cell_shape.argtypes = [ctypes.POINTER(SolverSolution), ctypes.c_int, ctypes.c_int]
    
    lib.solver_cleanup.restype = None
    lib.solver_cleanup.argtypes = [ctypes.POINTER(SolverContext)]
    
    return (SolverContext, SolverSolution)


def format_board(lib, solution):
    """Format a solution as an ASCII board"""
    width = 10
    height = 6
    
    # Create empty board
    board_chars = [['-' for _ in range(width)] for _ in range(height)]
    
    # Fill with shape letters based on exact shape occupancy
    for y in range(height):
        for x in range(width):
            shape_idx = lib.solver_get_solution_cell_shape(ctypes.byref(solution), x, y)
            if 0 <= shape_idx < 12:
                board_chars[y][x] = chr(ord('A') + shape_idx)
    
    # Format as string
    result = []
    for row in board_chars:
        result.append(' '.join(row))
    return '\n'.join(result)


def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description="Pentomino Solver Command-Line Interface"
    )
    parser.add_argument(
        '--mode',
        choices=['multi', 'single'],
        default='multi',
        help='Solving mode: multi-color (all 2339 solutions) or single-color (369 solutions)'
    )
    parser.add_argument(
        '--show-solutions',
        type=int,
        default=0,
        help='Show first N solutions (0=none, -1=all)'
    )
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Verbose output'
    )
    
    args = parser.parse_args()
    
    # Load library
    print("Loading pentomino solver library...")
    lib = load_library()
    if not lib:
        print("Error: Could not load solver library")
        return 1
    
    # Setup ctypes
    print("Initializing solver...")
    structs = setup_ctypes(lib)
    if not structs:
        print("Error: Could not setup ctypes")
        return 1
    
    SolverContext, SolverSolution = structs
    
    # Create and run solver
    use_single_color = args.mode == 'single'
    mode_name = "Single-Color" if use_single_color else "Multi-Color"
    
    print(f"\nRunning solver in {mode_name} mode...")
    print("-" * 60)
    
    context = lib.solver_init()
    if not context:
        print("Error: Could not create solver context")
        return 1
    
    start_time = time.time()
    count = lib.solver_run(context, 1 if use_single_color else 0)
    elapsed_time = time.time() - start_time
    
    # Display results
    print(f"Solutions found: {count}")
    print(f"Time elapsed: {elapsed_time:.2f} seconds")
    
    if args.verbose and count > 0:
        avg_time = (elapsed_time / count) * 1000
        print(f"Average time per solution: {avg_time:.2f} ms")
    
    # Show solutions if requested
    if args.show_solutions != 0:
        show_count = count if args.show_solutions == -1 else min(args.show_solutions, count)
        print(f"\n{mode_name} mode solutions (showing {show_count} of {count}):")
        print("=" * 60)
        
        for i in range(show_count):
            sol_ptr = lib.solver_get_solution(context, i)
            if sol_ptr:
                print(f"\nSolution #{i + 1}:")
                print(format_board(lib, sol_ptr.contents))
                if i < show_count - 1:
                    print("-" * 60)
    
    # Cleanup
    lib.solver_cleanup(context)
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
