"""Build the held-out Project Beta eval set: renders case images (clean + degraded) and writes cases_beta.jsonl.

Expected statuses below were worked out by hand from data/project_beta, not by running Plumbline.
Run: uv run python eval/build_beta.py
"""

import json
import random
from pathlib import Path

from PIL import Image

from plumbline.records import load_records
from plumbline.render import degrade, render_nameplate, render_room_tag, render_slip

ROOT = Path(__file__).parent
IMG = ROOT / "beta_images"
rec = load_records(ROOT.parent / "data" / "project_beta")
S = rec.schedule
lines = {f"{r['po_id']}#L{r['line']}": r for r in rec.po_lines}


def plate(name, tag, show_tag=True, override=None):
    return render_nameplate(S[tag], IMG / f"{name}.png", show_tag=show_tag, override=override)


def noise(name):
    rnd = random.Random(7)
    im = Image.new("RGB", (640, 480))
    im.putdata([(rnd.randint(60, 120),) * 3 for _ in range(640 * 480)])
    p = IMG / f"{name}.png"
    im.save(p)
    return p


# (case id, [image builders], room_id, expected statuses)
CASES = [
    ("xfmr1_ok", [lambda: plate("xfmr1", "XFMR-1")], "GF-MER-1", ["MATCH"]),
    ("cdu_pending", [lambda: plate("cdu", "CDU-3", show_tag=False)], "GF-WH-B", ["NOT_APPROVED"]),
    ("xfmr2_wrong_room", [lambda: plate("xfmr2", "XFMR-2")], "GF-WH-A", ["WRONG_LOCATION"]),
    ("swgr_resubmit", [lambda: plate("swgr", "SWGR-1")], "GF-MER-1", ["NOT_APPROVED"]),
    ("gen_rejected", [lambda: plate("gen", "GEN-1")], "YD-1", ["NOT_APPROVED"]),
    ("ups_low_capacity", [lambda: plate("ups_low", "UPS-1", override={"capacity": "800"})], "GF-MER-1", ["SPEC_DEVIATION"]),
    ("ahu_no_submittal", [lambda: plate("ahu", "AHU-1")], "R1-PLANT", ["NOT_APPROVED"]),
    ("dc1_ok", [lambda: plate("dc1", "DC-1")], "R1-PLANT", ["MATCH"]),
    ("pdu_tag_wrong_hall", [lambda: plate("pdua2", "PDU-A2")], "GF-WH-B", ["WRONG_LOCATION"]),
    ("pdu_ambiguous", [lambda: plate("pdu_untagged", "PDU-B1", show_tag=False)], None, ["CANNOT_MATCH"]),
    ("pdu_room_resolves", [lambda: plate("pdu_untagged", "PDU-B1", show_tag=False)], "GF-WH-B", ["MATCH"]),
    ("unknown_model", [lambda: plate("zz", "DC-1", show_tag=False, override={"model": "ZZ-404"})], "R1-PLANT", ["CANNOT_MATCH"]),
    ("pdu_low_voltage", [lambda: plate("pdub3_v", "PDU-B3", override={"voltage": "400"})], "GF-WH-B", ["SPEC_DEVIATION"]),
    ("dc2_wrong_model", [lambda: plate("dc2_model", "DC-2", override={"model": "MC-DC1200"})], "R1-PLANT", ["NOT_APPROVED"]),
    ("slip_b214_full", [lambda: render_slip("PO-B214", [(r, r["qty"]) for r in rec.po_lines if r["po_id"] == "PO-B214"],
                                            IMG / "slip_b214.png")], None, ["MATCH"] * 4),
    ("slip_b210_partial", [lambda: render_slip("PO-B210", [(lines["PO-B210#L3"], 2), (lines["PO-B210#L5"], 2)],
                                               IMG / "slip_b210.png")], None, ["SHORT", "MATCH"]),
    ("room_sign_sets_room", [lambda: render_room_tag(rec.rooms["GF-WH-A"], IMG / "room_wha.png"),
                             lambda: plate("xfmr1", "XFMR-1")], None, ["WRONG_LOCATION"]),
    ("noise_photo", [lambda: noise("noise")], "GF-MER-1", ["CANNOT_MATCH"]),
]


def main():
    IMG.mkdir(exist_ok=True)
    out = []
    for cid, builders, room, expected in CASES:
        paths = [b() for b in builders]
        out.append({"id": cid, "images": [p.relative_to(ROOT).as_posix() for p in paths], "room_id": room, "expected": expected})
        if cid != "noise_photo":
            deg = [degrade(p, IMG / f"{cid}_{i}_d.jpg", seed=i + len(out)) for i, p in enumerate(paths)]
            out.append({"id": f"{cid}_degraded", "images": [p.relative_to(ROOT).as_posix() for p in deg],
                        "room_id": room, "expected": expected})
    (ROOT / "cases_beta.jsonl").write_text("\n".join(json.dumps(c) for c in out) + "\n", encoding="utf-8")
    print(len(out), "cases")


if __name__ == "__main__":
    main()
