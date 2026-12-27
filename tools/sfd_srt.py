#!/usr/bin/env python3
"""sfd_srt.py - burn an .srt subtitle file into an original Lupin Sansei .SFD movie.

Needs Python 3.8+, ffmpeg (ffmpeg.exe next to this script, in PATH, or --ffmpeg ...)
and sfd_tool.py in the same folder.

  python sfd_srt.py 34C15.SFD 34C15.srt 34C15_EN.SFD
  python sfd_srt.py ASLI_FOLDER SRT_FOLDER OUT_FOLDER        (batch: every SFD that has NAME.srt and/or
                                                              NAME.title.txt in SRT_FOLDER; finished
                                                              files are skipped when you run it again)
  NAME.title.txt = line 1: English chapter title (\\N = new line), line 2 (optional): start second or auto

Options
  --font "Arial"        font name (must be installed on the PC; default Arial)
  --size 22             font size in pixels of the 512x448 video (default 22)
  --margin 46           distance from the bottom edge (default 46 = inside the TV title-safe area)
  --color FFFFFF        text colour (default white), outline is always black
  --title "Text" --title-start 21.62
                        also cover a burned-in Japanese chapter title (blurred dark panel from
                        that second on) and write this English title over it. Use \\N for a new line.
                        --title-start auto  = start at the last scene change.

The audio, the CRI header and the stream layout of the original file are kept; the new SFD has
exactly the same size, so it goes back into the CVM in place (put it in patch\\TM2\\).
In the SRT you may use <i>...</i> and <b>...</b>. Line breaks in the SRT are kept.
"""
import os, sys, re, shutil, tempfile, argparse, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sfd_tool as ST

def srt_to_events(path):
    raw = open(path, 'rb').read()
    for enc in ('utf-8-sig', 'utf-16', 'cp1252'):
        try: txt = raw.decode(enc); break
        except UnicodeDecodeError: continue
    txt = txt.replace('\r\n', '\n').replace('\r', '\n')
    ev = []
    for block in re.split(r'\n\s*\n', txt.strip()):
        lines = [l for l in block.split('\n')]
        for i, l in enumerate(lines):
            m = re.match(r'\s*(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)', l)
            if m:
                g = [int(x) for x in m.groups()]
                t0 = g[0]*3600 + g[1]*60 + g[2] + g[3] / (1000 if len(m.group(4)) == 3 else 100)
                t1 = g[4]*3600 + g[5]*60 + g[6] + g[7] / (1000 if len(m.group(8)) == 3 else 100)
                text = '\n'.join(lines[i+1:]).strip()
                if text: ev.append((t0, t1, text))
                break
    return ev

def ass_time(t):
    cs = int(round(t * 100)); h = cs // 360000; m = cs // 6000 % 60; s = cs // 100 % 60
    return '%d:%02d:%02d.%02d' % (h, m, s, cs % 100)

def ass_text(t):
    t = t.replace('\\', '\\\\').replace('{', '(').replace('}', ')')
    t = re.sub(r'<\s*i\s*>', r'{\\i1}', t); t = re.sub(r'<\s*/\s*i\s*>', r'{\\i0}', t)
    t = re.sub(r'<\s*b\s*>', r'{\\b1}', t); t = re.sub(r'<\s*/\s*b\s*>', r'{\\b0}', t)
    t = re.sub(r'<[^>]+>', '', t)
    return t.replace('\n', '\\N')

def make_ass(events, a, title=None, title_start=None, end=None):
    col = a.color.upper(); bgr = col[4:6] + col[2:4] + col[0:2]
    L = ['[Script Info]', 'ScriptType: v4.00+', 'PlayResX: 512', 'PlayResY: 448',
         'ScaledBorderAndShadow: yes', 'WrapStyle: 0', '',
         '[V4+ Styles]',
         'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, '
         'Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, '
         'MarginR, MarginV, Encoding',
         # ScaleX 86: the 512x448 picture is shown 4:3 on TV (stretched ~17% wider)
         'Style: Sub,%s,%d,&H00%s,&H000000FF,&H00000000,&H80000000,-1,0,0,0,86,100,0,0,1,2,1,2,48,48,%d,1'
         % (a.font, a.size, bgr, a.margin),
         'Style: Title,%s,40,&H00F4F4F4,&H000000FF,&H00202020,&H90000000,-1,0,0,0,86,100,0,0,1,2.5,2,5,10,10,10,1'
         % a.title_font, '',
         '[Events]', 'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text']
    for t0, t1, text in events:
        L.append('Dialogue: 0,%s,%s,Sub,,0,0,0,,%s' % (ass_time(t0), ass_time(t1), ass_text(text)))
    if title:
        L.append('Dialogue: 1,%s,%s,Title,,0,0,0,,{\\pos(256,206)\\fad(300,0)}%s'
                 % (ass_time(title_start), ass_time(end + 1), title))
    return '\n'.join(L) + '\n'

def last_scene_change(sfd):
    r = subprocess.run([ST.FF, '-hide_banner', '-i', sfd, '-vf', "select='gt(scene,0.3)',showinfo",
                        '-an', '-f', 'null', '-'], capture_output=True, text=True, errors='ignore')
    ts = [float(x) for x in re.findall(r'pts_time:([0-9.]+)', r.stderr)]
    return ts[-1] if ts else 0.0

def one(sfd, srt, out, a):
    d = open(sfd, 'rb').read(); T, es, pics = ST.timeline(d); dur = len(pics) * 1001 / 30000
    events = srt_to_events(srt) if srt else []
    tstart = None
    if a.title:
        tstart = last_scene_change(sfd) if a.title_start in (None, 'auto') else float(a.title_start)
        print('  chapter title from %.2f s' % tstart)
    tmp = tempfile.mkdtemp(prefix='sfdsrt_')
    try:
        open(os.path.join(tmp, 'sub.ass'), 'w', encoding='utf-8').write(make_ass(events, a, a.title, tstart, dur))
        shutil.copy(sfd, os.path.join(tmp, 'in.sfd'))
        vf = 'ass=sub.ass'
        if a.title:
            vf = ("split[a][b];[b]crop=384:144:64:136,boxblur=24:3,eq=brightness=-0.18,format=yuva420p,"
                  "geq=lum='p(X,Y)':cb='p(X,Y)':cr='p(X,Y)':a='255*min(1,min(min(X,W-X),min(Y,H-Y))/20)'[c];"
                  "[a][c]overlay=64:136:enable='gte(t,%.3f)',ass=sub.ass" % tstart)
        print('%s + %s: %d subtitle(s)' % (os.path.basename(sfd), os.path.basename(srt) if srt else '-', len(events)))
        # only the GOPs that show text are re-encoded; the rest stay the original bytes
        ranges = [(t0, t1) for t0, t1, _ in events] + ([(tstart, dur + 1)] if a.title else [])
        ST.build(os.path.join(tmp, 'in.sfd'), 'in.sfd', os.path.abspath(out), 'keep', a.quality, vf=vf, cwd=tmp, tmp=tmp,
                 layout=a.layout, bframes=a.bframes, tmpgenc=not a.no_tmpgenc, closed=a.closed_gop,
                 ranges=None if a.all_gops else ranges)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('sfd'); ap.add_argument('srt'); ap.add_argument('out')
    ap.add_argument('--font', default='Arial'); ap.add_argument('--title-font', default='Georgia')
    ap.add_argument('--size', type=int, default=22); ap.add_argument('--margin', type=int, default=46)
    ap.add_argument('--color', default='FFFFFF')
    ap.add_argument('--title'); ap.add_argument('--title-start')
    ap.add_argument('--quality', type=int); ap.add_argument('--ffmpeg', default='ffmpeg')
    ap.add_argument('--layout', choices=['matched', 'compact', 'paced', 'filled', 'aligned', 'packed'], default='matched')
    ap.add_argument('--bframes', type=int, default=0)
    ap.add_argument('--no-tmpgenc', action='store_true')
    ap.add_argument('--closed-gop', action='store_true')
    ap.add_argument('--all-gops', action='store_true', help='re-encode every GOP, not only those with text')
    ap.add_argument('--redo', action='store_true', help='batch: encode again even if the output exists')
    a = ap.parse_args(); ST.FF = ST.find_ffmpeg(a.ffmpeg)
    if os.path.isdir(a.sfd):
        # batch: every SFD that has NAME.srt and/or NAME.title.txt in the SRT folder
        import time, copy
        os.makedirs(a.out, exist_ok=True)
        jobs = []
        for fn in sorted(os.listdir(a.sfd)):
            if not fn.upper().endswith('.SFD'): continue
            base = os.path.splitext(fn)[0]
            srt = os.path.join(a.srt, base + '.srt'); ttl = os.path.join(a.srt, base + '.title.txt')
            if not os.path.exists(srt) and not os.path.exists(ttl): continue
            jobs.append((fn, srt if os.path.exists(srt) else None, ttl if os.path.exists(ttl) else None))
        print('%d movie(s) to do' % len(jobs))
        done = skipped = 0; failed = []; t0 = time.time()
        for i, (fn, srt, ttl) in enumerate(jobs):
            outp = os.path.join(a.out, fn)
            if os.path.exists(outp) and not a.redo:
                print('[%d/%d] %s already done - skipped (use --redo to encode again)' % (i + 1, len(jobs), fn)); skipped += 1; continue
            b = copy.copy(a)
            if ttl:
                lines = [l.rstrip('\r\n') for l in open(ttl, encoding='utf-8-sig')]
                b.title = lines[0] if lines else None
                b.title_start = lines[1].strip() if len(lines) > 1 and lines[1].strip() else 'auto'
            print('\n[%d/%d] %s' % (i + 1, len(jobs), fn))
            try:
                one(os.path.join(a.sfd, fn), srt, outp + '.part', b)
                os.replace(outp + '.part', outp); done += 1
            except (SystemExit, Exception) as e:
                failed.append((fn, str(e))); print('  FAILED: %s' % e)
                if os.path.exists(outp + '.part'): os.remove(outp + '.part')
        mins = (time.time() - t0) / 60
        print('\n%d done, %d skipped, %d failed in %.0f min' % (done, skipped, len(failed), mins))
        for fn, e in failed: print('  FAILED %s: %s' % (fn, e))
    else:
        one(a.sfd, a.srt, a.out, a)
