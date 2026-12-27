"""Rendering helpers for English replacement textures."""
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
F = os.environ.get('LUPIN_FONTS', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')) + os.sep
FONTS = {
    'cond': F + 'roboto-condensed-latin-500-normal.ttf',
    'cond7': F + 'roboto-condensed-latin-700-normal.ttf',
    'cond4': F + 'roboto-condensed-latin-400-normal.ttf',
    'bebas': F + 'bebas-neue-latin-400-normal.ttf',
}
def font(name, size): return ImageFont.truetype(FONTS.get(name, name), size)

def text_mask(text, fnt, size_wh, xy, anchor='la', spacing=0):
    m = Image.new('L', size_wh, 0); d = ImageDraw.Draw(m)
    d.text(xy, text, font=fnt, fill=255, anchor=anchor)
    return m

def fit_font(text, name, size, maxw, minsize=10):
    while size > minsize:
        f = font(name, size)
        if f.getlength(text) <= maxw: return f
        size -= 1
    return font(name, minsize)

def dilate(m, r):
    for _ in range(r): m = m.filter(ImageFilter.MaxFilter(3))
    return m

def layer(mask, rgb):
    im = Image.new('RGBA', mask.size, rgb + (0,)); im.putalpha(mask); return im

def outlined(mask, fill=(243, 243, 243), rings=((2, (10, 108, 4)), (3, (12, 64, 7))), soft=0):
    """mask -> RGBA with concentric outline rings (radius, colour); outermost drawn first."""
    out = Image.new('RGBA', mask.size, (0, 0, 0, 0))
    for r, col in sorted(rings, key=lambda t: -t[0]):
        mm = dilate(mask, r)
        if soft: mm = mm.filter(ImageFilter.GaussianBlur(soft))
        out.alpha_composite(layer(mm, col))
    out.alpha_composite(layer(mask, fill))
    return out
