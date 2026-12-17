# g20 build: how-it-was-graded images + manifest entries for the 19 Alt cards graded from dl22 photos. Run from SCR/g20.
import json,os,sys,cv2,numpy as np
sys.path.insert(0,'tools'); from surfimg_g20 import surface_img
D='../regrade_all/dl22'; OUT='../howimg'
CENT=json.load(open('cent.json'))
RES={c['id'][2:]:c for c in json.load(open('../regrade_all/results.json'))['cards']}
GREEN=(60,200,0); YEL=(0,215,255); RED=(30,30,235)
CORNER={'fleck':-4,'small':-15,'large':-30}; EDGE={'fleck':-1.5,'small':-6,'large':-12}
SP=['TL','TR','BL','BR','T','B','L','R']
def M(s): return s.replace('-','−')
def fm(v): return M(f"{v:g}")
def ratio(a,b): s=a+b; return f"{100*a/s:.1f}/{100*b/s:.1f}"
def worst(a,b): return round(100*max(a,b)/(a+b),1)
def band(s):
    if s is None: return 'Not graded'
    return 'TAG 10' if s>=950 else 'TAG 9' if s>=900 else 'TAG 8.5' if s>=850 else 'TAG 8' if s>=800 else 'TAG 7 or lower'
def bar(img,lines,bg=(255,255,255)):
    k=max(1.0,img.shape[1]/900); fs=0.8*k; th=max(2,int(2*k)); lh=int(34*k); h=lh*len(lines)+int(14*k)
    b=np.full((h,img.shape[1],3),bg,np.uint8)
    for i,t in enumerate(lines): cv2.putText(b,t.replace('−','-'),(12,int(30*k)+i*lh),cv2.FONT_HERSHEY_SIMPLEX,fs,(20,20,20),th,cv2.LINE_AA)
    return np.vstack([img,b])
PAD=80
def load(src): return cv2.copyMakeBorder(cv2.imread(src),PAD,PAD,PAD,PAD,cv2.BORDER_CONSTANT,value=(40,40,40))
def cent_img(src,box,px,face,dst):
    im=load(src); L,T,R,B=[v+PAD for v in box]; bl,br,bt,bb=px; Mg=40
    cr=im[T-Mg:B+Mg,L-Mg:R+Mg].copy(); x0,y0=L-Mg,T-Mg
    s=900/cr.shape[1]; cr=cv2.resize(cr,(900,int(cr.shape[0]*s)),interpolation=cv2.INTER_AREA)
    f=lambda v,o: int(round((v-o)*s))
    l,t,r,b=f(L,x0),f(T,y0),f(R,x0),f(B,y0); cv2.rectangle(cr,(l,t),(r,b),GREEN,3)
    il,ir,it,ib=f(L+bl,x0),f(R-br,x0),f(T+bt,y0),f(B-bb,y0)
    for x in(il,ir):
        for y in range(t,b,26): cv2.line(cr,(x,y),(x,min(y+15,b)),YEL,3)
    for y in(it,ib):
        for x in range(l,r,26): cv2.line(cr,(x,y),(min(x+15,r),y),YEL,3)
    cap=[f"{face.title()}  L/R {ratio(bl,br)}   T/B {ratio(bt,bb)}",f"border px  L {bl:g}  R {br:g}  T {bt:g}  B {bb:g}",
         "green = card cut   yellow dashes = inner border line"]
    cv2.imwrite(dst,bar(cr,cap),[cv2.IMWRITE_JPEG_QUALITY,90])
    return dict(lr=ratio(bl,br),tb=ratio(bt,bb),px=dict(L=bl,R=br,T=bt,B=bb))
def spot_img(src,box,face,sp,marks,charged,lines,dst,outline=None):
    im=load(src); L,T,R,B=[v+PAD for v in box]; c=int((R-L)*.07); m=30
    if len(sp)==2:
        x,y=dict(TL=(L,T),TR=(R,T),BL=(L,B),BR=(R,B))[sp]; x0=x-m if sp[1]=='L' else x-c; y0=y-m if sp[0]=='T' else y-c
        z=3; img=cv2.resize(im[y0:y0+c+m,x0:x0+c+m],None,fx=z,fy=z,interpolation=cv2.INTER_CUBIC)
        for mx,my,r in marks: cv2.circle(img,(int((mx+PAD-x0)*z),int((my+PAD-y0)*z)),int(r*z),RED,4)
    else:
        bd=40
        if sp in 'TB':
            yy=T if sp=='T' else B; strip=im[yy-bd:yy+bd,L+c:R-c].copy()
            for mx,my,r in marks: cv2.circle(strip,(mx+PAD-(L+c),my+PAD-(yy-bd)),max(r,16),RED,2)
        else:
            xx=L if sp=='L' else R; strip=im[T+c:B-c,xx-bd:xx+bd].copy()
            for mx,my,r in marks: cv2.circle(strip,(mx+PAD-(xx-bd),my+PAD-(T+c)),max(r,16),RED,2)
            strip=cv2.rotate(strip,cv2.ROTATE_90_COUNTERCLOCKWISE)
        W=1000; segs=[]
        for i in range(0,strip.shape[1],W):
            sg=strip[:,i:i+W]; segs.append(cv2.copyMakeBorder(sg,0,6,0,W-sg.shape[1],cv2.BORDER_CONSTANT,value=(60,60,60)))
        img=np.vstack(segs)
    col=outline or (RED if charged else None)
    if col: cv2.rectangle(img,(0,0),(img.shape[1]-1,img.shape[0]-1),col,max(10,img.shape[1]//150))
    bg=(225,225,255) if charged else (220,240,255) if outline else (255,255,255)
    cv2.imwrite(dst,bar(img,[f"{face[0].upper()}-{sp}: {lines[0]}"]+lines[1:],bg=bg),[cv2.IMWRITE_JPEG_QUALITY,90])

# ---- findings (original-photo px). charges: 'F-TL' -> [(x,y,kind)], surface: face -> [(x,y,desc)] ----
C={
 'bf65e773':dict(ch={'B-T':[(812,834,'fleck')]},sf={'front':[],'back':[]}),
 '5f684c8e':dict(ch={'B-TL':[(295,1080,'fleck')],'B-TR':[(1994,1105,'fleck')],'B-BL':[(283,3461,'fleck')],'B-BR':[(1984,3483,'fleck')],
                     'B-T':[(681,1064,'fleck')],'B-B':[(1459,3497,'small'),(1734,3499,'fleck')]},
                 sf={'front':[],'back':[(1990,3180,'curved hair-line mark on the back border')]}),
 '3e50623c':dict(ch={'F-BL':[(280,3030,'fleck')],'F-BR':[(1697,3029,'fleck')],'B-TL':[(263,938,'fleck')]},
                 sf={'front':[(760,964,'scratch line in the top border'),(1330,3006,'diagonal scratch near the bottom edge')],'back':[]}),
 '7abc52b3':dict(ch={'B-TL':[(245,889,'fleck')],'B-BL':[(258,2827,'fleck')],'B-T':[(1110,866,'large')]},
                 sf={'front':[(754,2836,'hair-line mark just inside the bottom edge')],'back':[(1617,1156,'hair-line mark in the upper right of the back')]}),
 'df1381e7':dict(ch={'B-TL':[(235,868,'fleck')],'B-BR':[(1619,2851,'fleck')],'B-T':[(480,846,'fleck'),(492,846,'fleck'),(1043,846,'small')],'B-B':[(705,2863,'fleck')]},
                 sf={'front':[],'back':[(1631,2818,'thin white line near the bottom-right corner')]}),
 '8f016707':dict(ch={'B-TR':[(1605,860,'fleck')],'B-BR':[(1598,2787,'fleck')]},sf={'front':[],'back':[]}),
 'a365ba2a':dict(ch={'B-TR':[(1683,911,'fleck')],'B-BL':[(245,2901,'fleck')],'B-BR':[(1692,2901,'fleck')],'B-T':[(803,887,'fleck'),(1178,887,'fleck')],
                     'B-L':[(231,2665,'fleck'),(231,2300,'fleck'),(231,1700,'fleck')],'B-R':[(1698,2750,'fleck'),(1698,2055,'fleck')]},sf={'front':[],'back':[]}),
 '4b8301cc':dict(ch={'B-TL':[(267,993,'fleck')],'B-BL':[(276,3156,'fleck')]},
                 sf={'front':[(889,975,'white streak in the top border')],'back':[(1802,2519,'curved hair-line mark on the right border')]}),
 'c41c153e':dict(ch={'B-BR':[(1989,3491,'fleck')],'B-B':[(1628,3515,'fleck')]},sf={'front':[],'back':[]}),
 'e0451f4d':dict(ch={'F-T':[(1213,752,'fleck')],'B-T':[(967,758,'fleck')]},sf={'front':[],'back':[]}),
 '98230cfb':dict(ch={'B-TL':[(228,862,'small')],'B-TR':[(1565,851,'fleck')]},
                 sf={'front':[],'back':[(565,2748,'curved hair-line mark just inside the bottom edge'),(218,1092,'branched hair-line mark just inside the left edge')]}),
 'aa2fc540':dict(ch={'B-TR':[(1680,912,'fleck')],'B-BL':[(258,2905,'fleck')],'B-R':[(1704,1907,'fleck')]},
                 sf={'front':[],'back':[(262,1738,'small curved hair-line mark inside the left border')]}),
 'a4a43fbd':dict(ch={'B-TL':[(247,861,'small')],'B-TR':[(1560,856,'fleck')],'B-BL':[(248,2719,'small')],'B-BR':[(1568,2709,'small')],
                     'B-T':[(540,838,'large'),(1285,840,'fleck')],'B-B':[(650,2727,'fleck'),(1046,2731,'small')],
                     'B-L':[(233,1121,'small'),(230,1750,'fleck')],'B-R':[(1578,1960,'small'),(1575,2455,'small')]},
                 sf={'front':[],'back':[(584,867,'Y-shaped scratch in the top border')]}),
 'fbbd8d6d':dict(ch={'B-TR':[(1858,1000,'fleck')],'B-T':[(1485,980,'fleck')]},sf={'front':[],'back':[]}),
 '8f942e4d':dict(ch={'B-TL':[(246,930,'fleck')],'B-TR':[(1646,912,'fleck')],'B-BL':[(246,2927,'fleck')],'B-BR':[(1655,2925,'fleck')],
                     'B-T':[(787,902,'fleck')],'B-B':[(982,2943,'fleck'),(1162,2943,'fleck')]},
                 sf={'front':[],'back':[(224,1720,'fine scratch line just inside the left edge')]}),
 '33b4e64b':dict(ch={'F-BR':[(1567,2727,'fleck')],'B-BL':[(262,2736,'fleck')],'B-BR':[(1555,2712,'fleck')],'B-T':[(852,846,'fleck')],
                     'B-B':[(1275,2737,'fleck')],'B-R':[(1570,1263,'fleck')]},
                 sf={'front':[],'back':[(1562,1130,'hair-line mark just inside the right edge')]}),
 'f2069484':dict(ch={'B-TL':[(238,863,'fleck')]},sf={'front':[],'back':[]}),
 '91543b2e':dict(ch={'F-T':[(1213,753,'fleck')]},
                 sf={'front':[],'back':[(205,2058,'curved white hair-line mark at the left edge'),(570,2491,'faint curved hair-line mark above the bottom edge')]}),
 'c7337851':dict(ch={'B-TR':[(1546,839,'fleck')],'B-BL':[(247,2684,'fleck')]},sf={'front':[],'back':[]},
                 not_graded="front corners F-TL and F-TR can't be checked: the photo is out of focus there and the light grey border blends into the holder, so whitening can't be told apart",
                 unchecked=['F-TL','F-TR']),
}
OUTLINE_NOTE={'8f016707':'edited photo with a black outline; the even light halo along the cut is from the edit, not charged',
              'e0451f4d':'edited photo with a black outline; the even light halo along the cut is from the edit, not charged',
              'f2069484':'edited photo with a black outline; the even light halo along the cut is from the edit, not charged',
              '91543b2e':'edited photo with a black outline; the even light halo along the cut is from the edit, not charged'}
KIND={'fleck':'white fleck (<0.3 mm)','small':'small chip (0.3-1 mm)','large':'large chip (>1 mm)'}
def caption(ch,corner):
    T=CORNER if corner else EDGE; parts=[]
    for k in('fleck','small','large'):
        n=sum(1 for c in ch if c[2]==k)
        if n: parts.append(f"{n}× {k} ({fm(T[k])} each) = {fm(n*T[k])}")
    return parts
man=json.load(open(f'{OUT}/manifest_w257.json')); gi=json.load(open(f'{OUT}/gradeimg.json'))
summary={}
for cid,F in C.items():
    od=f'{OUT}/{cid}'; os.makedirs(od,exist_ok=True); R0=RES[cid]
    rec=dict(card_id=R0['id'],title=R0['title'],tab=R0['tab'],old_score=R0['old_score'],mode='full',photos='Alt full-size photos (dl22)',spots={})
    if cid in OUTLINE_NOTE: rec['photo_note']=OUTLINE_NOTE[cid]
    ce_pts=0; worst_f=worst_b=None; ng=F.get('not_graded'); unchecked=F.get('unchecked',[])
    for fc in('front','back'):
        k=f'{cid}_{fc}'; src=f'{D}/{k}.png'; box=CENT[k]['box']; p=CENT[k]['px']; px=[p['L'],p['R'],p['T'],p['B']]
        ci=cent_img(src,box,px,fc,f'{od}/{fc}_centering.jpg')
        w=max(worst(px[0],px[1]),worst(px[2],px[3]))
        rec[f'centering_{fc}']=dict(image=f'{cid}/{fc}_centering.jpg',box=box,worst=w,**ci)
        if fc=='front': worst_f=w
        else: worst_b=w
        for sp in SP:
            key=f'{fc[0].upper()}-{sp}'; ch=F['ch'].get(key,[]); corner=len(sp)==2; T=CORNER if corner else EDGE
            pts=round(sum(T[c[2]] for c in ch),1); r=10 if corner else 14
            if key in unchecked:
                lines=['NOT CHECKABLE - out of focus, border blends into holder']; verdict='not checkable'; reason=ng
            elif ch:
                lines=caption(ch,corner); verdict='worn'
                reason='; '.join(f"{sum(1 for c in ch if c[2]==kk)}× {KIND[kk]}" for kk in('fleck','small','large') if any(c[2]==kk for c in ch))+f"; {fm(pts)} total."
            else:
                lines=['clean, no charge']; verdict='clean'
                reason='No whitening, nicks or chips seen.'+(' Even halo from the photo edit not charged.' if cid in OUTLINE_NOTE else '')
            if ng and key not in unchecked: lines=[lines[0]+'  (card Not graded)']+lines[1:]
            fn=f'{key}.jpg'
            spot_img(src,box,fc,sp,[(c[0],c[1],r) for c in ch],bool(ch) and key not in unchecked,lines,f'{od}/{fn}',outline=(0,140,255) if key in unchecked else None)
            rule=('corner: fleck −4, small chip −15, large chip −30' if corner else 'edge: fleck −1.5, small chip −6, large chip −12')
            rec['spots'][f'{fc} {sp}']=dict(image=f'{cid}/{fn}',verdict=verdict,reason=reason,charged=bool(ch) and not ng,points=pts if not ng else 0,rule=rule,
                                            marks=[dict(x=c[0],y=c[1],kind=c[2],points=T[c[2]]) for c in ch])
            ce_pts+=pts
        ms=[dict(x=x,y=y,points=-10,description=d,radius_px=18) for x,y,d in F['sf'][fc]]
        surface_img(src,box,fc.title(),ms,f'{od}/{fc}_surface.jpg',title_line=f'{fc.title()} surface')
        rec[f'surface_{fc}']=f'{cid}/{fc}_surface.jpg'
    rec['surface_charges']=[dict(face=fc,description=d,points=-10,rule='−10 per mark / −25 per clear flaw',image=f'{cid}/{fc}_surface.jpg',x=x,y=y)
                            for fc in('front','back') for x,y,d in F['sf'][fc]]
    sf_pts=-10*len(rec['surface_charges']); ce_pts=round(ce_pts,1)
    Fv=round(worst_f+1.0,1); cf=round(-12*max(0,Fv-50),1); cb=round(-4*max(0,worst_b-52),1)
    raw=round(1000+cf+cb+ce_pts+sf_pts,1)
    caps=[]
    if ce_pts or sf_pts: caps.append((949,'ding present (any corner, edge or surface charge caps at 949)'))
    for line,cap,bn in((55,949,'TAG 10'),(60,899.9,'TAG 9'),(62.5,849.9,'TAG 8.5'),(65,799.9,'TAG 8')):
        if abs(worst_f-line)<=1.5: caps.append((cap,f'front worst {worst_f} is within 1.5 of the {line} line, so not {bn}'))
    act=[c for c in caps if raw>c[0]]
    score=round(min([raw]+[c[0] for c in act]),1)
    rec['centering_note']=None
    if ng:
        rec.update(score=None,band='Not graded',not_graded_reason=ng)
        rec['breakdown']=dict(rule='rule_1216',start=1000,centering_front=cf,front_worst_plus_lean=Fv,centering_back=cb,back_worst=worst_b,
                              corners_edges=None,surface=None,raw=None,cap=None,cap_reason=None,score=None,band='Not graded',reason=ng)
    else:
        rec.update(score=score,band=band(score))
        cap=min(c[0] for c in act) if act else None
        rec['breakdown']=dict(rule='rule_1216',start=1000,centering_front=cf,front_worst_plus_lean=Fv,centering_back=cb,back_worst=worst_b,
                              corners_edges=ce_pts,surface=sf_pts,raw=raw,cap=cap,cap_reason='; '.join(c[1] for c in act) if act else None,score=score,band=band(score))
    man[cid]=rec
    g=dict(card_id=rec['card_id'],title=rec['title'],tab=rec['tab'],old_score=rec['old_score'],score=rec['score'],band=rec['band'],
           centering_front=rec['centering_front']['image'],centering_back=rec['centering_back']['image'],
           front_lr=rec['centering_front']['lr'],front_tb=rec['centering_front']['tb'],back_lr=rec['centering_back']['lr'],back_tb=rec['centering_back']['tb'],
           centering_note=None,spots={k:{kk:v[kk] for kk in('image','verdict','reason','charged','points','rule')} for k,v in rec['spots'].items()},
           surface_front=rec['surface_front'],surface_back=rec['surface_back'],surface_charges=rec['surface_charges'],breakdown=rec['breakdown'])
    for k in('photo_note','not_graded_reason'):
        if k in rec: g[k]=rec[k]
    gi[cid]=g
    summary[cid]=dict(tab=rec['tab'],old=rec['old_score'],new=rec['score'],band=rec['band'],bd=rec['breakdown'])
json.dump(man,open(f'{OUT}/manifest_w257.json','w'),indent=1); json.dump(gi,open(f'{OUT}/gradeimg.json','w'),indent=1)
json.dump(summary,open('summary.json','w'),indent=1)
for cid,s in summary.items(): print(cid,s['tab'],s['old'],s['new'],s['band'],{k:s['bd'][k] for k in('centering_front','centering_back','corners_edges','surface','raw','cap')})
