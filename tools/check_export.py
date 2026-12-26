from pathlib import Path
import json,subprocess,sys
from PIL import Image,ImageDraw
r=Path(__file__).resolve().parents[1];ch=int(sys.argv[1]);v=r/f'out/ch{ch}.mp4';w=r/f'work2/ch{ch}'
if '--quality' in sys.argv:v=r/f'out/quality-v3/ch{ch}.mp4';w=r/f'work2/quality-v3/ch{ch}'
probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(v)]))
(w/'export_probe.json').write_text(json.dumps(probe,indent=2))
vs=next(s for s in probe['streams'] if s['codec_type']=='video');a=next(s for s in probe['streams'] if s['codec_type']=='audio')
assert (vs['width'],vs['height'],vs['r_frame_rate'])==(1920,1080,'30/1')
assert a['sample_rate']=='48000'
assert abs(float(vs['duration'])-float(a['duration']))<.15
d=float(probe['format']['duration']);times=[1,12,d*.25,d*.5,max(0,d-10),max(0,d-4)]
canvas=Image.new('RGB',(1920,1160),'#222222');draw=ImageDraw.Draw(canvas)
for i,t in enumerate(times):
 p=w/f'export-{i}.jpg'
 subprocess.run(['ffmpeg','-y','-loglevel','error','-ss',str(t),'-i',str(v),'-frames:v','1','-q:v','2',str(p)],check=True)
 im=Image.open(p);im.thumbnail((640,540));x=i%3*640;y=i//3*580
 canvas.paste(im,(x,y+30));draw.text((x+8,y+6),f'{t:.2f}s',fill='white')
canvas.save(w/'export-review.jpg',quality=90)
result=subprocess.run(['ffmpeg','-v','error','-i',str(v),'-f','null','-'],capture_output=True,text=True)
(w/'decode-check.txt').write_text(f'exit={result.returncode}\n'+result.stderr)
assert result.returncode==0 and not result.stderr.strip(),result.stderr
print(f'Chapter {ch}: {d:.2f}s; matching 1080p30/AAC48k streams, full decode passed.',flush=True)
