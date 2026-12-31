# Changelog

Notable changes of each published version, newest first. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the numbers follow [Semantic Versioning](https://semver.org/): new features raise the middle number, fixes raise the last one.

Patch notes in English, French and German: [releases](https://github.com/Rootcaster/Crossweave/releases).

## [Unreleased]

## [0.3.3] - 2026-12-31

### Fixed

- Penumbra refused some exported mods ("Multiple groups or options with the GUID … exist inside this mod") when a garment that can be switched off was exported in several sizes: each size now has its own identifier. Mods already exported this way have to be exported again.

## [0.3.2] - 2026-12-30

### Fixed

- On Linux, the window stayed black under Wayland with an NVIDIA graphics card: the program now asks for desktop OpenGL, not OpenGL ES.
- On Linux, when the graphics driver refuses OpenGL 3.3, the program tries OpenGL 3.0, X11, then software drawing. If nothing works, a message says so.

## [0.3.1] - 2026-12-30

### Fixed

- A mod with a group of combined boxes (“Combining” in Penumbra) is exported again: the export stopped with an error. Its boxes and their files are kept.
- With several sizes, each size carries the race rules of its own garment. A top in several sizes with a bottom in a single size carried the rules of the bottom.
- Leaving the outfit page during an animation, to create a pack for example, no longer leaves the outfit frozen in its last pose.
- The skin of the last correction is computed on the way back to the outfit page: the former skin stayed when the page was left too early.
- The brushes used on a moving outfit act on the point under the mouse, and no longer elsewhere on the outfit.
- The light on a previewed part no longer turns at each picture of the animation.
- Models that hold two different addresses for their data are read like in the game, and no longer stop the program with an error (“index … is out of bounds”).
- A very dense garment takes less memory, with the same result.

## [0.3.0] - 2026-12-29

### Added

- Open TexTools packs (`.ttmp2` and `.ttmp`), alone or in a `.zip`.
- Open a mod installed in Penumbra: “Mods installed in Penumbra”, “Open a mod folder…”, or drop its folder into the window. The mod is only read.

### Fixed

- Garments of the game whose path shares its index entry with another one (“type 27491”) are read correctly, without the peak of memory.
- Changing the language saves the open project first, then opens it again.

## [0.2.0] - 2026-12-29

### Added

- “Duplicate” next to each project: a second project with the same corrections, to try others without changing the first one.
- Restore Brush, in the workshop: rub a spot to bring it back to the converted shape, without undoing the other corrections. Older versions refuse to open an outfit that uses it; a copy of the former file is kept in `projects/before`.
- History, on the left of the workshop: click a step to go back to it, or to restore it.
- “Reuse values”: a tool can start from the values of its last correction on the same part.
- The mouse pointer becomes a brush while a brush is used.

### Changed

- The 3D view can zoom closer and farther out.
- Lift the front of a garment where the chest would otherwise show through a wide panel.
- Shorter version numbers: 0.2.0 follows 0.1.0-alpha.13.
- Animations are prepared behind the window as soon as the outfit is open: they start at once, and go on while you correct. After a correction, the picture is brought to the exact shape of the pack within seconds.

### Fixed

- 3D preview: when an enabled option of the mod and its always-present files give the same texture, the option is shown, as in Penumbra.
- 3D preview: the textures taken from the game are found even when the game folder is not saved in the settings.

## [0.1.0-alpha.13] - 2026-12-28

### Added

- Animations of the game in the 3D views (walking, running, sitting, emotes…), with pause.
- Corrections limited to the size on screen. Older versions apply them to every size; a copy of the former file is kept in `projects/before`.
- Tool “Move one layer”, for a panel that goes through another one of the same part.

### Fixed

- Textures missing from the 3D view for some mods.
- Clear message when GitHub limits the requests.
- A download no longer replaces a file that arrived in the meantime.

## [0.1.0-alpha.12] - 2026-12-28

### Fixed

- “Corrections made” opens again after a conversion or when an outfit is resumed.
- Files ending in `.PMP` or `.ZIP`, in capitals, can be opened.
- ZIP with several versions of a mod: two versions with the same file name can be told apart.

## [0.1.0-alpha.11] - 2026-12-27

### Changed

- The fabric changes at once after “Apply”; the skin follows in the background.
- Outfits already converted open at once in the workshop.

## [0.1.0-alpha.10] - 2026-12-27

### Added

- Yellow bar and “Save again” button when the work cannot be saved.
- Question before leaving an outfit that is not saved.

### Fixed

- The message after an export says that the pack is ready even if the project could not be saved.
- Opening and exporting work when the settings cannot be written.

## [0.1.0-alpha.9] - 2026-12-27

### Added

- Mods stored in a `.zip` are listed in the library, one line for each version.
- The chosen language is remembered.

### Changed

- Clear outline for empty boxes.
- Clearer messages when a file is damaged, missing or protected.

### Fixed

- Settings are better protected if the program stops while saving them.

## [0.1.0-alpha.7] - 2026-12-27

### Added

- Search for a new version on GitHub, once a day at most, and on demand in the settings. It can be turned off.

## [0.1.0-alpha.6] - 2026-12-27

### Added

- A body can be added from a file before the first reading of the bodies.
- Message naming the body or the part that is missing.

### Changed

- `--add-body` works before the first reading.

## [0.1.0-alpha.5] - 2026-12-27

### Added

- Several sizes of legs in the same pack.
- `--legs` accepts several sizes, separated by commas.

### Changed

- A garment that depends on the chest and the legs has a single menu listing the pairs.
- Outfits saved with this version do not open in earlier ones.

## [0.1.0-alpha.4] - 2026-12-27

### Added

- Eleven more tools (XYZ dimensions, twist, flare, cinch, hem, train…), 26 in all, in four groups with a search box.
- Version number on the home page.

### Changed

- New workspace: options of the mod on the left, 3D views in the middle, workshop on the right.
- New colours.

### Fixed

- Close-fitting fabric moves like the breast below it, up to the largest bust of the game.
- Gaps between an armhole and the arm.

### Removed

- Check, suggestions and comparison of bodies: the program no longer edits an outfit on its own.

## [0.1.0-alpha.3] - 2026-12-27

### Changed

- Fitting an outfit needs about half as much memory.
- Layers are pushed apart only where it mends something.

### Fixed

- A tiny piece of fabric without any surface stopped the conversion.
- Jackets stored in a jewel slot are ordered with the other layers.

## [0.1.0-alpha.2] - 2026-12-27

### Added

- First version: outfits made for men (TBSE) to five female bodies, Tre+, Bibo+, YAB+, Rue+ and LavaBod+.
- Several chest sizes in the same pack.
- Preview next to the original, and fifteen tools.

[Unreleased]: https://github.com/Rootcaster/Crossweave/compare/v0.3.3...HEAD
[0.3.3]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.3.3
[0.3.2]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.3.2
[0.3.1]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.3.1
[0.3.0]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.3.0
[0.2.0]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.2.0
[0.1.0-alpha.13]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.1.0-alpha.13
[0.1.0-alpha.12]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.1.0-alpha.12
[0.1.0-alpha.11]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.1.0-alpha.11
[0.1.0-alpha.10]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.1.0-alpha.10
[0.1.0-alpha.9]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.1.0-alpha.9
[0.1.0-alpha.7]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.1.0-alpha.7
[0.1.0-alpha.6]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.1.0-alpha.6
[0.1.0-alpha.5]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.1.0-alpha.5
[0.1.0-alpha.4]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.1.0-alpha.4
[0.1.0-alpha.3]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.1.0-alpha.3
[0.1.0-alpha.2]: https://github.com/Rootcaster/Crossweave/releases/tag/v0.1.0-alpha.2
