import json
import shutil

import pytest

import catalogue

REPO = catalogue.REPO_ROOT


@pytest.fixture(scope="module")
def cat():
    return catalogue.load()


def test_load_has_all_sections(cat):
    assert "omz-git" in cat.plugins
    assert "p10k" in cat.themes
    assert "docker" in cat.aliases
    assert set(cat.options) >= {"history", "shell", "completion", "extras", "highlight", "keys"}
    assert set(cat.presets) >= {"modem7", "minimal", "developer", "sysadmin"}


def test_syntax_highlighting_loads_last(cat):
    last = max(cat.plugins.values(), key=lambda e: e["order"])
    assert last["id"] == "zsh-syntax-highlighting"


def test_repo_plugins_file_is_covered_by_catalogue(cat):
    lines = {e["line"] for e in cat.plugins.values()}
    lines |= {t["line"] for t in cat.themes.values() if t["line"]}
    for raw in (REPO / ".zsh_plugins.txt").read_text().splitlines():
        entry = raw.strip().lstrip("# ").strip()
        if not entry or "/" not in entry:
            continue  # blank line or section-header comment
        assert entry in lines, entry


def _copy_gen(tmp_path):
    dst = tmp_path / "gen"
    shutil.copytree(catalogue.GEN_DIR / "catalogue", dst / "catalogue")
    shutil.copytree(catalogue.GEN_DIR / "presets", dst / "presets")
    return dst


def test_unknown_requires_is_rejected(tmp_path):
    gen = _copy_gen(tmp_path)
    path = gen / "catalogue" / "plugins.json"
    data = json.loads(path.read_text())
    data[0]["requires"] = ["nope"]
    path.write_text(json.dumps(data))
    with pytest.raises(catalogue.CatalogueError, match="nope"):
        catalogue.load(gen)


def test_missing_snippet_is_rejected(tmp_path):
    gen = _copy_gen(tmp_path)
    (gen / "catalogue" / "snippets" / "keys" / "terminfo.zsh").unlink()
    with pytest.raises(catalogue.CatalogueError, match="terminfo"):
        catalogue.load(gen)


def test_preset_name_must_match_filename(tmp_path):
    gen = _copy_gen(tmp_path)
    path = gen / "presets" / "minimal.json"
    data = json.loads(path.read_text())
    data["name"] = "other"
    path.write_text(json.dumps(data))
    with pytest.raises(catalogue.CatalogueError, match="minimal"):
        catalogue.load(gen)
