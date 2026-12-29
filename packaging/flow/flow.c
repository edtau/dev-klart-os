/* KLART Flow 0.1.0. Original generative stereo synthesizer.
 * No sound files, network, GPU or allocation in the render loop.
 * One engine per playing sequence. All durations in seconds unless noted. */
#include <stdint.h>
#include <stdlib.h>
#include <math.h>
#define SR 48000
#define N 4096
#define TAU 6.283185307179586
#define DELAY 48000
#define VOICES 32
enum { PAD, GLASS, BASS, GLOW };
typedef struct {
    double phase, inc, bend, env, attack, sustain, decay, gain, pan, colour;
    int type;
} Voice;

typedef struct {
    uint32_t rand;
    int d0, d1, mode, tonic, chord, progression, motif, sparse, step, write, next;
    double clock, tempo, energy, depth, shade, bass, volume, rhythm, slow;
    double kick, kphase, hat, snare, noise, hp, air, memory[2];
    float table[N+1], delay[2][DELAY], room[4][7000], lp[4];
    int p[4];
    Voice v[VOICES];
} Engine;

static uint32_t roll(Engine *e) {
    uint32_t x=e->rand;
    x^=x<<13; x^=x>>17; x^=x<<5;
    return e->rand=x;
}
static inline double wave(Engine *e,double phase) {
    double pos=phase*N;
    int i=(int)pos;
    double f=pos-i;
    i&=N-1;
    return e->table[i]+f*(e->table[i+1]-e->table[i]);
}
static inline double clip(double x) {return x/(1+fabs(x)*.68);}

Engine *flow_new(uint32_t seed,int mode,double tempo,double energy,double depth,double shade,double bass) {
    if(mode<0 || mode>4) return NULL;
    Engine *e=calloc(1,sizeof *e);
    if(!e) return NULL;
    e->rand=seed?seed:13;
    e->mode=mode; e->tonic=34+(roll(e)%7);
    e->d0=(int)(SR*45./tempo); e->d1=(int)(SR*30./tempo);
    e->progression=roll(e)%4; e->motif=roll(e)%4;
    e->tempo=tempo; e->energy=energy; e->depth=depth; e->shade=shade; e->bass=bass;
    for(int i=0;i<=N;i++) e->table[i]=sin(i*TAU/N);
    return e;
}
void flow_free(Engine *e) { free(e); }

static void note(Engine *e,int type,double midi,double gain,double pan,double attack,double hold,double decay) {
    int index=0;
    for(int i=0;i<VOICES;i++) {
        if(e->v[i].gain==0) {index=i; break;}
        if(e->v[i].gain*e->v[i].env<e->v[index].gain*e->v[index].env) index=i;
    }
    Voice *v=&e->v[index];
    *v=(Voice){.type=type,.inc=440.*exp2((midi-69)/12.)/SR,.gain=gain,.pan=pan,
        .attack=1./(SR*attack),.sustain=hold*SR,.decay=exp(-1./(SR*decay)),
        .bend=(roll(e)%1000)*.001,.colour=.82+.00035*(roll(e)%1000)};
}
/* Scale degrees relative to a minor tonic. Upper voices are folded for
 * smooth movement. The bass alternates between roots, fifths and octaves. */
static const int harmony[6][5]={
    {0,3,7,10,14},{-4,0,3,7,10},{3,7,10,14,17},
    {-2,2,5,8,12},{-5,-2,2,5,8},{5,8,12,15,19}
};
static const int cycles[4][8]={
    {0,1,2,3,0,1,5,4},{0,4,1,3,0,2,5,3},
    {0,2,1,5,0,4,1,1},{0,5,1,3,0,2,1,4}
};
static const int hooks[4][8]={
    {0,2,3,1,4,2,1,2},{2,1,0,2,3,1,2,4},
    {4,2,0,3,1,2,0,1},{1,3,2,4,3,0,2,1}
};
static void sequence(Engine *e) {
    int s=e->step%16, bar=e->step/16, mode=e->mode;
    double beat=60./e->tempo, energy=e->energy;
    int bars=(mode==1 || mode==3)?1:2;
    if(s==0 && bar%8==0) {
        e->motif=(e->motif+1+roll(e)%3)%4;
        e->sparse=bar && (bar/8)%4==3;
        if(bar%16==0) e->progression=(e->progression+1+roll(e)%3)%4;
    }
    if(!s && bar%bars==0) {
        e->chord=cycles[e->progression][(bar/bars)%8];
        const int *c=harmony[e->chord];
        for(int i=0;i<5;i++){
            int pitch=e->tonic+12+c[i];
            if(pitch<48) pitch+=12;
            note(e,PAD,pitch,.051-i*.004,(i%2?.62:-.62),beat*.65,
                 beat*(4*bars-.97),beat*.85);
        }
        note(e,GLOW,e->tonic+24+c[2],.039,.18,beat*.33,beat,beat*1.7);
    }
    const int *c=harmony[e->chord];
    int root=e->tonic+c[0];
    if(root<29) root+=12;
    int soft=mode==4;
    if(!soft && ((!s || s==8) || (s%4==0 && (mode==1 || (mode==0 && !e->sparse))) ||
         (s==10 && (mode==3 || (mode==2 && bar%2))) || (s==14 && mode==1 && bar%4==3))) {
        e->kick=.16+.18*energy; e->kphase=0;
    }
    if(!soft && (s==4 || s==12) && !e->sparse) e->snare=.038+.075*energy;
    if(!soft && (s%4==2 || ((roll(e)%100)<energy*35 && !e->sparse))) {
        e->hat=(s%4==2?.048:.019)*(.44+energy)*(mode==2?.62:1);
    }
    int drive=mode==1;
    if(soft || e->sparse) {
        if(!s) note(e,BASS,root,.125,0,.1,beat*3.1,beat*.45);
    } else {
        static const int masks[4]={0x4449,0x4444,0x0441,0x2491};
        if((masks[mode]>>s)&1) {
            int pitch=root;
            if(s==14 && bar%2) pitch+=7;
            else if(s && roll(e)%9==0) pitch+=12;
            note(e,BASS,pitch,.19,0,.008,beat*(drive?.26:.37),beat*.11);
        }
    }
    static const int arps[5]={0x4949,0x5555,0x4081,0x5295,0x0101};
    if((arps[mode]>>s)&1) {
        int idx=hooks[e->motif][(s/2+bar%2*4)%8];
        int pitch=e->tonic+c[idx]+24;
        if(pitch<58) pitch+=12;
        if(mode==3 && (roll(e)%5==0)) pitch+=12;
        int skip=(soft?18:9)+(int)(25*(1-energy))+(e->sparse?33:0);
        if(s==0 || (int)(roll(e)%100)>=skip)
            note(e,GLASS,pitch,(.065+.032*energy)*(s?.76:1),((int)(roll(e)%120)-60)/100.,
                 soft?.08:.007,0,beat*(soft?1.1:(drive?.24:.42)));
    }
    if(!s && bar%4==2) note(e,GLOW,e->tonic+c[1]+36,.025,-.46,.31,beat,.58);
    e->step=(e->step+1)%1048576;
}
/* Interleaved float stereo. Ramps suppress clicks when moving controls. */
void flow_render(Engine *e,float *out,int frames,double tempo,double energy,
                 double depth,double shade,double bass,double volume) {
    int d0=e->d0, d1=e->d1;
    if(d0>=DELAY) d0=DELAY-1;
    if(d1>=DELAY) d1=DELAY-1;
    for(int i=0;i<frames;i++) {
        if(e->clock<=0) {sequence(e);e->clock+=SR*15./e->tempo;}
        e->clock--;
        e->tempo+=(tempo-e->tempo)*.000028;
        e->energy+=(energy-e->energy)*.0001;
        e->shade+=(shade-e->shade)*.0001;
        e->depth+=(depth-e->depth)*.0001;
        e->bass+=(bass-e->bass)*.0001;
        e->volume+=(volume-e->volume)*.001;
        e->rhythm+=e->tempo/(60.*SR);
        e->rhythm-=(int)e->rhythm;
        e->slow+=.073/SR; e->slow-=(int)e->slow;
        double l=0,r=0,b=0;
        for(int j=0;j<VOICES;j++){
            Voice *v=e->v+j;
            if(!v->gain) continue;
            if(v->attack) {
                v->env+=v->attack;
                if(v->env>=1) {v->env=1; v->attack=0;}
            } else if(v->sustain>0) v->sustain--;
            else {v->env*=v->decay;if(v->env<.00075) {v->gain=0;continue;}}
            double p=v->phase, x=wave(e,p), a=v->gain*v->env;
            v->phase+=v->inc;
            v->phase-=(int)v->phase;
            if(v->type==BASS) {
                b+=a*(x+.29*wave(e,p*2)+.18*wave(e,p*3));continue;
            }
            if(v->type==GLASS) {
                x+=v->env*e->shade*v->colour*(.72*wave(e,p*2)+.47*wave(e,p*3)+.21*wave(e,p*5));
            } else {
                v->bend+=v->inc*.0023;
                v->bend-=(int)v->bend;
                x=.77*x+.54*wave(e,p+v->bend)+e->shade*.33*wave(e,p*2);
                if(v->type==GLOW) x*=.7+.3*wave(e,2*e->slow+v->bend);
            }
            l+=x*a*(1-v->pan); r+=x*a*(1+v->pan);
        }
        double pulse=1-e->depth*(.13+.095*wave(e,e->rhythm*2+.25)+.035*wave(e,e->rhythm*4+.25));
        double noise=roll(e)/2147483648.-1, high=noise-e->noise;
        e->noise=noise;
        e->air+=.31*(noise-e->air);
        double kit=0;
        if(e->kick>.00001) {
            e->kphase+=(49+118*e->kick*e->kick*e->kick*23)/SR;
            kit=e->kick*wave(e,e->kphase); e->kick*=.999714;
        }
        if(e->hat>.00001) {kit+=high*e->hat*(.3+e->shade);e->hat*=.99848;}
        if(e->snare>.00001) {kit+=e->snare*(e->air+.24*high);e->snare*=.99957;}
        double side=1-.96*e->kick;
        l*=pulse*side; r*=pulse*side;
        double a=e->delay[0][(e->write+DELAY-d0)%DELAY];
        double z=e->delay[1][(e->write+DELAY-d1)%DELAY];
        e->memory[0]+=.29*(a-e->memory[0]);e->memory[1]+=.29*(z-e->memory[1]);
        e->delay[0][e->write]=r+.34*e->memory[1];
        e->delay[1][e->write]=l+.34*e->memory[0];
        e->write=(e->write+1)%DELAY;
        l+=.26*e->memory[0];r+=.26*e->memory[1];
        const int len[4]={2381,3167,4093,5741};
        double sum=0;
        for(int j=0;j<4;j++) {
            e->lp[j]+=.28*(e->room[j][e->p[j]]-e->lp[j]);
            sum+=e->lp[j];
        }
        for(int j=0;j<4;j++) {
            e->room[j][e->p[j]]=.29*(j%2?l:r)+.76*(.5*sum-e->lp[j]);
            e->p[j]=(e->p[j]+1)%len[j];
        }
        l+=.4*(e->lp[0]+e->lp[2]); r+=.4*(e->lp[1]+e->lp[3]);
        double mono=kit+b*e->bass*1.65*side;
        out[2*i]=e->volume*clip(1.6*(l+mono));
        out[2*i+1]=e->volume*clip(1.6*(r+mono));
    }
}

/* Apply transport fades independently of the mix, including the final sample. */
void flow_pcm(int16_t *pcm,const float *a,const float *b,int n,double mix0,double mix1,double g0,double g1){
    for(int i=0;i<n;i++) {
        double f=(double)i/(n>1?n-1:1);
        double mix=mix0+(mix1-mix0)*f, g=g0+(g1-g0)*f;
        for(int ch=0;ch<2;ch++) {
            int k=2*i+ch;
            double x=(b? a[k]*(1-mix)+b[k]*mix : a[k])*g;
            pcm[k]=(int16_t)(32767*fmax(-.989,fmin(.989,x)));
        }
    }
}
