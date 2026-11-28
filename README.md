# BOR-Cosmetics

Cosmetics of Better Other Roles (BOR-MiraAPI), as [CorsacCosmetics](https://www.nuget.org/packages/CorsacCosmetics) bundles.
The mod downloads the missing bundles from this repository when the game starts.

## Content

- `Bundles/`: the bundles (`.ccb`), one per package:
  - `BOR.Community.ccb`: 325 hats;
  - `BOR.Developer.ccb`: 8 hats;
  - `BOR.Eterzx.ccb`: 9 hats.
- `Sources/`: the hats of BetterOtherRoles 1.7.1, from [TheOtherHats](https://github.com/Brybry16/TheOtherHats) (`CustomHats.json` and the images).
- `tools/build_ccb.py`: builds the bundles from the sources.
- `CREDITS.md`: the author of each hat.

## Building the bundles

Requires Python 3 and Pillow (`pip install pillow`).

```
python tools/build_ccb.py
```

The images are scaled and placed so that each hat is drawn at the same size and place as in BetterOtherRoles 1.7.1.
Hats are sorted by name; a hat with a back image is drawn behind the player and gets a preview of the whole hat.
