"""Builds the CorsacCosmetics bundles (.ccb) of Better Other Roles from the hats of TheOtherHats.

Usage: python tools/build_ccb.py [Sources] [Bundles]

Sources: CustomHats.json and the Hats folder (format of TheOtherHats, used by BetterOtherRoles 1.7.1).
Bundles: one bundle per package, BOR.<package>.ccb, and CREDITS.md next to the Bundles folder.

Bundle format (CorsacCosmetics 3.0.2, version 2): a 16-byte header ("SROC", version, flags, manifest length, data
length, little endian), the JSON manifest (groups of hats, visors and nameplates, each sprite as an offset and a size
in the data), then the PNG files one after the other.

Sprites: BetterOtherRoles draws a hat with (texture width * 0.375) pixels per unit and the pivot at (0.53, 0.575);
CorsacCosmetics with 100 pixels per unit and the pivot at the center. Each image is scaled to 100 pixels per unit and
put on a transparent canvas whose center is the pivot of BetterOtherRoles, without cutting anything: the hat is drawn
at the same place and the same size.
"""

import io
import json
import math
import re
import struct
import sys
from pathlib import Path

from PIL import Image

MAGIC = 0x434F5253  # "SROC"
VERSION = 2
PIXELS_PER_UNIT = 100.0
BOR_PIVOT = (0.53, 0.575)
BOR_UNITS_PER_WIDTH = 0.375

# Package of TheOtherHats -> (bundle name, group name shown by CorsacCosmetics).
PACKAGES = {
    "Community Hats": ("Community", "BOR Community"),
    "Developer Hats": ("Developer", "BOR Developer"),
    "Eterzx Hats": ("Eterzx", "BOR Eterzx"),
}

# Sprite of TheOtherHats -> sprite of CorsacCosmetics.
SPRITES = {
    "resource": "MainSprite",
    "backresource": "BackSprite",
    "climbresource": "ClimbSprite",
    "flipresource": "LeftMainSprite",
    "backflipresource": "LeftBackSprite",
}

EMPTY_SPRITES = ["PreviewSprite", "MainSprite", "BackSprite", "ClimbSprite", "FloorSprite", "LeftMainSprite",
                 "LeftBackSprite", "LeftClimbSprite", "LeftFloorSprite"]


def read_hats(path):
    # TheOtherHats has trailing commas, which the json module refuses.
    text = re.sub(r",(\s*[\]}])", r"\1", path.read_text(encoding="utf-8-sig"))
    data = json.loads(text)
    return data["hats"] if isinstance(data, dict) else data


def convert(path):
    return to_png(convert_image(Image.open(path).convert("RGBA")))


# The back image, then the main one over it (same size and pivot once converted).
def compose(back_path, main_path):
    back = convert_image(Image.open(back_path).convert("RGBA"))
    main = convert_image(Image.open(main_path).convert("RGBA"))
    width, height = max(back.width, main.width), max(back.height, main.height)
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    for image in (back, main):
        layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        layer.paste(image, ((width - image.width) // 2, (height - image.height) // 2))
        canvas = Image.alpha_composite(canvas, layer)
    return to_png(canvas)


def to_png(image):
    out = io.BytesIO()
    image.save(out, format="PNG", optimize=True)
    return out.getvalue()


def convert_image(image):
    width, height = image.size
    scale = PIXELS_PER_UNIT / (width * BOR_UNITS_PER_WIDTH)
    new_width = max(1, round(width * scale))
    new_height = max(1, round(height * scale))
    image = image.resize((new_width, new_height), Image.LANCZOS)

    # Pivot from the left and from the top of the scaled image (Unity counts it from the bottom).
    pivot_x = BOR_PIVOT[0] * new_width
    pivot_top = new_height - (BOR_PIVOT[1] * new_height)
    canvas_width = 2 * math.ceil(max(pivot_x, new_width - pivot_x))
    canvas_height = 2 * math.ceil(max(pivot_top, new_height - pivot_top))
    canvas = Image.new("RGBA", (canvas_width, canvas_height), (0, 0, 0, 0))
    canvas.paste(image, (round(canvas_width / 2 - pivot_x), round(canvas_height / 2 - pivot_top)))
    return canvas


def build(sources, bundles):
    hats = read_hats(sources / "CustomHats.json")
    hats_folder = sources / "Hats"
    bundles.mkdir(parents=True, exist_ok=True)
    credits = {}
    missing = []

    for package, (bundle_name, group_name) in PACKAGES.items():
        data = bytearray()
        cache = {}
        manifest_hats = []
        # In alphabetical order: CorsacCosmetics shows the hats in the order of the bundle.
        for hat in sorted([x for x in hats if x.get("package") == package], key=lambda x: x["name"].casefold()):
            # As BetterOtherRoles (CustomHatManager.CreateHatBehaviour): a hat with a back image is behind.
            # "Author" is not read by CorsacCosmetics (unknown fields are skipped): BetterOtherRoles reads it to show
            # the author under the hat.
            entry = {
                "Name": hat["name"],
                "Author": hat.get("author") or "",
                "MatchPlayerColor": bool(hat.get("adaptive")),
                "BlocksVisors": False,
                "InFront": not (bool(hat.get("behind")) or bool(hat.get("backresource"))),
                "NoBounce": not bool(hat.get("bounce")),
            }
            for sprite in EMPTY_SPRITES:
                entry[sprite] = {"Size": 0, "Offset": 0}

            for field, sprite in SPRITES.items():
                file = hat.get(field)
                if not file:
                    continue
                path = hats_folder / file
                if not path.exists():
                    missing.append(f"{hat['name']}: {file}")
                    continue
                # A file used twice is stored once.
                if file not in cache:
                    png = convert(path)
                    cache[file] = {"Size": len(png), "Offset": len(data)}
                    data += png
                entry[sprite] = dict(cache[file])

            # Preview of the hats tab: CorsacCosmetics draws the main image only; BetterOtherRoles drew the whole hat.
            # With a back image, the back image under the main one.
            if hat.get("backresource") and entry["BackSprite"]["Size"] and entry["MainSprite"]["Size"]:
                preview = compose(hats_folder / hat["backresource"], hats_folder / hat["resource"])
                entry["PreviewSprite"] = {"Size": len(preview), "Offset": len(data)}
                data += preview

            # Images used again, as BetterOtherRoles: on the floor the main image, to the left the back image
            # (unless there is a flipped one) and the climb image.
            entry["FloorSprite"] = dict(entry["MainSprite"])
            if not entry["LeftBackSprite"]["Size"]:
                entry["LeftBackSprite"] = dict(entry["BackSprite"])
            entry["LeftClimbSprite"] = dict(entry["ClimbSprite"])

            manifest_hats.append(entry)
            credits.setdefault(group_name, []).append((hat["name"], hat.get("author") or "?"))

        manifest = {
            "Version": VERSION,
            "Groups": [{"Name": group_name, "Hats": manifest_hats, "Visors": [], "Nameplates": []}],
        }
        manifest_bytes = json.dumps(manifest, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        header = struct.pack("<IHHII", MAGIC, VERSION, 0, len(manifest_bytes), len(data))
        target = bundles / f"BOR.{bundle_name}.ccb"
        target.write_bytes(header + manifest_bytes + bytes(data))
        print(f"{target.name}: {len(manifest_hats)} hats, {len(cache)} images, {target.stat().st_size // 1024} KB")

    write_credits(bundles.parent / "CREDITS.md", credits)
    if missing:
        print(f"{len(missing)} missing images:")
        for line in missing:
            print("  " + line)


def write_credits(path, credits):
    lines = ["# Credits", "", "Hats of BetterOtherRoles 1.7.1, from TheOtherHats (https://github.com/Brybry16/TheOtherHats).", ""]
    for group, hats in credits.items():
        lines += [f"## {group}", "", "| Hat | Author |", "|---|---|"]
        lines += [f"| {name} | {author} |" for name, author in sorted(hats, key=lambda x: x[0].lower())]
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    root = Path(__file__).resolve().parent.parent
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else root / "Sources",
          Path(sys.argv[2]) if len(sys.argv) > 2 else root / "Bundles")
