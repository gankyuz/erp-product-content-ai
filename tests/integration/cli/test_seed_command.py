"""`erp-content seed` (T02): manifest without Odoo, and the localhost guard."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from erp_product_content_ai.interfaces.cli.main import main

pytest.importorskip("faker")


def test_manifest_only_writes_the_manifest_without_odoo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("ODOO_URL", "ODOO_DB", "ODOO_USER", "ODOO_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)  # no .env here
    path = tmp_path / "out" / "seed_manifest.json"
    assert main(["seed", "--manifest-only", "--products", "100", "--manifest", str(path)]) == 0
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert (manifest["profile"], manifest["products"]) == ("alimentos", 100)


def test_manifest_of_the_multi_category_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "seed_manifest.json"
    args = ["seed", "--manifest-only", "--profile", "multicategoria", "--manifest", str(path)]
    assert main(args) == 0
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert (manifest["profile"], manifest["products"]) == ("multicategoria", 300)


def test_refuses_remote_odoo_before_generating(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ODOO_URL", "https://erp.example.com")
    monkeypatch.setenv("ODOO_DB", "producao")
    monkeypatch.setenv("ODOO_USER", "admin")
    monkeypatch.setenv("ODOO_PASSWORD", "secret")
    path = tmp_path / "seed_manifest.json"
    with pytest.raises(SystemExit) as exit_info:
        main(["seed", "--manifest", str(path)])
    assert exit_info.value.code == 2
    assert "refusing to seed 'erp.example.com'" in capsys.readouterr().err
    assert not path.exists()


def test_rejects_catalog_size_outside_range(tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(
            ["seed", "--manifest-only", "--products", "50", "--manifest", str(tmp_path / "m.json")]
        )
    assert exit_info.value.code == 2
