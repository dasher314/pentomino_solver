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

/* Snapshot of solver global state (board/usedShapes/shapePos) */
typedef struct {
    SolverBoard board;
    int used_shapes[SOLVER_SHAPE_COUNT];
    int shape_pos[SOLVER_SHAPE_COUNT][SOLVER_MAX_ROTATIONS];
} SolverGlobals;

/* Function declarations */

/**
 * Initialize the solver context
 * Returns: pointer to SolverContext, or NULL on failure
 */
SolverContext* solver_init(void);

/**
 * Run the solver to find all pentomino solutions.
 * If this context already has manual placements, solving continues from that state;
 * otherwise solving starts from an empty board.
 * Parameters:
 *   ctx: solver context from solver_init()
 *   use_single_color: 1 for single color mode, 0 for two-color
 * Returns: number of solutions found
 */
int solver_run(SolverContext *ctx, int use_single_color);

/**
 * Compatibility wrapper around solver_run(ctx, ctx->use_single_color)
 * Parameters:
 *   ctx: solver context already used for manual placement
 * Returns: number of solutions found from current partial board state
 */
int solver_run_from_manual(SolverContext *ctx);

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
 * Reset manual board state for interactive placement mode
 * Parameters:
 *   ctx: solver context
 *   use_single_color: 1 for single color mode, 0 for two-color
 * Returns: 1 on success, 0 on failure
 */
int solver_manual_reset(SolverContext *ctx, int use_single_color);

/**
 * Place a shape using solver placement logic (same checks as solver)
 * Parameters:
 *   ctx: solver context
 *   shape_index: shape id (0-11)
 *   board_x: target board x (0-9)
 *   board_y: target board y (0-5)
 * Returns: 1 if placement succeeds, 0 if invalid/collision
 */
int solver_manual_place_shape(SolverContext *ctx, int shape_index, int board_x, int board_y);

/**
 * Remove a shape from manual board state
 * Parameters:
 *   ctx: solver context
 *   shape_index: shape id (0-11)
 * Returns: 1 if removed, 0 if not present
 */
int solver_manual_remove_shape(SolverContext *ctx, int shape_index);

/**
 * Get current manual board occupancy bitboard
 */
SolverBoard solver_manual_get_board(SolverContext *ctx);

/**
 * Get usedShapes[shape_index] from manual solver state
 * Returns: 0/1 for valid index, -1 on invalid state/index
 */
int solver_manual_get_used_shape(SolverContext *ctx, int shape_index);

/**
 * Get shapePos[shape_index][rot_index] from manual solver state
 * Returns: position value (or -1 when not placed), -2 on invalid state/index
 */
int solver_manual_get_shape_pos(SolverContext *ctx, int shape_index, int rot_index);

/* Neutral aliases for board-state operations */
int solver_reset_board_state(SolverContext *ctx, int use_single_color);
int solver_place_shape(SolverContext *ctx, int shape_index, int board_x, int board_y);
int solver_place_shape_rot(SolverContext *ctx, int shape_index, int rot_index, int board_x, int board_y);
int solver_remove_shape(SolverContext *ctx, int shape_index);
SolverBoard solver_get_board_state(SolverContext *ctx);
int solver_get_used_shape_state(SolverContext *ctx, int shape_index);
int solver_get_shape_pos_state(SolverContext *ctx, int shape_index, int rot_index);
int solver_get_shape_rotation_count(int shape_index);
uint32_t solver_get_shape_rotation_bits(int shape_index, int rot_index);

/**
 * Snapshot global solver structures for the active context.
 * Parameters:
 *   ctx: active solver/manual context
 *   out_globals: output struct to fill
 * Returns: 1 on success, 0 on invalid context/output
 */
int solver_get_globals(SolverContext *ctx, SolverGlobals *out_globals);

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
