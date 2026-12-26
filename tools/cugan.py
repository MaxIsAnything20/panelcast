"""Real-CUGAN Pro conservative 3x ONNX, bounded tiles and preserved RGB range."""
from pathlib import Path
from functools import lru_cache
import os
import numpy as np
from PIL import Image
import onnxruntime as ort

def model_path():
    return Path(os.environ.get('CUGAN_MODEL',str(Path(os.environ.get('SR_MODELS','models'))/'pro-conservative-up3x.onnx')))

@lru_cache(maxsize=1)
def session():
    options=ort.SessionOptions();options.intra_op_num_threads=4;options.inter_op_num_threads=1
    s=ort.InferenceSession(str(model_path()),sess_options=options,providers=['CPUExecutionProvider'])
    actual={x.name:x.type for x in s.get_inputs()}
    if actual!={'image':'tensor(float)','alpha':'tensor(float)'}:
        raise ValueError(f'Unexpected CUGAN input schema: {actual}')
    return s

def upscale(im,tile=192,pad=12,alpha=1.0):
    if tile<32 or pad<0:raise ValueError('Invalid CUGAN tile settings')
    # This specific ONNX export takes RGB floats in [0,1] and returns uint8.
    a=np.asarray(im.convert('RGB'),dtype=np.float32)/255.0
    h,w=a.shape[:2];result=np.empty((h*3,w*3,3),dtype=np.uint8);s=session()
    for y in range(0,h,tile):
        for x in range(0,w,tile):
            y0=max(0,y-pad);x0=max(0,x-pad);y1=min(h,y+tile+pad);x1=min(w,x+tile+pad)
            inp=np.ascontiguousarray(a[y0:y1,x0:x1].transpose(2,0,1)[None])
            out=s.run(None,{'image':inp,'alpha':np.array(alpha,dtype=np.float32)})[0]
            if out.shape!=(1,3,(y1-y0)*3,(x1-x0)*3):raise ValueError(f'Unexpected CUGAN output: {out.shape}')
            out=np.clip(out[0].transpose(1,2,0),0,255).astype(np.uint8)
            ey=min(h,y+tile);ex=min(w,x+tile)
            result[y*3:ey*3,x*3:ex*3]=out[(y-y0)*3:(ey-y0)*3,(x-x0)*3:(ex-x0)*3]
    return Image.fromarray(result)

if __name__=='__main__':
    import sys,time
    start=time.monotonic();upscale(Image.open(sys.argv[1])).save(sys.argv[2]);print(f'CUGAN finished in {time.monotonic()-start:.1f}s')
