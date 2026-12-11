/* Cross-platform monotonic wall clock, deliberately not process CPU time. */
#ifdef _WIN32
#include <windows.h>
double GetTime(void) {
    LARGE_INTEGER t,f; QueryPerformanceCounter(&t);QueryPerformanceFrequency(&f);
    return (double)t.QuadPart/(double)f.QuadPart;
}
#else
#include <time.h>
double GetTime(void) {
    struct timespec t;clock_gettime(CLOCK_MONOTONIC,&t);
    return (double)t.tv_sec+(double)t.tv_nsec*1e-9;
}
#endif
