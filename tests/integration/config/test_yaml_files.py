"""Every file in config/ must be valid YAML.

brand_style.yaml is read as text by the generator, so a syntax error there
would not break any other test (found during T05).
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"


@pytest.mark.parametrize("path", sorted(CONFIG_DIR.glob("*.yaml")), ids=lambda p: p.name)
def test_config_file_is_valid_yaml(path: Path) -> None:
    assert isinstance(yaml.safe_load(path.read_text(encoding="utf-8")), dict)


def test_brand_style_keeps_the_title_rule() -> None:
    style = yaml.safe_load((CONFIG_DIR / "brand_style.yaml").read_text(encoding="utf-8"))
    assert any("Casa Aurora" in rule for rule in style["meta"]["title"])
