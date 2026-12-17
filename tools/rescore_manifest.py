"""Recompute every card's score from its marked spots, surface marks and centering,
redraw spot captions, and write the breakdown into the manifests.
Rule lives in RULE so a new rule (e.g. rule_v2) is a one-place swap:
    python3 tools/rescore_manifest.py [rule_name]
"""
import json,os,re,sys,cv2,numpy as np
W257=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(W257)
HOW=os.path.join(os.path.dirname(W257),'howimg')
RULES={'rule_1216':dict(corner=dict(fleck=4,small=15,large=30),edge=dict(fleck=1.5,small=6,large=12),
        surface=dict(mark=10,clear=25),front_k=12,front_base=50,front_lean=1.0,back_k=4,back_base=52,ding_cap=949,wearonly_cap=949)}
RN=sys.argv[1] if len(sys.argv)>1 else 'rule_1216'; R=RULES[RN]
RED=(30,30,235)
R16=json.load(open('fa32/regrade16.json'))
import ast,glob
PHOTO_CAP={}
for g in glob.glob('tools/grade*.py'):
    m=re.search(r'^CAP9=(\{.*?\})$',open(g).read(),re.M)
    if m:
        try: PHOTO_CAP.update(ast.literal_eval(m.group(1)))
        except ValueError: pass
PHOTO_CAP.update({k:'White front border: edge whitening cannot be seen against it, so the score is capped at 949 (TAG 9 max).' for k in '17299 17331 17478 17479 17508F1 17898F1'.split()})
def pxw(c): return max(100*max(c['L'],c['R'])/(c['L']+c['R']),100*max(c['T'],c['B'])/(c['T']+c['B']))
EXTRA={'26949':{'front T':[('fleck',502,127)],'front B':[('fleck',510,130)],'front L':[('fleck',347,126)]}}
F_OVERRIDE={'26949':52.9}   # 17 Dec regrade read front T/B as 52.9 (harsher rounding)
NOTE={'26949':'17 Dec regrade: 3 tiny white dots on the front cut charged as flecks (harsher read).'}
def counts(basis):
    return {c:int(n) for n,c in re.findall(r'(\d+)×\s*(fleck|small|large)',basis)}
def band(s): return 'TAG 10' if s>=950 else 'TAG 9' if s>=900 else 'TAG 8.5' if s>=850 else 'TAG 8' if s>=800 else 'TAG 7 or lower'
def worst(r): return max(float(x) for x in re.findall(r'[\d.]+',r)) if r else None
def caption(src,dst,label,charged,pts=()):
    im=cv2.imread(src)
    if im is None: return False
    for x,y in pts: cv2.circle(im,(x,y),14,RED,3)
    if charged: cv2.rectangle(im,(0,0),(im.shape[1]-1,im.shape[0]-1),RED,max(10,im.shape[1]//150))
    k=max(1.0,im.shape[1]/900); h=int(48*k)
    b=np.full((h,im.shape[1],3),(225,225,255) if charged else (255,255,255),np.uint8)
    cv2.putText(b,label[:70],(12,int(32*k)),cv2.FONT_HERSHEY_SIMPLEX,0.8*k,(20,20,20),max(2,int(2*k)),cv2.LINE_AA)
    cv2.imwrite(dst,np.vstack([im,b]),[cv2.IMWRITE_JPEG_QUALITY,88]); return True
def lots(b):
    d=json.load(open(f'out/b{b}/graded_batch{b}.json')); return d['graded'] if isinstance(d,dict) else d
def fmt(v): return f'{v:g}'
live=json.load(open('site_grades.json'))
out={}; bad=[]
for b in '12345678':
    for e in lots(b):
        lot=e['id'][4:]; sd=f'out/b{b}/lot-{lot}'
        wear=0; spots={}; ding=False
        for fc in('front','back'):
            for sp in['TL','TR','BL','BR','T','B','L','R']:
                part='corner' if len(sp)==2 else 'edge'
                ch=[p for p in e.get('points',[]) if p['part'] in('Corner','Edge') and p['where']==f'{fc} {sp}']
                cn={}
                for p in ch:
                    for c,n in counts(p['basis']).items(): cn[c]=cn.get(c,0)+n
                ex=EXTRA.get(lot,{}).get(f'{fc} {sp}',[])
                for c,_,_ in ex: cn[c]=cn.get(c,0)+1
                pts=sum(R[part][c]*n for c,n in cn.items()); wear+=pts; ding|=pts>0
                desc=', '.join(f'{n}× {c} (−{fmt(R[part][c])} each)' for c,n in cn.items())
                fn=f'{fc[0].upper()}-{sp}.jpg'
                label=f'{fc[0].upper()}-{sp}: '+(f'{desc} = −{fmt(pts)}' if pts else 'clean, no charge')
                caption(os.path.join(sd,fn),os.path.join(HOW,lot,fn),label,pts>0,[(x,y) for _,x,y in ex])
                spots[f'{fc} {sp}']=dict(image=f'{lot}/{fn}',verdict='worn' if pts else 'clean',charged=pts>0,
                    reason=desc or 'no wear seen',points=-pts,rule=f'{part}: fleck −{fmt(R[part]["fleck"])}, small −{R[part]["small"]}, large −{R[part]["large"]}')
        surf=sum(-p['points'] for p in e.get('points',[]) if p['part']=='Surface'); ding|=surf>0
        mode=e.get('mode','full'); fpts=bpts=0; F=Bv=None
        if lot in R16:
            r=R16[lot]; F=max(r['flr'],r['ftb'])+R['front_lean']; Bv=max(r['blr'],r['btb']); mode='full (borderless regrade 17 Dec, wear-only cap removed on request)'
        elif e.get('centering'):
            c=e['centering']; F=F_OVERRIDE.get(lot,pxw(c['front']))+R['front_lean']; Bv=pxw(c['back'])
        if F is not None:
            fpts=R['front_k']*max(0,F-R['front_base']); bpts=R['back_k']*max(0,Bv-R['back_base'])
        raw=round(1000-fpts-bpts-wear-surf,1)
        cap=R['wearonly_cap'] if (F is None) else (R['ding_cap'] if (ding or lot in PHOTO_CAP) else None)
        score=min(raw,cap) if cap else raw
        bd=dict(rule=RN,start=1000,centering_front=-round(fpts,1),front_worst_plus_lean=F and round(F,1),centering_back=-round(bpts,1),back_worst=Bv and round(Bv,1),
                corners_edges=-wear,surface=-surf,raw=raw,cap=cap if cap and raw>cap else None,
                cap_reason=('wear-only: centering not measured' if F is None else PHOTO_CAP.get(lot,'any ding caps at 949')) if cap and raw>cap else None,score=score,band=band(score))
        if lot in NOTE: bd['note']=NOTE[lot]
        lv=live.get(lot,{}).get('score')
        if lot=='26949': lv=948.7
        if lot in R16: lv=R16[lot]['score']
        if lv is not None and abs(lv-score)>0.15: bad.append((lot,b,lv,score))
        out[lot]=dict(spots=spots,breakdown=bd)
for f in('manifest_w257.json','gradeimg.json'):
    m=json.load(open(os.path.join(HOW,f)))
    for lot,v in out.items():
        r=m[lot]; r['breakdown']=v['breakdown']; r['score']=v['breakdown']['score']; r['band']=v['breakdown']['band']
        for k,s in v['spots'].items():
            if f=='gradeimg.json': r['spots'][k]=dict(image=s['image'],verdict=s['verdict'],reason=s['reason'],charged=s['charged'],points=s['points'],rule=s['rule'])
            else: r['spots'][k]=s
    json.dump(m,open(os.path.join(HOW,f),'w'),indent=1)
print(len(out),'lots rescored with',RN,'| mismatches vs live/regrade:',len(bad))
for x in bad: print(' ',x)
