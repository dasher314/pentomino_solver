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


SHAPE_COUNT = 12
MAX_ROTATIONS = 9
BOARD_WIDTH = 10
BOARD_HEIGHT = 6


def load_library():
    """Load the compiled C library"""
    try:
        if platform.system() == "Windows":
            lib_name = "pentomino_solver.dll"
        else:
            lib_name = "libpentomino_solver.so" if platform.system() != "Darwin" else "libpentomino_solver.dylib"

        local_lib = str((Path(__file__).parent / lib_name).resolve())
        for path in [local_lib, lib_name]:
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

    class SolverGlobals(ctypes.Structure):
        _fields_ = [
            ("board", ctypes.c_ulonglong),
            ("used_shapes", ctypes.c_int * SHAPE_COUNT),
            ("shape_pos", (ctypes.c_int * MAX_ROTATIONS) * SHAPE_COUNT),
        ]
    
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

    lib.solver_manual_reset.restype = ctypes.c_int
    lib.solver_manual_reset.argtypes = [ctypes.POINTER(SolverContext), ctypes.c_int]

    lib.solver_manual_place_shape.restype = ctypes.c_int
    lib.solver_manual_place_shape.argtypes = [ctypes.POINTER(SolverContext), ctypes.c_int, ctypes.c_int, ctypes.c_int]

    lib.solver_manual_remove_shape.restype = ctypes.c_int
    lib.solver_manual_remove_shape.argtypes = [ctypes.POINTER(SolverContext), ctypes.c_int]

    lib.solver_get_globals.restype = ctypes.c_int
    lib.solver_get_globals.argtypes = [ctypes.POINTER(SolverContext), ctypes.POINTER(SolverGlobals)]
    
    lib.solver_cleanup.restype = None
    lib.solver_cleanup.argtypes = [ctypes.POINTER(SolverContext)]
    
    return (SolverContext, SolverSolution, SolverGlobals)


def shape_to_index(shape_token):
    """Accept shape as A-L or 0-11 and return index."""
    token = shape_token.strip()
    if token.isdigit():
        idx = int(token)
        if 0 <= idx < SHAPE_COUNT:
            return idx
        raise ValueError("shape index must be 0..11")

    if len(token) == 1 and token.upper().isalpha():
        idx = ord(token.upper()) - ord('A')
        if 0 <= idx < SHAPE_COUNT:
            return idx

    raise ValueError("shape must be A-L or 0..11")


def parse_place_command(cmd):
    """Parse PLACE as shape,x,y (e.g. A,3,2)."""
    parts = [p.strip() for p in cmd.split(',')]
    if len(parts) != 3:
        raise ValueError("--place expects shape,x,y (example: A,3,2)")

    shape_idx = shape_to_index(parts[0])
    x = int(parts[1])
    y = int(parts[2])
    return shape_idx, x, y


def get_globals_snapshot(lib, context, SolverGlobals):
    snapshot = SolverGlobals()
    ok = lib.solver_get_globals(context, ctypes.byref(snapshot))
    if not ok:
        return None

    used_shapes = [int(snapshot.used_shapes[i]) for i in range(SHAPE_COUNT)]
    shape_pos = []
    for i in range(SHAPE_COUNT):
        shape_pos.append([int(snapshot.shape_pos[i][r]) for r in range(MAX_ROTATIONS)])

    return {
        "board": int(snapshot.board),
        "used_shapes": used_shapes,
        "shape_pos": shape_pos,
    }


def print_globals_snapshot(snapshot):
    board_val = snapshot["board"]
    print(f"board = 0x{board_val:016X}")

    print("usedShapes = {" + ", ".join(str(v) for v in snapshot["used_shapes"]) + "}")

    print("shapePos = {")
    for row in snapshot["shape_pos"]:
        print("  {" + ", ".join(str(v) for v in row) + "}")
    print("}")

    print("board bits (10x6):")
    for y in range(BOARD_HEIGHT):
        line = []
        for x in range(BOARD_WIDTH):
            pos = y * BOARD_WIDTH + x
            bit = (board_val >> (63 - pos)) & 1
            line.append(str(bit))
        print("".join(line))


def run_manual_actions(lib, context, SolverGlobals, use_single_color, place_cmds, remove_cmds, dump_globals):
    if not lib.solver_manual_reset(context, 1 if use_single_color else 0):
        print("Error: failed to initialize manual board state")
        return 1

    if place_cmds:
        for cmd in place_cmds:
            try:
                shape_idx, x, y = parse_place_command(cmd)
            except ValueError as e:
                print(f"Invalid --place '{cmd}': {e}")
                return 1

            before = get_globals_snapshot(lib, context, SolverGlobals)
            if before is None:
                print("Error: failed to read solver globals before placement")
                return 1

            if before["used_shapes"][shape_idx] > 0:
                shape_letter = chr(ord('A') + shape_idx)
                print(f"Rejecting placement: shape {shape_letter} is already used")
                continue

            ok = lib.solver_manual_place_shape(context, shape_idx, x, y)
            shape_letter = chr(ord('A') + shape_idx)
            if ok:
                print(f"Placed shape {shape_letter} at ({x},{y})")
            else:
                print(f"Could not place shape {shape_letter} at ({x},{y})")

    if remove_cmds:
        for cmd in remove_cmds:
            try:
                shape_idx = shape_to_index(cmd)
            except ValueError as e:
                print(f"Invalid --remove '{cmd}': {e}")
                return 1

            ok = lib.solver_manual_remove_shape(context, shape_idx)
            shape_letter = chr(ord('A') + shape_idx)
            if ok:
                print(f"Removed shape {shape_letter}")
            else:
                print(f"Shape {shape_letter} is not present")

    if dump_globals or place_cmds or remove_cmds:
        snapshot = get_globals_snapshot(lib, context, SolverGlobals)
        if snapshot is None:
            print("Error: failed to read solver globals")
            return 1
        print_globals_snapshot(snapshot)

    return 0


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
    parser.add_argument(
        '--place',
        action='append',
        default=[],
        help='Manual placement: shape,x,y (example: --place A,3,2). Can be used multiple times.'
    )
    parser.add_argument(
        '--remove',
        action='append',
        default=[],
        help='Manual removal: shape (A-L or 0-11). Can be used multiple times.'
    )
    parser.add_argument(
        '--dump-globals',
        action='store_true',
        help='Print board/usedShapes/shapePos snapshot from solver API globals'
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
    
    SolverContext, SolverSolution, SolverGlobals = structs
    
    # Create and run solver
    use_single_color = args.mode == 'single'
    mode_name = "Single-Color" if use_single_color else "Multi-Color"
    
    print(f"\nRunning solver in {mode_name} mode...")
    print("-" * 60)
    
    context = lib.solver_init()
    if not context:
        print("Error: Could not create solver context")
        return 1
    
    manual_mode = bool(args.place or args.remove or args.dump_globals)

    if manual_mode:
        result = run_manual_actions(
            lib,
            context,
            SolverGlobals,
            use_single_color,
            args.place,
            args.remove,
            args.dump_globals,
        )
        lib.solver_cleanup(context)
        return result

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
