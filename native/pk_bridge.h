#ifndef TSP_PK_BRIDGE_H
#define TSP_PK_BRIDGE_H
#include "LKH.h"
void PKInit(void);
int PKExpired(void);
void PKCandidates(void);
void PKPublish(const char *source);
GainType PKMergeProposal(GainType cost);
#endif
