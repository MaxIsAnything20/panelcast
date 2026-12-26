import json
def mk(ch, lines, cfix={}, extra={}, cxfix={}):
    """lines: {auto shot#: text}; shots not listed are dropped.
    extra: {auto shot#: [(p, c, cx, text), ...]} inserted right after that shot (whether or not it's kept)."""
    A=json.load(open(f"auto/ch{ch}.json")); out=[]
    for i,e in enumerate(A,1):
        if i in lines:
            out.append({"p":e['p'],"c":cfix.get(i,e.get('c')),"cx":cxfix.get(i,e.get('cx')),"t":lines[i]})
        for p,c,cx,t in extra.get(i,[]):
            out.append({"p":p,"c":c,"cx":cx,"t":t})
    bad=[k for k in list(lines)+list(extra) if k<1 or k>len(A)]
    assert not bad, bad
    json.dump(out,open(f"script/ch{ch}.json","w"),indent=1)
    json.dump(out,open(f"script/ch{ch}.orig.json","w"),indent=1)
    print(ch,len(out),"shots",sum(len(x['t'].split()) for x in out),"words")
