#include <stdlib.h>
#include <stdio.h>
#include <unistd.h>
#include "shapes.h"

int usedShapes[shapeNum];
int shapePos[shapeNum][maxRotNum];
int solutions=0;
int verbose=0;
int quiet=0;
int rotationNum=maxRotNum;
char asciiBoard[boardSize];
//= "------------------------------------------------------------";

#define BYTE 8
#define UNSINT (sizeof(unsigned int) * BYTE)
#define UNSLLINT (sizeof(unsigned long long int) * BYTE)

void resetAsciiBoard(void) {
  int i;
  for(i=0; i<boardSize; i++) asciiBoard[i] = '-';
}

void printThisBoard(unsigned long long int val) {
  unsigned int mask = 0x80000000;
  int i,j,k;

  resetAsciiBoard();

  // create ascii board
  for(i=0; i<shapeNum; i++) {
    //printf("processing shape %i of %i\n",i, shapeNum);
    for(j=1; j<SHAPE[i][0]; j++) {
      //printf("Processing rotation %i of %i\n",j, SHAPE[i][0]);
      if(shapePos[i][j] > -1) {
	//printf("In location %i\n", shapePos[i][j]);
	for(k=0; k<shapeSize; k++) {
	  //printf("Processing shape box %i mask=%x\n",k, mask);
	  if (SHAPE[i][j] & mask) {
	    asciiBoard[shapePos[i][j]+10*(k/5)+k%5] = shapeLetter[i];
	  }
	  mask = mask >> 1;
	}
	mask = 0x80000000;
      }
    }
  }

  for (i=0; i<boardSize; i++) {
    printf("%c", asciiBoard[i]);
    if ( i && (i+1)%10 == 0 ) printf("\n");
  }
}

void printBoard(void) {
  printThisBoard(board);
}
		       

void printShape(int shape, int rot) {
  unsigned int mask = 0x80000000;
  int i;

  for(i=0; i<shapeSize; i++) {
    if ( SHAPE[shape][rot] & mask ) printf("%c",shapeLetter[shape]);
    else printf("-");
    if ( i && (i+1)%5 == 0 ) printf("\n");
    mask = mask >> 1;
  }

}

void singleColor(void) {
  int i, num = 5;

  for(i=0; i<shapeNum; i++) {
    if (SHAPE[i][0] > num) {
      SHAPE[i][0] = num;
    }
  }

  // followng shapes must be handled manually
  SHAPE[7][0] = 3;
}

void initUsedShapes(void) {

  int i;

  // Set used shapes to -1, our key that it is not used
  for(i=0; i<shapeNum; i++) {
      usedShapes[i] = 0;
  }
}

void initShapePos(void) {
  int i,j;
  
  for(i=0; i<shapeNum; i++) {
    for(j=0; j<SHAPE[i][0]; j++) {
      shapePos[i][j] = -1;
    }
  }
}

int getNextPos(void) {

  unsigned long long int mask = 0x8000000000000000;
  int i;

  for(i=0; i<boardSize; i++) {
    if (!(board & mask) ) return i;
    mask = mask >> 1;
  }

  return -1;
}

int getLongestShapeRow(int shape, int rot) {

  unsigned int mask = 0x80000000;
  int i, j, tmp, rowLength=0;

  for(i=0; i<5; i++) {
    for(j=tmp=1; j<=5; j++) {
      if (SHAPE[shape][rot] & mask) {
	tmp=j;
      }
      mask = mask >> 1;
    }
    if (tmp>rowLength) rowLength=tmp;
  }
  return rowLength;
}

int getULCorner(int shape, int rot) {
  unsigned int mask = 0x80000000;
  int i;

  for(i=0; i<shapeSize; i++) {
    if (SHAPE[shape][rot] & mask) return i;
    mask = mask >> 1;
  }
  return 0;
}

// Calculates position for a shape at a specified location on the board with a specified orientation. 
// Takes a shape pattern and aligns it to the board starting at the given position, storing the result in
// allignedShape. Returns 1 if successful, 0 if the shape goes off the board.
int padShape(int shape, int rot, int pos, unsigned long long int* allignedShape) {
  // local vars
  *allignedShape = 0x0000000000000000;
  unsigned long long int bit = 0x8000000000000000;
  unsigned int mask = 0x80000000;
  unsigned char offboard = 0x0f;
  int i,j,shifts=pos;

  // first shift over the alligned shape to get to the right position
  bit = bit >> pos;

 // 5 rows
  for (i=0; i<5; i++) {

    // 5 cols
    for (j=0; j<5; j++) {

      // isolate this one bit and set it in alligned shape
      if (SHAPE[shape][rot] & mask) {
	if (shifts>=boardSize) return 0;
	*allignedShape = *allignedShape | bit;
      }
      // prepare for next bit
      bit = bit >> 1;
      shifts++;
      mask = mask >> 1;
    }

    // once the row is alligned, we waste 5 bits and repeat for the next row
    bit = bit >> 5;
    shifts += 5;
  }

  return 1;
}

int placeShape(int shape, int rot, int pos) {

  // local vars
  unsigned long long int allignedShape = 0x0000000000000000;
  unsigned char offboard = 0x0f;

  // if shape already used, stop here
  if (usedShapes[shape]) return 0;

  // if the longest of the shape rows can't fit to the end of the board, stop here
  if (getLongestShapeRow(shape,rot)>(10-(pos%10))) return 0;

  // allign shape on the board
  if (!padShape(shape, rot, pos, &allignedShape)) return 0;

  // check for off board condition
  if (allignedShape & offboard) return 0;

  // now that we have final shape perform placement and register as used and at what location
  if ( !(board & allignedShape) ) {
    board = board | allignedShape;
    usedShapes[shape]++;
    shapePos[shape][rot] = pos;
    return 1;
  }
   return 0;
}

int removeShape(int shape, int rot, int pos) {
  // local vars
  unsigned long long int allignedShape = 0x0000000000000000;
  unsigned char offboard = 0x0f;

  // if shape not used, stop here
  if (!usedShapes[shape]) return 0;

  // allign shape on the board
  if (!padShape(shape, rot, pos, &allignedShape)) return 0;

  // check for off board condition
  if ( (allignedShape & offboard) ) return 0;

  // now that we have final shape perform removal and unregister 
  if (board & allignedShape) {
    board = board & ~allignedShape;
    usedShapes[shape]--;
    shapePos[shape][rot] = -1;
    return 1;
  }
  
  return 0;
}

// Here is my algorithm with parallel int processing on the board
void runPlacement() {

  int nextPos;
  int i, j, nextShape, nextRot;

  if ( board == 0xfffffffffffffff0 ) {
    solutions++;

    if ( !quiet ) {
      printf("Found solution #%i...\n", solutions);
    }

    // if verbose mode, print solution as well
    if (verbose && !quiet) {
      printBoard();
      printf("\n\n");
    }
    return;
  }

  for(nextShape=0; nextShape<shapeNum; nextShape++) {
    for(nextRot=1; nextRot<SHAPE[nextShape][0]; nextRot++) {
    //for(nextRot=1; nextRot<3; nextRot++) {
      
      if(usedShapes[nextShape]) continue;
      nextPos=getNextPos() - getULCorner(nextShape,nextRot);
      
      // if everything worked, descend and redo for next position
      if (nextShape > -1 && nextPos > -1 && placeShape(nextShape, nextRot, nextPos)) {
	
	// running recursive placement
	runPlacement();
	
	// if we are here we are backing out of the recursion thus remove shape
	removeShape(nextShape, nextRot, nextPos);
      }
    }
  }
}
    
int main (int argc, char** argv) {
  //printf("Size of long,long %i\n", sizeof(long long int));

  // initialize global vars
  solutions=0;

  // Initialize all shapes
  initShapes();

  // Initialize used shape positions
  initShapePos();

  // Initialize used shapes
  initUsedShapes();

  // Process command line args
  char c;
  while( (c=getopt(argc, argv, "vnq")) != EOF ) {
    switch(c) {
    case 'v':
      verbose = 1;
      break;
    case 'n':
      singleColor();
      break;
    case 'q':
      quiet = 1;
      break;
    case '?':
      printf("Usage is:\n");
      printf("\t-v\t\t-- verbose mode (prints all solutions)\n");
      printf("\t-n\t\t-- run only one color\n");
      printf("\t-q\t\t-- quiet mode\n");
      exit(0);
    }
  }

  // run placement
  runPlacement();

  printf("Number of solutions is %i\n", solutions);

}
