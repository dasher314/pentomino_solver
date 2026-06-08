/*
 * solver_api.h
 * 
 * Clean C API for the pentomino solver
 * Designed for Python ctypes integration
 */

#ifndef SOLVER_API_H
#define SOLVER_API_H

#include <stdint.h>

/* Constants */
#define SOLVER_BOARD_SIZE 60
#define SOLVER_SHAPE_COUNT 12
#define SOLVER_MAX_ROTATIONS 9
#define SOLVER_BOARD_WIDTH 10
#define SOLVER_BOARD_HEIGHT 6

/* Board representation: 60-bit unsigned long long representing 10x6 grid */
typedef uint64_t SolverBoard;

/* Solution struct to hold one complete solution */
typedef struct {
    SolverBoard board;           /* Final board state */
    int shape_pos[SOLVER_SHAPE_COUNT];  /* Position of each shape (12 shapes) */
    int shape_rot[SOLVER_SHAPE_COUNT];  /* Rotation of each shape */
} SolverSolution;

/* Solver context for managing state */
typedef struct {
    int solution_count;
    SolverSolution *solutions;
    int max_solutions;
    int use_single_color;
    int stop_requested;
} SolverContext;

/* Function declarations */

/**
 * Initialize the solver context
 * Returns: pointer to SolverContext, or NULL on failure
 */
SolverContext* solver_init(void);

/**
 * Run the solver to find all pentomino solutions
 * Parameters:
 *   ctx: solver context from solver_init()
 *   use_single_color: 1 for single color mode, 0 for two-color
 * Returns: number of solutions found
 */
int solver_run(SolverContext *ctx, int use_single_color);

/**
 * Request that an in-progress solver run stops early
 */
void solver_request_stop(SolverContext *ctx);

/**
 * Check whether stop was requested for this context
 * Returns: 1 if stop requested, 0 otherwise
 */
int solver_was_stopped(SolverContext *ctx);

/**
 * Get the number of solutions found
 */
int solver_get_solution_count(SolverContext *ctx);

/**
 * Get a specific solution
 * Parameters:
 *   ctx: solver context
 *   index: solution index (0-based)
 * Returns: pointer to SolverSolution, or NULL if index out of range
 */
SolverSolution* solver_get_solution(SolverContext *ctx, int index);

/**
 * Get the shape letter for a given shape index
 * Returns: ASCII character 'A'-'L'
 */
char solver_get_shape_letter(int shape_index);

/**
 * Get board cell content at position (x, y)
 * Parameters:
 *   board: board state
 *   x: column (0-9)
 *   y: row (0-5)
 * Returns: shape index (0-11) if occupied, -1 if empty
 */
int solver_get_board_cell(SolverBoard board, int x, int y);

/**
 * Get board cell content at linear position
 * Parameters:
 *   board: board state
 *   pos: linear position (0-59)
 * Returns: shape index (0-11) if occupied, -1 if empty
 */
int solver_get_board_cell_at_pos(SolverBoard board, int pos);

/**
 * Get which shape occupies a specific cell in a solved solution
 * Parameters:
 *   sol: solution to query
 *   x: column (0-9)
 *   y: row (0-5)
 * Returns: shape index (0-11), or -1 if cell is empty/invalid
 */
int solver_get_solution_cell_shape(SolverSolution *sol, int x, int y);

/**
 * Convert solution to ASCII board representation for debugging
 * Parameters:
 *   sol: solution to visualize
 *   buffer: output buffer (must be at least SOLVER_BOARD_SIZE + 7 bytes)
 */
void solver_solution_to_ascii(SolverSolution *sol, char *buffer);

/**
 * Free solver context and all allocated memory
 */
void solver_cleanup(SolverContext *ctx);

#endif /* SOLVER_API_H */
