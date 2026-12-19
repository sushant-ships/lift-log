# montage: default view, s=0 and s=1 for a list of ids, 2 exercises per row
import sys
from PIL import Image, ImageDraw
out, ids = sys.argv[1], sys.argv[2:]
ims = [[Image.open(f'{out}/{i}_default_{s}.png') for s in ('0', '1')] for i in ids]
w, h = ims[0][0].size
m = Image.new('RGB', (w*4, h*((len(ids)+1)//2)), (11, 13, 18)); dr = ImageDraw.Draw(m)
for k, pair in enumerate(ims):
    for c, im in enumerate(pair): m.paste(im, ((k % 2)*2*w+c*w, (k//2)*h))
    dr.text(((k % 2)*2*w+6, (k//2)*h+4), ids[k], fill=(255, 255, 0))
m.save(f'{out}/all_{ids[0]}.jpg', quality=82)
