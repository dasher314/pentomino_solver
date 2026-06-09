/*
 * solver_api.c
 * 
 * Implementation of the pentomino solver API
 * Wraps the existing solve.c logic for use via ctypes
 */

#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include "solver_api.h"
#include "shapes.h"

/* Global state for current solving session */
static SolverContext *g_current_context = NULL;
static int g_collecting_solutions = 0;
static int g_manual_initialized = 0;

/* Local solver state (kept independent from solve.c globals/main) */
static int g_used_shapes[shapeNum];
static int g_shape_pos[shapeNum][maxRotNum];

/* Local function declarations */
static void init_solver_state(void);
static void collect_solution(void);
static void solve_recursive(void);
static int can_place_shape(int shape, int rot, int pos, unsigned long long int *aligned_shape);
static int place_shape(int shape, int rot, int pos);
static int remove_shape(int shape, int rot, int pos);
static int get_next_pos(void);
static int get_ul_corner(int shape, int rot);
static int get_longest_shape_row(int shape, int rot);
static int pad_shape(int shape, int rot, int pos, unsigned long long int *aligned_shape);
static int get_shape_rotation_for_solution(const SolverSolution *sol, int shape_index);
static int place_shape_for_context(SolverContext *ctx, int shape_index, int rot, int board_x, int board_y);

#define BYTE 8
#define UNSINT (sizeof(unsigned int) * BYTE)
#define UNSLLINT (sizeof(unsigned long long int) * BYTE)

/* Implementation of solver functions */

SolverContext* solver_init(void) {
    SolverContext *ctx = (SolverContext *)malloc(sizeof(SolverContext));
    if (!ctx) return NULL;
    
    ctx->solution_count = 0;
    ctx->max_solutions = 10000;  /* Pre-allocate for up to 10000 solutions */
    ctx->solutions = (SolverSolution *)malloc(sizeof(SolverSolution) * ctx->max_solutions);
    
    if (!ctx->solutions) {
        free(ctx);
        return NULL;
    }
    
    ctx->use_single_color = 0;
    ctx->stop_requested = 0;
    g_current_context = ctx;
    g_collecting_solutions = 0;
    
    return ctx;
}

int solver_run(SolverContext *ctx, int use_single_color) {
    int continue_from_current_state;

    if (!ctx) return 0;

    continue_from_current_state = (
        g_manual_initialized &&
        g_current_context == ctx &&
        ctx->use_single_color == use_single_color
    );

    g_current_context = ctx;
    ctx->use_single_color = use_single_color;
    ctx->solution_count = 0;
    ctx->stop_requested = 0;

    if (!continue_from_current_state) {
        g_manual_initialized = 0;

        /* Initialize shapes */
        initShapes();

        /* Apply single color mode if requested */
        if (use_single_color) {
            int i;
            unsigned long int num = 5;
            for (i = 0; i < shapeNum; i++) {
                if (SHAPE[i][0] > num) {
                    SHAPE[i][0] = num;
                }
            }
            SHAPE[7][0] = 3;
        }

        /* Initialize solver state */
        init_solver_state();
    }
    
    /* Enable solution collection */
    g_collecting_solutions = 1;
    
    /* Run the recursive solver */
    solve_recursive();
    
    g_collecting_solutions = 0;
    return ctx->solution_count;
}

int solver_run_from_manual(SolverContext *ctx) {
    if (!ctx) return 0;
    return solver_run(ctx, ctx->use_single_color);
}

int solver_manual_reset(SolverContext *ctx, int use_single_color) {
    if (!ctx) return 0;

    g_current_context = ctx;
    ctx->use_single_color = use_single_color;

    initShapes();

    if (use_single_color) {
        int i;
        unsigned long int num = 5;
        for (i = 0; i < shapeNum; i++) {
            if (SHAPE[i][0] > num) {
                SHAPE[i][0] = num;
            }
        }
        SHAPE[7][0] = 3;
    }

    init_solver_state();
    g_manual_initialized = 1;
    return 1;
}

int solver_manual_place_shape(SolverContext *ctx, int shape_index, int board_x, int board_y) {
    return place_shape_for_context(ctx, shape_index, 1, board_x, board_y);
}

int solver_manual_remove_shape(SolverContext *ctx, int shape_index) {
    int rot;
    int rotation_count;

    if (!ctx || shape_index < 0 || shape_index >= shapeNum) return 0;
    if (!g_manual_initialized || g_current_context != ctx) return 0;

    rotation_count = (int)SHAPE[shape_index][0];
    for (rot = 1; rot < rotation_count; rot++) {
        int pos = g_shape_pos[shape_index][rot];
        if (pos >= 0) {
            return remove_shape(shape_index, rot, pos);
        }
    }

    return 0;
}

SolverBoard solver_manual_get_board(SolverContext *ctx) {
    if (!ctx) return 0;
    if (!g_manual_initialized || g_current_context != ctx) return 0;
    return (SolverBoard)board;
}

int solver_manual_get_used_shape(SolverContext *ctx, int shape_index) {
    if (!ctx) return -1;
    if (!g_manual_initialized || g_current_context != ctx) return -1;
    if (shape_index < 0 || shape_index >= shapeNum) return -1;
    return g_used_shapes[shape_index];
}

int solver_manual_get_shape_pos(SolverContext *ctx, int shape_index, int rot_index) {
    if (!ctx) return -2;
    if (!g_manual_initialized || g_current_context != ctx) return -2;
    if (shape_index < 0 || shape_index >= shapeNum) return -2;
    if (rot_index < 0 || rot_index >= maxRotNum) return -2;
    return g_shape_pos[shape_index][rot_index];
}

int solver_reset_board_state(SolverContext *ctx, int use_single_color) {
    return solver_manual_reset(ctx, use_single_color);
}

int solver_place_shape(SolverContext *ctx, int shape_index, int board_x, int board_y) {
    return solver_manual_place_shape(ctx, shape_index, board_x, board_y);
}

int solver_place_shape_rot(SolverContext *ctx, int shape_index, int rot_index, int board_x, int board_y) {
    return place_shape_for_context(ctx, shape_index, rot_index, board_x, board_y);
}

int solver_remove_shape(SolverContext *ctx, int shape_index) {
    return solver_manual_remove_shape(ctx, shape_index);
}

SolverBoard solver_get_board_state(SolverContext *ctx) {
    return solver_manual_get_board(ctx);
}

int solver_get_used_shape_state(SolverContext *ctx, int shape_index) {
    return solver_manual_get_used_shape(ctx, shape_index);
}

int solver_get_shape_pos_state(SolverContext *ctx, int shape_index, int rot_index) {
    return solver_manual_get_shape_pos(ctx, shape_index, rot_index);
}

int solver_get_shape_rotation_count(int shape_index) {
    if (shape_index < 0 || shape_index >= shapeNum) return 0;
    if (SHAPE[shape_index][0] <= 1) return 0;
    return (int)SHAPE[shape_index][0] - 1;
}

uint32_t solver_get_shape_rotation_bits(int shape_index, int rot_index) {
    int rotation_count;
    if (shape_index < 0 || shape_index >= shapeNum) return 0U;
    rotation_count = (int)SHAPE[shape_index][0];
    if (rot_index < 1 || rot_index >= rotation_count) return 0U;
    return (uint32_t)SHAPE[shape_index][rot_index];
}

int solver_get_globals(SolverContext *ctx, SolverGlobals *out_globals) {
    int i;
    int j;

    if (!ctx || !out_globals) return 0;
    if (g_current_context != ctx) return 0;

    out_globals->board = (SolverBoard)board;

    for (i = 0; i < SOLVER_SHAPE_COUNT; i++) {
        out_globals->used_shapes[i] = g_used_shapes[i];
        for (j = 0; j < SOLVER_MAX_ROTATIONS; j++) {
            out_globals->shape_pos[i][j] = g_shape_pos[i][j];
        }
    }

    return 1;
}

void solver_request_stop(SolverContext *ctx) {
    if (!ctx) return;
    ctx->stop_requested = 1;
}

int solver_was_stopped(SolverContext *ctx) {
    if (!ctx) return 0;
    return ctx->stop_requested ? 1 : 0;
}

int solver_get_solution_count(SolverContext *ctx) {
    if (!ctx) return 0;
    return ctx->solution_count;
}

SolverSolution* solver_get_solution(SolverContext *ctx, int index) {
    if (!ctx || index < 0 || index >= ctx->solution_count) {
        return NULL;
    }
    return &ctx->solutions[index];
}

char solver_get_shape_letter(int shape_index) {
    if (shape_index < 0 || shape_index >= shapeNum) return '?';
    return shapeLetter[shape_index];
}

int solver_get_board_cell(SolverBoard board, int x, int y) {
    if (x < 0 || x >= SOLVER_BOARD_WIDTH || y < 0 || y >= SOLVER_BOARD_HEIGHT) {
        return -1;
    }

    int pos = y * SOLVER_BOARD_WIDTH + x;
    uint64_t mask = 0x8000000000000000ULL >> pos;

    return (board & mask) ? 1 : 0;
}

int solver_get_board_cell_at_pos(SolverBoard board, int pos) {
    if (pos < 0 || pos >= SOLVER_BOARD_SIZE) return -1;

    uint64_t mask = 0x8000000000000000ULL >> pos;
    if (board & mask) return 1;  /* Occupied */
    return 0;  /* Empty */
}

int solver_get_solution_cell_shape(SolverSolution *sol, int x, int y) {
    int i;
    int pos;
    uint64_t cell_mask;

    if (!sol || x < 0 || x >= SOLVER_BOARD_WIDTH || y < 0 || y >= SOLVER_BOARD_HEIGHT) {
        return -1;
    }

    pos = y * SOLVER_BOARD_WIDTH + x;
    cell_mask = 0x8000000000000000ULL >> pos;

    for (i = 0; i < SOLVER_SHAPE_COUNT; i++) {
        int rot;
        int shape_pos;
        uint64_t aligned_shape;

        rot = get_shape_rotation_for_solution(sol, i);
        if (rot < 1) {
            continue;
        }

        shape_pos = sol->shape_pos[i];
        if (shape_pos < 0) {
            continue;
        }

        aligned_shape = 0;
        if (!pad_shape(i, rot, shape_pos, &aligned_shape)) {
            continue;
        }

        if (aligned_shape & cell_mask) {
            return i;
        }
    }

    return -1;
}

void solver_solution_to_ascii(SolverSolution *sol, char *buffer) {
    if (!sol || !buffer) return;

    char board_chars[SOLVER_BOARD_SIZE];
    memset(board_chars, '-', SOLVER_BOARD_SIZE);

    for (int y = 0; y < SOLVER_BOARD_HEIGHT; y++) {
        for (int x = 0; x < SOLVER_BOARD_WIDTH; x++) {
            int shape_idx = solver_get_solution_cell_shape(sol, x, y);
            if (shape_idx >= 0 && shape_idx < SOLVER_SHAPE_COUNT) {
                board_chars[y * SOLVER_BOARD_WIDTH + x] = shapeLetter[shape_idx];
            }
        }
    }

    /* Format with newlines */
    int idx = 0;
    for (int i = 0; i < SOLVER_BOARD_SIZE; i++) {
        buffer[idx++] = board_chars[i];
        if ((i + 1) % SOLVER_BOARD_WIDTH == 0) {
            buffer[idx++] = '\n';
        }
    }
    buffer[idx] = '\0';
}

void solver_cleanup(SolverContext *ctx) {
    if (!ctx) return;
    
    if (ctx->solutions) {
        free(ctx->solutions);
    }
    free(ctx);
    g_current_context = NULL;
}

/* Local helper functions */

static void init_solver_state(void) {
    int i, j;

    /* Initialize usedShapes */
    for (i = 0; i < shapeNum; i++) {
        g_used_shapes[i] = 0;
    }

    /* Initialize shapePos */
    for (i = 0; i < shapeNum; i++) {
        for (j = 0; j < maxRotNum; j++) {
            g_shape_pos[i][j] = -1;
        }
    }

    /* Initialize board */
    board = 0x0000000000000000ULL;
}

static void collect_solution(void) {
    if (!g_collecting_solutions || !g_current_context) return;

    if (g_current_context->solution_count >= g_current_context->max_solutions) {
        return;  /* Reached max solutions */
    }

    SolverSolution *sol = &g_current_context->solutions[g_current_context->solution_count];
    sol->board = board;

    for (int i = 0; i < SOLVER_SHAPE_COUNT; i++) {
        int found_rot = -1;
        int found_pos = -1;
        int rotation_count = (int)SHAPE[i][0];

        for (int rot = 1; rot < rotation_count; rot++) {
            if (g_shape_pos[i][rot] >= 0) {
                found_rot = rot;
                found_pos = g_shape_pos[i][rot];
                break;
            }
        }

        sol->shape_pos[i] = found_pos;
        sol->shape_rot[i] = found_rot;
    }

    g_current_context->solution_count++;
}

static int get_next_pos(void) {
    uint64_t mask = 0x8000000000000000ULL;
    for (int i = 0; i < SOLVER_BOARD_SIZE; i++) {
        if (!(board & mask)) return i;
        mask = mask >> 1;
    }
    return -1;
}

static int get_ul_corner(int shape, int rot) {
    unsigned int mask = 0x80000000;
    for (int i = 0; i < 25; i++) {
        if (SHAPE[shape][rot] & mask) return i;
        mask = mask >> 1;
    }
    return 0;
}

static int get_longest_shape_row(int shape, int rot) {
    unsigned int mask = 0x80000000;
    int rowLength = 0;
    
    for (int i = 0; i < 5; i++) {
        int tmp = 0;
        for (int j = 1; j <= 5; j++) {
            if (SHAPE[shape][rot] & mask) {
                tmp = j;
            }
            mask = mask >> 1;
        }
        if (tmp > rowLength) rowLength = tmp;
    }
    return rowLength;
}

static int pad_shape(int shape, int rot, int pos, unsigned long long int *aligned_shape) {
    if (pos < 0 || pos >= SOLVER_BOARD_SIZE) {
        *aligned_shape = 0;
        return 0;
    }

    *aligned_shape = 0x0000000000000000ULL;
    uint64_t bit = 0x8000000000000000ULL >> pos;
    unsigned int mask = 0x80000000;
    int shifts = pos;
    
    for (int i = 0; i < 5; i++) {
        for (int j = 0; j < 5; j++) {
            if (SHAPE[shape][rot] & mask) {
                if (shifts >= SOLVER_BOARD_SIZE) {
                    return 0;
                }
                *aligned_shape = *aligned_shape | bit;
            }
            bit = bit >> 1;
            shifts++;
            mask = mask >> 1;
        }
        bit = bit >> 5;
        shifts += 5;
    }

    return 1;
}

static int can_place_shape(int shape, int rot, int pos, unsigned long long int *aligned_shape) {
    /* Check if shape is already used */
    if (g_used_shapes[shape]) return 0;
    if (pos < 0 || pos >= SOLVER_BOARD_SIZE) return 0;
    
    /* Check if longest row can fit to end of board */
    if (get_longest_shape_row(shape, rot) > (10 - (pos % 10))) return 0;
    
    /* Pad shape to board position */
    if (!pad_shape(shape, rot, pos, aligned_shape)) return 0;
    
    /* Check for wrap-around (off-board) */
    if (*aligned_shape & 0x0fULL) return 0;
    
    /* Check for collision */
    if (board & *aligned_shape) return 0;
    
    return 1;
}

static int place_shape(int shape, int rot, int pos) {
    unsigned long long int aligned_shape = 0;
    
    if (!can_place_shape(shape, rot, pos, &aligned_shape)) return 0;

    board = board | aligned_shape;
    g_used_shapes[shape]++;
    g_shape_pos[shape][rot] = pos;
    return 1;
}

static int remove_shape(int shape, int rot, int pos) {
    if (!g_used_shapes[shape]) return 0;

    unsigned long long int aligned_shape = 0;
    if (!pad_shape(shape, rot, pos, &aligned_shape)) return 0;
    
    if (!(board & aligned_shape)) return 0;

    board = board & ~aligned_shape;
    g_used_shapes[shape]--;
    g_shape_pos[shape][rot] = -1;
    return 1;
}

static void solve_recursive(void) {
    if (g_current_context && g_current_context->stop_requested) {
        return;
    }

    /* Check if board is full */
    if (board == 0xfffffffffffffff0ULL) {
        collect_solution();
        return;
    }
    
    for (int next_shape = 0; next_shape < shapeNum; next_shape++) {
        if (g_current_context && g_current_context->stop_requested) {
            return;
        }

        int rotation_count = (int)SHAPE[next_shape][0];
        for (int next_rot = 1; next_rot < rotation_count; next_rot++) {
            if (g_current_context && g_current_context->stop_requested) {
                return;
            }

            if (g_used_shapes[next_shape]) continue;

            int next_pos = get_next_pos() - get_ul_corner(next_shape, next_rot);

            if (next_shape > -1 && next_pos > -1 && place_shape(next_shape, next_rot, next_pos)) {
                solve_recursive();
                remove_shape(next_shape, next_rot, next_pos);
            }
        }
    }
}

static int get_shape_rotation_for_solution(const SolverSolution *sol, int shape_index) {
    int rot;

    if (!sol || shape_index < 0 || shape_index >= SOLVER_SHAPE_COUNT) {
        return -1;
    }

    rot = sol->shape_rot[shape_index];
    if (rot >= 1 && rot < (int)SHAPE[shape_index][0]) {
        return rot;
    }

    return -1;
}

static int place_shape_for_context(SolverContext *ctx, int shape_index, int rot, int board_x, int board_y) {
    int pos;
    int rotation_count;
    int old_rot = -1;
    int old_pos = -1;

    if (!ctx || shape_index < 0 || shape_index >= shapeNum) return 0;
    if (board_x < 0 || board_x >= SOLVER_BOARD_WIDTH || board_y < 0 || board_y >= SOLVER_BOARD_HEIGHT) return 0;

    if (!g_manual_initialized || g_current_context != ctx) {
        if (!solver_manual_reset(ctx, ctx->use_single_color)) return 0;
    }

    rotation_count = (int)SHAPE[shape_index][0];
    if (rot < 1 || rot >= rotation_count) return 0;

    pos = (board_y * SOLVER_BOARD_WIDTH + board_x) - get_ul_corner(shape_index, rot);

    /* In manual mode, placing an already-used shape should move it. */
    if (g_used_shapes[shape_index]) {
        int r;
        for (r = 1; r < rotation_count; r++) {
            if (g_shape_pos[shape_index][r] >= 0) {
                old_rot = r;
                old_pos = g_shape_pos[shape_index][r];
                break;
            }
        }

        if (old_rot < 0 || old_pos < 0) {
            return 0;
        }

        if (old_rot == rot && old_pos == pos) {
            return 1;
        }

        if (!remove_shape(shape_index, old_rot, old_pos)) {
            return 0;
        }

        if (place_shape(shape_index, rot, pos)) {
            return 1;
        }

        /* Restore previous placement if move target is invalid. */
        (void)place_shape(shape_index, old_rot, old_pos);
        return 0;
    }

    return place_shape(shape_index, rot, pos);
}
