<p align="center"><img src="crossweave/crossweave.svg" width="96" alt=""></p>

# Crossweave

**English** · [Français](README.fr.md) · [Deutsch](README.de.md)

[Website](https://rootcaster.github.io/Crossweave/) · [Download](https://github.com/Rootcaster/Crossweave/releases)

Crossweave turns Final Fantasy XIV outfits **made for men (TBSE) into outfits for women**: Tre+, Bibo+, YAB+, Rue+ or LavaBod+. It reads a Penumbra pack (`.pmp`), fits the clothes to the body you choose, and creates a new pack. You do not need Blender or any 3D knowledge.

> [!WARNING]
> **Still in development, with many bugs.** Look at the result in motion before using it.
>
> If an outfit does not convert, or converts badly, [send me the link to the mod](https://github.com/Rootcaster/Crossweave/issues/new?template=mod.yml). Please send the link to the mod page, not the mod file.

![The list of bodies](images/bodies-en.png)

## What you need

- Final Fantasy XIV and [Penumbra](https://github.com/xivdev/Penumbra).
- **TBSE** and **at least one** of the female bodies: Tre+, Bibo+, YAB+, Rue+ or LavaBod+. Install them in Penumbra, or add their file in Crossweave.

Crossweave contains no body, no mod and no game file. The **Bodies** page shows what is ready and opens the page of each author. Other bodies will come little by little.

## Install

Download the latest version from the [releases page](https://github.com/Rootcaster/Crossweave/releases):

| System | File |
|---|---|
| Windows | `Crossweave.exe` |
| Linux | `Crossweave-x86_64.AppImage` or `Crossweave.flatpak` |

The Windows program is not signed, so SmartScreen may warn you.

<details>
<summary>Run from source, or from the command line</summary>

Python 3.12 or newer:

```bash
pip install -r requirements.txt
python -m crossweave
```

Without a window:

```bash
python -m crossweave --prepare --mods "path/to/penumbra mods" --game "path/to/FINAL FANTASY XIV"
python -m crossweave --list-bodies
python -m crossweave --convert outfit.pmp --body "Rue+" --chest "Small,Medium,Large" --legs "Watermelon Crushers - A,Skull Crushers - A" --output "outfit Rue.pmp"
```

</details>

## Convert an outfit

1. **First start.** Check the two folders Crossweave found (Penumbra mods and the game), then click **Read the bodies**.
2. **Open a mod.** Pick it in the library, click **Open a mod**, or drop a `.pmp`, `.ttmp2` or `.zip` file into the window. A mod installed in Penumbra works too: click **Mods installed in Penumbra**, or drop its folder. It is only read. Then click **Set up conversion**. The recommended choices are already made.
3. **Choose the new body** and tick one or more sizes for the chest and for the legs. A dress or a long coat depends on both: Penumbra then shows a single menu with the pairs, and the conversion takes longer.
4. **Convert.** The original is on the left, the result on the right.
5. **Export the pack** and import it into Penumbra. The new body must be enabled there too, and its chest and legs must match those of the outfit.

## Adjust the outfit

**Mod options**, on the left: tick or untick the options the author built into the outfit. This only changes the preview; they all stay available in Penumbra.

**Workshop**, on the right: click a part of the outfit or pick it in the list, then choose one of the 28 tools. They are sorted in four groups (Transform, Tailoring, Sculpt, Fit and layers) and there is a search box. Look at the preview, then apply it. You can undo everything, and your corrections apply to every size you chose, unless you tick “Only …” for the one you are looking at.

## How it works

1. TBSE is placed on the new body bone by bone, then its skin is fitted to the new one.
2. A flat chest does not know where to go on a breast. So the new body is first given a flat chest, on its own mesh; TBSE is matched with it; then every point goes back to its real place on the breast.
3. The relief of the male muscles moulded in tight fabric is smoothed out.
4. Layers are put back in order, from the skin outwards.
5. The new pack uses the skin of the new body. The same model is used for every female race except Lalafell.

The original mod is never changed, and an existing pack is never overwritten. Everything runs on your computer. None of your files leave it. Once a day, Crossweave asks GitHub whether there is a new version: you can turn this off in the settings. The Flatpak has no internet access, so it never asks.

## Limits

- Bodies close to TBSE, such as TBSE-X, can work, less precisely. Models made only for Highlander are not read.
- Hats and earrings are not converted.
- Outfits with many layers may need corrections, especially on a large chest.
- Hands converted to Tre+ always have the short nails.
- The preview can play some of the game’s animations, but long fabrics do not swing there. Check the result in game too.

## Respect the authors

A converted outfit is still the work of its author. Keep it for yourself unless the author allows sharing. The same goes for the bodies: download them from their authors’ pages.

## Transparency

Crossweave is made by vibe coding, with Claude and Codex.

## Licence

[MIT](LICENSE), © 2026 RootCaster. The packages include Python, NumPy, PyOpenGL, Pillow and Qt for Python (LGPL), each under its own licence.

Fan project, not affiliated with Square Enix, Penumbra or the authors of the bodies. FINAL FANTASY XIV © SQUARE ENIX.
