"""Render synthetic nameplates, packing slips and room signs from project records (for printing and eval).

CLI: python -m plumbline.render data/project_alpha out/alpha
"""

import hashlib
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from plumbline.records import Records, load_records

EXTRA = {"CH": [("REFRIGERANT", "R-1233zd")], "SWBD": [("SCCR", "100 kA")]}  # printed extras per tag prefix


def _font(size: int):
    return ImageFont.load_default(size=size)


def serial_for(tag: str) -> str:
    return "SN-" + hashlib.sha1(tag.encode()).hexdigest()[:8].upper()


def render_nameplate(sched_row: dict, out: Path, show_tag: bool = False, override: dict | None = None) -> Path:
    o = {"model": sched_row["model"], "capacity": sched_row["capacity"], "voltage": sched_row["voltage"], **(override or {})}
    img = Image.new("RGB", (900, 560), (196, 199, 202))
    d = ImageDraw.Draw(img)
    d.rectangle([12, 12, 887, 547], outline=(70, 72, 75), width=4)
    for x, y in ((30, 30), (850, 30), (30, 510), (850, 510)):
        d.ellipse([x, y, x + 20, y + 20], fill=(120, 122, 125))
    d.text((60, 50), sched_row["manufacturer"].upper(), font=_font(44), fill=(20, 20, 22))
    rows = [("MODEL NO.", o["model"]), ("SERIAL NO.", serial_for(sched_row["tag"]))]
    if o["voltage"]:
        rows.append(("RATED VOLTAGE", f"{o['voltage']} V  3 PH  60 HZ"))
    rows.append(("CAPACITY", f"{o['capacity']} {sched_row['capacity_unit']}"))
    rows += EXTRA.get(sched_row["tag"].split("-")[0], [])
    for i, (k, v) in enumerate(rows):
        d.text((60, 140 + i * 56), k, font=_font(26), fill=(55, 55, 58))
        d.text((380, 136 + i * 56), str(v), font=_font(32), fill=(10, 10, 12))
    if show_tag:
        d.rectangle([640, 440, 860, 520], fill=(250, 214, 40), outline=(0, 0, 0), width=3)
        d.text((660, 458), sched_row["tag"], font=_font(38), fill=(0, 0, 0))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def render_slip(po_id: str, lines: list[tuple[dict, int]], out: Path) -> Path:
    img = Image.new("RGB", (1000, 360 + 70 * len(lines)), (252, 252, 248))
    d = ImageDraw.Draw(img)
    d.text((50, 40), "PACKING SLIP", font=_font(48), fill=(0, 0, 0))
    d.text((50, 110), f"Supplier: {lines[0][0]['manufacturer']}", font=_font(26), fill=(30, 30, 30))
    d.text((50, 150), f"Customer PO: {po_id}", font=_font(26), fill=(30, 30, 30))
    cols = [(50, "LINE"), (160, "MODEL"), (420, "DESCRIPTION"), (880, "QTY")]
    for x, h in cols:
        d.text((x, 230), h, font=_font(22), fill=(80, 80, 80))
    d.line([50, 262, 950, 262], fill=(0, 0, 0), width=2)
    for i, (row, qty) in enumerate(lines):
        y = 285 + i * 70
        for (x, _), v in zip(cols, (row["line"], row["model"], row["description"][:34], str(qty))):
            d.text((x, y), v, font=_font(24), fill=(10, 10, 10))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def render_room_tag(room: dict, out: Path) -> Path:
    img = Image.new("RGB", (800, 400), (24, 52, 92))
    d = ImageDraw.Draw(img)
    d.rectangle([16, 16, 783, 383], outline=(255, 255, 255), width=4)
    d.text((60, 90), room["room_id"], font=_font(96), fill=(255, 255, 255))
    d.text((60, 250), room["name"].upper(), font=_font(36), fill=(220, 230, 240))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    return out


def degrade(img: Path, out: Path, seed: int) -> Path:
    rnd = random.Random(seed)
    im = Image.open(img).convert("RGB")
    im = im.rotate(rnd.uniform(-8, 8), expand=True, fillcolor=(90, 90, 90))
    im = im.filter(ImageFilter.GaussianBlur(rnd.uniform(0, 1.5)))
    im = ImageEnhance.Brightness(im).enhance(rnd.uniform(0.6, 1.2))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "JPEG", quality=rnd.randint(40, 70))
    return out


def render_project(rec: Records, out_dir: Path, variants: int = 2) -> list[Path]:
    made = []
    for tag, row in rec.schedule.items():
        made.append(render_nameplate(row, out_dir / "plates" / f"{tag}.png", show_tag=True))
    for po_id in dict.fromkeys(r["po_id"] for r in rec.po_lines):
        lines = [(r, r["qty"]) for r in rec.po_lines if r["po_id"] == po_id]
        made.append(render_slip(po_id, lines, out_dir / "slips" / f"{po_id}.png"))
    for room in rec.rooms.values():
        made.append(render_room_tag(room, out_dir / "rooms" / f"{room['room_id']}.png"))
    for p in list(made):
        for s in range(variants):
            made.append(degrade(p, p.parent / "degraded" / f"{p.stem}_d{s}.jpg", int(hashlib.sha1(p.stem.encode()).hexdigest(), 16) % 1000 + s))
    return made


if __name__ == "__main__":
    print(len(render_project(load_records(Path(sys.argv[1])), Path(sys.argv[2]))), "images")
