# How to apply the patch

You need:

- the **Japanese** ISO of the game, SLPS-25740, dumped from your own disc
- the patch file from [Releases](../../../releases/latest), e.g. `lupin_is_dead_zenigata_is_in_Love.xdelta`

## Check your ISO first

The patch only works on the exact Japanese ISO. Compare your file with these values:

| | |
|---|---|
| File size | `3.293.806.592 bytes` |
| MD5 | `9EBCF9B5A6C4131FC85DEAF3BDEE7F94` |
| SHA-1 | `ACE72176E30ACB669E6B246FDC0609C65A7669E6` |


If the checksum does not match (for example, a different dump format or an already patched
ISO), the patcher will refuse the file or produce a broken ISO.

## Option A: Delta Patcher (Windows, easiest)

1. Download Delta Patcher and open it.
2. **Original file:** your Japanese ISO.
3. **XDelta patch:** the `.xdelta` file.
4. Click **Apply patch**. Tick *Backup original file* first if you want to keep the Japanese ISO.

## Option B: Rom Patcher JS (browser, any OS)

1. Open <https://www.marcrobledo.com/RomPatcher.js/>.
2. Choose your ISO as **ROM file** and the `.xdelta` as **Patch file**.
3. Click **Apply patch** and save the result.

Large ISOs need a fair amount of memory. Use a desktop browser.

## Playing

- **PCSX2:** open the patched ISO as usual.
- **Real PS2 with OPL (USB):** copy the ISO to the `DVD` folder of the drive. On FAT32 the ISO must
  be under 4 GB; exFAT works with OPL 1.2 or newer. Keep the file **defragmented**: copy it to an
  empty drive, or check with `contig -a`. A fragmented ISO can make the movies stutter or freeze.
- **Burned DVD:** not tested yet. Feedback is welcome.

Old Japanese saves still work with the patched game.
