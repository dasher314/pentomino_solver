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
    QCheckBox, QGroupBox, QScrollArea, QSizePolicy
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize, QTimer
from PyQt6.QtGui import QColor, QPalette, QFont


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
            
            # Try current directory first, then library paths
            for path in [lib_name, str(Path(__file__).parent / lib_name)]:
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
        
        SolverContextCTypes._fields_ = [
            ("solution_count", ctypes.c_int),
            ("solutions", ctypes.POINTER(SolverSolutionCTypes)),
            ("max_solutions", ctypes.c_int),
            ("use_single_color", ctypes.c_int),
            ("stop_requested", ctypes.c_int),
        ]
        
        self.SolverContext = SolverContextCTypes
        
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
    
    def __init__(self, use_single_color=False):
        super().__init__()
        self.use_single_color = use_single_color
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
            
            # Create context and run solver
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
    
    def __init__(self, x: int, y: int):
        super().__init__()
        self.x = x
        self.y = y
        self.shape_index = -1  # -1 means empty
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setContentsMargins(0, 0, 0, 0)
        self.set_empty()

    def set_cell_size(self, size: int):
        """Resize this board cell to a square of the given size"""
        size = max(8, size)
        self.setFixedSize(size, size)
    
    def set_empty(self):
        """Set cell to empty"""
        self.shape_index = -1
        self.setStyleSheet("background-color: white; border: 0; border-radius: 0; margin: 0; padding: 0;")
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


class BoardWidget(QFrame):
    """10x6 pentomino board display"""
    
    def __init__(self):
        super().__init__()
        self.cells: List[List[BoardCell]] = []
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
    
    def display_solution(self, api: SolverAPI, solution, highlight_shape_index: int = -1):
        """Display a solution on the board"""
        self.clear()
        if not api or not solution:
            return

        for y in range(SolverAPI.BOARD_HEIGHT):
            for x in range(SolverAPI.BOARD_WIDTH):
                shape_idx = api.get_solution_cell_shape(solution, x, y)
                if shape_idx >= 0:
                    dimmed = highlight_shape_index >= 0 and shape_idx != highlight_shape_index
                    self.cells[y][x].set_shape(shape_idx, dimmed=dimmed)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_cell_sizes()


class ShapePreviewWidget(QFrame):
    """Mini 5x5 preview for one shape in the side palette"""

    clicked = pyqtSignal(int)

    def __init__(self, shape_index: int):
        super().__init__()
        self.shape_index = shape_index
        self.preview_cells: List[QLabel] = []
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
        pattern = SolverAPI.SHAPE_PREVIEWS[self.shape_index]

        self.letter_label.setStyleSheet(f"font-weight: bold; color: {color};")

        idx = 0
        for y in range(5):
            for x in range(5):
                occupied = pattern[y][x] == 'X'
                if occupied:
                    self.preview_cells[idx].setStyleSheet(f"background-color: {color}; border: 0;")
                else:
                    self.preview_cells[idx].setStyleSheet("background-color: #ffffff; border: 0;")
                idx += 1

    def set_selected(self, selected: bool):
        if selected:
            self.setStyleSheet("QFrame { border: 2px solid #222; border-radius: 4px; background: #f1f1f1; }")
        else:
            self.setStyleSheet("QFrame { border: 1px solid #ddd; border-radius: 4px; background: #fafafa; }")

    def mousePressEvent(self, event):
        self.clicked.emit(self.shape_index)
        super().mousePressEvent(event)


class ShapePaletteWidget(QFrame):
    """Vertical palette with all available shapes"""

    shape_selected = pyqtSignal(int)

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
        
        main_layout = QHBoxLayout()
        
        # Left side: Shape palette
        self.shape_palette = ShapePaletteWidget()
        self.shape_palette.shape_selected.connect(self.on_shape_selected)
        main_layout.addWidget(self.shape_palette, 0)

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
        
        central_widget.setLayout(main_layout)
        
        # Status bar
        self.statusBar().showMessage("Ready")
    
    def on_solve_clicked(self):
        """Handle solve button click"""
        if not self.api:
            QMessageBox.critical(self, "Error", "Solver not initialized")
            return
        
        self.btn_solve.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.single_color_check.setEnabled(False)
        self.statusBar().showMessage("Solving...")

        self._cleanup_solver_context()
        
        # Create and start solver thread
        self.solver_thread = SolverThread(self.single_color_check.isChecked())
        self.solver_thread.set_api(self.api)
        self.solver_thread.finished.connect(self.on_solve_finished)
        self.solver_thread.error.connect(self.on_solve_error)
        self.solver_thread.start()
    
    def on_stop_clicked(self):
        """Handle stop button click"""
        if self.solver_thread and self.solver_thread.isRunning():
            self.solver_thread.request_stop()
            self.btn_stop.setEnabled(False)
            self.statusBar().showMessage("Stopping...")
    
    def on_clear_clicked(self):
        """Handle clear button click"""
        self.board_widget.clear()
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
        self.statusBar().showMessage("Ready")
    
    def on_solve_finished(self, count):
        """Handle solve completion"""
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
    
    def on_solve_error(self, error_msg):
        """Handle solve error"""
        QMessageBox.critical(self, "Solve Error", error_msg)
        self.btn_solve.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self.single_color_check.setEnabled(True)
        self.statusBar().showMessage("Error occurred")
    
    def on_solution_selected(self, item):
        """Handle solution selection from list"""
        idx = self.solutions_list.row(item)
        self.display_solution(idx)

    def on_shape_selected(self, shape_index):
        """Handle shape selection from left palette"""
        if self.selected_shape_index == shape_index:
            self.selected_shape_index = -1
        else:
            self.selected_shape_index = shape_index

        self.shape_palette.set_selected_shape(self.selected_shape_index)
        if self.solutions and 0 <= self.current_solution_index < len(self.solutions):
            self.display_solution(self.current_solution_index)
    
    def on_prev_clicked(self):
        """Handle previous button"""
        if self.current_solution_index > 0:
            self.current_solution_index -= 1
            self.display_solution(self.current_solution_index)
    
    def on_next_clicked(self):
        """Handle next button"""
        if self.current_solution_index < len(self.solutions) - 1:
            self.current_solution_index += 1
            self.display_solution(self.current_solution_index)
    
    def on_theme_changed(self, theme):
        """Handle theme change"""
        if theme in SolverAPI.THEMES:
            SolverAPI.SHAPE_COLORS = SolverAPI.THEMES[theme]
            self.shape_palette.refresh()
            if self.solutions and 0 <= self.current_solution_index < len(self.solutions):
                self.display_solution(self.current_solution_index)
    
    def display_solution(self, index):
        """Display a solution"""
        if 0 <= index < len(self.solutions):
            sol = self.solutions[index]
            self.board_widget.display_solution(self.api, sol, self.selected_shape_index)
            self.current_solution_index = index
            self.current_solution_label.setText(f"{index + 1} / {len(self.solutions)}")
            self.solutions_list.setCurrentRow(index)
            self.update_nav_buttons()

    def _cleanup_solver_context(self):
        """Release native solver context, if allocated"""
        if self.api and self.solver_context:
            self.api.cleanup(self.solver_context)
            self.solver_context = None

    def closeEvent(self, event):
        """Ensure native resources are released on window close"""
        self._cleanup_solver_context()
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
