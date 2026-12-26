import sys,glob,os,numpy as np,collections
from PIL import Image
Image.MAX_IMAGE_PIXELS=None
for c in sys.argv[1:]:
    fs=sorted(glob.glob(f'pages/ch{c}/q*'))
    ims=[Image.open(f).convert('RGB') for f in fs]
    cn=collections.Counter(i.width for i in ims if i.width!=720)
    W=cn.most_common(1)[0][0] if cn else 720
    ims=[i for i in ims if i.width==W]
    # never upscale pages (skill 0b): keep native width
    a=np.concatenate([np.asarray(i) for i in ims],0)
    os.makedirs(f'raw/ch{c}col',exist_ok=True)
    Image.fromarray(a).save(f'raw/ch{c}col/col.png'); print(c,a.shape,W)
