# apply review-page edits: python3 tools/apply_edits.py edits.json  ({"N":{"approved":..,"shots":{n:{top,bot,left,right,cut,t,x}}}})
# rebuilds script/chN.json from script/chN.orig.json; cut shots' lines are folded into the previous kept shot (reported).
import json, sys, subprocess
E=json.load(open(sys.argv[1]))
def cxv(l,r): return None if (l<=0.005 and r>=0.995) else [round(l,3),round(r,3)]
def cv(t,b): return None if (t<=0.005 and b>=0.995) else [round(t,3),round(b,3)]
for ch,d in E.items():
    O=json.load(open(f"script/ch{ch}.orig.json")); S=d.get("shots",{}); out=[]; folded=[]; needs=[]
    for n,e in enumerate(O,1):
        ed=S.get(str(n))
        if not ed:
            out.append(dict(e)); continue
        t=(ed.get("t") or e["t"]).strip()
        if ed.get("cut"):
            if out: out[-1]["t"]=out[-1]["t"].rstrip()+" "+t; folded.append(n)
            else: folded.append(f"{n}(first, dropped line: {t})")
        else:
            base=e.get("c") or [0,1]; bx=e.get("cx") or [0,1]
            out.append({"p":e["p"],"c":cv(ed.get("top",base[0]),ed.get("bot",base[1])),"cx":cxv(ed.get("left",bx[0]),ed.get("right",bx[1])),"t":t})
        pieces=[]
        for x in ed.get("x",[]) or []:
            pieces.append({"p":e["p"],"c":cv(x["top"],x["bot"]),"cx":cxv(x.get("left",0),x.get("right",1)),"t":(x.get("t") or "").strip() or "__NEEDS_LINE__"})
        if pieces:
            grp=([] if ed.get("cut") else [out.pop()])+pieces
            grp.sort(key=lambda z:(z["c"] or [0,1])[0])
            out+=grp
    json.dump(out,open(f"script/ch{ch}.json","w"),indent=1)
    print("ch",ch,len(O),"->",len(out),"shots; folded cuts:",folded,"; needs line:",[i+1 for i,z in enumerate(out) if z["t"]=="__NEEDS_LINE__"])
    subprocess.run(["python3","tools/finalize.py",str(ch)])
