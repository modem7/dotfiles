import subprocess

import catalogue

SCRIPT = catalogue.REPO_ROOT / "install.sh"


def test_install_sh_is_valid_posix_sh():
    assert subprocess.run(["sh", "-n", str(SCRIPT)]).returncode == 0


def test_install_sh_pins_a_release_tag_not_master():
    text = SCRIPT.read_text()
    assert 'ZSHGEN_REF="${ZSHGEN_REF:-v1.0.0}"' in text
    assert "master" not in text.split("ZSHGEN_REF=", 1)[1].splitlines()[0]


def test_install_sh_refuses_non_linux_and_missing_python():
    text = SCRIPT.read_text()
    assert "Linux only" in text
    assert "python3" in text
