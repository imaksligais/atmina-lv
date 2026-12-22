"""scripts/check_brief_images.py: a missing variant, or a day with no approved image, must not pass."""

import src.db
from scripts import check_brief_images as script
from src.db import get_db, init_db
from src.image_variants import VARIANTS, variant_filename

PNG = "2026-12-21-dienas-parskats-ab.png"


def test_missing_variant_and_empty_day_fail(tmp_path, monkeypatch, capsys):
    path = str(tmp_path / "t.db")
    init_db(path)
    monkeypatch.setattr(src.db, "DB_PATH", path)
    monkeypatch.setattr(script, "TREE", tmp_path)
    db = get_db(path)
    db.execute("INSERT INTO context_notes (id, topic, note_type, content, created_at) "
               "VALUES (1, 'Dienas pārskats 2026-12-21', 'daily_brief', 'x', '2026-12-21 21:00:00')")
    db.execute("INSERT INTO brief_images (note_id, prompt, model, image_path, approved, generated_at) "
               "VALUES (1, 'p', 'm', ?, 1, '2026-12-21 21:00:00')", (f"output/images/briefs/{PNG}",))
    db.commit()
    db.close()
    for v in VARIANTS:
        (tmp_path / variant_filename(PNG, v)).write_bytes(b"x")
    assert script.main(["--day", "2026-12-21"]) == 0
    (tmp_path / variant_filename(PNG, "og")).unlink()
    assert script.main(["--day", "2026-12-21"]) == 1
    assert "trūkst 1" in capsys.readouterr().out
    assert script.main(["--day", "2026-12-22"]) == 1
