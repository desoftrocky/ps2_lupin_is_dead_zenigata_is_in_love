#!/usr/bin/env python3
"""Export all MEB text to one Excel workbook / import translated workbook back to MEB.
  python lupin_xlsx.py export MEB_FOLDER OUT.xlsx
  python lupin_xlsx.py import MEB_FOLDER IN.xlsx OUT_FOLDER
"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lupin_text as T
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation

SKIP = re.compile(r'^29TESTMES|^45SMES')
KIND = [(r'AREA\d+MES', 'Dialog / event di area'), (r'UNITNAME', 'Nama NPC / unit di area'),
        (r'DOOREVENT', 'Komentar saat membuka pintu'), (r'CHAPTER\d+$', 'Petunjuk / tutorial chapter'),
        (r'29MINI0+MES', 'Dialog minigame kejar-kejaran mobil'), (r'29INFO_', 'Info layar judul / demo'),
        (r'29LOAD', 'Layar loading'), (r'35CHAPTERHELP', 'Sinopsis chapter (menu pilih chapter)'),
        (r'35OMAKEMOVIE', 'Judul movie (menu bonus)'), (r'44ITEMHELP', 'Deskripsi item'),
        (r'44ITEM', 'Nama item / pesan item'), (r'44MEMO', 'Memo / tujuan misi'),
        (r'44OPTION', 'Menu pause / opsi'), (r'44RESULT', 'Layar hasil chapter'),
        (r'44SKILLCOMMAND', 'Skill & command'), (r'45CAPTION', 'Nama lokasi (caption di layar)'),
        (r'45EXTERIOR', 'Judul chapter'), (r'45OPTION', 'Menu opsi'), (r'45SAVELOAD', 'Save / load'),
        (r'45TUTORIAL', 'Tutorial kontrol')]
SPK = re.compile(r'^\{C:(\d+)\}([^\n{]+)\n(?=\{C:\d+\})')

def kind_of(name):
    for pat, k in KIND:
        if re.search(pat, name): return k
    return 'Lainnya'

def split(raw):
    """raw page text -> display parts + meta needed to rebuild"""
    m = {'pre': '', 'stag': None, 'c0': None, 'end': '', 'indent': False}
    s = raw
    if '{6EF}' in s:
        k = s.find('{C:'); m['pre'], s = s[:k], s[k:]
    name = ''
    g = SPK.match(s)
    if g: m['stag'], name, s = int(g.group(1)), g.group(2), s[g.end():]
    g = re.match(r'^\{C:(\d+)\}( ?)', s)
    if g and m['stag'] is not None: m['c0'] = [int(g.group(1)), g.group(2)]; s = s[g.end():]
    g = re.search(r'((?:\{6E6\})?\n*)$', s)
    m['end'] = g.group(1); s = s[:g.start()]
    lines = s.split('\n')
    if len(lines) > 1 and all(l.startswith(' ') for l in lines[1:] if l and not l.startswith('{')) \
       and any(l.startswith(' ') for l in lines[1:]):
        m['indent'] = True
        lines = [lines[0]] + [l[1:] if l.startswith(' ') else l for l in lines[1:]]
    return name, '\n'.join(lines), m

def join(name, body, m):
    lines = body.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    if m['indent']:
        lines = [lines[0]] + [(' ' + l.lstrip(' ')) if l and not l.startswith('{') else l for l in lines[1:]]
    s = '\n'.join(lines)
    if m['c0'] is not None: s = '{C:%d}%s' % (m['c0'][0], m['c0'][1]) + s
    if m['stag'] is not None: s = '{C:%d}%s\n' % (m['stag'], name) + s
    return m['pre'] + s + m['end']

def visible(s): return re.sub(r'\{[^}]*\}|\s', '', s)

def load_all(folder):
    files = {}
    for f in sorted(os.listdir(folder)):
        if f.upper().endswith('.MEB'):
            files[f[:-4]] = T.parse(T.dump_bytes(open(os.path.join(folder, f), 'rb').read()))
    return files

def export(folder, out):
    files = load_all(folder)
    cap = files.get('45CAPTION', {})
    capname = {i: visible(p[0]) for i, p in cap.items()}
    rows, seen, names = [], {}, {}
    for fn, ents in files.items():
        if SKIP.search(fn): continue
        a = re.search(r'AREA(\d+)', fn)
        loc = capname.get(int(a.group(1)), '') if a else ''
        for e, pages in ents.items():
            for k, raw in enumerate(pages):
                if not visible(raw): continue
                if raw in seen: rows[seen[raw]]['count'] += 1; rows[seen[raw]]['also'].append('%s#%03d' % (fn, e)); continue
                name, body, meta = split(raw)
                if name: names.setdefault(name, len(names))
                w = max(len(visible(l)) + l.count(' ') for l in body.split('\n'))
                seen[raw] = len(rows)
                rows.append(dict(fn=fn, grp=fn[:2], loc=loc, kind=kind_of(fn), e=e, p=k + 1, name=name, body=body,
                                 meta=meta, raw=raw, count=1, also=[], w=w, lines=body.count('\n') + 1))
    wb = Workbook()
    F = 'Arial'; hdr_fill = PatternFill('solid', fgColor='1F3864'); inp = PatternFill('solid', fgColor='FFF2CC')
    thin = Side(style='thin', color='BFBFBF'); bd = Border(left=thin, right=thin, top=thin, bottom=thin)
    # --- Petunjuk
    ws = wb.active; ws.title = 'Petunjuk'
    lines = [('Terjemahan Lupin Sansei: Lupin ni wa Shi o, Zenigata ni wa Koi o (SLPS-25740)', True),
             ('', False),
             ('Yang diisi:', True),
             ('1. Sheet "Teks", kolom kuning "Terjemahan (EN)". Biarkan kosong = teks Jepang tetap dipakai.', False),
             ('2. Sheet "Nama", kolom kuning "Nama (EN)". Cukup sekali per nama; kolom "Pembicara (EN)" di sheet Teks terisi otomatis.', False),
             ('3. Kolom "Catatan" bebas untuk catatan Anda.', False),
             ('', False),
             ('Aturan:', True),
             ('- Ganti baris di dalam sel (Alt+Enter) = ganti baris di game. Jumlah baris boleh berubah.', False),
             ('- Tag {...} di dalam teks WAJIB disalin apa adanya: {=437} dll = ikon tombol, {C:n} = warna, {6E9} = satu pilihan jawaban, {6E8}/{6EB}/{6EA} = kode khusus.', False),
             ('- Nama pembicara, tag warna awal, {6E6} di akhir, dan spasi indentasi sudah disembunyikan; tool memasangnya kembali otomatis.', False),
             ('- Sementara (sebelum font diperbaiki) usahakan maks. ±20 huruf per baris. Kolom "Lebar JP" = lebar baris terpanjang aslinya.', False),
             ('- Jangan menambah/menghapus/mengurutkan ulang baris, dan jangan mengubah kolom abu-abu atau kolom tersembunyi.', False),
             ('- Setiap baris hanya muncul sekali walau teks yang sama dipakai di beberapa file; kolom "Muncul" = berapa kali dipakai.', False),
             ('- Tanda baca yang bisa dipakai: . , ! ? \' " - : ; ( ) / % & ~ + dan "…".', False),
             ('', False),
             ('Contoh pengisian:', True),
             ('Teks Jepang:   ほぉ…。⏎意外とやるじゃないか', False),
             ('Terjemahan:    Hmm...⏎Not bad at all.', False),
             ('', False),
             ('Teks debug developer (29TESTMES1-4, 45SMES) tidak dimasukkan dan dibiarkan apa adanya.', False)]
    for i, (t, b) in enumerate(lines, 1):
        c = ws.cell(i, 1, t); c.font = Font(name=F, bold=b, size=12 if i == 1 else 10)
    ws.column_dimensions['A'].width = 140
    # --- Nama
    wn = wb.create_sheet('Nama')
    for j, h in enumerate(['Nama (JP)', 'Nama (EN)', 'Jumlah dialog'], 1):
        c = wn.cell(1, j, h); c.font = Font(name=F, bold=True, color='FFFFFF'); c.fill = hdr_fill; c.border = bd
    cnt = {}
    for r in rows: cnt[r['name']] = cnt.get(r['name'], 0) + r['count'] if r['name'] else 0
    for i, n in enumerate(sorted(names, key=lambda x: -cnt.get(x, 0)), 2):
        wn.cell(i, 1, n).font = Font(name=F); c = wn.cell(i, 2); c.fill = inp; c.font = Font(name=F)
        wn.cell(i, 3, cnt.get(n, 0)).font = Font(name=F)
        for j in range(1, 4): wn.cell(i, j).border = bd
    wn.column_dimensions['A'].width = 24; wn.column_dimensions['B'].width = 28; wn.column_dimensions['C'].width = 14
    wn.freeze_panes = 'A2'; nlast = len(names) + 1
    # --- Teks
    wt = wb.create_sheet('Teks')
    H = ['No', 'File', 'Grup', 'Lokasi / scene', 'Jenis teks', 'Entri', 'Hal.', 'Muncul', 'Pembicara (JP)',
         'Pembicara (EN)', 'Teks Jepang', 'Terjemahan (EN)', 'Catatan', 'Lebar JP', 'Baris JP', 'Juga dipakai di', 'meta']
    widths = [6, 18, 6, 18, 24, 6, 5, 7, 14, 16, 46, 46, 24, 8, 7, 26, 10]
    for j, h in enumerate(H, 1):
        c = wt.cell(1, j, h); c.font = Font(name=F, bold=True, color='FFFFFF'); c.fill = hdr_fill
        c.alignment = Alignment(wrap_text=True, vertical='center'); c.border = bd
        wt.column_dimensions[c.column_letter].width = widths[j - 1]
    grey = PatternFill('solid', fgColor='F2F2F2')
    for i, r in enumerate(rows, 2):
        vals = [i - 1, r['fn'], r['grp'], r['loc'], r['kind'], r['e'], r['p'], r['count'], r['name'] or None,
                ('=IF(I{0}="","",IFERROR(IF(INDEX(Nama!$B$2:$B${1},MATCH(I{0},Nama!$A$2:$A${1},0))="","",'
                 'INDEX(Nama!$B$2:$B${1},MATCH(I{0},Nama!$A$2:$A${1},0))),""))').format(i, nlast) if r['name'] else None,
                r['body'], None, None, r['w'], r['lines'], ', '.join(r['also'][:6]) + (' …' if len(r['also']) > 6 else '') or None,
                json.dumps([r['fn'], r['e'], r['p'] - 1, r['meta']], ensure_ascii=False)]
        for j, v in enumerate(vals, 1):
            c = wt.cell(i, j, v); c.font = Font(name=F, size=10); c.border = bd
            c.alignment = Alignment(wrap_text=j in (4, 5, 11, 12, 13, 16), vertical='top')
            if j == 12: c.fill = inp
            elif j != 13: c.fill = grey
    wt.column_dimensions['Q'].hidden = True
    wt.freeze_panes = 'L2'; wt.auto_filter.ref = 'A1:P%d' % (len(rows) + 1)
    wb.active = 2
    wb.save(out)
    print('rows', len(rows), 'names', len(names))

def do_import(folder, xlsx, outdir):
    wb = load_workbook(xlsx)
    names = {}
    wn = wb['Nama']
    for row in wn.iter_rows(min_row=2, values_only=True):
        if row[0] and row[1] and str(row[1]).strip(): names[str(row[0])] = str(row[1]).strip()
    wt = wb['Teks']; hdr = [c.value for c in wt[1]]
    ci = {h: k for k, h in enumerate(hdr)}
    trans, problems = {}, []
    files = load_all(folder)
    for row in wt.iter_rows(min_row=2, values_only=True):
        if not row[ci['meta']]: continue
        fn, e, p, meta = json.loads(row[ci['meta']])
        en = row[ci['Terjemahan (EN)']]; jpname = row[ci['Pembicara (JP)']] or ''
        raw = files[fn][e][p]
        if en is None or not str(en).strip():
            if jpname in names:                      # only the name is translated
                _, body, _ = split(raw); new = join(names[jpname], body, meta)
            else: continue
        else:
            new = join(names.get(jpname, jpname), str(en).rstrip('\n'), meta)
        try: enc, w, l = T.from_text(new, True)
        except SystemExit as ex: problems.append('No %s: %s' % (row[0], ex)); continue
        if w > 20: problems.append('No %s (%s#%03d): baris terpanjang %d huruf' % (row[0], fn, e, w))
        trans[raw] = new
    os.makedirs(outdir, exist_ok=True); changed = 0
    for fn, ents in files.items():
        if SKIP.search(fn): continue
        newtxt = []
        for e, pages in ents.items():
            newtxt.append('#### %03d\n' % e)
            for k, raw in enumerate(pages):
                if k: newtxt.append('---- %d\n' % (k + 1))
                newtxt.append(trans.get(raw, raw) + '\n')
        src = open(os.path.join(folder, fn + '.MEB'), 'rb').read()
        new = T.build_bytes(src, ''.join(newtxt))
        if new != src:
            open(os.path.join(outdir, fn + '.MEB'), 'wb').write(new); changed += 1
            if -(-len(new) // 2048) > -(-len(src) // 2048): problems.append('%s.MEB terlalu besar: %d -> %d byte' % (fn, len(src), len(new)))
    print('MEB changed:', changed)
    for p in problems: print('!', p)

if __name__ == '__main__':
    a = sys.argv
    if a[1] == 'export': export(a[2], a[3])
    elif a[1] == 'import': do_import(a[2], a[3], a[4])

# ---------------------------------------------------------------- import v2 (auto wrap + report)
def do_import2(folder, xlsx, outdir, report_xlsx):
    import lupin_rules as R
    from openpyxl.styles import PatternFill, Alignment, Font
    wb = load_workbook(xlsx)
    names = {str(r[0]): str(r[1]).strip() for r in wb['Nama'].iter_rows(min_row=2, values_only=True) if r[0] and r[1] and str(r[1]).strip()}
    wt = wb['Teks']
    for j in range(wt.max_column, 0, -1):                 # drop result columns of an earlier run
        if wt.cell(1, j).value in ('Hasil di game (otomatis)', 'Peringatan'): wt.delete_cols(j)
    hdr = [c.value for c in wt[1]]; ci = {h: k for k, h in enumerate(hdr)}
    files = load_all(folder)
    trans, warn_rows, filemax = {}, 0, {}
    col_res = len(hdr) + 1; col_warn = len(hdr) + 2
    for j, h in ((col_res, 'Hasil di game (otomatis)'), (col_warn, 'Peringatan')):
        c = wt.cell(1, j, h); c.font = Font(name='Arial', bold=True, color='FFFFFF'); c.fill = PatternFill('solid', fgColor='C00000')
        wt.column_dimensions[c.column_letter].width = 48 if j == col_res else 40
    for i, row in enumerate(wt.iter_rows(min_row=2, values_only=True), 2):
        if not row[ci['meta']]: continue
        fn, e, p, meta = json.loads(row[ci['meta']])
        en = row[ci['Terjemahan (EN)']]; jpname = row[ci['Pembicara (JP)']] or ''
        raw = files[fn][e][p]; _, jpbody, _ = split(raw)
        warns = []
        if en is None or not str(en).strip():
            if jpname not in names: continue
            body = jpbody; warns.append('belum diterjemahkan')
        else:
            body = str(en).replace('\r\n', '\n').strip('\n')
            body = body.replace('\u2026', '...') if False else body
        lim, maxl = R.limit_for(fn, jpbody)
        dialog_indent = R.is_dialog(fn) and meta.get('c0') is not None and meta['c0'][1] == ' '
        if dialog_indent: meta = dict(meta, indent=True)      # every dialogue line starts with one space
        indent = 1 if meta.get('indent') or meta.get('c0') else 0
        if en:
            body = body.replace('{6EA}{FFFF}{=76}', "{6EA}{FFFF}'")          # item-name variable + closing quote
            m = re.match(r"^(\{6E8\})?(\S+) ('.*)$", body)                # 'Learned / Obtained / Unlocked' popups
            if fn == '44ITEM' and m and '\n' not in body and ('\n{6E8}を' in jpbody or '{6EA}' in jpbody):
                pre = m.group(1) or ''
                second = m.group(3)
                if sum(T._vislen(t) for t in T._TOK.findall(second)) > lim:   # too long: drop the quotes
                    second = re.sub(r"^'(.*)'(!?)$", r'\1\2', second)
                body = pre + m.group(2) + '\n' + pre + second
            body = '\n'.join(l.lstrip(' ') if dialog_indent else l for l in body.split('\n'))
            # answer choices: question / {6EF} header / one {6E9} option per line, like the Japanese
            mm = re.search(r'\{6EF\}((?:\{=\d+\})*)', body)
            if mm and '{6EF}' in jpbody:
                q = body[:mm.start()].rstrip('\n ')
                opts = [o.strip(' \n') for o in body[mm.end():].split('{6E9}')]
                lead = opts.pop(0) if opts and not opts[0] else ''
                body = (q + '\n' if q else '') + '{6EF}' + mm.group(1) + '{6E9}' + '\n{6E9}'.join(opts)
            # answer choices ({6E9}) are shown in their own box: never wrapped
            body = '\n'.join(l if ('{6E9}' in l or '{6EF}' in l) else T.wrap(l, lim - indent)
                              for l in body.split('\n'))
            if jpbody.lstrip().startswith('{6E8}'):
                body = '\n'.join(l if l.startswith('{6E8}') else '{6E8}' + l for l in body.split('\n'))
        lines = body.split('\n')
        if maxl and len(lines) > maxl: warns.append('%d baris (maks %d)' % (len(lines), maxl))
        tl = [l for l in lines if '{6E9}' not in l and '{6EF}' not in l]
        if re.search(r'AREA\d+MES|MINI0+MES', fn) and len(tl) > 2: warns.append('%d baris: lanjut ke kotak berikutnya' % len(tl))
        for l in lines:
            if '{6E9}' in l and sum(T._vislen(t) for t in T._TOK.findall(l)) > 45:
                warns.append('pilihan jawaban terlalu panjang (maks 45): "%s…"' % l[:25])
            u = R.units(l) + (6 if indent else 0)
            if R.is_dialog(fn) and u > 440 and '{6E9}' not in l: warns.append('baris terlalu lebar: "%s…"' % l[:20])
            if False:
                box = filemax.setdefault(fn, max(sum(T._vislen(x) for x in T._TOK.findall(jl))
                                                 for pp in files[fn].values() for pg in pp for jl in split(pg)[1].split('\n')))
                if R.units(l) > box * 22: warns.append('mungkin terlalu lebar untuk kotaknya (±%d huruf)' % (box * 22 // 12))
        tj = sorted(set(re.findall(r'\{(?:=\d+|6E[9A-F]|FF..)\}', jpbody.replace('{=76}', '')))); te = sorted(set(re.findall(r'\{(?:=\d+|6E[9A-F]|FF..)\}', body)))
        if tj != te: warns.append('tag berbeda: JP %s / EN %s' % (' '.join(tj), ' '.join(te)))
        new = join(names.get(jpname, jpname), body, meta)
        try: T.from_text(new, True)
        except SystemExit as ex: warns.append(str(ex)); new = raw
        trans[raw] = new
        c = wt.cell(i, col_res, body if en else None); c.alignment = Alignment(wrap_text=True, vertical='top'); c.font = Font(name='Arial', size=10)
        if warns:
            warn_rows += 1
            c = wt.cell(i, col_warn, '; '.join(dict.fromkeys(warns))); c.font = Font(name='Arial', size=10, color='C00000')
            c.alignment = Alignment(wrap_text=True, vertical='top')
    os.makedirs(outdir, exist_ok=True); report = []
    for fn, ents in files.items():
        if SKIP.search(fn): continue
        newtxt = []
        for e, pages in ents.items():
            newtxt.append('#### %03d\n' % e)
            for k, raw in enumerate(pages):
                if k: newtxt.append('---- %d\n' % (k + 1))
                newtxt.append(trans.get(raw, raw) + '\n')
        src = open(os.path.join(folder, fn + '.MEB'), 'rb').read()
        new = T.build_bytes(src, ''.join(newtxt))
        open(os.path.join(outdir, fn + '.MEB'), 'wb').write(new)
        s = lambda n: -(-n // 2048)
        report.append((fn, len(src), len(new), s(len(src)), s(len(new))))
    wb.save(report_xlsx)
    return report, warn_rows
