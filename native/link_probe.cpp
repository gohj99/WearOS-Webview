// SPDX-License-Identifier: GPL-3.0-only
#include <dlfcn.h>
#include <stdio.h>
#include <unistd.h>
#include <signal.h>
#include <stdlib.h>
#include <sys/wait.h>

int main(int argc, char** argv) {
  if (argc>=4 && __builtin_strcmp(argv[1],"--run")==0) {
    int seconds=atoi(argv[2]);
    if (seconds<1 || seconds>90) return 2;
    pid_t child=fork();
    if (child<0) { perror("FAIL fork preflight"); return 2; }
    if (child==0) {
      if (setpgid(0,0)!=0) { perror("FAIL isolate preflight process"); _exit(126); }
      execv(argv[3],argv+3); perror("FAIL exec preflight"); _exit(127);
    }
    setpgid(child,child);
    for (int tick=0;tick<seconds*10;tick++) {
      int status;
      pid_t result=waitpid(child,&status,WNOHANG);
      if (result==child) return WIFEXITED(status)?WEXITSTATUS(status):128+WTERMSIG(status);
      if (result<0) return 2;
      usleep(100000);
    }
    kill(-child,SIGKILL); kill(child,SIGKILL); waitpid(child,nullptr,0);
    fprintf(stderr,"FAIL framework preflight timed out after %d seconds\n",seconds);
    return 124;
  }
  signal(SIGALRM, [](int) {
    const char message[]="FAIL native link preflight timed out\n";
    write(STDERR_FILENO,message,sizeof(message)-1);
    _exit(124);
  });
  alarm(20);
  if (argc != 3) { fprintf(stderr, "FAIL expected two bridge paths\n"); return 2; }
  for (int i=1;i<argc;i++) {
    void* h=dlopen(argv[i], RTLD_NOW | RTLD_LOCAL);
    if (!h) { fprintf(stderr,"FAIL dlopen %s: %s\n",argv[i],dlerror()); return 1; }
    if (!dlsym(h,"JNI_OnLoad")) { fprintf(stderr,"FAIL missing JNI_OnLoad: %s\n",argv[i]); return 1; }
    printf("PASS native linkage: %s\n",argv[i]);
    // Do not call JNI_OnLoad without a VM and provider ClassLoader. Do not
    // dlclose libhwui dependencies: their process lifetime may be intentional.
  }
  printf("PREFLIGHT_LINK_PASS bits=%zu page_size=%ld (root linker namespace only)\n",sizeof(void*)*8,sysconf(_SC_PAGESIZE));
  return 0;
}
