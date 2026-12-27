#!/usr/bin/env python3
"""TM2 <-> PNG for the Lupin translation.   Needs: pip install pillow numpy

  python tm2_tool.py export  FILE.TM2  FILE.png          TM2 -> PNG (with transparency)
  python tm2_tool.py exportall FOLDER_TM2 FOLDER_PNG     all TM2 in a folder -> PNG
  python tm2_tool.py import  ORIGINAL.TM2 EDITED.png NEW.TM2            keep the original palette
  python tm2_tool.py import  ORIGINAL.TM2 EDITED.png NEW.TM2 --newpal   make a new 16/256-colour palette
  python tm2_tool.py importall FOLDER_TM2_ASLI FOLDER_PNG FOLDER_OUT [--newpal]

The PNG must have exactly the same width/height as the original TM2.
Use --newpal when you add colours the original image does not have (new logo, new colours);
without it every pixel is mapped to the nearest colour of the original palette.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tim2
from PIL import Image

def export(src, dst):
    d, p = tim2.read(src); tim2.to_image(p[0]).save(dst)
    if len(p) > 1: print('  note: %s has %d pictures, only the first is exported' % (src, len(p)))

def imp(orig, png, out, newpal):
    img = Image.open(png)
    if newpal: tim2.encode_new_palette(orig, img, out)
    else: tim2.encode_with_palette(orig, img, out)

a = sys.argv[1:]
if not a: print(__doc__); sys.exit()
newpal = '--newpal' in a; a = [x for x in a if x != '--newpal']
cmd = a[0]
if cmd == 'export': export(a[1], a[2])
elif cmd == 'exportall':
    os.makedirs(a[2], exist_ok=True)
    for fn in sorted(os.listdir(a[1])):
        if fn.upper().endswith('.TM2'):
            export(os.path.join(a[1], fn), os.path.join(a[2], os.path.splitext(fn)[0] + '.png')); print(fn)
elif cmd == 'import': imp(a[1], a[2], a[3], newpal); print('written', a[3])
elif cmd == 'importall':
    os.makedirs(a[3], exist_ok=True)
    for fn in sorted(os.listdir(a[2])):
        if not fn.lower().endswith('.png'): continue
        base = os.path.splitext(fn)[0]; orig = os.path.join(a[1], base + '.TM2')
        if not os.path.exists(orig): print('  no original TM2 for', fn); continue
        imp(orig, os.path.join(a[2], fn), os.path.join(a[3], base + '.TM2'), newpal); print(base + '.TM2')
else: print(__doc__)
