#!/usr/bin/env python3
"""sfd_tool.py - turn an edited MP4 back into a Sofdec .SFD for Lupin Sansei (PS2).

Needs Python 3.8+ and ffmpeg (ffmpeg.exe in PATH, or give --ffmpeg C:\\path\\ffmpeg.exe).

  python sfd_tool.py build  ORIGINAL.SFD  EDITED.mp4  NEW.SFD            (keeps the original audio)
  python sfd_tool.py build  ORIGINAL.SFD  EDITED.mp4  NEW.SFD --audio mp4  (uses the MP4's audio)
  python sfd_tool.py tomp4  ORIGINAL.SFD  PREVIEW.mp4                     (SFD -> MP4, optional)
  python sfd_tool.py info   FILE.SFD
  python sfd_tool.py baseline ORIGINAL.SFD TEST.SFD   (original video re-muxed by this tool: for testing)

How it works: the original SFD is used as a template. Its CRI header, pack layout and clock
are kept; only the video packets (and with --audio mp4 the audio packets) get new content.
The new SFD therefore has exactly the same size as the original and fits back in place.
"""
import os, sys, struct, bisect, subprocess, tempfile, shutil, argparse

# ---------------------------------------------------------------- MPEG-1 program stream
def ts_read(b):
    return ((b[0] >> 1) & 7) << 30 | b[1] << 22 | (b[2] >> 1) << 15 | b[3] << 7 | b[4] >> 1

def ts_write(prefix, v):
    return bytes([(prefix << 4) | (((v >> 30) & 7) << 1) | 1, (v >> 22) & 0xFF, (((v >> 15) & 0x7F) << 1) | 1,
                  (v >> 7) & 0xFF, ((v & 0x7F) << 1) | 1])

def packs(d):
    i = 0; n = len(d)
    while i < n:
        if d[i:i+4] != b'\x00\x00\x01\xba':
            yield i, n - i, [('tail', i, n - i)]; return
        j = i + 12; pk = []
        while j + 6 <= n and d[j:j+3] == b'\x00\x00\x01' and d[j+3] != 0xBA:
            sid = d[j+3]
            if sid == 0xB9: pk.append((sid, j, 0)); j += 4; break
            ln = struct.unpack('>H', d[j+4:j+6])[0]
            pk.append((sid, j, ln)); j += 6 + ln
        yield i, j - i, pk
        i = j

def pes_parse(d, j, ln):
    p = j + 6; k = p
    while d[k] == 0xFF: k += 1
    if d[k] >> 6 == 1: k += 2
    f = d[k] >> 4; pts = dts = None
    if f == 2: pts = ts_read(d[k:k+5]); k += 5
    elif f == 3: pts = ts_read(d[k:k+5]); dts = ts_read(d[k+5:k+10]); k += 10
    else: k += 1
    return k - p, pts, dts

def stream_bytes(d, want):
    out = bytearray()
    for o, size, pk in packs(d):
        for sid, j, ln in pk:
            if sid == want:
                h, _, _ = pes_parse(d, j, ln); out += d[j+6+h:j+6+ln]
    return bytes(out)

def pictures(es):
    pics = []; p = 0
    while True:
        p = es.find(b'\x00\x00\x01\x00', p)
        if p < 0: break
        pics.append((p, (es[p+5] >> 3) & 7, (es[p+4] << 2) | (es[p+5] >> 6))); p += 4
    return pics

def display_index(es, pics):
    gops = []; p = 0
    while True:
        p = es.find(b'\x00\x00\x01\xb8', p)
        if p < 0: break
        gops.append(p); p += 4
    disp = []; gi = 0; base = 0; cnt = 0
    for off, t, tr in pics:
        while gi < len(gops) and gops[gi] < off: base = cnt; gi += 1
        cnt += 1; disp.append(base + tr)
    return disp

def timeline(d):
    es = stream_bytes(d, 0xE0); pics = pictures(es); disp = display_index(es, pics)
    offs = [x[0] for x in pics]; T = {}; pos = 0
    for o, size, pk in packs(d):
        for sid, j, ln in pk:
            if sid != 0xE0: continue
            h, pts, dts = pes_parse(d, j, ln); L = ln - h
            if pts is not None:
                k = bisect.bisect_left(offs, pos)
                if k < len(offs) and offs[k] < pos + L: T[disp[k]] = pts
            pos += L
    out = []
    for i in range(len(pics)):
        out.append(T[i] if i in T else (out[-1] + 3003 if out else 0))
    return out, es, pics

def ends(es, pics):
    o = [p[0] for p in pics]
    return [o[i + 1] if i + 1 < len(o) else len(es) for i in range(len(o))]

def pack_scrs(d):
    return [ts_read(d[o + 4:o + 9]) if not (pk and pk[0][0] == 'tail') else None for o, size, pk in packs(d)]



ZIGZAG = [0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14,
          21, 28, 35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39, 46, 53,
          60, 61, 54, 47, 55, 62, 63]

def orig_matrices(es):
    """(intra, inter) quantiser matrices of the original sequence header in raster order, or None"""
    class R:
        def __init__(s, b, p): s.b = b; s.p = p * 8
        def r(s, n):
            v = 0
            for _ in range(n): v = (v << 1) | ((s.b[s.p >> 3] >> (7 - (s.p & 7))) & 1); s.p += 1
            return v
    b = R(es, es.find(b'\x00\x00\x01\xb3') + 4); b.r(12); b.r(12); b.r(4); b.r(4); b.r(18); b.r(1); b.r(10); b.r(1)
    res = []
    for _ in range(2):
        if b.r(1):
            zz = [b.r(8) for _ in range(64)]; m = [0] * 64
            for i, v in enumerate(zz): m[ZIGZAG[i]] = v
            res.append(m)
        else: res.append(None)
    return res

def use_orig_header(new_es, old_es):
    """replace the sequence header block of new_es (up to the first GOP) by the original one"""
    a = new_es.find(b'\x00\x00\x01\xb8'); b = old_es.find(b'\x00\x00\x01\xb8')
    return old_es[:b] + new_es[a:]

def find_all(es, code):
    res = []; p = es.find(code)
    while p >= 0: res.append(p); p = es.find(code, p + 4)
    return res

def segments(es):
    """split points: start of each picture INCLUDING the sequence/GOP headers right before it"""
    pics = [p[0] for p in pictures(es)]
    heads = sorted(find_all(es, b'\x00\x00\x01\xb8') + find_all(es, b'\x00\x00\x01\xb3'))
    res = []; prev_pic = -1
    for off in pics:
        st = off
        i = bisect.bisect_left(heads, off)
        # header start codes between the previous picture and this one belong to this picture
        while i > 0 and heads[i - 1] > prev_pic:
            i -= 1; st = heads[i]
        res.append(st); prev_pic = off
    return res

def strip_repeated_seq_headers(es):
    """keep the first sequence header, drop the repeats (they sit right before a GOP header)"""
    first = es.find(b'\x00\x00\x01\xb3'); out = bytearray(es[:first + 4]); p = first + 4
    while True:
        q = es.find(b'\x00\x00\x01\xb3', p)
        if q < 0: out += es[p:]; break
        g = es.find(b'\x00\x00\x01\xb8', q)
        out += es[p:q]; p = g
    return bytes(out)

def align_es(new_es, old_es):
    """Pad the new stream with zero bytes (legal MPEG stuffing before start codes) so that every
    picture starts at exactly the same byte position as in the original. Then the packet layout,
    every PTS/DTS and the decoder buffer timing are identical to the original file.
    Returns None if some picture is bigger than the room the original had."""
    so = segments(old_es); sn = segments(new_es)
    if len(so) != len(sn): return None
    body = new_es
    if body.endswith(b'\x00\x00\x01\xb7'): body = body[:-4]
    sn = sn + [len(body)]; so_end = so + [len(old_es) - 4]
    out = bytearray()
    for k in range(len(so)):
        # start where the original picture started; if the previous picture ran over, start right after it
        if len(out) < so[k]: out += bytes(so[k] - len(out))
        out += body[sn[k]:sn[k + 1]]
    if len(out) > len(old_es) - 4: return None
    out += bytes(len(old_es) - 4 - len(out)) + b'\x00\x00\x01\xb7'
    return bytes(out)


def align_es_userdata(new_es, old_es):
    """Like align_es, but the gaps are filled with MPEG user_data (00 00 01 B2 + 0xFF bytes) placed
    inside the picture header, right before the first slice. No zero runs, no padding packets:
    every picture occupies the same bytes as in the original whenever it is not bigger."""
    so = segments(old_es); sn = segments(new_es)
    if len(so) != len(sn): return None
    body = new_es[:-4] if new_es.endswith(b'\x00\x00\x01\xb7') else new_es
    sn = sn + [len(body)]; so = so + [len(old_es) - 4]
    # latest possible start of every picture so that everything still fits before the end
    n = len(so) - 1; lim = [0] * (n + 1); lim[n] = so[n]
    for k in range(n - 1, -1, -1):
        lim[k] = min(so[k], lim[k + 1] - (sn[k + 1] - sn[k]))
    if lim[0] < 0: return None
    tgt = [min(so[k], lim[k]) for k in range(n)] + [so[n]]
    out = bytearray()
    for k in range(n):
        seg = body[sn[k]:sn[k + 1]]
        if len(out) > lim[k]: return None
        room = tgt[k + 1] - (len(out) + len(seg))   # filler so that picture k+1 starts where the original one did
        if room >= 4:
            p = seg.find(b'\x00\x00\x01\x01')       # first slice of this picture
            seg = seg[:p] + b'\x00\x00\x01\xb2' + b'\xff' * (room - 4) + seg[p:]
        out += seg
    if len(out) > len(old_es) - 4: return None
    if len(out) < len(old_es) - 4:
        n = len(old_es) - 4 - len(out)
        out += (b'\x00\x00\x01\xb2' + b'\xff' * (n - 4)) if n >= 4 else b'\xff' * n
    return bytes(out + b'\x00\x00\x01\xb7')

def end_packs(d, es, pics):
    """pack number in which each picture of the ORIGINAL stream is complete"""
    e = ends(es, pics); res = []; pos = 0; k = 0
    for pi, (o, size, pk) in enumerate(packs(d)):
        for sid, j, ln in pk:
            if sid == 0xE0:
                h, _, _ = pes_parse(d, j, ln); pos += ln - h
        while k < len(e) and e[k] <= pos: res.append(pi); k += 1
    return res

def remux(d, new_es, new_audio=None, cut=True, pace=False, drop=False):
    """Put new_es (and optionally new ADX audio) into the packet layout of SFD d.
    Every picture starts a new video packet, so every picture gets its own PTS (like the original)."""
    T, old_es, old_pics = timeline(d)
    pics = pictures(new_es)
    if len(pics) != len(old_pics):
        raise SystemExit('frame count %d != original %d' % (len(pics), len(old_pics)))
    disp = display_index(new_es, pics); offs = [p[0] for p in pics] + [len(new_es)]
    old_end = end_packs(d, old_es, old_pics); new_ends = ends(new_es, pics)
    out = bytearray(); pos = 0; N = len(new_es); apos = 0; done_at = [None] * len(pics); kdone = 0
    skipped = 0
    if pace:
        so_ = segments(old_es); sn = segments(new_es); opos = 0; vslot = 0
        old_caps = []
        for o_, s_, pk_ in packs(d):
            for sid_, j_, ln_ in pk_:
                if sid_ == 0xE0:
                    h_, _, _ = pes_parse(d, j_, ln_); old_caps.append(ln_ - h_)
    for pi, (o, size, pk) in enumerate(packs(d)):
        if pk and pk[0][0] == 'tail': out += d[o:o + size]; continue
        out += d[o:o + 12]
        for sid, j, ln in pk:
            if sid == 0xB9: out += d[j:j + 4]; continue
            if sid == 0xC0 and new_audio is not None:
                h, _, _ = pes_parse(d, j, ln); L = ln - h
                out += d[j:j + 6 + h] + new_audio[apos:apos + L]; apos += L; continue
            if sid != 0xE0: out += d[j:j + 6 + ln]; continue
            if pos >= N:
                if drop and len(pk) == 1:
                    del out[-12:]; skipped += 1
                    if pace: vslot += 1; opos += old_caps[vslot - 1]
                    continue
                if pace: vslot += 1; opos += old_caps[vslot - 1]
                out += b'\x00\x00\x01\xbe' + struct.pack('>H', ln) + b'\xff' * ln; continue
            datacap = ln - 12; end = min(N, pos + datacap)
            if pace:
                # never run ahead of the original: picture j may only start once the original
                # stream has reached the start of its own picture j (padding packets meanwhile)
                ocap = old_caps[vslot]; vslot += 1
                j = bisect.bisect_left(sn, pos)
                while j < len(sn) and so_[j] < opos + ocap: j += 1   # pictures the original has started by now
                allowed = sn[j] if j < len(sn) else N             # the next one has to wait
                opos += ocap
                if pos >= allowed:
                    if drop and len(pk) == 1:            # pack holds only this video packet: leave it out
                        del out[-12:]; skipped += 1; continue
                    out += b'\x00\x00\x01\xbe' + struct.pack('>H', ln) + b'\xff' * ln; continue
            k = bisect.bisect_left(offs, pos)            # first picture starting at/after pos
            ts = b'\x0f'
            if offs[k] < end and k < len(pics):
                # one picture start per packet (each picture gets its own PTS, like the original),
                # but only while we are ahead of the original schedule: tiny pictures (black or
                # still frames) must be allowed to share a packet, otherwise we would fall behind.
                if offs[k + 1] < end and offs[k + 1] > offs[k] and cut and pi < old_end[k] - 2: end = offs[k + 1]
                t = pics[k][1]; pts = T[disp[k]]
                ts = ts_write(3, pts) + ts_write(1, T[k]) if t in (1, 2) else ts_write(2, pts)
            chunk = new_es[pos:end]
            body = b'\xff' * (10 - len(ts)) + b'\x60\x2e' + ts + chunk
            pes = b'\x00\x00\x01\xe0' + struct.pack('>H', len(body)) + body
            rest = 6 + ln - len(pes)
            if rest:
                if rest < 6:   # too small for a padding packet: use PES stuffing instead (max 16)
                    body = b'\xff' * rest + body; pes = b'\x00\x00\x01\xe0' + struct.pack('>H', len(body)) + body
                else:
                    pes += b'\x00\x00\x01\xbe' + struct.pack('>H', rest - 6) + b'\xff' * (rest - 6)
            out += pes; pos = end
            while kdone < len(pics) and new_ends[kdone] <= pos: done_at[kdone] = pi; kdone += 1
    # timing check: a picture must be complete before the decoder needs it. For every picture
    # margin = decode time (DTS) - clock (SCR) of the pack in which it is complete. The original
    # file has a smallest margin; the new file may not go below it (by more than TOLERANCE ticks).
    scr = pack_scrs(d)
    m_old = min(T[i] - scr[old_end[i]] for i in range(len(old_pics)))
    lates = []
    for i in range(len(pics)):
        if done_at[i] is None: lates.append((i, 10 ** 9)); continue
        m = T[i] - scr[done_at[i]]
        if m < m_old: lates.append((i, m_old - m))
    worst = max((x[1] for x in lates), default=0)
    if drop and len(out) < len(d): out += b'\xff' * (len(d) - len(out))
    return bytes(out), dict(fits=pos >= N, late=len(lates), worst=worst, lates=lates[:5], video=N)

# ---------------------------------------------------------------- ffmpeg helpers
FF = 'ffmpeg'
TOLERANCE = 400   # 90 kHz ticks (~4 ms, one packet): never noticeably tighter than the original
MAXRATE, BUFSIZE = 3500, 1179648

def find_ffmpeg(given):
    here = os.path.dirname(os.path.abspath(__file__))
    for c in (given, os.path.join(here, 'ffmpeg.exe'), os.path.join(here, 'ffmpeg'),
              os.path.join(here, 'bin', 'ffmpeg.exe'), r'C:\ffmpeg\bin\ffmpeg.exe'):
        if c and (os.path.isfile(c) or shutil.which(c)):
            return c if os.path.isfile(c) else shutil.which(c)
    raise SystemExit('ffmpeg tidak ditemukan. Taruh ffmpeg.exe di folder yang sama dengan sfd_tool.py,\n'
                     'atau jalankan dengan --ffmpeg "C:\\lokasi\\ffmpeg.exe".\n'
                     'Unduh: https://www.gyan.dev/ffmpeg/builds/  (ffmpeg-release-essentials.zip, isi folder bin)')

def run(args, cwd=None):
    r = subprocess.run([FF, '-hide_banner', '-v', 'error', '-y'] + args, cwd=cwd)
    if r.returncode: raise SystemExit('ffmpeg failed: ' + ' '.join(args))

def encode_video(src, n_frames, kbps, out, tmp, vf=None, cwd=None, extra=()):
    vf = vf or ('fps=30000/1001,scale=512:448:flags=lanczos,setsar=1,'
                'tpad=stop_mode=clone:stop_duration=5')
    common = ['-c:v', 'mpeg2video', '-profile:v', '4', '-level:v', '8', '-pix_fmt', 'yuv420p',
              '-g', '18', '-sc_threshold', '1000000000', '-maxrate', '%dk' % MAXRATE,
              '-bufsize', str(BUFSIZE), '-rc_init_occupancy', str(BUFSIZE // 2), '-mbd', 'bits',
              '-qmin', '2', '-qmax', '28',
              '-intra_vlc', '1', '-non_linear_quant', '1', '-dc', '10', '-seq_disp_ext', 'never', '-an', '-frames:v', str(n_frames),
              '-b:v', '%dk' % kbps, '-f', 'mpeg2video']
    run_progress(['-i', src, '-vf', vf] + common[:-2] + list(extra) + common[-2:] + [out], n_frames, cwd)

def run_progress(args, total, cwd=None, label='  video'):
    """run ffmpeg and draw a 0-100 % progress bar from its frame counter"""
    p = subprocess.Popen([FF, '-hide_banner', '-v', 'error', '-y', '-nostats', '-progress', 'pipe:1'] + args,
                         cwd=cwd, stdout=subprocess.PIPE, text=True, errors='ignore')
    def bar(done):
        pct = min(100, int(done * 100 / max(1, total))); n = pct * 30 // 100
        sys.stdout.write('\r%s [%s%s] %3d%%  (%d/%d frames)' % (label, '#' * n, '-' * (30 - n), pct, min(done, total), total))
        sys.stdout.flush()
    bar(0)
    for line in p.stdout:
        if line.startswith('frame='):
            try: bar(int(line.split('=')[1]))
            except ValueError: pass
    p.wait(); bar(total) if p.returncode == 0 else None; print()
    if p.returncode: raise SystemExit('ffmpeg failed: ' + ' '.join(args))

def encode_audio(src, d, tmp):
    """MP4 audio -> ADX data with the ORIGINAL ADX header, exact original length"""
    adx0 = stream_bytes(d, 0xC0)
    hlen = struct.unpack('>H', adx0[2:4])[0] + 4
    ch = adx0[7]; rate = struct.unpack('>I', adx0[8:12])[0]; samples = struct.unpack('>I', adx0[12:16])[0]
    wav = os.path.join(tmp, 'a.wav'); out = os.path.join(tmp, 'a.adx')
    # two steps: going straight from AAC to ADX loses samples in some ffmpeg builds
    run(['-i', src, '-vn', '-ac', str(ch),
         '-af', 'aresample=%d,apad=whole_dur=%.6f,atrim=end_sample=%d' % (rate, samples / rate + 0.05, samples),
         '-c:a', 'pcm_s16le', wav])
    run(['-i', wav, '-c:a', 'adpcm_adx', '-f', 'adx', out])
    a = open(out, 'rb').read(); ah = struct.unpack('>H', a[2:4])[0] + 4
    data = a[ah:]
    need = len(adx0) - hlen
    data = data[:need] + bytes(max(0, need - len(data)))
    return adx0[:hlen] + data


def gop_header(es, p):
    return es[p:p + 8]


def max_f_code(es):
    """largest motion-vector range code (f_code) used by any picture"""
    m = 0; p = 0
    while True:
        p = es.find(b'\x00\x00\x01\xb5', p)
        if p < 0: return m
        if es[p + 4] >> 4 == 8:
            bits = int.from_bytes(es[p + 4:p + 9], 'big')
            m = max([m] + [c for c in ((bits >> (32 - 4 * i)) & 15 for i in range(4)) if c != 15])
        p += 4

def orig_dc_precision(es):
    p = 0
    while True:
        p = es.find(b'\x00\x00\x01\xb5', p)
        if p < 0: return 9
        if es[p + 4] >> 4 == 8: return 8 + ((es[p + 6] >> 2) & 3)
        p += 4

def no_seq_headers(data):
    """drop every sequence header (+ its extensions) - ffmpeg repeats one before each intra-only
    picture, with a different aspect ratio, bitrate and buffer size. The original movies have just
    one at the very start; a real PS2 freezes on the repeats (PCSX2 does not)."""
    out = bytearray(); p = 0
    while True:
        q = data.find(b'\x00\x00\x01\xb3', p)
        if q < 0: out += data[p:]; return bytes(out)
        g = data.find(b'\x00\x00\x01\xb8', q)
        out += data[p:q]; p = g if g >= 0 else len(data)

def one_gop(data):
    """bf=0 chunk: keep only the first GOP header and number the pictures 0,1,2,... (temporal_reference)"""
    first = data.find(b'\x00\x00\x01\xb8')
    if data.find(b'\x00\x00\x01\xb8', first + 8) < 0: return data   # one GOP already: keep its numbering (B pictures)
    out = bytearray(data[:first + 8]); p = first + 8
    while True:
        q = data.find(b'\x00\x00\x01\xb8', p)
        if q < 0: out += data[p:]; break
        out += data[p:q]; p = q + 8
    tr = 0; p = 0
    while True:
        p = out.find(b'\x00\x00\x01\x00', p)
        if p < 0: break
        out[p + 4] = (tr >> 2) & 0xFF; out[p + 5] = (out[p + 5] & 0x3F) | ((tr & 3) << 6)
        tr += 1; p += 4
    return bytes(out)

def build_matched(orig, src, outp, audio='keep', vf=None, cwd=None, tmp=None, ranges=None, bf=0):
    """Re-encode GOP by GOP so that the new video takes (almost) exactly as many bytes as the original
    up to every GOP. Tests on PS2/PCSX2 showed the CRI player stalls once the new video falls about
    200-300 KB behind the original, so the running difference is kept small all the time.
    ranges: list of (start, end) seconds that need new pictures (subtitles); GOPs outside them are
    copied from the original byte for byte. None = re-encode everything."""
    d = open(orig, 'rb').read()
    T, es, pics = timeline(d)
    n = len(pics); disp = display_index(es, pics)
    gops = find_all(es, b'\x00\x00\x01\xb8'); offs = [p[0] for p in pics]
    # GOP g: decode pictures [k0,k1) = display frames [base, base+len); target = original bytes of the GOP
    G = []
    for gi, gp in enumerate(gops):
        k0 = bisect.bisect_left(offs, gp); k1 = bisect.bisect_left(offs, gops[gi + 1]) if gi + 1 < len(gops) else n
        start = gp if gi else 0
        end = gops[gi + 1] if gi + 1 < len(gops) else len(es) - 4
        G.append((min(disp[k0:k1]), k1 - k0, end - start))
    mi, mn = orig_matrices(es)
    DC = orig_dc_precision(es)     # same intra DC precision as the original (TMPGEnc: 9 bits)
    BF = bf                        # B pictures like the original (closed GOP: I P B B P B B ...)
    W, H = 512, 448; fsz = W * H * 3 // 2
    own_tmp = tmp is None; tmp = tmp or tempfile.mkdtemp(prefix='sfd_')
    try:
        raw = os.path.join(tmp, 'frames.yuv')
        vf = vf or 'fps=30000/1001,scale=512:448:flags=lanczos,setsar=1,tpad=stop_mode=clone:stop_duration=5'
        print('  preparing frames ...')
        run_progress(['-i', src, '-vf', vf, '-frames:v', str(n), '-pix_fmt', 'yuv420p', '-f', 'rawvideo', raw], n, cwd, '  frames')
        if os.path.getsize(os.path.join(cwd or '', raw) if not os.path.isabs(raw) else raw) < n * fsz:
            raise SystemExit('source has fewer frames than the original movie')
        new_audio = encode_audio(src if os.path.isabs(src) or not cwd else os.path.join(cwd, src), d, tmp) if audio == 'mp4' else None
        fr = open(raw, 'rb')
        def enc(base, cnt, q, out, intra=False):
            fr.seek(base * fsz); data = fr.read(cnt * fsz)
            args = [FF, '-hide_banner', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', '%dx%d' % (W, H),
                    '-r', '30000/1001', '-i', '-', '-c:v', 'mpeg2video', '-profile:v', '4', '-level:v', '8',
                    '-g', '1' if intra else str(cnt), '-bf', '0' if intra else str(BF), '-flags', '+cgop', '-sc_threshold', '1000000000',
                    '-qscale:v', str(q), '-qmin', '1', '-qmax', '28', '-intra_vlc', '1', '-non_linear_quant', '1', '-dc', str(DC),
                    '-seq_disp_ext', 'never', '-me_range', '56', '-mbd', 'bits', '-an']
            if mi: args += ['-intra_matrix', ','.join(map(str, mi))]
            if mn: args += ['-inter_matrix', ','.join(map(str, mn))]
            args += ['-f', 'mpeg2video', out]
            r = subprocess.run(args, input=data)
            if r.returncode: raise SystemExit('ffmpeg failed while encoding a GOP')
            b = open(out, 'rb').read()
            g = b.find(b'\x00\x00\x01\xb8')
            if b.endswith(b'\x00\x00\x01\xb7'): b = b[:-4]
            return one_gop(no_seq_headers(b[g:]))
        out = bytearray(es[:gops[0]])          # original sequence header (same matrices)
        carry = 0; q = 4; tmpf = os.path.join(tmp, 'g.m2v'); worst = 0
        # stay a little BELOW the original byte count all the time: more bytes than the original
        # would make every later picture arrive late (a real PS2 freezes, PCSX2 does not mind);
        # far fewer bytes makes PCSX2 stall (seen at 200-300 KB). Target: 8 KB below.
        CUSHION = -8 * 1024
        def cushion(gi):          # ramps in over the first GOPs
            return max(CUSHION, CUSHION * gi // 4)
        def needed(base, cnt):
            if ranges is None: return True
            a, b = base * 1001 / 30000 - 0.1, (base + cnt) * 1001 / 30000 + 0.1
            return any(t0 < b and t1 > a for t0, t1 in ranges)
        kept = 0
        for gi, (base, cnt, target) in enumerate(G):
            budget = target + carry - 8 + cushion(gi) - (cushion(gi - 1) if gi else 0)
            if not needed(base, cnt):
                start = gops[gi]; end = gops[gi + 1] if gi + 1 < len(gops) else len(es) - 4
                data = es[start:end]; out += data; kept += 1
                carry = budget + 8 - len(data) + (gops[0] if gi == 0 else 0)
                pct = (gi + 1) * 100 // len(G); m = pct * 30 // 100
                sys.stdout.write('\r  video [%s%s] %3d%%  (GOP %d/%d, original)  ' % ('#' * m, '-' * (30 - m), pct, gi + 1, len(G)))
                sys.stdout.flush(); continue
            if gi == 0: budget -= gops[0]             # the original sequence header is already in 'out'
            if gi >= len(G) - 3: budget -= 1024       # safety at the very end
            lo, hi, best = 1, 31, None
            # search the best quality (lowest q) that fits the budget, starting near the last q
            for qq in sorted(set([q, max(1, q - 1), q + 1])):
                pass
            cand = {}
            def size_at(qq):
                if qq not in cand: cand[qq] = enc(base, cnt, qq, tmpf)
                return len(cand[qq])
            qq = q
            if size_at(qq) <= budget:
                while qq > 1 and size_at(qq - 1) <= budget: qq -= 1
            else:
                while qq < 28 and size_at(qq) > budget: qq += 1
            size_at(qq)
            q = qq; data = cand[qq]
            if BF == 0 and budget - len(data) > 24 * 1024:
                # the quantiser steps are coarse at the fine end (q=1 can be twice q=2), and very simple
                # pictures cannot use the room at all. Intra-only versions of the GOP give more sizes to
                # choose from, so the video does not fall behind the original.
                lo, hi, got = 1, 28, None             # smallest intra q that fits (binary search)
                while lo <= hi:
                    mid = (lo + hi) // 2; c = enc(base, cnt, mid, tmpf, intra=True)
                    if len(c) <= budget: got = c; hi = mid - 1
                    else: lo = mid + 1
                if got is not None and len(got) > len(data): data = got
            # fix the GOP header: time code of the original, closed GOP
            gh = bytearray(es[gops[gi]:gops[gi] + 8]); gh[7] |= 0x40; gh[7] &= ~0x20 & 0xFF
            data = bytes(gh) + data[8:]
            out += data
            carry = budget + 8 - len(data)
            worst = max(worst, -carry if carry < 0 else 0)
            pct = (gi + 1) * 100 // len(G); m = pct * 30 // 100
            sys.stdout.write('\r  video [%s%s] %3d%%  (GOP %d/%d, q=%d)  ' % ('#' * m, '-' * (30 - m), pct, gi + 1, len(G), q))
            sys.stdout.flush()
        print()
        fr.close()
        new_es = bytes(out) + b'\x00\x00\x01\xb7'
        if len(new_es) > len(es): raise SystemExit('internal: video bigger than the original (%d > %d, carry %d)' % (len(new_es), len(es), carry))
        data, rep = remux(d, new_es, new_audio, cut=False, pace=False, drop=True)
        if not rep['fits']: raise SystemExit('internal: video does not fit')
        so = segments(es); sn = segments(new_es)
        maxdef = max(so[k] - sn[k] for k in range(len(so)))
        maxlate = max(sn[k] - so[k] for k in range(len(so)))
        assert len(data) == len(d)
        open(outp, 'wb').write(data)
        print('OK  %s  (same size as original; video %d KB of %d KB = %d%%; largest lag behind the original %d KB; '
              'largest excess %d KB; layout: matched; %d of %d GOPs kept original)'
              % (outp, len(new_es) // 1024, len(es) // 1024, len(new_es) * 100 // len(es), maxdef // 1024, max(0, maxlate) // 1024, kept, len(G)))
        if maxdef > 150 * 1024: print('  WARNING: lag above 150 KB - the movie may stall on PS2')
        if max_f_code(new_es) > max_f_code(es): print('  WARNING: motion vectors longer than the original (f_code %d > %d) - a real PS2 freezes' % (max_f_code(new_es), max_f_code(es)))
        if maxlate > 16 * 1024: print('  WARNING: excess above 16 KB - pictures arrive late, a real PS2 may freeze')
    finally:
        if own_tmp: shutil.rmtree(tmp, ignore_errors=True)

def build(orig, mp4, outp, audio='keep', quality=None, vf=None, cwd=None, tmp=None, layout='matched', bframes=0, tmpgenc=True, closed=False, ranges=None):
    if layout == 'matched':
        return build_matched(orig, mp4, outp, audio, vf, cwd, tmp, ranges)
    d = open(orig, 'rb').read()
    T, es, pics = timeline(d)
    n = len(pics); dur = n * 1001 / 30000; disp0 = display_index(es, pics)
    # same video bitrate class as the original: the CRI player is happiest when the new video
    # fills the file about as densely as the original did (tests: half-size video stalls)
    global MAXRATE, BUFSIZE
    hb = es[es.find(b'\x00\x00\x01\xb3') + 4:]
    MAXRATE = ((hb[4] << 10) | (hb[5] << 2) | (hb[6] >> 6)) * 400 // 1000
    BUFSIZE = (((hb[6] & 0x1f) << 5) | (hb[7] >> 3)) * 16384
    kb = quality or MAXRATE
    own_tmp = tmp is None
    tmp = tmp or tempfile.mkdtemp(prefix='sfd_')
    try:
        new_audio = encode_audio(mp4, d, tmp) if audio == 'mp4' else None
        prev = None
        for attempt in range(12):
            m2v = os.path.join(tmp, 'v.m2v')
            print('  encoding video: %d frames, %d kbps' % (n, kb))
            extra = ['-bf', str(bframes)] + (['-flags', '+cgop'] if closed else [])
            if bframes:   # same GOP structure as the original: I-frames on the same frames, fixed B pattern
                kf = [disp0[k] for k, (o_, t_, tr_) in enumerate(pics) if t_ == 1]
                extra += ['-g', '300', '-b_strategy', '0',
                          '-force_key_frames', ','.join('%.4f' % (f * 1001 / 30000) for f in kf)]
            if tmpgenc:
                mi, mn = orig_matrices(es)
                if mi: extra += ['-intra_matrix', ','.join(map(str, mi))]
                if mn: extra += ['-inter_matrix', ','.join(map(str, mn))]
            encode_video(mp4, n, kb, m2v, tmp, vf, cwd, extra)
            new_es = strip_repeated_seq_headers(open(m2v, 'rb').read())
            if not new_es.endswith(b'\x00\x00\x01\xb7'): new_es += b'\x00\x00\x01\xb7'
            if tmpgenc: new_es = use_orig_header(new_es, es)
            aligned = align_es(new_es, es) if layout == 'aligned' else None
            if layout == 'filled':
                filled = align_es_userdata(new_es, es)
                if filled is None:
                    print('  video is still too big for the original file, lowering bitrate'); kb = int(kb * 0.85); continue
                data, rep = remux(d, filled, new_audio, cut=False); rep['mode'] = 'filled'
                if rep['fits'] and rep['worst'] <= TOLERANCE: break
                print('  frame(s) would arrive too late: %s, lowering bitrate' % rep['lates'][:3]); kb = int(kb * 0.85); continue
            if layout in ('paced', 'compact'):
                if len(new_es) > len(es):
                    print('  video %d KB > original %d KB, lowering bitrate' % (len(new_es) // 1024, len(es) // 1024))
                    kb = int(kb * min(0.97, len(es) / len(new_es) * 0.99)); continue
                data, rep = remux(d, new_es, new_audio, cut=False, pace=True, drop=(layout == 'compact')); rep['mode'] = layout
                if rep['fits'] and rep['worst'] <= TOLERANCE: break
                print('  frame(s) would arrive too late: %s, lowering bitrate' % rep['lates'][:3]); kb = int(kb * 0.95); continue
            if layout == 'packed':
                data, rep = remux(d, new_es, new_audio, cut=False); rep['mode'] = 'packed'
                if rep['fits'] and rep['worst'] <= TOLERANCE: break
                print('  frame(s) would arrive too late: %s, lowering bitrate' % rep['lates'][:3]); kb = int(kb * 0.85); continue
            if aligned is not None:
                # best case: byte layout, packets and timestamps identical to the original file
                data, rep = remux(d, aligned, new_audio, cut=False); rep['mode'] = 'aligned'
                if rep['fits'] and rep['worst'] <= TOLERANCE: break
                if attempt < 4:
                    print('  some frames would arrive late (%s), lowering bitrate' % rep['lates'][:3])
                    kb = int(kb * 0.85); continue
            elif attempt < 4:
                print('  video is still too big for the original file, lowering bitrate')
                kb = int(kb * 0.85); continue
            data, rep = remux(d, new_es, new_audio); rep['mode'] = 'repacked'
            # a frame that is complete at most 4 packets (~15 ms) later than in the original is harmless
            if rep['fits'] and rep['worst'] <= TOLERANCE: break
            print('  frame(s) would arrive too late: %s (frame, ticks)' % rep['lates'])
            if prev is not None and rep['lates'] == prev:
                raise SystemExit('Lowering the bitrate does not help (same frame every time: %s). '
                                 'Please send this message to the translator.' % rep['lates'])
            prev = rep['lates']; kb = int(kb * 0.85)
        else:
            raise SystemExit('could not fit the video; try a lower --quality')
        assert len(data) == len(d)
        open(outp, 'wb').write(data)
        if rep['late']: print('  note: %d frame(s) up to %d ticks (1/90000 s) tighter than the original - within tolerance' % (rep['late'], rep['worst']))
        print('OK  %s  (%d bytes, same size as original; video %d KB of %d KB (%d%%); audio: %s; layout: %s)'
              % (outp, len(data), len(new_es) // 1024, len(es) // 1024, len(new_es) * 100 // len(es), audio, rep['mode']))
    finally:
        if own_tmp: shutil.rmtree(tmp, ignore_errors=True)

def baseline(orig, out):
    """test file: the ORIGINAL video and audio, only taken apart and put together again by this tool"""
    d = open(orig, 'rb').read(); es = stream_bytes(d, 0xE0)
    data, rep = remux(d, es, cut=False)
    open(out, 'wb').write(data)
    print('OK  %s  (%d bytes differ from the original)' % (out, sum(1 for a, b in zip(data, d) if a != b)))

def tomp4(orig, out):
    run(['-i', orig, '-vf', 'scale=640:480:flags=lanczos,setsar=1', '-c:v', 'libx264', '-crf', '16',
         '-preset', 'veryfast', '-c:a', 'aac', '-b:a', '192k', out])
    print('OK', out)

def info(p):
    d = open(p, 'rb').read(); T, es, pics = timeline(d)
    a = stream_bytes(d, 0xC0)
    print('%s: %d frames (%.2f s at 29.97 fps), video %d KB, audio ADX %d ch %d Hz'
          % (p, len(pics), len(pics) * 1001 / 30000, len(es) // 1024, a[7], struct.unpack('>I', a[8:12])[0]))

if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['build', 'tomp4', 'info', 'baseline'])
    ap.add_argument('files', nargs='+')
    ap.add_argument('--audio', choices=['keep', 'mp4'], default='keep')
    ap.add_argument('--quality', type=int, help='video kbps (default: 95%% of the original)')
    ap.add_argument('--ffmpeg', default='ffmpeg')
    ap.add_argument('--layout', choices=['matched', 'compact', 'paced', 'filled', 'aligned', 'packed'], default='matched')
    ap.add_argument('--bframes', type=int, default=0)
    ap.add_argument('--no-tmpgenc', action='store_true')
    ap.add_argument('--closed-gop', action='store_true')
    a = ap.parse_args(); FF = find_ffmpeg(a.ffmpeg)
    if a.cmd == 'build': build(a.files[0], a.files[1], a.files[2], a.audio, a.quality, layout=a.layout, bframes=a.bframes, tmpgenc=not a.no_tmpgenc, closed=a.closed_gop)
    elif a.cmd == 'tomp4': tomp4(a.files[0], a.files[1])
    elif a.cmd == 'baseline': baseline(a.files[0], a.files[1])
    else:
        for f in a.files: info(f)
