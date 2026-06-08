CC = gcc
CFLAGS = -O2 -Wall -Wextra -fPIC

ifeq ($(OS),Windows_NT)
TARGET = pentomino_solver.dll
LDFLAGS = -shared
else
UNAME_S := $(shell uname -s)
ifeq ($(UNAME_S),Darwin)
TARGET = libpentomino_solver.dylib
LDFLAGS = -dynamiclib
else
TARGET = libpentomino_solver.so
LDFLAGS = -shared
endif
endif

.PHONY: all clean

all: $(TARGET)

$(TARGET): solver_api.o
	$(CC) $(LDFLAGS) -o $@ $^

solver_api.o: solver_api.c solver_api.h shapes.h
	$(CC) $(CFLAGS) -c solver_api.c -o solver_api.o

clean:
	rm -f solver_api.o pentomino_solver.dll libpentomino_solver.so libpentomino_solver.dylib
