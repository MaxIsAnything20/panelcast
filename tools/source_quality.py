"""Audit native chapter widths, compression density and sampled 8px block boundaries."""
from pathlib import Path
import argparse,json,statistics,hashlib
from PIL import Image
import numpy as np

def block_ratio(im):
    # Work at native resolution: resizing would destroy the JPEG-grid signal.
    a=np.asarray(im.convert('L'),dtype=np.float32)
    ratios=[]
    for axis in [0,1]:
        d=np.abs(np.diff(a,axis=axis));positions=np.arange(1,a.shape[axis]);grid=positions%8==0
        if grid.sum()<4:continue
        boundary=np.take(d,np.flatnonzero(grid),axis=axis).mean()
        other=np.take(d,np.flatnonzero(~grid),axis=axis).mean()
        ratios.append(float(boundary/max(float(other),1e-5)))
    return max(ratios,default=1.)

def audit(root,samples=3):
    excluded_path=root/'excluded_source_hashes.json'
    excluded=json.loads(excluded_path.read_text()) if excluded_path.exists() else {}
    rows=[]
    for folder in sorted((root/'pages').glob('ch*'),key=lambda p:int(p.name[2:])):
        manifest=folder/'manifest.json'
        metadata=json.loads(manifest.read_text()) if manifest.exists() else []
        lookup={x['file']:x for x in metadata}
        files=[p for p in sorted(folder.iterdir()) if p.suffix.lower() in ('.jpg','.jpeg','.png','.webp') and lookup.get(p.name,{}).get('sha256') not in excluded]
        if not files:continue
        selected=set(np.linspace(0,len(files)-1,min(samples,len(files)),dtype=int).tolist())
        pages=[]
        for i,p in enumerate(files):
            with Image.open(p) as im:
                w,h=im.size;entry={'file':p.name,'width':w,'height':h,'kb_per_megapixel':round(p.stat().st_size/1024/(w*h/1e6),2)}
                if i in selected:entry['block_ratio_8px']=round(block_ratio(im),3)
            pages.append(entry)
        widths=sorted(set(x['width'] for x in pages));sampled=[x['block_ratio_8px'] for x in pages if 'block_ratio_8px' in x]
        rows.append({'chapter':int(folder.name[2:]),'page_count':len(pages),'widths':widths,'median_kb_per_megapixel':round(statistics.median(x['kb_per_megapixel'] for x in pages),2),'max_sampled_block_ratio':max(sampled),'review_compression':max(sampled)>1.35,'mixed_widths':len(widths)>1,'source_urls':sorted(set(x.get('source_url','').split('/')[2] for x in metadata if x.get('source_url'))),'pages':pages})
    baseline=min(rows[0]['widths']) if rows else 0
    for row in rows:row['narrower_than_first']=min(row['widths'])<baseline
    return {'note':'Compression density and an 8px boundary ratio are comparison heuristics, not proof of damage or source authenticity. Inspect flagged native-resolution artwork. Never stretch pages to a common width; pad or process separately.','chapters':rows}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--project',type=Path,default=Path.cwd());p.add_argument('--output',type=Path,default=Path('work2/source-quality.json'));p.add_argument('--samples',type=int,default=3);args=p.parse_args()
    data=audit(args.project,args.samples);args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(data,indent=2),encoding='utf-8')
    print(json.dumps([{k:v for k,v in c.items() if k!='pages'} for c in data['chapters']],indent=2))
