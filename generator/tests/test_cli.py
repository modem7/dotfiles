import shutil

import pytest

import zshgen
from wizard import Prompter

requires_zsh = pytest.mark.skipif(shutil.which("zsh") is None, reason="zsh not installed")
ALL = lambda c: "/usr/bin/" + c  # noqa: E731
NONE = lambda c: None  # noqa: E731


def run(tmp_path, *extra, prompter=None, which=ALL):
    home = tmp_path / "home"
    home.mkdir(exist_ok=True)
    argv = [*extra, "--home", str(home), "--backup-root", str(tmp_path / "bk")]
    return zshgen.main(argv, prompter=prompter, which=which, osr={"ID": "ubuntu"}), home


@pytest.fixture(autouse=True)
def _shell(monkeypatch):
    monkeypatch.setenv("SHELL", "/usr/bin/zsh")


@requires_zsh
def test_yes_installs_preset(tmp_path):
    rc, home = run(tmp_path, "--preset", "minimal", "--yes")
    assert rc == 0
    assert (home / ".zshrc").read_text().startswith("# zshgen:")
    assert "zsh-users/zsh-autosuggestions" in (home / ".zsh_plugins.txt").read_text()


@requires_zsh
def test_dry_run_writes_nothing(tmp_path, capsys):
    rc, home = run(tmp_path, "--preset", "minimal", "--yes", "--dry-run")
    assert rc == 0
    assert not (home / ".zshrc").exists()
    assert ".zshrc: new file" in capsys.readouterr().out


def test_yes_requires_preset(tmp_path):
    assert run(tmp_path, "--yes")[0] == 2


def test_unknown_preset_is_rejected(tmp_path):
    assert run(tmp_path, "--preset", "nope", "--yes")[0] == 2


def test_missing_prereqs_abort_before_touching_files(tmp_path):
    rc, home = run(tmp_path, "--preset", "minimal", "--yes", which=NONE)
    assert rc == 3
    assert not (home / ".zshrc").exists()


@requires_zsh
def test_foreign_file_blocks_then_force_backs_up_and_restore_works(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    (home / ".zshrc").write_text("mine\n")
    rc, _ = run(tmp_path, "--preset", "minimal", "--yes")
    assert rc == 2
    assert (home / ".zshrc").read_text() == "mine\n"
    rc, _ = run(tmp_path, "--preset", "minimal", "--yes", "--force")
    assert rc == 0
    assert (home / ".zshrc").read_text().startswith("# zshgen:")
    rc, _ = run(tmp_path, "--restore")
    assert rc == 0
    assert (home / ".zshrc").read_text() == "mine\n"


@requires_zsh
def test_add_plugin_extends_preset(tmp_path):
    rc, home = run(tmp_path, "--preset", "minimal", "--add-plugin", "omz-git", "--yes")
    assert rc == 0
    assert "ohmyzsh/ohmyzsh path:plugins/git" in (home / ".zsh_plugins.txt").read_text()
    assert run(tmp_path, "--preset", "minimal", "--add-plugin", "nope", "--yes")[0] == 2


def test_list_presets(tmp_path, capsys):
    assert run(tmp_path, "--list-presets")[0] == 0
    out = capsys.readouterr().out
    assert "modem7" in out and "minimal" in out


@requires_zsh
def test_interactive_defaults_match_non_interactive_output(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    p = Prompter(input_fn=lambda _p: "", print_fn=lambda _s: None)
    rc, home = run(tmp_path / "a", "--preset", "minimal", prompter=p)
    assert rc == 0
    rc2, home2 = run(tmp_path / "b", "--preset", "minimal", "--yes")
    assert rc2 == 0
    body = lambda h: (h / ".zshrc").read_text().split("\n", 1)[1]  # noqa: E731
    assert body(home) == body(home2)


@requires_zsh
def test_interactive_decline_installs_nothing(tmp_path):
    answers = iter([""] * 11 + ["n"])
    p = Prompter(input_fn=lambda _p: next(answers, ""), print_fn=lambda _s: None)
    rc, home = run(tmp_path, "--preset", "minimal", prompter=p)
    assert rc == 1
    assert not (home / ".zshrc").exists()
