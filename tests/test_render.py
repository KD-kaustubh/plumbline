from conftest import ALPHA
from PIL import Image

from plumbline.records import load_records
from plumbline.render import degrade, render_nameplate, render_room_tag, render_slip


def test_render_nameplate_writes_png(tmp_path):
    rec = load_records(ALPHA)
    p = render_nameplate(rec.schedule["CH-2"], tmp_path / "ch2.png", show_tag=True)
    w, h = Image.open(p).size
    assert w > 300 and h > 200


def test_override_changes_printed_value(tmp_path):
    rec = load_records(ALPHA)
    a = render_nameplate(rec.schedule["CH-1"], tmp_path / "a.png")
    b = render_nameplate(rec.schedule["CH-1"], tmp_path / "b.png", override={"capacity": "850"})
    assert a.read_bytes() != b.read_bytes()


def test_slip_and_room_tag(tmp_path):
    rec = load_records(ALPHA)
    row = rec.po_lines[0]
    assert render_slip(row["po_id"], [(row, 1)], tmp_path / "s.png").exists()
    assert render_room_tag(rec.rooms["L3-PR-02"], tmp_path / "r.png").exists()


def test_degrade_deterministic_by_seed(tmp_path):
    rec = load_records(ALPHA)
    p = render_nameplate(rec.schedule["CH-2"], tmp_path / "ch2.png")
    a, b = degrade(p, tmp_path / "a.jpg", 3), degrade(p, tmp_path / "b.jpg", 3)
    assert a.read_bytes() == b.read_bytes()
    assert degrade(p, tmp_path / "c.jpg", 4).read_bytes() != a.read_bytes()
