# Tools

| Tool | What it does |
|---|---|
| `lupin_build.py` | builds the English ISO from the Japanese ISO and a `patch/` folder (ELF, fonts, MEB, TM2/BIN/SFD, area packs) |
| `cvm_patch.py` | lists, extracts and patches files inside `LUPIN3.CVM`, directly in the ISO |
| `lupin_xlsx.py` | exports all MEB text to one Excel workbook, and imports the translated workbook back |
| `lupin_text.py` | MEB reader/writer: text codes, wrapping, page alignment, shared entries |
| `lupin_meb.py` | low-level MEB parser |
| `lupin_rules.py` | characters per line for each kind of window |
| `check_meb.py` | checks translated MEB files against the real-PS2 rules (alignment, lines, widths) |
| `lupin_cnt.py` | reads and writes the `.CNT` area packs |
| `tim2.py`, `tm2_tool.py` | TM2 (TIM2) ↔ PNG |
| `imgtext.py` | text rendering helpers for new textures (fonts go in `tools/fonts/`) |
| `sfd_tool.py` | CRI Sofdec (.SFD) analysis, remux and re-encode |
| `sfd_srt.py` | burns SRT subtitles into an SFD movie, keeping the original stream layout |
| `mdis.py` | small MIPS disassembler for the ELF (needs capstone) |
| `images/` | scripts that rendered the English chapter cards, lists, map names and memory card messages |

Run any tool without arguments to see its usage.
