#!/usr/bin/env python3
"""
Pentomino Solver GUI
A PyQt6 graphical interface for the C pentomino solver
"""

import sys
import os
import ctypes
import platform
from pathlib import Path
from typing import List, Optional, Tuple
from dataclasses import dataclass

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QGridLayout, QPushButton, QLabel, QListWidget, QListWidgetItem,
    QSpinBox, QComboBox, QMessageBox, QSplitter, QFrame, QSpinBox,
    QCheckBox, QGroupBox, QScrollArea, QSizePolicy, QTabWidget,
    QTableWidget, QTableWidgetItem, QTextEdit
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize, QTimer, QMimeData
from PyQt6.QtGui import QColor, QPalette, QFont, QDrag


# ============================================================================
# C API Integration via ctypes
# ============================================================================

@dataclass
class SolverSolution:
    """Python representation of a solution"""
    board: int
    shape_pos: List[int]
    shape_rot: List[int]


class SolverAPI:
    """Interface to the C pentomino solver via ctypes"""
    
    BOARD_SIZE = 60
    SHAPE_COUNT = 12
    MAX_ROTATIONS = 9
    BOARD_WIDTH = 10
    BOARD_HEIGHT = 6
    
    # Shape colors: 12 distinct colors for 12 pentominoes
    SHAPE_COLORS = [
        QColor(220, 20, 60),      # A - Crimson
        QColor(30, 144, 255),     # B - Dodger Blue
        QColor(50, 205, 50),      # C - Lime Green
        QColor(255, 165, 0),      # D - Orange
        QColor(218, 112, 214),    # E - Orchid
        QColor(64, 224, 208),     # F - Turquoise
        QColor(255, 69, 0),       # G - Red-Orange
        QColor(34, 139, 34),      # H - Forest Green
        QColor(135, 206, 250),    # I - Light Sky Blue
        QColor(255, 215, 0),      # J - Gold
        QColor(199, 21, 133),     # K - Medium Violet Red
        QColor(72, 209, 204),     # L - Medium Turquoise
    ]

    THEMES = {
        "Default": SHAPE_COLORS,
        "Pastel": [
            QColor(244, 179, 194), QColor(173, 216, 230), QColor(186, 225, 174), QColor(255, 214, 165),
            QColor(221, 190, 239), QColor(179, 229, 229), QColor(255, 183, 178), QColor(165, 214, 167),
            QColor(197, 202, 233), QColor(255, 236, 179), QColor(248, 187, 208), QColor(178, 235, 242),
        ],
        "Vibrant": [
            QColor(230, 25, 75), QColor(0, 130, 200), QColor(60, 180, 75), QColor(245, 130, 48),
            QColor(145, 30, 180), QColor(70, 240, 240), QColor(240, 50, 230), QColor(0, 200, 120),
            QColor(67, 99, 216), QColor(255, 225, 25), QColor(240, 0, 120), QColor(66, 212, 244),
        ],
    }

    # Canonical 5x5 previews (first listed orientation from shapes.h)
    SHAPE_PREVIEWS = [
        ["XXXXX", "-----", "-----", "-----", "-----"],  # A
        ["XXX--", "X-X--", "-----", "-----", "-----"],  # B
        ["-X---", "XXX--", "-X---", "-----", "-----"],  # C
        ["X----", "XX---", "XX---", "-----", "-----"],  # D
        ["XXX--", "--X--", "--X--", "-----", "-----"],  # E
        ["-XX--", "XX---", "-X---", "-----", "-----"],  # F
        ["X----", "XXXX-", "-----", "-----", "-----"],  # G
        ["X----", "XXX--", "--X--", "-----", "-----"],  # H
        ["X----", "X----", "XX---", "-X---", "-----"],  # I
        ["-XX--", "XX---", "X----", "-----", "-----"],  # J
        ["-X---", "XX---", "-X---", "-X---", "-----"],  # K
        ["-X---", "-X---", "XXX--", "-----", "-----"],  # L
    ]
    
    def __init__(self):
        """Load the C library"""
        self.lib = self._load_library()
        if self.lib is None:
            raise RuntimeError("Failed to load pentomino_solver library")

        self.active_context = None
        
        self._setup_ctypes()
    
    def _load_library(self):
        """Load the compiled C library"""
        try:
            if platform.system() == "Windows":
                lib_name = "pentomino_solver.dll"
            elif platform.system() == "Darwin":
                lib_name = "libpentomino_solver.dylib"
            else:
                lib_name = "libpentomino_solver.so"
            
            # Prefer absolute path in this workspace first to avoid loading stale DLLs from PATH.
            local_lib = str((Path(__file__).parent / lib_name).resolve())
            for path in [local_lib, lib_name]:
                try:
                    return ctypes.CDLL(path)
                except OSError:
                    continue
            
            raise RuntimeError(f"Could not find {lib_name}")
        except Exception as e:
            print(f"Error loading library: {e}")
            return None
    
    def _setup_ctypes(self):
        """Configure ctypes function signatures"""
        # Define structs
        class SolverSolutionCTypes(ctypes.Structure):
            pass
        
        SolverSolutionCTypes._fields_ = [
            ("board", ctypes.c_ulonglong),
            ("shape_pos", ctypes.c_int * self.SHAPE_COUNT),
            ("shape_rot", ctypes.c_int * self.SHAPE_COUNT),
        ]
        
        self.SolverSolution = SolverSolutionCTypes
        
        class SolverContextCTypes(ctypes.Structure):
            pass

        class SolverGlobalsCTypes(ctypes.Structure):
            _fields_ = [
                ("board", ctypes.c_ulonglong),
                ("used_shapes", ctypes.c_int * self.SHAPE_COUNT),
                ("shape_pos", (ctypes.c_int * self.MAX_ROTATIONS) * self.SHAPE_COUNT),
            ]
        
        SolverContextCTypes._fields_ = [
            ("solution_count", ctypes.c_int),
            ("solutions", ctypes.POINTER(SolverSolutionCTypes)),
            ("max_solutions", ctypes.c_int),
            ("use_single_color", ctypes.c_int),
            ("stop_requested", ctypes.c_int),
        ]
        
        self.SolverContext = SolverContextCTypes
        self.SolverGlobals = SolverGlobalsCTypes
        
        # Define function signatures
        self.lib.solver_init.restype = ctypes.POINTER(self.SolverContext)
        self.lib.solver_init.argtypes = []
        
        self.lib.solver_run.restype = ctypes.c_int
        self.lib.solver_run.argtypes = [ctypes.POINTER(self.SolverContext), ctypes.c_int]

        self.lib.solver_get_solution_count.restype = ctypes.c_int
        self.lib.solver_get_solution_count.argtypes = [ctypes.POINTER(self.SolverContext)]
        
        self.lib.solver_get_solution.restype = ctypes.POINTER(self.SolverSolution)
        self.lib.solver_get_solution.argtypes = [ctypes.POINTER(self.SolverContext), ctypes.c_int]
        
        self.lib.solver_get_shape_letter.restype = ctypes.c_char
        self.lib.solver_get_shape_letter.argtypes = [ctypes.c_int]

        self.lib.solver_get_solution_cell_shape.restype = ctypes.c_int
        self.lib.solver_get_solution_cell_shape.argtypes = [ctypes.POINTER(self.SolverSolution), ctypes.c_int, ctypes.c_int]

        self.lib.solver_request_stop.restype = None
        self.lib.solver_request_stop.argtypes = [ctypes.POINTER(self.SolverContext)]

        self.lib.solver_was_stopped.restype = ctypes.c_int
        self.lib.solver_was_stopped.argtypes = [ctypes.POINTER(self.SolverContext)]

        self.lib.solver_reset_board_state.restype = ctypes.c_int
        self.lib.solver_reset_board_state.argtypes = [ctypes.POINTER(self.SolverContext), ctypes.c_int]

        self.lib.solver_place_shape.restype = ctypes.c_int
        self.lib.solver_place_shape.argtypes = [ctypes.POINTER(self.SolverContext), ctypes.c_int, ctypes.c_int, ctypes.c_int]

        self.lib.solver_place_shape_rot.restype = ctypes.c_int
        self.lib.solver_place_shape_rot.argtypes = [ctypes.POINTER(self.SolverContext), ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int]

        self.lib.solver_remove_shape.restype = ctypes.c_int
        self.lib.solver_remove_shape.argtypes = [ctypes.POINTER(self.SolverContext), ctypes.c_int]

        self.lib.solver_get_board_state.restype = ctypes.c_ulonglong
        self.lib.solver_get_board_state.argtypes = [ctypes.POINTER(self.SolverContext)]

        self.lib.solver_get_used_shape_state.restype = ctypes.c_int
        self.lib.solver_get_used_shape_state.argtypes = [ctypes.POINTER(self.SolverContext), ctypes.c_int]

        self.lib.solver_get_shape_pos_state.restype = ctypes.c_int
        self.lib.solver_get_shape_pos_state.argtypes = [ctypes.POINTER(self.SolverContext), ctypes.c_int, ctypes.c_int]

        self.lib.solver_get_shape_rotation_count.restype = ctypes.c_int
        self.lib.solver_get_shape_rotation_count.argtypes = [ctypes.c_int]

        self.lib.solver_get_shape_rotation_bits.restype = ctypes.c_uint
        self.lib.solver_get_shape_rotation_bits.argtypes = [ctypes.c_int, ctypes.c_int]

        # Neutral aliases used by the Python layer.
        self._fn_reset_board = self.lib.solver_reset_board_state
        self._fn_place_shape = self.lib.solver_place_shape
        self._fn_place_shape_rot = self.lib.solver_place_shape_rot
        self._fn_remove_shape = self.lib.solver_remove_shape
        self._fn_get_board = self.lib.solver_get_board_state
        self._fn_get_used_shape = self.lib.solver_get_used_shape_state
        self._fn_get_shape_pos = self.lib.solver_get_shape_pos_state

        self.lib.solver_get_globals.restype = ctypes.c_int
        self.lib.solver_get_globals.argtypes = [ctypes.POINTER(self.SolverContext), ctypes.POINTER(self.SolverGlobals)]
        
        self.lib.solver_cleanup.restype = None
        self.lib.solver_cleanup.argtypes = [ctypes.POINTER(self.SolverContext)]
    
    def create_context(self):
        """Create a new solver context"""
        return self.lib.solver_init()
    
    def solve(self, context, use_single_color=False):
        """Run the solver"""
        return self.lib.solver_run(context, 1 if use_single_color else 0)
    
    def get_solution_count(self, context):
        """Get number of solutions"""
        return self.lib.solver_get_solution_count(context)
    
    def get_solution(self, context, index):
        """Get a specific solution"""
        sol_ptr = self.lib.solver_get_solution(context, index)
        if not sol_ptr:
            return None
        return sol_ptr.contents
    
    def get_shape_letter(self, index):
        """Get the letter for a shape"""
        return self.lib.solver_get_shape_letter(index).decode('utf-8')
    
    def cleanup(self, context):
        """Clean up solver context"""
        if context:
            self.lib.solver_cleanup(context)

    def request_stop(self, context):
        """Request stop for currently running solve"""
        if context:
            self.lib.solver_request_stop(context)

    def was_stopped(self, context) -> bool:
        """Check whether current context was stopped by user"""
        if not context:
            return False
        return bool(self.lib.solver_was_stopped(context))

    def _ensure_active_context(self):
        if not self.active_context:
            self.active_context = self.create_context()
        return self.active_context

    def reset_board_state(self, use_single_color: bool):
        ctx = self._ensure_active_context()
        if not ctx:
            return False
        return bool(self._fn_reset_board(ctx, 1 if use_single_color else 0))

    def place_shape(self, shape_index: int, board_x: int, board_y: int, rot_index: int = 1) -> bool:
        ctx = self._ensure_active_context()
        if not ctx:
            return False
        return bool(self._fn_place_shape_rot(ctx, shape_index, rot_index, board_x, board_y))

    def remove_shape(self, shape_index: int) -> bool:
        ctx = self._ensure_active_context()
        if not ctx:
            return False
        return bool(self._fn_remove_shape(ctx, shape_index))

    def get_board(self) -> int:
        ctx = self._ensure_active_context()
        if not ctx:
            return 0
        return int(self._fn_get_board(ctx))

    def get_used_shapes(self) -> List[int]:
        ctx = self._ensure_active_context()
        if not ctx:
            return [-1] * self.SHAPE_COUNT
        return [int(self._fn_get_used_shape(ctx, i)) for i in range(self.SHAPE_COUNT)]

    def get_shape_pos_matrix(self) -> List[List[int]]:
        ctx = self._ensure_active_context()
        if not ctx:
            return [[-2 for _ in range(self.MAX_ROTATIONS)] for _ in range(self.SHAPE_COUNT)]
        matrix = []
        for shape_idx in range(self.SHAPE_COUNT):
            row = []
            for rot_idx in range(self.MAX_ROTATIONS):
                row.append(int(self._fn_get_shape_pos(ctx, shape_idx, rot_idx)))
            matrix.append(row)
        return matrix

    def get_shape_rotation_count(self, shape_index: int) -> int:
        count = int(self.lib.solver_get_shape_rotation_count(shape_index))
        return max(1, count)

    def get_shape_rotation_cells(self, shape_index: int, rot_index: int) -> List[Tuple[int, int]]:
        bits = int(self.lib.solver_get_shape_rotation_bits(shape_index, rot_index))
        if bits == 0:
            return []

        mask = 0x80000000
        cells = []
        for k in range(25):
            if bits & mask:
                x = k % 5
                y = k // 5
                cells.append((x, y))
            mask >>= 1
        return cells

    def get_globals_snapshot(self, context=None):
        """Get board/usedShapes/shapePos snapshot from solver API."""
        ctx = context if context is not None else self._ensure_active_context()
        if not ctx:
            return None

        snapshot = self.SolverGlobals()
        ok = self.lib.solver_get_globals(ctx, ctypes.byref(snapshot))
        if not ok:
            return None

        used_shapes = [int(snapshot.used_shapes[i]) for i in range(self.SHAPE_COUNT)]
        shape_pos = []
        for shape_idx in range(self.SHAPE_COUNT):
            row = [int(snapshot.shape_pos[shape_idx][rot_idx]) for rot_idx in range(self.MAX_ROTATIONS)]
            shape_pos.append(row)

        return {
            "board": int(snapshot.board),
            "used_shapes": used_shapes,
            "shape_pos": shape_pos,
        }

    def cleanup_active_context(self):
        if self.active_context:
            self.cleanup(self.active_context)
            self.active_context = None
    
    @staticmethod
    def get_board_cell(board: int, x: int, y: int) -> bool:
        """Check if a cell is occupied"""
        if x < 0 or x >= SolverAPI.BOARD_WIDTH or y < 0 or y >= SolverAPI.BOARD_HEIGHT:
            return False
        pos = y * SolverAPI.BOARD_WIDTH + x
        mask = 1 << (SolverAPI.BOARD_SIZE - 1 - pos)
        return bool(board & mask)
    
    def get_solution_cell_shape(self, solution, x: int, y: int) -> int:
        """Get shape index for a specific board cell in one solution"""
        return self.lib.solver_get_solution_cell_shape(ctypes.byref(solution), x, y)


# ============================================================================
# Solver Thread
# ============================================================================

class SolverThread(QThread):
    """Background thread for solving"""
    
    finished = pyqtSignal(int)        # solution count
    error = pyqtSignal(str)
    
    def __init__(self, use_single_color=False, initial_context=None):
        super().__init__()
        self.use_single_color = use_single_color
        self.initial_context = initial_context
        self.api = None
        self.context = None
        self._stop_requested = False
    
    def set_api(self, api: SolverAPI):
        """Set the solver API"""
        self.api = api
    
    def request_stop(self):
        """Request stop"""
        self._stop_requested = True
        if self.api and self.context:
            self.api.request_stop(self.context)
    
    def run(self):
        """Run the solver in background"""
        try:
            if not self.api:
                self.error.emit("Solver API not initialized")
                return

            if self.initial_context is not None:
                self.context = self.initial_context
            else:
                self.context = self.api.create_context()
                if not self.context:
                    self.error.emit("Failed to create solver context")
                    return

            if self._stop_requested:
                self.api.request_stop(self.context)
            
            solution_count = self.api.solve(self.context, self.use_single_color)
            self.finished.emit(solution_count)
            
        except Exception as e:
            self.error.emit(str(e))


# ============================================================================
# Board Widget
# ============================================================================

class BoardCell(QLabel):
    """A single cell in the pentomino board"""

    shape_dropped = pyqtSignal(int, int, int, int)
    
    def __init__(self, x: int, y: int):
        super().__init__()
        self.x = x
        self.y = y
        self.shape_index = -1  # -1 means empty
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setContentsMargins(0, 0, 0, 0)
        self.setAcceptDrops(True)
        self.set_empty()

    def set_cell_size(self, size: int):
        """Resize this board cell to a square of the given size"""
        size = max(8, size)
        self.setFixedSize(size, size)
    
    def set_empty(self):
        """Set cell to empty"""
        self.shape_index = -1
        self.setStyleSheet("background-color: white; border: 1px dotted #d7d7d7; border-radius: 0; margin: 0; padding: 0;")
        self.setText("")
    
    def set_shape(self, shape_index: int, dimmed: bool = False):
        """Set the shape in this cell"""
        self.shape_index = shape_index
        if shape_index >= 0 and shape_index < len(SolverAPI.SHAPE_COLORS):
            color = SolverAPI.SHAPE_COLORS[shape_index]
            text_color = "#111"
            if dimmed:
                dim_color = QColor(color)
                hue = dim_color.hsvHue()
                if hue < 0:
                    hue = 0
                dim_color.setHsv(hue, max(0, dim_color.hsvSaturation() // 10), 240)
                color = dim_color
                text_color = "#666"
            self.setStyleSheet(f"background-color: {color.name()}; color: {text_color}; border: 0; border-radius: 0; margin: 0; padding: 0; font-weight: bold;")
            self.setText(chr(ord('A') + shape_index))
        else:
            self.set_empty()

    def dragEnterEvent(self, event):
        text = event.mimeData().text()
        if text.startswith("shape:"):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        text = event.mimeData().text()
        if text.startswith("shape:"):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        text = event.mimeData().text()
        if not text.startswith("shape:"):
            event.ignore()
            return

        try:
            parts = text.split(":")
            shape_index = int(parts[1])
            rot_index = int(parts[2]) if len(parts) >= 3 else 1
        except (ValueError, IndexError):
            event.ignore()
            return

        self.shape_dropped.emit(self.x, self.y, shape_index, rot_index)
        event.acceptProposedAction()


class BoardWidget(QFrame):
    """10x6 pentomino board display"""

    placement_feedback = pyqtSignal(str)
    placement_attempted = pyqtSignal()
    
    def __init__(self):
        super().__init__()
        self.cells: List[List[BoardCell]] = []
        self.current_api = None
        self.current_solution = None
        self.current_highlight_shape_index = -1
        self.placed_overlay = [[-1 for _ in range(SolverAPI.BOARD_WIDTH)] for _ in range(SolverAPI.BOARD_HEIGHT)]
        self.board_int = 0
        self.init_ui()
    
    def init_ui(self):
        """Initialize the board UI"""
        layout = QGridLayout()
        layout.setSpacing(0)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.grid_layout = layout
        
        for y in range(6):
            row = []
            for x in range(10):
                cell = BoardCell(x, y)
                cell.shape_dropped.connect(self._on_shape_dropped)
                layout.addWidget(cell, y, x)
                row.append(cell)
            self.cells.append(row)
        
        self.setLayout(layout)
        self.setStyleSheet("border: 2px solid #333; background: white;")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        if self.grid_layout is not None:
            for x in range(SolverAPI.BOARD_WIDTH):
                self.grid_layout.setColumnStretch(x, 1)
            for y in range(SolverAPI.BOARD_HEIGHT):
                self.grid_layout.setRowStretch(y, 1)

        self._update_cell_sizes()

    def _update_cell_sizes(self):
        """Keep the grid locked to a square-cell aspect ratio while resizing."""
        if not self.cells:
            return

        available_width = max(1, self.contentsRect().width())
        available_height = max(1, self.contentsRect().height())
        cell_size = min(available_width // SolverAPI.BOARD_WIDTH, available_height // SolverAPI.BOARD_HEIGHT)

        for row in self.cells:
            for cell in row:
                cell.set_cell_size(cell_size)
    
    def clear(self):
        """Clear all cells"""
        for row in self.cells:
            for cell in row:
                cell.set_empty()

    def clear_overlay(self):
        """Remove all dropped shapes from the board overlay."""
        self.placed_overlay = [[-1 for _ in range(SolverAPI.BOARD_WIDTH)] for _ in range(SolverAPI.BOARD_HEIGHT)]
        self._recompute_board_integer()

    def get_board_integer(self) -> int:
        """Return current 64-bit board occupancy integer."""
        return self.board_int

    def _coord_mask(self, x: int, y: int) -> int:
        """Map board coordinate to solver bitboard mask (top 60 bits used)."""
        pos = y * SolverAPI.BOARD_WIDTH + x
        return 1 << (63 - pos)

    def _recompute_board_integer(self):
        """Recompute board occupancy integer from solution + manual overlay."""
        board_value = int(self.current_solution.board) if self.current_solution is not None else 0

        # In solution view, show solver board only. Manual overlay is for manual mode.
        if self.current_solution is None:
            for y in range(SolverAPI.BOARD_HEIGHT):
                for x in range(SolverAPI.BOARD_WIDTH):
                    if self.placed_overlay[y][x] >= 0:
                        board_value |= self._coord_mask(x, y)

        self.board_int = board_value
    
    def display_solution(self, api: SolverAPI, solution, highlight_shape_index: int = -1):
        """Display a solution on the board"""
        self.current_api = api
        self.current_solution = solution
        self.current_highlight_shape_index = highlight_shape_index
        self._render()

    def _render(self):
        self.clear()

        if self.current_api and self.current_solution:
            for y in range(SolverAPI.BOARD_HEIGHT):
                for x in range(SolverAPI.BOARD_WIDTH):
                    shape_idx = self.current_api.get_solution_cell_shape(self.current_solution, x, y)
                    if shape_idx >= 0:
                        dimmed = self.current_highlight_shape_index >= 0 and shape_idx != self.current_highlight_shape_index
                        self.cells[y][x].set_shape(shape_idx, dimmed=dimmed)

        if self.current_solution is None:
            for y in range(SolverAPI.BOARD_HEIGHT):
                for x in range(SolverAPI.BOARD_WIDTH):
                    overlay_shape = self.placed_overlay[y][x]
                    if overlay_shape >= 0:
                        dimmed = self.current_highlight_shape_index >= 0 and overlay_shape != self.current_highlight_shape_index
                        self.cells[y][x].set_shape(overlay_shape, dimmed=dimmed)

        self._recompute_board_integer()

    def _shape_offsets(self, shape_index: int, rot_index: int = 1):
        occupied = []

        if self.current_api is not None:
            occupied = self.current_api.get_shape_rotation_cells(shape_index, rot_index)

        if not occupied:
            pattern = SolverAPI.SHAPE_PREVIEWS[shape_index]
            for y in range(5):
                for x in range(5):
                    if pattern[y][x] == 'X':
                        occupied.append((x, y))

        if not occupied:
            return []

        anchor_x, anchor_y = occupied[0]
        return [(x - anchor_x, y - anchor_y) for x, y in occupied]

    def _can_place_shape(self, shape_index: int, rot_index: int, drop_x: int, drop_y: int) -> bool:
        offsets = self._shape_offsets(shape_index, rot_index)
        for dx, dy in offsets:
            x = drop_x + dx
            y = drop_y + dy
            if x < 0 or x >= SolverAPI.BOARD_WIDTH or y < 0 or y >= SolverAPI.BOARD_HEIGHT:
                return False

            existing = self.placed_overlay[y][x]
            if existing >= 0 and existing != shape_index:
                return False
        return True

    def _clear_shape_from_overlay(self, shape_index: int):
        for y in range(SolverAPI.BOARD_HEIGHT):
            for x in range(SolverAPI.BOARD_WIDTH):
                if self.placed_overlay[y][x] == shape_index:
                    self.placed_overlay[y][x] = -1

    def _place_shape(self, shape_index: int, rot_index: int, drop_x: int, drop_y: int):
        placed_cells = []
        offsets = self._shape_offsets(shape_index, rot_index)
        for dx, dy in offsets:
            x = drop_x + dx
            y = drop_y + dy
            self.placed_overlay[y][x] = shape_index
            placed_cells.append((x, y))
        return placed_cells

    def remove_shape(self, shape_index: int) -> bool:
        """Remove one shape from the manual board state."""
        if shape_index < 0 or shape_index >= SolverAPI.SHAPE_COUNT:
            self.placement_feedback.emit("Select a valid shape to remove")
            return False

        if not self.current_api:
            self.placement_feedback.emit("Solver API not initialized")
            return False

        removed = self.current_api.remove_shape(shape_index)
        self._clear_shape_from_overlay(shape_index)
        self._render()
        self.board_int = self.current_api.get_board()

        shape_letter = chr(ord('A') + shape_index)
        if removed:
            self.placement_feedback.emit(
                f"Removed shape {shape_letter} (board=0x{self.board_int:016X})"
            )
        else:
            self.placement_feedback.emit(
                f"Shape {shape_letter} not present on board (board=0x{self.board_int:016X})"
            )
        return bool(removed)

    def _on_shape_dropped(self, x: int, y: int, shape_index: int, rot_index: int):
        self.placement_attempted.emit()
        if not self.current_api:
            self.placement_feedback.emit("Solver API not initialized")
            return

        # Required by request: manual placement must execute solver placement logic.
        if not self.current_api.place_shape(shape_index, x, y, rot_index):
            self._render()
            self.board_int = self.current_api.get_board()
            self.placement_feedback.emit(f"Cannot place shape here (board=0x{self.board_int:016X})")
            return

        self._clear_shape_from_overlay(shape_index)
        if not self._can_place_shape(shape_index, rot_index, x, y):
            self._render()
            self.placement_feedback.emit(f"Cannot place shape here (board=0x{self.board_int:016X})")
            return

        placed_cells = self._place_shape(shape_index, rot_index, x, y)
        coords = ", ".join(f"({cx},{cy})" for cx, cy in sorted(placed_cells, key=lambda p: (p[1], p[0])))
        self._render()
        self.board_int = self.current_api.get_board()
        self.placement_feedback.emit(
            f"Placed shape {chr(ord('A') + shape_index)} r{rot_index} at: {coords} (board=0x{self.board_int:016X})"
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_cell_sizes()


class ShapePreviewWidget(QFrame):
    """Mini 5x5 preview for one shape in the side palette"""

    clicked = pyqtSignal(int)
    rotate_requested = pyqtSignal(int)

    def __init__(self, shape_index: int):
        super().__init__()
        self.shape_index = shape_index
        self.preview_cells: List[QLabel] = []
        self.occupied_cells: List[Tuple[int, int]] = []
        self.rotation_index = 1
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("QFrame { border: 1px solid #ddd; border-radius: 4px; background: #fafafa; }")
        root = QHBoxLayout()
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(8)

        letter = chr(ord('A') + self.shape_index)
        self.letter_label = QLabel(letter)
        self.letter_label.setFixedWidth(20)
        self.letter_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.letter_label.setStyleSheet("font-weight: bold;")
        root.addWidget(self.letter_label)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(0)

        for y in range(5):
            for x in range(5):
                cell = QLabel()
                cell.setFixedSize(10, 10)
                cell.setContentsMargins(0, 0, 0, 0)
                grid.addWidget(cell, y, x)
                self.preview_cells.append(cell)

        root.addLayout(grid)
        root.addStretch()
        self.setLayout(root)

    def apply_theme(self):
        color = SolverAPI.SHAPE_COLORS[self.shape_index].name()

        self.letter_label.setStyleSheet(f"font-weight: bold; color: {color};")

        occupied = set(self.occupied_cells)
        if not occupied:
            pattern = SolverAPI.SHAPE_PREVIEWS[self.shape_index]
            for y in range(5):
                for x in range(5):
                    if pattern[y][x] == 'X':
                        occupied.add((x, y))

        idx = 0
        for y in range(5):
            for x in range(5):
                if (x, y) in occupied:
                    self.preview_cells[idx].setStyleSheet(f"background-color: {color}; border: 0;")
                else:
                    self.preview_cells[idx].setStyleSheet("background-color: #ffffff; border: 0;")
                idx += 1

    def set_rotation_preview(self, rot_index: int, occupied_cells: List[Tuple[int, int]]):
        self.rotation_index = rot_index
        self.occupied_cells = occupied_cells or []
        self.apply_theme()

    def set_selected(self, selected: bool):
        if selected:
            self.setStyleSheet("QFrame { border: 2px solid #222; border-radius: 4px; background: #f1f1f1; }")
        else:
            self.setStyleSheet("QFrame { border: 1px solid #ddd; border-radius: 4px; background: #fafafa; }")

    def mousePressEvent(self, event):
        self.clicked.emit(self.shape_index)
        if event.button() == Qt.MouseButton.RightButton:
            self.rotate_requested.emit(self.shape_index)
        elif event.button() == Qt.MouseButton.LeftButton:
            mime = QMimeData()
            mime.setText(f"shape:{self.shape_index}:{self.rotation_index}")
            drag = QDrag(self)
            drag.setMimeData(mime)
            drag.setPixmap(self.grab())
            drag.exec(Qt.DropAction.CopyAction)
        super().mousePressEvent(event)


class ShapePaletteWidget(QFrame):
    """Vertical palette with all available shapes"""

    shape_selected = pyqtSignal(int)
    shape_rotated = pyqtSignal(int)

    def __init__(self):
        super().__init__()
        self.preview_widgets: List[ShapePreviewWidget] = []
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout()
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(6)

        title = QLabel("Shapes")
        title_font = QFont()
        title_font.setPointSize(12)
        title_font.setBold(True)
        title.setFont(title_font)
        root.addWidget(title)

        container = QWidget()
        stack = QVBoxLayout()
        stack.setContentsMargins(0, 0, 0, 0)
        stack.setSpacing(6)

        for shape_index in range(SolverAPI.SHAPE_COUNT):
            preview = ShapePreviewWidget(shape_index)
            preview.apply_theme()
            preview.clicked.connect(self.shape_selected.emit)
            preview.rotate_requested.connect(self.shape_rotated.emit)
            self.preview_widgets.append(preview)
            stack.addWidget(preview)

        stack.addStretch()
        container.setLayout(stack)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(container)
        root.addWidget(scroll, 1)

        self.setLayout(root)
        self.setMinimumWidth(180)

    def refresh(self):
        for preview in self.preview_widgets:
            preview.apply_theme()

    def set_selected_shape(self, shape_index: int):
        for preview in self.preview_widgets:
            preview.set_selected(preview.shape_index == shape_index)

    def set_shape_rotation_preview(self, shape_index: int, rot_index: int, occupied_cells: List[Tuple[int, int]]):
        if 0 <= shape_index < len(self.preview_widgets):
            self.preview_widgets[shape_index].set_rotation_preview(rot_index, occupied_cells)


# ============================================================================
# Main Window
# ============================================================================

class PentominoSolverGUI(QMainWindow):
    """Main GUI window for the pentomino solver"""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pentomino Solver")

        # Choose startup size from a target square cell size so board tiles
        # look correct immediately on first render.
        target_cell_px = 64
        board_w = (SolverAPI.BOARD_WIDTH * target_cell_px) + 4
        board_h = (SolverAPI.BOARD_HEIGHT * target_cell_px) + 4
        self.startup_board_w = board_w
        self.startup_board_h = board_h
        # Keep startup height board-first; shape palette uses scrolling.
        side_panels_w = 180 + 360
        chrome_w = 140
        chrome_h = 220
        startup_w = board_w + side_panels_w + chrome_w
        startup_h = board_h + chrome_h
        self.setGeometry(100, 100, startup_w, startup_h)
        
        self.api = None
        self.solver_context = None
        self.solutions: List = []
        self.current_solution_index = 0
        self.solver_thread = None
        self.selected_shape_index = -1
        self.shape_rotation_indices = [1 for _ in range(SolverAPI.SHAPE_COUNT)]
        self.shape_rotation_counts = [1 for _ in range(SolverAPI.SHAPE_COUNT)]
        self._placement_message_active = False
        
        try:
            self.api = SolverAPI()
        except RuntimeError as e:
            QMessageBox.critical(self, "Error", f"Failed to load solver: {e}")
            self.api = None
        
        self.init_ui()
    
    def init_ui(self):
        """Initialize the user interface"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        root_layout = QHBoxLayout()
        right_column_layout = QVBoxLayout()
        main_layout = QHBoxLayout()
        
        # Left side: Shape palette
        self.shape_palette = ShapePaletteWidget()
        self.shape_palette.shape_selected.connect(self.on_shape_selected)
        self.shape_palette.shape_rotated.connect(self.on_shape_rotated)
        self.shape_palette.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        root_layout.addWidget(self.shape_palette, 0)

        # Center: Board and controls
        center_widget = QWidget()
        center_layout = QVBoxLayout()
        
        # Title
        title = QLabel("Pentomino Solver")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title.setFont(title_font)
        center_layout.addWidget(title)
        
        # Board
        self.board_widget = BoardWidget()
        self.board_widget.setFixedSize(self.startup_board_w, self.startup_board_h)
        self.board_widget.placement_feedback.connect(self._show_placement_message)
        self.board_widget.placement_attempted.connect(self._mark_placement_message_active)
        center_layout.addWidget(self.board_widget, 1)
        
        # Controls
        controls_layout = QHBoxLayout()
        
        self.btn_solve = QPushButton("Solve")
        self.btn_solve.clicked.connect(self.on_solve_clicked)
        controls_layout.addWidget(self.btn_solve)
        
        self.btn_stop = QPushButton("Stop")
        self.btn_stop.clicked.connect(self.on_stop_clicked)
        self.btn_stop.setEnabled(False)
        controls_layout.addWidget(self.btn_stop)
        
        self.btn_clear = QPushButton("Clear")
        self.btn_clear.clicked.connect(self.on_clear_clicked)
        controls_layout.addWidget(self.btn_clear)

        self.btn_remove_shape = QPushButton("Remove Selected")
        self.btn_remove_shape.clicked.connect(self.on_remove_selected_shape_clicked)
        controls_layout.addWidget(self.btn_remove_shape)
        
        self.single_color_check = QCheckBox("Single Color Mode")
        controls_layout.addWidget(self.single_color_check)
        
        center_layout.addLayout(controls_layout)
        
        center_widget.setLayout(center_layout)
        main_layout.addWidget(center_widget, 2)
        
        # Right side: Solutions list and navigation
        right_widget = QWidget()
        right_layout = QVBoxLayout()
        
        # Solutions title
        solutions_title = QLabel("Solutions")
        solutions_font = QFont()
        solutions_font.setPointSize(12)
        solutions_font.setBold(True)
        solutions_title.setFont(solutions_font)
        right_layout.addWidget(solutions_title)
        
        # Solution count
        count_layout = QHBoxLayout()
        count_layout.addWidget(QLabel("Solutions found:"))
        self.label_solution_count = QLabel("0")
        self.label_solution_count.setStyleSheet("font-weight: bold; font-size: 14px;")
        count_layout.addWidget(self.label_solution_count)
        count_layout.addStretch()
        right_layout.addLayout(count_layout)
        
        # Solutions list
        self.solutions_list = QListWidget()
        self.solutions_list.itemClicked.connect(self.on_solution_selected)
        right_layout.addWidget(self.solutions_list, 1)

        self.btn_load_to_board = QPushButton("Load to Board")
        self.btn_load_to_board.clicked.connect(self.on_load_to_board_clicked)
        right_layout.addWidget(self.btn_load_to_board)
        
        # Navigation controls
        nav_layout = QHBoxLayout()
        
        self.btn_prev = QPushButton("← Previous")
        self.btn_prev.clicked.connect(self.on_prev_clicked)
        self.btn_prev.setEnabled(False)
        nav_layout.addWidget(self.btn_prev)
        
        self.current_solution_label = QLabel("0 / 0")
        self.current_solution_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.current_solution_label.setStyleSheet("font-weight: bold; font-size: 12px;")
        nav_layout.addWidget(self.current_solution_label)
        
        self.btn_next = QPushButton("Next →")
        self.btn_next.clicked.connect(self.on_next_clicked)
        self.btn_next.setEnabled(False)
        nav_layout.addWidget(self.btn_next)
        
        right_layout.addLayout(nav_layout)
        
        # Color theme selector
        theme_layout = QHBoxLayout()
        theme_layout.addWidget(QLabel("Color Theme:"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItems(["Default", "Pastel", "Vibrant"])
        self.theme_combo.currentTextChanged.connect(self.on_theme_changed)
        theme_layout.addWidget(self.theme_combo)
        theme_layout.addStretch()
        right_layout.addLayout(theme_layout)
        
        right_widget.setLayout(right_layout)
        main_layout.addWidget(right_widget, 1)
        
        right_column_layout.addLayout(main_layout, 1)

        self._build_inspector_panel(right_column_layout)
        root_layout.addLayout(right_column_layout, 1)
        central_widget.setLayout(root_layout)

        if self.api:
            self.api.reset_board_state(self.single_color_check.isChecked())
            self._sync_shape_rotation_previews()
            self.board_widget.display_solution(self.api, None, self.selected_shape_index)
        self._refresh_inspector()
        
        # Status bar
        self.statusBar().showMessage("Ready")

    def _mark_placement_message_active(self):
        self._placement_message_active = True

    def _show_placement_message(self, message: str):
        self._placement_message_active = True
        self.statusBar().showMessage(message)
        self._refresh_inspector()

    def _sync_shape_rotation_previews(self):
        if not self.api:
            return

        for shape_index in range(SolverAPI.SHAPE_COUNT):
            count = max(1, self.api.get_shape_rotation_count(shape_index))
            current = self.shape_rotation_indices[shape_index]
            if current < 1 or current > count:
                current = 1

            self.shape_rotation_counts[shape_index] = count
            self.shape_rotation_indices[shape_index] = current

            cells = self.api.get_shape_rotation_cells(shape_index, current)
            self.shape_palette.set_shape_rotation_preview(shape_index, current, cells)

    def _build_inspector_panel(self, parent_layout: QVBoxLayout):
        """Create bottom inspector for live runtime state."""
        inspector_frame = QFrame()
        inspector_frame.setFrameShape(QFrame.Shape.StyledPanel)
        inspector_layout = QVBoxLayout()
        inspector_layout.setContentsMargins(6, 6, 6, 6)
        inspector_layout.setSpacing(4)

        title = QLabel("Interactive Inspector")
        title_font = QFont()
        title_font.setPointSize(11)
        title_font.setBold(True)
        title.setFont(title_font)
        inspector_layout.addWidget(title)

        tabs = QTabWidget()

        variables_tab = QWidget()
        variables_layout = QVBoxLayout()
        variables_layout.setContentsMargins(0, 0, 0, 0)
        self.variables_table = QTableWidget(0, 2)
        self.variables_table.setHorizontalHeaderLabels(["Variable", "Value"])
        self.variables_table.verticalHeader().setVisible(False)
        self.variables_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.variables_table.setAlternatingRowColors(True)
        self.variables_table.horizontalHeader().setStretchLastSection(True)
        variables_layout.addWidget(self.variables_table)
        variables_tab.setLayout(variables_layout)
        tabs.addTab(variables_tab, "Variables")

        shapes_tab = QWidget()
        shapes_layout = QVBoxLayout()
        shapes_layout.setContentsMargins(0, 0, 0, 0)
        self.shapes_table = QTableWidget(0, 4)
        self.shapes_table.setHorizontalHeaderLabels(["Shape", "Placed Cells", "Placed", "Selected"])
        self.shapes_table.verticalHeader().setVisible(False)
        self.shapes_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.shapes_table.setAlternatingRowColors(True)
        self.shapes_table.horizontalHeader().setStretchLastSection(True)
        shapes_layout.addWidget(self.shapes_table)
        shapes_tab.setLayout(shapes_layout)
        tabs.addTab(shapes_tab, "Shapes")

        details_tab = QWidget()
        details_layout = QVBoxLayout()
        details_layout.setContentsMargins(0, 0, 0, 0)
        self.details_text = QTextEdit()
        self.details_text.setReadOnly(True)
        self.details_text.setMinimumHeight(100)
        details_layout.addWidget(self.details_text)
        details_tab.setLayout(details_layout)
        tabs.addTab(details_tab, "Board Bits")

        solver_state_tab = QWidget()
        solver_state_layout = QVBoxLayout()
        solver_state_layout.setContentsMargins(0, 0, 0, 0)
        self.solver_state_text = QTextEdit()
        self.solver_state_text.setReadOnly(True)
        self.solver_state_text.setMinimumHeight(100)
        solver_state_layout.addWidget(self.solver_state_text)
        solver_state_tab.setLayout(solver_state_layout)
        tabs.addTab(solver_state_tab, "Solver Structs")

        inspector_layout.addWidget(tabs)

        controls = QHBoxLayout()
        self.btn_refresh_inspector = QPushButton("Refresh Inspector")
        self.btn_refresh_inspector.clicked.connect(self._refresh_inspector)
        controls.addWidget(self.btn_refresh_inspector)
        controls.addStretch()
        inspector_layout.addLayout(controls)

        inspector_frame.setLayout(inspector_layout)
        inspector_frame.setMinimumHeight(220)
        inspector_frame.setMaximumHeight(300)
        parent_layout.addWidget(inspector_frame, 0)

    def _set_table_rows(self, table: QTableWidget, rows):
        table.setRowCount(len(rows))
        for row_idx, row_data in enumerate(rows):
            for col_idx, value in enumerate(row_data):
                table.setItem(row_idx, col_idx, QTableWidgetItem(str(value)))
        table.resizeColumnsToContents()

    def _collect_overlay_shape_cells(self):
        per_shape = {i: [] for i in range(SolverAPI.SHAPE_COUNT)}
        for y in range(SolverAPI.BOARD_HEIGHT):
            for x in range(SolverAPI.BOARD_WIDTH):
                shape_idx = self.board_widget.placed_overlay[y][x]
                if shape_idx >= 0:
                    per_shape[shape_idx].append((x, y))
        return per_shape

    def _refresh_inspector(self):
        if not hasattr(self, "variables_table"):
            return

        board_int = self.board_widget.get_board_integer()
        solution_count = len(self.solutions)
        selected_letter = "None" if self.selected_shape_index < 0 else chr(ord('A') + self.selected_shape_index)

        var_rows = [
            ("selected_shape", selected_letter),
            ("single_color_mode", bool(self.single_color_check.isChecked())),
            ("solution_count", solution_count),
            ("current_solution_index", self.current_solution_index),
            ("board_int_hex", f"0x{board_int:016X}"),
            ("board_int_dec", board_int),
            ("solver_context", "set" if self.solver_context else "none"),
            ("active_context", "set" if (self.api and self.api.active_context) else "none"),
            ("solver_thread_running", bool(self.solver_thread and self.solver_thread.isRunning())),
        ]
        self._set_table_rows(self.variables_table, var_rows)

        overlay = self._collect_overlay_shape_cells()
        shape_rows = []
        for shape_idx in range(SolverAPI.SHAPE_COUNT):
            coords = overlay[shape_idx]
            letter = chr(ord('A') + shape_idx)
            coord_text = ", ".join(f"({x},{y})" for x, y in coords[:8])
            if len(coords) > 8:
                coord_text += f" ... (+{len(coords) - 8})"
            shape_rows.append((
                letter,
                coord_text if coord_text else "-",
                "yes" if len(coords) > 0 else "no",
                "yes" if shape_idx == self.selected_shape_index else "no",
            ))
        self._set_table_rows(self.shapes_table, shape_rows)

        bits = f"{board_int:064b}"
        grouped = " ".join(bits[i:i + 4] for i in range(0, len(bits), 4))
        board_lines = [
            "Board Integer (hex): " + f"0x{board_int:016X}",
            "Board Integer (binary, 64-bit):",
            grouped,
            "",
            "Top 60 bits mapped as 10x6 board:",
        ]
        for y in range(SolverAPI.BOARD_HEIGHT):
            line = []
            for x in range(SolverAPI.BOARD_WIDTH):
                pos = y * SolverAPI.BOARD_WIDTH + x
                bit = (board_int >> (63 - pos)) & 1
                line.append(str(bit))
            board_lines.append("".join(line))

        self.details_text.setPlainText("\n".join(board_lines))

        if self.api:
            globals_snapshot = self.api.get_globals_snapshot()
        else:
            globals_snapshot = None

        if globals_snapshot is not None:
            c_board = globals_snapshot["board"]
            used_shapes = globals_snapshot["used_shapes"]
            shape_pos = globals_snapshot["shape_pos"]
        else:
            c_board = 0
            used_shapes = [-1] * SolverAPI.SHAPE_COUNT
            shape_pos = [[-2 for _ in range(SolverAPI.MAX_ROTATIONS)] for _ in range(SolverAPI.SHAPE_COUNT)]

        c_board_lines = []
        for y in range(SolverAPI.BOARD_HEIGHT):
            line = []
            for x in range(SolverAPI.BOARD_WIDTH):
                pos = y * SolverAPI.BOARD_WIDTH + x
                bit = (c_board >> (63 - pos)) & 1
                line.append(str(bit))
            c_board_lines.append("".join(line))

        used_shapes_text = "{" + ", ".join(str(v) for v in used_shapes) + "}"
        shape_pos_rows = []
        for row in shape_pos:
            shape_pos_rows.append("  {" + ", ".join(str(v) for v in row) + "}")

        solver_struct_text = [
            "board (manual solver state)",
            f"hex: 0x{c_board:016X}",
            "grid:",
            *c_board_lines,
            "",
            "usedShapes[12]",
            used_shapes_text,
            "",
            "shapePos[12][9]",
            "{",
            *shape_pos_rows,
            "}",
        ]
        self.solver_state_text.setPlainText("\n".join(solver_struct_text))
    
    def on_solve_clicked(self):
        """Handle solve button click"""
        if not self.api:
            QMessageBox.critical(self, "Error", "Solver not initialized")
            return
        
        self.btn_solve.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.single_color_check.setEnabled(False)
        self._placement_message_active = False
        self.statusBar().showMessage("Solving...")

        self._cleanup_solver_context()

        solve_context = None
        if self.api:
            active_context = self.api._ensure_active_context()
            if active_context:
                state_snapshot = self.api.get_globals_snapshot(active_context)
                if state_snapshot and any(v > 0 for v in state_snapshot["used_shapes"]):
                    solve_context = active_context

        if solve_context is not None:
            self.statusBar().showMessage("Solving from manual board state...")

        # Create and start solver thread
        self.solver_thread = SolverThread(
            self.single_color_check.isChecked(),
            initial_context=solve_context,
        )
        self.solver_thread.set_api(self.api)
        self.solver_thread.finished.connect(self.on_solve_finished)
        self.solver_thread.error.connect(self.on_solve_error)
        self.solver_thread.start()
        self._refresh_inspector()
    
    def on_stop_clicked(self):
        """Handle stop button click"""
        if self.solver_thread and self.solver_thread.isRunning():
            self.solver_thread.request_stop()
            self.btn_stop.setEnabled(False)
            self._placement_message_active = False
            self.statusBar().showMessage("Stopping...")
            self._refresh_inspector()
    
    def on_clear_clicked(self):
        """Handle clear button click"""
        self.board_widget.clear()
        self.board_widget.clear_overlay()
        if self.api:
            self.api.reset_board_state(self.single_color_check.isChecked())
            self._sync_shape_rotation_previews()
        self.board_widget.display_solution(self.api, None, self.selected_shape_index)
        self.solutions_list.clear()
        self.solutions = []
        self.selected_shape_index = -1
        self.shape_palette.set_selected_shape(-1)
        self.solver_thread = None
        self._cleanup_solver_context()
        self.current_solution_index = 0
        self.label_solution_count.setText("0")
        self.current_solution_label.setText("0 / 0")
        self.btn_prev.setEnabled(False)
        self.btn_next.setEnabled(False)
        self.btn_stop.setEnabled(False)
        self.btn_solve.setEnabled(True)
        self.single_color_check.setEnabled(True)
        self._placement_message_active = False
        self.statusBar().showMessage("Ready")
        self._refresh_inspector()

    def on_remove_selected_shape_clicked(self):
        """Remove currently selected shape from manual board state."""
        if self.selected_shape_index < 0:
            self.statusBar().showMessage("Select a shape first, then click Remove Selected")
            return

        self.board_widget.remove_shape(self.selected_shape_index)
        self._refresh_inspector()

    def on_load_to_board_clicked(self):
        """Load currently selected solution into manual board starting state."""
        if not self.api:
            self.statusBar().showMessage("Solver API not initialized")
            return

        if not self.solutions:
            self.statusBar().showMessage("No solutions to load")
            return

        selected_idx = self.solutions_list.currentRow()
        if selected_idx < 0:
            if self.board_widget.current_solution is not None and 0 <= self.current_solution_index < len(self.solutions):
                selected_idx = self.current_solution_index
            else:
                self.statusBar().showMessage("Select a solution first")
                return

        if selected_idx < 0 or selected_idx >= len(self.solutions):
            self.statusBar().showMessage("Invalid solution selection")
            return

        solution = self.solutions[selected_idx]
        if not self.api.reset_board_state(self.single_color_check.isChecked()):
            self.statusBar().showMessage("Failed to reset board state")
            return

        # Recreate placement anchors from stored solution (shape_pos + shape_rot).
        for shape_index in range(SolverAPI.SHAPE_COUNT):
            rot_index = int(solution.shape_rot[shape_index])
            shape_pos = int(solution.shape_pos[shape_index])
            if rot_index <= 0 or shape_pos < 0:
                continue

            cells = self.api.get_shape_rotation_cells(shape_index, rot_index)
            if not cells:
                self.statusBar().showMessage(f"Failed loading shape {chr(ord('A') + shape_index)}")
                return

            anchor_x, anchor_y = cells[0]
            ul_corner = (anchor_y * 5) + anchor_x
            board_linear = shape_pos + ul_corner
            board_x = board_linear % SolverAPI.BOARD_WIDTH
            board_y = board_linear // SolverAPI.BOARD_WIDTH

            if board_y < 0 or board_y >= SolverAPI.BOARD_HEIGHT:
                self.statusBar().showMessage(f"Invalid board coordinates for shape {chr(ord('A') + shape_index)}")
                return

            if not self.api.place_shape(shape_index, board_x, board_y, rot_index):
                self.statusBar().showMessage(f"Failed to place shape {chr(ord('A') + shape_index)} from solution")
                return

        self.board_widget.clear_overlay()
        globals_snapshot = self.api.get_globals_snapshot()
        shape_pos_matrix = globals_snapshot["shape_pos"] if globals_snapshot else self.api.get_shape_pos_matrix()

        for shape_index in range(SolverAPI.SHAPE_COUNT):
            rot_index = -1
            for r in range(1, SolverAPI.MAX_ROTATIONS):
                if shape_pos_matrix[shape_index][r] >= 0:
                    rot_index = r
                    break

            if rot_index < 0:
                continue

            cells = self.api.get_shape_rotation_cells(shape_index, rot_index)
            if not cells:
                continue

            anchor_x, anchor_y = cells[0]
            ul_corner = (anchor_y * 5) + anchor_x
            board_linear = int(shape_pos_matrix[shape_index][rot_index]) + ul_corner
            board_x = board_linear % SolverAPI.BOARD_WIDTH
            board_y = board_linear // SolverAPI.BOARD_WIDTH

            self.board_widget._clear_shape_from_overlay(shape_index)
            self.board_widget._place_shape(shape_index, rot_index, board_x, board_y)

        self.board_widget.display_solution(self.api, None, self.selected_shape_index)
        self.solutions_list.clearSelection()
        self.current_solution_label.setText("Manual board")
        self.statusBar().showMessage(f"Loaded solution {selected_idx + 1} to manual board")
        self._placement_message_active = True
        self._refresh_inspector()
    
    def on_solve_finished(self, count):
        """Handle solve completion"""
        self._placement_message_active = False
        if self.solver_thread and self.solver_thread.context and self.api.was_stopped(self.solver_thread.context):
            self.statusBar().showMessage(f"Stopped. Collected {count} solutions")
        else:
            self.statusBar().showMessage(f"Found {count} solutions")
        self.btn_solve.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.single_color_check.setEnabled(True)
        self.label_solution_count.setText(str(count))
        
        if self.solver_thread and self.solver_thread.context:
            self.solver_context = self.solver_thread.context

            # Load solutions
            self.solutions_list.clear()
            self.solutions = []
            for i in range(count):
                sol = self.api.get_solution(self.solver_context, i)
                if sol:
                    self.solutions.append(sol)
                    item = QListWidgetItem(f"Solution #{i + 1}")
                    self.solutions_list.addItem(item)
            
            if self.solutions:
                self.current_solution_index = 0
                self.display_solution(0)
                self.update_nav_buttons()
        self._refresh_inspector()
    
    def on_solve_error(self, error_msg):
        """Handle solve error"""
        QMessageBox.critical(self, "Solve Error", error_msg)
        self.btn_solve.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.single_color_check.setEnabled(True)
        self._placement_message_active = False
        self.statusBar().showMessage("Error occurred")
        self._refresh_inspector()
    
    def on_solution_selected(self, item):
        """Handle solution selection from list"""
        idx = self.solutions_list.row(item)

        # Toggle behavior: clicking the currently shown solution returns to manual board view.
        if (
            idx == self.current_solution_index
            and self.board_widget.current_solution is not None
        ):
            self.board_widget.display_solution(self.api, None, self.selected_shape_index)
            self.solutions_list.clearSelection()
            self.current_solution_label.setText("Manual board")
            if not self._placement_message_active:
                self.statusBar().showMessage("Returned to manual board view")
            self._refresh_inspector()
            return

        self.display_solution(idx)
        self._refresh_inspector()

    def on_shape_selected(self, shape_index):
        """Handle shape selection from left palette"""
        if self.selected_shape_index == shape_index:
            self.selected_shape_index = -1
        else:
            self.selected_shape_index = shape_index

        self.shape_palette.set_selected_shape(self.selected_shape_index)
        if (
            self.board_widget.current_solution is not None
            and self.solutions
            and 0 <= self.current_solution_index < len(self.solutions)
        ):
            self.display_solution(self.current_solution_index)
        else:
            self.board_widget.display_solution(self.api, None, self.selected_shape_index)
        self._refresh_inspector()

    def on_shape_rotated(self, shape_index):
        """Cycle selected shape rotation used for drag/drop placement."""
        if not self.api or shape_index < 0 or shape_index >= SolverAPI.SHAPE_COUNT:
            return

        count = max(1, self.api.get_shape_rotation_count(shape_index))
        current = self.shape_rotation_indices[shape_index]
        next_rot = current + 1
        if next_rot > count:
            next_rot = 1

        self.shape_rotation_counts[shape_index] = count
        self.shape_rotation_indices[shape_index] = next_rot
        cells = self.api.get_shape_rotation_cells(shape_index, next_rot)
        self.shape_palette.set_shape_rotation_preview(shape_index, next_rot, cells)

        shape_letter = chr(ord('A') + shape_index)
        self.statusBar().showMessage(f"Shape {shape_letter} rotation set to r{next_rot}/{count}")
        self._refresh_inspector()
    
    def on_prev_clicked(self):
        """Handle previous button"""
        if self.current_solution_index > 0:
            self.current_solution_index -= 1
            self.display_solution(self.current_solution_index)
            self._refresh_inspector()
    
    def on_next_clicked(self):
        """Handle next button"""
        if self.current_solution_index < len(self.solutions) - 1:
            self.current_solution_index += 1
            self.display_solution(self.current_solution_index)
            self._refresh_inspector()
    
    def on_theme_changed(self, theme):
        """Handle theme change"""
        if theme in SolverAPI.THEMES:
            SolverAPI.SHAPE_COLORS = SolverAPI.THEMES[theme]
            self.shape_palette.refresh()
            if (
                self.board_widget.current_solution is not None
                and self.solutions
                and 0 <= self.current_solution_index < len(self.solutions)
            ):
                self.display_solution(self.current_solution_index)
            else:
                self.board_widget.display_solution(self.api, None, self.selected_shape_index)
        self._refresh_inspector()

    def display_solution(self, index):
        """Display a solution"""
        if 0 <= index < len(self.solutions):
            sol = self.solutions[index]
            self.board_widget.display_solution(self.api, sol, self.selected_shape_index)
            self.current_solution_index = index
            self.current_solution_label.setText(f"{index + 1} / {len(self.solutions)}")
            self.solutions_list.setCurrentRow(index)
            self.update_nav_buttons()
            if not self._placement_message_active:
                self.statusBar().showMessage(f"Showing solution {index + 1} of {len(self.solutions)}")
            self._refresh_inspector()

    def _cleanup_solver_context(self):
        """Release native solver context, if allocated"""
        if self.api and self.solver_context:
            if self.api.active_context and ctypes.addressof(self.solver_context.contents) == ctypes.addressof(self.api.active_context.contents):
                self.solver_context = None
                return
            self.api.cleanup(self.solver_context)
            self.solver_context = None

    def closeEvent(self, event):
        """Ensure native resources are released on window close"""
        self._cleanup_solver_context()
        if self.api:
            self.api.cleanup_active_context()
        super().closeEvent(event)
    
    def update_nav_buttons(self):
        """Update navigation button states"""
        self.btn_prev.setEnabled(self.current_solution_index > 0)
        self.btn_next.setEnabled(self.current_solution_index < len(self.solutions) - 1)


# ============================================================================
# Main Entry Point
# ============================================================================

def main():
    """Main application entry point"""
    app = QApplication(sys.argv)
    
    window = PentominoSolverGUI()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
