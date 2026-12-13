#include <stdint.h>
#include <string.h>
/* Minkowski sums of all convex-polygon pairs (CCW, int64 coords).
   A: concatenated coords (x,y), aoff[na+1] vertex offsets. same for B.
   out: concatenated coords; ooff[na*nb+1] vertex offsets (output).
   returns total vertices written, or -1 on overflow. */
static int cmp_start(const int64_t *P, int n){ /* index of bottom-most (then left-most) vertex */
    int b=0; for(int i=1;i<n;i++){ if(P[2*i+1]<P[2*b+1] || (P[2*i+1]==P[2*b+1] && P[2*i]<P[2*b])) b=i; } return b; }
static inline __int128 cr(int64_t ax,int64_t ay,int64_t bx,int64_t by){ return (__int128)ax*by-(__int128)ay*bx; }
long msum_batch(const int64_t*A,const int*aoff,int na,const int64_t*B,const int*boff,int nb,
                int64_t*out,int*ooff,long cap){
    long pos=0; int k=0; ooff[0]=0;
    for(int a=0;a<na;a++){
        const int64_t*P=A+2*aoff[a]; int n=aoff[a+1]-aoff[a];
        int sa=cmp_start(P,n);
        for(int b=0;b<nb;b++){
            const int64_t*Q=B+2*boff[b]; int m=boff[b+1]-boff[b];
            int sb=cmp_start(Q,m);
            if(pos+ (long)(n+m)>cap) return -1;
            int i=0,j=0;
            while(i<n||j<m){
                int64_t px=P[2*((sa+i)%n)],py=P[2*((sa+i)%n)+1];
                int64_t qx=Q[2*((sb+j)%m)],qy=Q[2*((sb+j)%m)+1];
                out[2*pos]=px+qx; out[2*pos+1]=py+qy; pos++;
                if(i>=n){ j++; continue; }
                if(j>=m){ i++; continue; }
                int64_t pex=P[2*((sa+i+1)%n)]-px, pey=P[2*((sa+i+1)%n)+1]-py;
                int64_t qex=Q[2*((sb+j+1)%m)]-qx, qey=Q[2*((sb+j+1)%m)+1]-qy;
                __int128 c=cr(pex,pey,qex,qey);
                if(c>0) i++; else if(c<0) j++; else {i++;j++;}
            }
            ooff[++k]=(int)pos;
        }
    }
    return pos;
}
