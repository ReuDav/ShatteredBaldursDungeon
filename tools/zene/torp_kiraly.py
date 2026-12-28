"""The Dwarf King remix: the original strings and choir over a new rhythm, plus a men's choir.

    python tools/zene/torp_kiraly.py <SPD music folder> <samples folder> <out.ogg> [soundfont.sf2]

The music is Lumine Thomas Haaristo's (Shattered Pixel Dungeon, GPLv3).  The
choir samples come from TimGM6mb.sf2 (GPL), all others are CC0.
"""
import sys,struct,warnings;warnings.simplefilter('ignore');from pathlib import Path;sys.path.insert(0,str(Path(__file__).resolve().parent))
import remix as R,lejegyzo as L,hangszerek as H,numpy as np
from szerzo import Orchestra,chord,melody
from scipy.signal import butter,sosfiltfilt,stft,istft
from scipy.ndimage import median_filter
from pathlib import Path
SR=44100;M=Path(sys.argv[1]);band=Orchestra(sys.argv[2])
PACE,UP,BPM=.86,-4,120;bpm=BPM*PACE;beat=60/bpm;BAR=4*beat
rng=np.random.default_rng(11)
def filt(x,lo=None,hi=None,o=2):
    if lo:x=sosfiltfilt(butter(o,lo,'high',fs=SR,output='sos'),x,axis=0)
    if hi:x=sosfiltfilt(butter(o,hi,'low',fs=SR,output='sos'),x,axis=0)
    return x.astype(np.float32)
def shelf(x,f,db):
    lo=filt(x,hi=f,o=1);return lo+(x-lo)*10**(db/20)
def harm(x,keep=.22):              # az eredeti dobjainak halkitasa
    out=[]
    for c in(0,1):
        f,t,S=stft(x[:,c],SR,nperseg=4096,noverlap=3072);A=np.abs(S)
        h=median_filter(A,(1,25));p=median_filter(A,(25,1));m=h**2/(h**2+p**2+1e-12)
        _,y=istft(S*(m+(1-m)*keep),SR,nperseg=4096,noverlap=3072);out.append(y[:len(x)])
    return np.stack(out,1).astype(np.float32)
SRC={}
def source(name,up):
    if (name,up) not in SRC:
        a=R.load(M/f'{name}.ogg',PACE,up);_,first=R.find_tempo(a,bpm);first=max(0,first) if name=='city_boss' else 0.
        a=a[int(first*SR):];h=filt(harm(a),lo=150)          # a regi basszus is kimegy, uj jon
        SRC[name,up]=shelf(h,1700,-7);
    return SRC[name,up]
def cut(name,b0,b1,up=UP):
    x=source(name,up);a,b=int(b0*BAR*SR),int(b1*BAR*SR);f=int(.05*SR);y=np.zeros((b-a+2*f,2),np.float32)
    s=max(0,a-f);z=x[s:min(len(x),b+f)];off=f-(a-s);y[off:off+len(z)]=z
    w=np.linspace(0,np.pi/2,2*f);y[:2*f]*=(np.sin(w)**2)[:,None];y[-2*f:]*=(np.cos(w)**2)[:,None];return y,f
# --- ferfikorus -----------------------------------------------------------
def sf2():
    d=open(sys.argv[4] if len(sys.argv)>4 else '/usr/share/sounds/sf2/TimGM6mb.sf2','rb').read();i=d.index(b'smpl');base=i+8;s=d.index(b'shdr');n=struct.unpack('<I',d[s+4:s+8])[0];out=[]
    for x in range(s+8,s+8+n,46):
        r=struct.unpack('<20sIIIIIBbHH',d[x:x+46]);nm=r[0].split(b'\0')[0].decode('latin1')
        if nm in('Choir-D#21','Choir-A21','Choir-D#31','Choir-A31'):
            a,e,l0,l1,rate=r[1:6];w=np.frombuffer(d[base+2*a:base+2*e],np.int16).astype(np.float32)/32768
            seg=w[l0-a:l1-a];step=H.NAMES[nm[6].lower()]+('#' in nm)
            full=np.concatenate([w[:l0-a]]+[seg]*max(2,int(14*rate/len(seg))));t=np.arange(int(len(full)*SR/rate)-2)*rate/SR
            y=np.interp(t,np.arange(len(full)),full).astype(np.float32);st=np.repeat(y[:,None],2,1)
            p=H._pitch(st,step,range(1,6));out.append((p,y/H._weigh(st)*.1));print(nm,rate,len(seg)/rate,round(p,2))
    return out
VOX=sf2()
def sing(track,at,length,pitch,power,men=6,hard=False):
    """Egy szolam: tobb enekes, kicsit mas hanggal, idovel es hellyel."""
    for k in range(men):
        order=sorted(VOX,key=lambda v:abs(v[0]-pitch+rng.normal(0,2.2)));p,y=order[0]
        n=int((length*beat+.35)*SR);t=np.arange(n)/SR
        cents=rng.normal(0,9)+7*np.sin(2*np.pi*(4.6+rng.normal(0,.4))*t+rng.uniform(0,6))*np.minimum(1,t/.6)
        if hard:cents-=90*np.exp(-t/.05)
        rate=2**((pitch-p+cents/100)/12);pos=np.cumsum(rate)+rng.uniform(.02,.5)*SR;pos=pos%(len(y)-2);i=pos.astype(int);w=y[i]+(y[i+1]-y[i])*(pos-i)
        a=int((.035 if hard else .16)*SR);r=int(.32*SR);w[:a]*=np.linspace(0,1,a)**1.3;w[-r:]*=np.linspace(1,0,r)**1.5
        if hard:w*=.55+.75*np.exp(-t/.28)
        pan=.12+.76*(k+.5)/men;s=np.stack([w*np.cos(pan*np.pi/2),w*np.sin(pan*np.pi/2)],1)*1.41
        track.add(at*beat+rng.normal(0,.016)-(.02 if hard else .07),s.astype(np.float32),power/men**.5)
def near(pc,a): return round(a)+(pc-round(a)+6)%12-6
# --- felepites -------------------------------------------------------------
LOOP='Cm Cm Fm Fm Eb Eb Ab Ab,Db'.split()
FIN='Cm Cm Ab Ab G G Cm Cm Cm Cm Ab Ab G G Cm Cm'.split()
# (forras, elso utem, utemek, akkordok, hangnem, eredeti szintje dB, dob, basszus, korus, ellenszolam)
FORM=[('city_boss',0,8,LOOP,0,-7,'halk','alap',.30,None),
 ('city_boss',16,16,LOOP*2,0,-1.5,'war','uj',0,None),
 ('city_boss',32,16,LOOP*2,0,-2,'war','uj',.18,'csello'),
 ('city_boss_finale',0,16,FIN,0,-2,'war','eredeti',.35,None),
 ('city_boss',0,16,LOOP*2,0,-5,'kez','alap',.42,'bracsa'),
 ('city_boss',24,8,LOOP,0,-1.5,'war','uj',.30,None),('city_boss',40,8,LOOP,0,-1.5,'war','uj',.45,'kurt'),
 ('city_boss_finale',0,16,FIN,0,-2,'nagy','eredeti',.95,None),
 ('city_boss_finale',16,16,FIN,1,-2.5,'nagy','eredeti',1.35,'harsona'),
 ('city_boss',40,8,'Cm Cm Fm Fm Ab G Cm Cm'.split(),0,-4,'zaro','uj',1.5,None)]
total=sum(f[2] for f in FORM);n=int(round(total*BAR*SR));print(total,'ütem',round(n/SR),'mp')
T={k:R.Track(n) for k in('eredeti','dob','basszus','korus','ellen')}
LINE=melody('g3:3 ab3:1 | g3:2 eb3:2 | ab3:3 c4:1 | c4:2 ab3:2 | bb3:3 g3:1 | eb4:2 bb3:2 | c4:3 bb3:1 | ab3:2 f3:1 g3:1',4)
HIGH=melody('c4:4 | g4:3 eb4:1 | c4:4 | eb4:2 c4:2 | d4:4 | b3:3 d4:1 | eb4:4 | c4:4 | g4:4 | eb4:3 d4:1 | c4:4 | ab3:2 c4:2 | b3:4 | d4:3 f4:1 | eb4:4 | c4:4',4)
CH=None
def hit(name,at,p,g=1.):
    t=band.hits(name,True);T['dob'].add(at*beat+rng.normal(0,.004),t[rng.integers(len(t))],g*p**1.3*rng.normal(1,.05))
SHEET={k:L.transcribe(M/f'{k}.ogg',BPM) for k in('city_boss','city_boss_finale')}
bar=0
for idx,(src,b0,bars,ch,key,db,drums,bassmode,cho,line) in enumerate(FORM):
    y,f=cut(src,b0,b0+bars,UP+key);g=10**(db/20)
    if idx==0:y=filt(y,hi=1000)
    if drums=='zaro':            # a vegere csak a korus es a dob marad
        k=int(3.5*BAR*SR);h=int(.8*BAR*SR);y[k:k+h]*=np.linspace(1,0,h)[:,None];y[k+h:]=0
    T['eredeti'].add(bar*BAR-f/SR,y,g)
    up=UP+key
    for i in range(bars):
        at=(bar+i)*4;names=ch[i%len(ch)].split(',');fill=(i%8==7)
        for j,nm in enumerate(names):
            bpc,tones=chord(nm);span=4/len(names);s=at+j*span
            root=near((bpc+up)%12,33);
            # basszus
            if bassmode=='uj' and not (drums=='zaro' and i>=6):
                for st,l,o in((0,.7,0),(.75,.7,0),(1.5,.45,0),(2,.45,12),(2.5,.45,0),(3.25,.6,7)):
                    if st<span:
                        T['basszus'].add((s+st)*beat-.03,band['t_bogo'].play(root,l*beat,.8,i),1.);T['basszus'].add((s+st)*beat,band['csello_spic'].play(root+12+(o if o!=12 else 12),0,.7,i),.75)
            elif bassmode=='alap':
                T['basszus'].add(s*beat-.05,band['t_bogo'].play(root,span*beat,.6,i),.8);T['basszus'].add(s*beat-.05,band['t_csello'].play(root+12,span*beat,.5,i),.5)
            # korus: tartott akkord, mely fekves
            if cho:
                tone=[(t+up)%12 for t in tones];pit=[near(tone[0],40),near(tone[-1] if len(tone)>2 else tone[1],46),near(tone[0],51),near(tone[1],55)]
                for v,q in enumerate(pit): sing(T['korus'],s,span*.98,q,cho*(1.,.9,.95,.75)[v],6)
                if cho>.9:       # kialtott utemek
                    for st in(() if drums=='zaro' and i>=6 else (0,1.5,3) if i%2==0 else (0,1.5,2.5,3.25)):
                        if st<span:
                            for q in pit[:3]+[pit[2]+12-(0 if pit[2]<52 else 12)]: sing(T['korus'],s+st,.55,q,cho*.62,5,True)
        if bassmode=='eredeti':
            for s0,l,p,v in SHEET[src].bass:
                if (b0+i)*16<=s0<(b0+i)*16+16:
                    q=near((p+up)%12,33);a=at+(s0-(b0+i)*16)/4;T['basszus'].add(a*beat-.03,band['t_bogo'].play(q,l/4*beat,.85,i),1.);T['basszus'].add(a*beat-.03,band['t_csello'].play(q+12,l/4*beat,.75,i),.7)
        last=drums=='zaro' and i>=6
        # dobok: 3-3-2 luktetes, nem az eredeti kepe
        P={'halk':{'melydob':'6.........4.....'},'kez':{'melydob':'7.....5...6.....','tenyer':'..3...4...3..4.4','keret':'....5.......5...'},
           'war':{'nagydob':'9.....7...8.....','melydob':'8..6..7.8..6..75','ostob':'....7.......8..4','kong_t':'..4...4.4..4..4.'},
           'zaro':({'nagydob':'9...............'} if i in(6,) else {} if i>6 else {'nagydob':'9.....8...9.....','melydob':'9..7..8.9..7..88','ostob':'....9.......9..8','tam_a':'......6.....7.88'}),
           'nagy':{'nagydob':'9.....8...9...6.','melydob':'9..7..8.9..7..87','ostob':'....9.......9..6','tam_a':'......6.....7.77','kong_t':'4.4.4.4.4.4.4.44'}}[drums]
        if fill and drums in('war','nagy'):P={'nagydob':'9...............','melydob':'8..6..6.7.7.8899','tam_a':'....6...7...7.88','tam_f':'........6..6.7.7'}
        for d,row in P.items():
            for k,m in enumerate(row):
                if m!='.':hit(d,at+k/4,int(m)/9*(.8 if drums in('halk','kez') else 1))
    if drums in('nagy','zaro'):hit('gong',bar*4,.7,.8)
    if line:
        notes=(LINE if bars==8 else LINE+[(a+32,l,p) for a,l,p in LINE]) if ch is not FIN and src!='city_boss_finale' else HIGH
        who={'csello':('t_csello',0,1.),'bracsa':('t_bracsa',12,1.),'kurt':('t_kurt',0,1.1),'harsona':('t_harsona',0,1.2)}[line]
        for k,(a,l,p) in enumerate(notes):
            T['ellen'].add((bar*4+a)*beat-.05,band[who[0]].play(p+up+who[1],l*beat,.75,k),who[2])
    bar+=bars
# az eredeti zarokorusanak melyitett arnyeka: ugyanaz az enek egy oktavval lejjebb
sh=R.load(M/'city_boss_finale.ogg',PACE,0)
import subprocess
def low(up):
    raw=R._ffmpeg(['-i',str(M/'city_boss_finale.ogg'),'-af',f'aresample={SR},rubberband=tempo={PACE}:pitch={2**((up-12)/12)}:formant=preserved:pitchq=quality','-f','f32le','-ac','2','-ar',str(SR),'-'])
    return filt(harm(np.frombuffer(raw,np.float32).reshape(-1,2).copy(),.05),180,1500)
for b,src0,key,g in((88,0,0,.55),(104,16,1,.75)):
    s=low(UP+key)[int(src0*BAR*SR):int((src0+16)*BAR*SR)].copy();f=2000;s[:f]*=np.linspace(0,1,f)[:,None];s[-f:]*=np.linspace(1,0,f)[:,None];T['korus'].add(b*BAR,s*(.1/H._weigh(s)),g*1.6)
# --- keveres ----------------------------------------------------------------
gain={'eredeti':0,'dob':-1.5,'basszus':-1.5,'korus':-1.5,'ellen':-8.5}
ref=H._weigh(T['eredeti'].data);dry=np.zeros((n,2),np.float32);wet=dry.copy();ST={}
for k,t in T.items():
    x=t.data
    if k=='korus':x=t.filtered(90,3800)
    if k=='dob':x=x+0
    x=x*(ref/H._weigh(x))*10**(gain[k]/20);ST[k]=x;dry+=x;wet+=x*{'eredeti':.25,'dob':.35,'basszus':.1,'korus':1.1,'ellen':.7}[k]
# a korus alatt a tobbi kicsit visszahuzodik
env=np.sqrt(np.convolve((ST['korus'].mean(1)[::100])**2,np.hanning(441)/220,'same'));env=np.interp(np.arange(n)/100,np.arange(len(env)),env/ (env.max()+1e-9))[:,None]
dry=dry-(ST['eredeti'])*(env*.33)
out=dry+R.hall(wet,3.2,2400)*.42
out=R._less_boom(out-out.mean(0),.40);from szerzo import _finish
out=_finish(out,.135)
R.save(Path(sys.argv[3]),out,5)
q=0
for f in FORM:
    a,b=int(q*BAR*SR),int((q+f[2])*BAR*SR);w={k:20*np.log10(np.sqrt((x[a:b]**2).mean())+1e-6) for k,x in ST.items()};print(q,f[0],'össz',round(20*np.log10(np.sqrt((out[a:b]**2).mean())),1),{k:round(v-w['eredeti']) for k,v in w.items() if k!='eredeti'});q+=f[2]
