# Translation scope

Everything the English patch changes, file by file. Base: Japanese release SLPS-25740.
Most game files live inside `LUPIN3.CVM`, a CRI ISO9660 container on the disc.

## 1. Text (MEB files)

The game stores its text in 84 `.MEB` files (format header `NEXTECH`). Each entry has a fixed
280-byte header (window size, colours, layout) followed by 16-bit character codes and control codes.

| Group | Files | Content |
|---|---|---|
| Area dialogue | `xxAREAnnnMES.MEB` | conversations, events, choices, quizzes |
| NPC names | `xxAREAnnnUNITNAME.MEB` | names shown above characters |
| Door events | `xxAREAnnnDOOREVENT.MEB` | comments when opening doors |
| Chapter help | `xxCHAPTERnn.MEB`, `35CHAPTERHELP.MEB` | tutorials and the chapter select descriptions |
| Menus | `44ITEM`, `44ITEMHELP`, `44MEMO`, `44OPTION`, `44RESULT`, `44SKILLCOMMAND`, `45OPTION`, `45SAVELOAD`, `45CAPTION`, `45EXTERIOR` | items, mission notes, options, results, saving |
| Tutorial / minigames | `45TUTORIAL.MEB`, `29MINI000MES.MEB` | tutorial pages, minigame text |
| Other | `29INFO_SCROLL`, `29LOAD`, `35OMAKEMOVIE` | scrolling hints, loading text, bonus movie list |

**Area packs.** The game reads the dialogue of an area from a copy of the MEB file that is stored
inside the area's `.CNT` pack, not from the stand-alone file. The build tool therefore replaces
the copies inside all 36 affected CNT packs as well.

**Names and terms.**
- 蒼海 → **Sokai** (the city/sea where the game takes place)
- 怪盗 → phantom thief
- Character names follow the common English spellings: Lupin, Jigen, Goemon, Fujiko, Zenigata (Pops), Ginrei.

## 2. Font

- `45FONT00.BIN`, `45FONT02.BIN`: half-width Latin glyphs, so English text is not spaced like Japanese.
- `SLPS_257.40` (the ELF): width table for the Latin glyphs, and a higher character limit per line.

## 3. Graphics (TM2 / BIN)

| Files | Content |
|---|---|
| `xxCAPTION00.TM2`, `xxCAPTION01.TM2` (62) | chapter title cards before each mission, plus the flashing letters |
| `35CHAPTER_51.TM2`, `35CHAPTER_52.TM2` | chapter names on the Chapter Select list |
| `MAP_FONT_*.TM2` (36) | mission and area names on the map |
| `45MEMORY_*.TM2` + ELF records | chapter titles on the save/load screen |
| `45OPTION_02B.TM2`, `45OPTION_02C.TM2` | option screen labels |
| `45ME_FONT00.BIN`, `45ME_FONT01.BIN` | memory card messages (boot-up check, saving, loading, formatting) |
| `46TITLE_*` | English title logo |

## 4. Movies (SFD)

The cutscenes are CRI Sofdec movies (MPEG-2 video + ADX audio). English subtitles are burned
into the picture from SRT files with `tools/sfd_srt.py`. Only the parts of a movie that show a
subtitle are re-encoded. The rest of the video, and all of the audio, stay byte-for-byte original.

## 5. Not changed

- Japanese voice acting
- Music and sound effects
- Japanese signs drawn inside the 3D levels
