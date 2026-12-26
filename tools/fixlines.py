import json
def fix(ch, m):
    S=json.load(open(f"script/ch{ch}.json"))
    for i,t in m.items(): S[i-1]["t"]=t
    json.dump(S,open(f"script/ch{ch}.json","w"),indent=1)
