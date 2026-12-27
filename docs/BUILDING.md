# Building the English ISO yourself

These are the steps used to make the release, for anyone who wants to fix a line, redo a
picture or continue the work. All tools are in `tools/` and need Python 3.8+.

```
pip install -r requirements.txt
```

`ffmpeg` is needed only for the movies. Put `ffmpeg.exe` next to `sfd_tool.py`, or install it on your PATH.

## 1. Extract the files

```
python tools/cvm_patch.py isolist    Lupin3_JP.iso LUPIN3.CVM            # list the files
python tools/cvm_patch.py isoextract Lupin3_JP.iso LUPIN3.CVM meb_jp 01AREA002MES.MEB
```

## 2. Text: MEB ↔ Excel

```
python tools/lupin_xlsx.py export meb_jp Lupin_text.xlsx               # all text in one workbook
python tools/lupin_xlsx.py import meb_jp Lupin_text.xlsx patch/MEB      # translated workbook -> MEB
python tools/check_meb.py meb_jp patch/MEB                              # real-PS2 safety checks
```

Before building, `check_meb.py` must report **0 problems**. The rules it enforces are explained in
[TECHNICAL_NOTES.md](TECHNICAL_NOTES.md#text).

## 3. Pictures: TM2 ↔ PNG

```
python tools/tm2_tool.py exportall tm2_jp png_jp
python tools/tm2_tool.py import tm2_jp/46TITLE_00.TM2 my_logo.png patch/TM2/46TITLE_00.TM2 --newpal
```

The PNG must be the same size as the original. Use `--newpal` only when the picture needs new
colours. The scripts in `tools/images/` rendered the chapter cards, chapter list, map names and
memory card messages. They expect a work folder (set `LUPIN_WORK`) with the original TM2 files in
`tm2/tm2_jp/` and the fonts in `fonts/`.

## 4. Movies: SRT → hardsubbed SFD

```
python tools/sfd_srt.py 34LN20_21_JP.SFD 34LN20_21.srt patch/TM2/34LN20_21.SFD
python tools/sfd_srt.py 34C15_JP.SFD 34C15.srt patch/TM2/34C15.SFD --title "A Love That Cannot\NBe Fulfilled"
```

Check the last line of the log for every movie:

- `largest lag` must be below 150 KB.
- `largest excess` must be 0–16 KB.
- There must be **no WARNING**.

## 5. Build the ISO

Folder layout:

```
patch/
  SLPS_257.40          patched ELF
  45FONT00.BIN, 45FONT02.BIN
  MEB/                 translated MEB files
  TM2/                 translated TM2 / BIN / SFD files
```

```
python tools/lupin_build.py Lupin3_JP.iso Lupin3_EN.iso patch
```

Files that no longer fit in their old place are moved to the end of `LUPIN3.CVM`, and the ISO
grows a little. `--skip elf,font,meb,tm2,cnt` and `--skip-files A.CNT,...` leave parts in
Japanese. These options are useful to find which part causes a problem.

## 6. Make the xdelta patch

```
xdelta3 -e -9 -S djw -s Lupin3_JP.iso Lupin3_EN.iso Lupin3_ShiKoi_English_v1.0.xdelta
```
