import os
import shutil
from datetime import datetime

import pytest

import install

HDR = "# zshgen: v1.0.0 answers={}\n"
requires_zsh = pytest.mark.skipif(shutil.which("zsh") is None, reason="zsh not installed")


def files():
    return {".zshrc": HDR + "echo hi\n", ".zsh_plugins.txt": HDR + "zsh-users/zsh-autosuggestions\n"}


def test_classify_statuses(tmp_path):
    (tmp_path / ".zshrc").write_text(HDR + "old\n")
    (tmp_path / ".zsh_plugins.txt").write_text("hand written\n")
    by_name = {c.name: c for c in install.classify(tmp_path, files())}
    assert by_name[".zshrc"].status == "update"
    assert by_name[".zsh_plugins.txt"].status == "foreign"


def test_classify_new_and_same(tmp_path):
    (tmp_path / ".zshrc").write_text(files()[".zshrc"])
    by_name = {c.name: c for c in install.classify(tmp_path, files())}
    assert by_name[".zshrc"].status == "same"
    assert by_name[".zsh_plugins.txt"].status == "new"


def test_diff_text_shows_changes_and_summarises_new_files(tmp_path):
    (tmp_path / ".zshrc").write_text(HDR + "old\n")
    text = install.diff_text(install.classify(tmp_path, files()))
    assert "-old" in text and "+echo hi" in text
    assert ".zsh_plugins.txt: new file" in text


def test_apply_backs_up_installs_and_restores(tmp_path):
    home, bk = tmp_path / "home", tmp_path / "bk"
    home.mkdir()
    (home / ".zshrc").write_text("precious\n")
    changes = install.classify(home, files())
    backup = install.apply(changes, bk, now=datetime(2026, 1, 2, 3, 4, 5))
    assert (home / ".zshrc").read_text() == files()[".zshrc"]
    assert (backup / ".zshrc").read_text() == "precious\n"
    assert (backup / "restore.sh").is_file()
    assert install.latest_backup(bk) == backup
    assert install.run_restore(backup) == 0
    assert (home / ".zshrc").read_text() == "precious\n"
    assert not (home / ".zsh_plugins.txt").exists()


def test_apply_with_nothing_to_do_returns_none(tmp_path):
    for name, text in files().items():
        (tmp_path / name).write_text(text)
    assert install.apply(install.classify(tmp_path, files()), tmp_path / "bk") is None


def test_apply_leaves_no_temp_files(tmp_path):
    install.apply(install.classify(tmp_path, files()), tmp_path / "bk")
    assert sorted(p.name for p in tmp_path.iterdir() if p.name != "bk") == [".zsh_plugins.txt", ".zshrc"]


def test_symlinked_zshrc_is_restored_as_symlink(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    target = tmp_path / "managed_zshrc"
    target.write_text("managed\n")
    (home / ".zshrc").symlink_to(target)
    backup = install.apply(install.classify(home, files()), tmp_path / "bk")
    assert not (home / ".zshrc").is_symlink()
    assert target.read_text() == "managed\n"
    install.run_restore(backup)
    assert (home / ".zshrc").is_symlink()
    assert os.readlink(home / ".zshrc") == str(target)


def test_existing_file_mode_is_preserved(tmp_path):
    (tmp_path / ".zshrc").write_text(HDR + "old\n")
    os.chmod(tmp_path / ".zshrc", 0o600)
    install.apply(install.classify(tmp_path, files()), tmp_path / "bk")
    assert (tmp_path / ".zshrc").stat().st_mode & 0o777 == 0o600


@requires_zsh
def test_check_syntax_accepts_good_and_rejects_bad():
    assert install.check_syntax({".zshrc": "echo ok\n"}) == []
    errs = install.check_syntax({".zshrc": "if true; then\n"})
    assert errs and errs[0].startswith(".zshrc:")


def test_check_syntax_ignores_non_zsh_files():
    assert install.check_syntax({".zsh_plugins.txt": "if then ("}, zsh="/nonexistent") == []
