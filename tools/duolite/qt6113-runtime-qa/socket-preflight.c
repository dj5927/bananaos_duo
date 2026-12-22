#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>
static int bad(const char *step) { perror(step); return 78; }
int main(void) {
    char dir[]="/tmp/qt6113-qemu.XXXXXX";
    struct sockaddr_un sa={.sun_family=AF_UNIX};
    int svr=socket(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0);
    if (svr<0) return bad("AF_UNIX socket");
    if (!mkdtemp(dir)) return bad("mkdtemp");
    snprintf(sa.sun_path,sizeof(sa.sun_path),"%s/s",dir);
    int pair[2]={-1,-1}, f=-1, rc=78;
    if (bind(svr,(struct sockaddr*)&sa,sizeof(sa)) || listen(svr,1)) {
        bad("AF_UNIX bind/listen"); goto out;
    }
    if (socketpair(AF_UNIX,SOCK_STREAM|SOCK_CLOEXEC,0,pair)) {
        bad("AF_UNIX socketpair"); goto out;
    }
    f=memfd_create("qt6113-scm-fixture",MFD_CLOEXEC);
    if (f<0 || write(f,"x",1)!=1) { bad("memfd"); goto out; }
    union { struct cmsghdr align; char buf[CMSG_SPACE(sizeof(int))]; } ctrl={0};
    char byte='s';
    struct iovec iov={.iov_base=&byte,.iov_len=1};
    struct msghdr msg={.msg_iov=&iov,.msg_iovlen=1,.msg_control=ctrl.buf,.msg_controllen=sizeof(ctrl.buf)};
    struct cmsghdr *c=CMSG_FIRSTHDR(&msg);
    c->cmsg_level=SOL_SOCKET; c->cmsg_type=SCM_RIGHTS; c->cmsg_len=CMSG_LEN(sizeof(f));
    memcpy(CMSG_DATA(c),&f,sizeof(f));
    if (sendmsg(pair[0],&msg,0)!=1) { bad("sendmsg SCM_RIGHTS"); goto out; }
    memset(ctrl.buf,0,sizeof(ctrl.buf));
    if (recvmsg(pair[1],&msg,MSG_CMSG_CLOEXEC)!=1 || (msg.msg_flags&MSG_CTRUNC)) {
        bad("recvmsg SCM_RIGHTS"); goto out;
    }
    c=CMSG_FIRSTHDR(&msg);
    if (!c || c->cmsg_level!=SOL_SOCKET || c->cmsg_type!=SCM_RIGHTS || c->cmsg_len!=CMSG_LEN(sizeof(int))) goto out;
    int received=-1;
    memcpy(&received,CMSG_DATA(c),sizeof(received));
    char value=0;
    if (pread(received,&value,1,0)==1 && value=='x') rc=0;
    close(received);
out:
    if (f>=0) close(f);
    for (size_t i=0;i<2;++i) if (pair[i]>=0) close(pair[i]);
    close(svr); unlink(sa.sun_path); rmdir(dir);
    if (!rc) puts("QEMU_AARCH64_AF_UNIX_MEMFD_SCM_RIGHTS_OK");
    return rc;
}
