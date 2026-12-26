"""FFmpeg motion path for single panels without an active character card."""
from pathlib import Path
import math,subprocess
from PIL import Image

def expressions(move,fw,fh,nfr):
    u=f'min(1,max(0,t*30/{max(1,nfr-1)}))'
    e=f'(.3*({u})+.35*(1-cos(PI*({u}))))'
    cx,cy=fw/2,fh/2
    fit=min(1080*.94/fh,1920*.9/fw)
    z='1';fx=str(cx);fy=str(cy)
    if move=='fit_zoom':z=f'{fit}*(1+.035*{e})'
    elif move=='pan_down':fy=f'540+({fh}-1080)*{e}'
    elif move=='pan_up':fy=f'{fh}-540-({fh}-1080)*{e}'
    elif move=='zoom_in':z=f'{fit}+(1-{fit})*{e}' if fh>1080 else f'1+.14*{e}'
    elif move=='zoom_out':z=f'1+({fit}-1)*{e}' if fh>1080 else f'1.14-.14*{e}'
    elif move=='zoom_pan':
        z=f'1.06+.06*{e}';fy=f'540/({z})+({fh}-1080/({z}))*{e}'
    elif move in ('drift_lr','drift_rl'):
        z=f'1.08+.08*{e}';sgn=1 if move=='drift_lr' else -1
        fx=f'{cx}-{sgn*fw*.05}+{sgn*fw*.1}*{e}'
    elif move in ('drift_up','drift_down'):
        z=f'1.08+.08*{e}';sgn=1 if move=='drift_up' else -1
        fy=f'{cy}+{sgn*fh*.06}-{sgn*fh*.12}*{e}'
    elif move=='push_drift':z=f'1+.12*{e}';fx=f'{cx}-{fw*.04}+{fw*.08}*{e}'
    if move!='fit_zoom':
        fx=f'if(lte({fw}*({z}),1920),{cx},min(max(({fx}),960/({z})),{fw}-960/({z})))'
        fy=f'if(lte({fh}*({z}),1080),{cy},min(max(({fy}),540/({z})),{fh}-540/({z})))'
    return z,fx,fy

def render(shot,move,nfr,prev_last,destination):
    path=Path(destination);asset=path.parent/'native';asset.mkdir(exist_ok=True)
    resampling='bicubic' if shot.get('quality') else 'bilinear'
    stem=path.stem
    fg,bg,sh=shot['fg'],shot['bg'],shot['sh']
    hr=shot.get('hr',1)
    sh=sh.resize((sh.width*hr,sh.height*hr),Image.Resampling.BICUBIC)
    panel=Image.new('RGBA',sh.size,(0,0,0,0));panel.putalpha(sh)
    panel.paste(fg,(80*hr,80*hr))
    fp=asset/f'{stem}-fg.png';bp=asset/f'{stem}-bg.png'
    panel.save(fp);bg.save(bp)
    z,fx,fy=expressions(move,shot.get('fw',fg.width),shot.get('fh',fg.height),nfr)
    z=f'({z})/{hr}'
    cmd=['ffmpeg','-y','-loglevel','error','-filter_complex_threads','2']
    for p in [bp,fp]:cmd+=['-loop','1','-framerate','30','-i',str(p)]
    graph=f"[1:v]scale=w='max(1,round(iw*({z})))':h='max(1,round(ih*({z})))':eval=frame:flags={resampling},format=rgba[p];[0:v][p]overlay=x='960-(({fx})+80)*{hr}*overlay_w/{panel.width}':y='540-(({fy})+80)*{hr}*overlay_h/{panel.height}':format=rgb:eval=frame[cur]"
    if prev_last is not None:
        pp=asset/f'{stem}-prev.png';prev_last.save(pp)
        cmd+=['-loop','1','-framerate','30','-i',str(pp)]
        graph+=";[2:v]format=rgba,colorchannelmixer=aa=0.888888889,fade=t=out:st=0:d=0.266666667:alpha=1[prev];[cur][prev]overlay=0:0:format=rgb[out]"
    else:graph+=';[cur]null[out]'
    cmd+=['-filter_complex',graph,'-map','[out]','-frames:v',str(nfr),'-an','-c:v','libx264','-preset','veryfast','-crf','16','-threads','2','-pix_fmt','yuv420p',str(path)]
    result=subprocess.run(cmd,capture_output=True,text=True)
    if result.returncode:raise RuntimeError(result.stderr[-3000:])

def render_pair(shots,nfr,prev_last,destination):
    path=Path(destination);asset=path.parent/'native';asset.mkdir(exist_ok=True)
    resampling='bicubic' if shots[0].get('quality') else 'bilinear'
    stem=path.stem;bp=asset/f'{stem}-bg.png';shots[0]['bg'].save(bp)
    cmd=['ffmpeg','-y','-loglevel','error','-filter_complex_threads','2','-loop','1','-framerate','30','-i',str(bp)]
    u=f'min(1,max(0,t*30/{max(1,nfr-1)}))';e=f'(.3*({u})+.35*(1-cos(PI*({u}))))'
    mode,flip=shots[0]['pmode'];graph=[];previous='0:v'
    for side,s in enumerate(shots):
        fg,sh=s['pfg'],s['psh'];hr=s.get('hr',1);sh=sh.resize((sh.width*hr,sh.height*hr),Image.Resampling.BICUBIC);panel=Image.new('RGBA',sh.size,(0,0,0,0));panel.putalpha(sh);panel.paste(fg,(80*hr,80*hr))
        fp=asset/f'{stem}-pair{side}.png';panel.save(fp);cmd+=['-loop','1','-framerate','30','-i',str(fp)]
        sign=1 if (side==0)!=flip else -1;cx=960+(1 if side else -1)*465
        z='1' if mode=='vert' else f'1+.07*({e})' if sign>0 else f'1+.07*(1-({e}))'
        cy=f'540+{sign*26}*(1-2*({e}))' if mode=='vert' else '540'
        z=f'({z})/{hr}'
        graph.append(f"[{side+1}:v]scale=w='max(1,round(iw*({z})))':h='max(1,round(ih*({z})))':eval=frame:flags={resampling},format=rgba[p{side}]")
        graph.append(f"[{previous}][p{side}]overlay=x='{cx}-overlay_w/2':y='({cy})-overlay_h/2':format=rgb:eval=frame[c{side}]")
        previous=f'c{side}'
    if prev_last is not None:
        pp=asset/f'{stem}-prev.png';prev_last.save(pp);cmd+=['-loop','1','-framerate','30','-i',str(pp)]
        graph.append('[3:v]format=rgba,colorchannelmixer=aa=0.888888889,fade=t=out:st=0:d=0.266666667:alpha=1[prev]')
        graph.append(f'[{previous}][prev]overlay=0:0:format=rgb[out]')
    else:graph.append(f'[{previous}]null[out]')
    cmd+=['-filter_complex',';'.join(graph),'-map','[out]','-frames:v',str(nfr),'-an','-c:v','libx264','-preset','veryfast','-crf','16','-threads','2','-pix_fmt','yuv420p',str(path)]
    result=subprocess.run(cmd,capture_output=True,text=True)
    if result.returncode:raise RuntimeError(result.stderr[-3000:])
