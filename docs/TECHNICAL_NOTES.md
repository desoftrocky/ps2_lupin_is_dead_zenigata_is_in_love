# Technical notes

Things learned while translating, for anyone hacking this game or other Banpresto/CRI PS2 games.
Most of them were found the hard way: **PCSX2 accepted everything, the real PS2 froze.** Always
test on real hardware.

## Disc layout

- `SLPS_257.40`: the game ELF, at the root of the disc.
- `LUPIN3.CVM`: almost all game data, in a CRI ROFS container (an ISO9660 image behind a CRI
  header). `cvm_patch.py` / `lupin_build.py` write files in place. A file that grows past its
  sectors is moved to the end of the CVM, the CVM is enlarged and `SYSTEM.CNF` is moved behind it.
  Moving files is safe on real hardware.

## Text

- **MEB** (`NEXTECH` header): an entry table of 32-bit offsets, then entries. Each page is a
  280-byte header followed by 16-bit codes. Header byte `0xE0` holds the window width and `0xE1`
  the number of lines. Codes `0x6E4` = space, `0x6E5` = new line, `0x6E6` = wait/next page,
  `0x6EC` = end, `0x6EF` = choice block, `0x6E9` = choice item.
- **Every page must be a multiple of 4 bytes.** If a page is followed by another and ends on a
  2-byte boundary, the next page header is misaligned and a real PS2 hangs (address error).
  The Japanese files insert an invisible space before the page-break code. `lupin_text.py` does the same.
- **No more lines than the Japanese file uses.** Dialogue windows hold the name plus 2 lines. A 4th
  line makes the window scroll: the name disappears and the console freezes. Choice windows hold 6
  lines in total.
- Identical entries may share their data (offset table pointing to the same entry). This saves
  memory and works on real hardware.
- **Area packs (`.CNT`)** hold a copy of the area's MEB, and that copy is what the game shows. The
  packs are loaded while cutscene movies stream. When the exhibition area pack of chapter 6 grew to
  1,047,104 bytes, a movie froze on real hardware. Keep area packs close to the original size. The
  Italian release, which works, has packs up to about 1,045,000 bytes.

## Graphics

- **TM2** (TIM2): 4- or 8-bit indexed. `tm2_tool.py` maps PNGs to the original palette, or builds a
  new palette with `--newpal`. Some textures use full 0–255 alpha instead of the PS2's 0–128.
- The save screen titles are one texture (`45MEMORY_04`) plus a table of 33 records in the ELF
  (9 floats each: x, y, u0, v0, u1, v1, w, h, 0) at file offset `0x599720`.

## Movies (CRI Sofdec .SFD)

- MPEG-1 program stream in 2048-byte packs. Video (0xE0) is MPEG-2 MP@ML 512×448 at 29.97 fps,
  made with TMPGEnc. Audio (0xC0) is ADX. A CRI header sits in private stream 0xBF.
- Rules for a re-encoded movie, based on tests on PCSX2 and a real PS2:
  - Keep the original file size and the original pack timing. Never let the new video fall more
    than about 150 KB behind the original byte count; PCSX2 stalls at about 200–300 KB.
  - No zero-byte runs, no padding packs in the middle of the stream, no large user data blocks.
  - Only **one sequence header**, the original one. ffmpeg repeats one before intra-only pictures.
  - Same intra DC precision as the original (9 or 10 bits, depending on the movie).
  - `f_code` no higher than the original (≤ 4). Limit the motion search with `-me_range 56`.
- `sfd_srt.py` copies every GOP without a subtitle byte for byte from the original and re-encodes
  only the GOPs that show text, using the original quantisation matrices and the same byte budget
  per GOP.

## Debugging freezes on real hardware

`lupin_build.py --skip elf,font,meb,tm2,cnt` and `--skip-files X.CNT` leave parts of the game in
Japanese. Building a few ISOs and testing them side by side finds the cause in two or three rounds.
Compare with the untouched Japanese ISO on the same console, the same USB drive and the same OPL settings.
