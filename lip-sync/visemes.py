"""Hindi IPA-to-viseme rig with smooth coarticulation, not a one-value mouth envelope."""
import bisect, math, unicodedata
import numpy as np
# width, opening, rounding, teeth, tongue, closure (all morph weights except width/opening are 0..1).
SHAPES={
 'REST':(8.0,0.4,0,.0,.0,.82),
 'MBP':(7.8,.25,.0,0,0,1.0),
 'FV':(8.4,2.3,.0,.85,0,.12),
 'AA':(9.1,8.0,.05,.1,.32,0),
 'AH':(8.0,4.8,.12,.2,.22,0),
 'EE':(11.0,3.4,.0,.8,.04,0),
 'EH':(10.1,5.2,.0,.5,.18,0),
 'OH':(6.3,6.5,.78,.09,.13,0),
 'OO':(4.8,3.3,1.,.0,.0,0),
 'AI':(9.6,6.3,.12,.3,.2,0),
 'AU':(6.6,6.0,.66,.12,.15,0),
 'TDN':(8.6,2.7,.02,.62,.62,0),
 'RETRO':(7.8,3.1,.08,.42,.24,0),
 'SZ':(9.8,2.2,0,.86,.0,.10),
 'SH':(6.7,3.9,.58,.54,.0,0),
 'KG':(8.3,4.3,.08,.18,.12,0),
 'L':(9.0,3.8,.0,.52,.88,0),
 'R':(8.1,3.6,.15,.3,.34,0),
 'Y':(10.,3.5,.02,.6,.12,0),
 'H':(8.6,5.4,.04,.12,.2,0),
 'GENERIC':(8.,3.6,.12,.3,.15,0),
}
GROUPS={
 'REST':{'REST','|','<pad>'},'MBP':{'p','pʰ','b','bʰ','bʱ','m','ⁿm'},
 'FV':{'f','v','ʋ'},'AA':{'ɑː','ɑ','aː','a'},'AH':{'ə','ɐ','ʌ'},
 'EE':{'i','iː','ɪ','ɨ'},'EH':{'e','eː','ɛ','ɛː'},'OH':{'o','oː','ɔ','ɔː'},
 'OO':{'u','uː','ʊ','w'},'AI':{'aːi','ai','əi'},'AU':{'aːu','au','əu'},
 'TDN':{'t̪','t̪ʰ','d̪','d̪ʰ','d̪ʱ','t','d','tʰ','dʰ','n','ⁿ'},
 'RETRO':{'ʈ','ʈʰ','ɖ','ɖʰ','ɖʱ','ɳ','ɽ','ɽʱ','ɽʰ'},
 'SZ':{'s','z'},'SH':{'ɕ','ʂ','ʃ','ʒ','c','cʰ','ɟ','ɟʰ','ɕc','tʃ','dʒ','kʃ','ɲ'},
 'KG':{'k','kʰ','g','gʰ','ɡ','ɡʰ','ɡʱ','q','ŋ','x','ɣ','gj'},
 'L':{'l','l̩','l̩ː'},'R':{'r','ɾ','ɹ','ɹ̩','ɹ̩ː','t̪ɾ'},
 'Y':{'j'},'H':{'h','ɦ','ʔ'}
}
MAP={unicodedata.normalize('NFC',p):v for v,ps in GROUPS.items() for p in ps}
def classify(p):
    p=unicodedata.normalize('NFC',p).replace('ˈ','').replace('ˌ','').replace('͡','').replace('̃','')
    return MAP.get(p,'GENERIC')
def smooth(x):
    x=max(0.,min(1.,x));return x*x*(3-2*x)
def blend(a,b,t):return tuple((1-t)*x+t*y for x,y in zip(a,b))
class Track:
    def __init__(self,segments,total,rate=24000):
        self.seg=segments;self.total=total;self.rate=rate;self.ends=[s['end_sample'] for s in self.seg]
        if not self.seg or self.seg[0]['start_sample']!=0 or self.ends[-1]!=total:raise ValueError('Track does not cover audio')
        for i,s in enumerate(self.seg):
            if s['end_sample']<=s['start_sample'] or i and s['start_sample']!=self.ends[i-1]:raise ValueError('Invalid phone intervals')
        self.names=[classify(s['phone']) for s in self.seg]
    def sample(self,n):
        if n<0 or n>=self.total:return 'REST','REST',SHAPES['REST']
        i=bisect.bisect_right(self.ends,n);s=self.seg[i];v=self.names[i];m=SHAPES[v]
        duration=s['end_sample']-s['start_sample']
        # Coarticulation at boundaries; shorter phones preserve their center/closure.
        if i>0:
            left=self.seg[i-1];r=min(round(.032*self.rate),duration//3,(left['end_sample']-left['start_sample'])//3)
            if r and n-s['start_sample']<r:
                t=.5+.5*smooth((n-s['start_sample'])/r);m=blend(SHAPES[self.names[i-1]],m,t)
        if i+1<len(self.seg):
            right=self.seg[i+1];r=min(round(.032*self.rate),duration//3,(right['end_sample']-right['start_sample'])//3)
            if r and s['end_sample']-n<=r:
                t=.5*(1-smooth((s['end_sample']-n)/r));m=blend(m,SHAPES[self.names[i+1]],t)
        return s['phone'],v,m

def paint_mouth(b,pose,upset=False,happy=False):
    """Watercolor mouth with independent width, jaw aperture, lip seal, teeth, tongue."""
    w,op,roundness,teeth,tongue,closure=pose
    cy=79+1.5*upset-.7*happy
    corner=1.4*happy-1.8*upset
    aperture=max(.15,op*(1-closure))
    if aperture<.80:
        # Bilabial closure, not a dark open shape under a consonant.
        b.stroke([(-w,cy+corner),(-w*.42,cy-.7),(0,cy-.15),(w*.42,cy-.7),(w,cy+corner)],(104,58,55),1.25,235)
        b.stroke([(-w*.38,cy+.85),(0,cy+1.25),(w*.38,cy+.85)],(180,104,94),.65,138)
        return
    up=aperture*.38;dn=aperture*.70
    # Outer lip pigment and inner aperture; round vowels are narrower, taller.
    lx=w;mid=cy
    contour=[(-lx,mid+corner),(-lx*.65,mid-up*.86),(-lx*.30,mid-up-1.0),(0,mid-up*.91),(lx*.30,mid-up-1.0),(lx*.65,mid-up*.86),(lx,mid+corner),(lx*.67,mid+dn*.83),(0,mid+dn+1.0),(-lx*.67,mid+dn*.83)]
    b.shape(contour,(153,87,79),(93,56,54),.8,236)
    ix=max(1.6,lx-1.15)
    inner=[(-ix,mid+corner*.48),(-ix*.60,mid-up*.65),(0,mid-up*.78),(ix*.60,mid-up*.65),(ix,mid+corner*.48),(ix*.60,mid+dn*.66),(0,mid+dn*.77),(-ix*.60,mid+dn*.66)]
    b.shape(inner,(66,36,39),None,alpha=250)
    if teeth>.23 and aperture>1.2:
        t=min(up*.85+0.55,1.8*teeth)
        b.shape([(-ix*.7,mid-up*.53),(0,mid-up*.68),(ix*.7,mid-up*.53),(ix*.55,mid-up*.53+t),(0,mid-up*.68+t),(-ix*.55,mid-up*.53+t)],(240,219,194),None,alpha=220)
    if tongue>.30 and aperture>2:
        b.oval(0,mid+dn*.40,ix*.43,min(dn*.29,1.6*tongue),(190,100,103),220)
    b.stroke([(-lx*.43,mid+dn*.78),(0,mid+dn*.96),(lx*.43,mid+dn*.78)],(203,125,112),.55,150)
