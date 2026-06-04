puzzle: solve

solve: solve.c shapes.h
	gcc solve.c -o solve

lnx: solve.c shapes.h
	gcc solve.c -o solve_lnx
