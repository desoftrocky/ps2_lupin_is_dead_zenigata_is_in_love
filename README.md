# Lupin the 3rd: Lupin ni wa Shi o, Zenigata ni wa Koi o - English Translation

**ルパン三世 ルパンには死を、銭形には恋を** · PlayStation 2 · SLPS-25740

An unofficial, non-profit fan translation of the 2007 Japanese PS2 game into English.
All in-game text, the title cards, menus and the memory card messages are in English.
The story cutscenes have burned-in English subtitles.

> **[⬇ Download the latest patch (Releases)](../../releases/latest)**
>

![Title screen](screenshots/ss(1).png)

---

TRANSLATED WITH LOVE BY HUMAN.
AI HELPED ME TO DEV THE HACKING TOOLS AND OPEN THE PATH TO EVERYTHING :)

---

## About the game

| | |
|---|---|
| Japanese title | ルパン三世 ルパンには死を、銭形には恋を |
| Romanized | Rupan Sansei: Rupan ni wa Shi o, Zenigata ni wa Koi o |
| English (literal) | *Lupin the 3rd: Lupin is Dead, Zenigata is in Love* |
| Platform | PlayStation 2 |
| Publisher | Banpresto |
| Japanese release | 22 February 2007 (SLPS-25740) |
| Other releases | Italy only, 15 February 2008 (505 Games, *Lupin la Morte, Zenigata l'Amore*) |
| Genre | Stealth / action adventure |

Lupin has been given three days to live. He has to steal the treasures of the ancient Ao Dynasty
before time runs out. Meanwhile Inspector Zenigata falls in love with the beautiful Ginrei.
You play as Lupin, Jigen, Goemon, Fujiko and, for the first time, Zenigata himself, across
30 chapters set in the fictional Chinese port city of **Sokai**. The game mixes stealth, brawling,
car chases, disguises and "Lupintic Action Events" (quick-time events). The soundtrack is by
Yuji Ohno.

Until now the game was only available in Japanese and Italian.

## What is translated

| Part | Status |
|---|---|
| Dialogue, NPC names, events (84 text files and their copies in 36 area packs) | ✅ |
| Chapter select, chapter help, tutorials, mission notes, items, options, save/load | ✅ |
| Chapter title cards shown before each mission (31 chapters) | ✅ |
| Chapter list, map/mission name graphics, save screen titles | ✅ |
| Memory card messages | ✅ |
| Title logo | ✅ |
| Latin font with proportional widths (no wide Japanese spacing) | ✅ |
| Yay! Story movie cutscenes (hardsubbed English subtitles) | ✅ |
| Voice acting | Japanese (kept) |

## Limitation that couldn't be translated
| Part | Status |
|---|---|
| Dialogues in real-time scenes that don't have texts placeholders (sorry) | ❌ |
| Japanese texts shown in-game textures | ❌ |

The full list is in [docs/TRANSLATION_SCOPE.md](docs/TRANSLATION_SCOPE.md).

## How to patch (The size of the patch is quite big due to hardsubbed movies)

1. Get the **Japanese** ISO of the game (SLPS-25740). This project does not provide it; dump your own disc.
2. Download the `.xdelta` patch from [Releases](../../releases/latest).
3. Apply it with **Delta Patcher** (Windows), **xdelta3** (any OS) or **[Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/)** (in the browser).

The steps for each tool and the checksum of the correct ISO are in [docs/PATCHING.md](docs/PATCHING.md).

## Compatibility

| Platform | Result |
|---|---|
| PCSX2 | ✅ plays to the end |
| Real PS2 + OPL (USB) | ✅ tested |
| Real PS2, burned DVD | not tested yet. Please report! |

Several problems showed up **only on real hardware** and are fixed in this patch: text alignment,
text boxes with too many lines, area pack size and movie encoding. They are described in
[docs/TECHNICAL_NOTES.md](docs/TECHNICAL_NOTES.md).

If you find a typo, a freeze or untranslated text, please
[open an issue](../../issues/new/choose) with a screenshot and the chapter number.

## Repository contents

This repository holds the **tools** used to make the translation and the documentation.
It contains **no game data**: no ISO, no game files and no translated game files. Everything
the patch changes is created by the tools from your own copy of the game.

```
tools/            Python tools (CVM/ISO patching, MEB text, CNT area packs, TM2 images, SFD movies)
tools/images/     scripts that rendered the English textures (reference)
docs/             patching guide, build guide, translation scope, technical notes
```

See [docs/BUILDING.md](docs/BUILDING.md) to rebuild the patched ISO yourself.

## Credits

- **Translation, editing, graphics and testing:** `de.rock/kabukijo`
- **Tools and ROM hacking:** written with the help of claude.ai (Anthropic)
- **Latin font glyphs and character widths:** adapted from the Italian PAL release
- **Fonts used for new graphics:** Roboto Condensed and Fredoka (SIL Open Font License)

## Legal

This is a free fan project, made out of my love for Lupin the 3rd. It is not affiliated with or
endorsed by TMS Entertainment, Bandai Namco or Banpresto. *Lupin the 3rd* © Monkey Punch /
TMS · NTV. The game © BANPRESTO 2007. Please support the official releases.

The tools in `tools/` are released under the [MIT License](LICENSE). The patch is distributed
for free and may not be sold or bundled with a game image.
