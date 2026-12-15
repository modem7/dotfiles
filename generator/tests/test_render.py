import copy
import json
import os
import re
import shlex
import shutil
import subprocess
from pathlib import Path

import pytest

import catalogue
import render
from version import VERSION

GOLDEN = Path(__file__).parent / "golden"
PRESETS = ["modem7", "minimal", "developer", "sysadmin"]
requires_zsh = pytest.mark.skipif(shutil.which("zsh") is None, reason="zsh not installed")


@pytest.fixture(scope="module")
def cat():
    return catalogue.load()


def _norm(line):
    return re.sub(r"\s+#\s.*$", "", line.strip()).strip()


def test_modem7_reproduces_current_zshrc(cat):
    out = render.render(cat, cat.presets["modem7"], VERSION)[".zshrc"]
    got = {_norm(line) for line in out.splitlines()}
    skipped = ("alias ", "export DC_PROJECT_DIR=")
    for raw in (catalogue.REPO_ROOT / ".zshrc").read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith(skipped):
            continue
        assert _norm(line) in got, f"missing from generated .zshrc: {line}"


def test_modem7_aliases_and_env(cat):
    out = render.render(cat, cat.presets["modem7"], VERSION)[".zshrc"]
    for name in ("zshconfig", "zshupdate", "dcprune", "dive"):
        assert re.search(rf"^alias {name}=", out, re.M), name
    assert "export DC_PROJECT_DIR=${DC_PROJECT_DIR:-/mnt/docker/HDA}" in out


def test_header_is_first_line_and_round_trips(cat):
    answers = cat.presets["minimal"]
    files = render.render(cat, answers, VERSION)
    for name in (".zshrc", ".zsh_plugins.txt"):
        first = files[name].splitlines()[0]
        assert first.startswith(render.HEADER_PREFIX)
        assert f"v{VERSION}" in first
        assert json.loads(first.split("answers=", 1)[1]) == answers


def test_instant_prompt_first_and_theme_source_last(cat):
    out = render.render(cat, cat.presets["modem7"], VERSION)[".zshrc"]
    assert out.index("p10k-instant-prompt") < out.index("antidote")
    assert out.rstrip().endswith("source ~/.p10k.zsh")


def test_minimal_plugins_file(cat):
    body = render.render(cat, cat.presets["minimal"], VERSION)[".zsh_plugins.txt"].splitlines()[1:]
    assert body == [
        "getantidote/use-omz",
        "ohmyzsh/ohmyzsh path:lib",
        "ohmyzsh/ohmyzsh path:themes/robbyrussell.zsh-theme",
        "zsh-users/zsh-autosuggestions",
        "zsh-users/zsh-completions",
        "zsh-users/zsh-syntax-highlighting",
    ]


def test_p10k_file_only_for_repo_config(cat):
    assert ".p10k.zsh" in render.render(cat, cat.presets["modem7"], VERSION)
    assert ".p10k.zsh" not in render.render(cat, cat.presets["developer"], VERSION)
    assert ".p10k.zsh" not in render.render(cat, cat.presets["minimal"], VERSION)
    repo_copy = (catalogue.REPO_ROOT / ".p10k.zsh").read_text()
    assert render.render(cat, cat.presets["modem7"], VERSION)[".p10k.zsh"] == repo_copy


def test_invalid_answers_raise(cat):
    bad = copy.deepcopy(cat.presets["minimal"])
    bad["plugins"] = ["nope"]
    with pytest.raises(ValueError, match="invalid answers"):
        render.render(cat, bad, VERSION)


@requires_zsh
def test_custom_alias_is_quoted_not_executed(cat, tmp_path):
    nasty = f"echo 'hi'; touch {tmp_path}/pwned"
    answers = copy.deepcopy(cat.presets["minimal"])
    answers["aliases"]["custom"] = {"x": nasty}
    out = render.render(cat, answers, VERSION)[".zshrc"]
    line = f"alias x={shlex.quote(nasty)}"
    assert line in out.splitlines()
    result = subprocess.run(["zsh", "-fc", line + "\nalias x"], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert not (tmp_path / "pwned").exists()


@requires_zsh
@pytest.mark.parametrize("name", PRESETS)
def test_zsh_syntax_ok(cat, name, tmp_path):
    for fname, text in render.render(cat, cat.presets[name], VERSION).items():
        if fname not in (".zshrc", ".p10k.zsh"):
            continue
        path = tmp_path / f"{name}{fname}"
        path.write_text(text)
        result = subprocess.run(["zsh", "-n", str(path)], capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("name", PRESETS)
def test_golden(cat, name):
    files = render.render(cat, cat.presets[name], VERSION)
    for fname in (".zshrc", ".zsh_plugins.txt"):
        path = GOLDEN / f"{name}{fname}"
        if os.environ.get("UPDATE_GOLDEN"):
            path.write_text(files[fname])
        assert path.read_text() == files[fname], f"{path} differs; rerun with UPDATE_GOLDEN=1 if intended"
