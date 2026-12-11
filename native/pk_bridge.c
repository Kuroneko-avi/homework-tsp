/* Safe-boundary asynchronous bridge. All IPC filenames are relative ASCII;
 * the parent sets cwd using the OS's Unicode-capable subprocess API. */
#include "pk_bridge.h"
#include <stdint.h>
#ifdef _WIN32
#include <windows.h>
#else
#include <unistd.h>
#endif
static char Job[80];
static int Enabled, CandidateSeq, ProposalSeq, PublishSeq;
static double Deadline, BestFloat = DBL_MAX, NextStopCheck;
static int Stopped;
static int *Added;

static void Event(const char *kind, int seq, long count) {
    FILE *f = fopen("native_events.jsonl", "a");
    if (f) {
        fprintf(f,"{\"event\":\"%s\",\"seq\":%d,\"count\":%ld,\"trial\":%d,\"run\":%d,\"seconds\":%.9f}\n",
                kind,seq,count,Trial,Run,GetTime()-StartTime);
        fclose(f);
    }
}
static int AtomicReplace(const char *tmp, const char *target) {
#ifdef _WIN32
    return MoveFileExA(tmp,target,MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH)!=0;
#else
    return rename(tmp,target)==0;
#endif
}
void PKInit(void) {
    const char *id=getenv("TSP_PK_JOB");
    const char *seconds=getenv("TSP_PK_SECONDS");
    if (!id || strlen(id)>=sizeof(Job) || !seconds) return;
    strcpy(Job,id); Enabled=1; Deadline=GetTime()+atof(seconds);
    Event("bridge_started",0,0);
}
int PKExpired(void) {
    double now;
    FILE *f;
    if (!Enabled) return GetTime()-StartTime>=TimeLimit;
    if (Stopped) return 1;
    now=GetTime();
    if(now>=Deadline) return 1;
    if(now>=NextStopCheck) {
        NextStopCheck=now+0.05;
        if((f=fopen("stop.flag","r"))) {fclose(f);Stopped=1;}
    }
    return Stopped;
}
static FILE *Header(const char *path,const char *wanted,int *seq,int *count) {
    char magic[16],kind[24],id[80];int n;
    FILE *f=fopen(path,"r");
    if(!f)return NULL;
    if(fscanf(f,"%15s %23s %d %d %d %79s",magic,kind,&n,seq,count,id)!=6 ||
       strcmp(magic,"TSPPK1") || strcmp(kind,wanted) || strcmp(id,Job) || n!=Dimension || *seq<1) {
        fclose(f);return NULL;
    }
    return f;
}
static int End(FILE *f) {
    char tag[8];int c;
    if(fscanf(f,"%7s",tag)!=1 || strcmp(tag,"END"))return 0;
    do {c=fgetc(f);} while(c!=EOF && isspace(c));
    return c==EOF;
}
void PKCandidates(void) {
    FILE *f;int seq,count,i,valid=1;int *edges;long inserted=0;
    if(!Enabled || PKExpired())return;
    f=Header("candidates.msg","EDGES",&seq,&count);
    if(!f)return;
    if(seq<=CandidateSeq || count<0 || count>4*Dimension) {fclose(f);return;}
    edges=(int*)malloc((size_t)count*2*sizeof(int));
    for(i=0;i<count;i++) {
        if(fscanf(f,"%d %d",&edges[2*i],&edges[2*i+1])!=2 || edges[2*i]<0 || edges[2*i]>=Dimension ||
           edges[2*i+1]<0 || edges[2*i+1]>=Dimension || edges[2*i]==edges[2*i+1]) {valid=0;break;}
    }
    if(valid)valid=End(f);
    fclose(f);
    if(!valid) {free(edges);Event("rejected_edges",seq,count);return;}
    CandidateSeq=seq;
    if(!Added)Added=(int*)calloc((size_t)Dimension+1,sizeof(int));
    for(i=0;i<count;i++) {
        Node *a=&NodeSet[edges[2*i]+1],*b=&NodeSet[edges[2*i+1]+1];
        int c=C(a,b);
        /* Preserve classical candidates; add at most four learned edges per node. */
        if(Added[a->Id]<4) {int x=AddCandidate(a,b,c,0);Added[a->Id]+=x;inserted+=x;}
        if(Added[b->Id]<4) {int x=AddCandidate(b,a,c,0);Added[b->Id]+=x;inserted+=x;}
    }
    free(edges);Event("accepted_edges",seq,inserted);
}
void PKPublish(const char *source) {
    Node *t;int i,*route;unsigned char *seen;double length=0;FILE *f;
    if(!Enabled || PKExpired() || Dimension!=DimensionSaved || ProblemType!=TSP)return;
    route=(int*)malloc((size_t)Dimension*sizeof(int));seen=(unsigned char*)calloc((size_t)Dimension,1);
    t=FirstNode;
    for(i=0;i<Dimension;i++) {
        int id=t->Id-1;
        if(id<0 || id>=Dimension || seen[id]) {free(route);free(seen);Event("invalid_native_tour",0,i);return;}
        seen[id]=1;route[i]=id;
        length+=hypot(t->X-t->Suc->X,t->Y-t->Suc->Y);t=t->Suc;
    }
    free(seen);
    if(t!=FirstNode || !isfinite(length) || length>=BestFloat || PKExpired()) {free(route);return;}
    f=fopen("native_best.tmp","w");
    if(!f) {free(route);return;}
    fprintf(f,"TSPPK1 TOUR %d %d %d %s\n",Dimension,PublishSeq+1,Dimension,Job);
    for(i=0;i<Dimension;i++)fprintf(f,"%d%c",route[i],i+1==Dimension?'\n':' ');
    fprintf(f,"END\n");fclose(f);free(route);
    if(!PKExpired() && AtomicReplace("native_best.tmp","native_best.msg")) {
        BestFloat=length;PublishSeq++;Event(source,PublishSeq,Dimension);
    }
}
GainType PKMergeProposal(GainType cost) {
    FILE *f;int seq,count,i,valid=1,*route;unsigned char *seen;GainType merged;
    if(!Enabled || PKExpired() || Dimension!=DimensionSaved || ProblemType!=TSP)return cost;
    f=Header("proposal.msg","TOUR",&seq,&count);if(!f)return cost;
    if(seq<=ProposalSeq || count!=Dimension) {fclose(f);return cost;}
    route=(int*)malloc((size_t)Dimension*sizeof(int));seen=(unsigned char*)calloc((size_t)Dimension,1);
    for(i=0;i<Dimension;i++) {
        if(fscanf(f,"%d",&route[i])!=1 || route[i]<0 || route[i]>=Dimension || seen[route[i]]) {valid=0;break;}
        seen[route[i]]=1;
    }
    if(valid) valid=End(f);
    fclose(f);
    free(seen);
    if(!valid) {free(route);Event("rejected_proposal",seq,0);return cost;}
    ProposalSeq=seq;
    for(i=0;i<Dimension;i++)NodeSet[route[i]+1].Next=&NodeSet[route[(i+1)%Dimension]+1];
    free(route);
    merged=MergeWithTour();
    Event("merged_proposal",seq,(long)(merged<cost));
    PKPublish("merged_tour");
    return merged;
}
