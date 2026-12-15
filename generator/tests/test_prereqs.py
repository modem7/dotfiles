import pytest

import prereqs

UBUNTU = 'ID=ubuntu\nID_LIKE=debian\nNAME="Ubuntu"\n'


def test_parse_os_release_strips_quotes():
    osr = prereqs.parse_os_release('ID=linuxmint\nID_LIKE="ubuntu debian"\n# c\n')
    assert osr == {"ID": "linuxmint", "ID_LIKE": "ubuntu debian"}


def test_apt_commands():
    osr = prereqs.parse_os_release(UBUNTU)
    assert prereqs.install_commands(osr, ["zsh", "git"]) == [
        ["sudo", "apt-get", "update"],
        ["sudo", "apt-get", "install", "-y", "zsh", "git"],
    ]


def test_derivative_uses_id_like():
    osr = prereqs.parse_os_release('ID=linuxmint\nID_LIKE="ubuntu debian"\n')
    assert prereqs.install_commands(osr, ["zsh"])[0][:3] == ["sudo", "apt-get", "update"]


def test_dnf_and_pacman():
    assert prereqs.install_commands({"ID": "fedora"}, ["zsh"]) == [["sudo", "dnf", "install", "-y", "zsh"]]
    assert prereqs.install_commands({"ID": "arch"}, ["zsh"]) == [["sudo", "pacman", "-S", "--noconfirm", "zsh"]]


def test_unknown_distro_has_no_commands():
    assert prereqs.install_commands({"ID": "plan9"}, ["zsh"]) is None


def test_missing_reports_in_required_order():
    assert prereqs.missing(lambda c: None) == ["zsh", "git"]
    assert prereqs.missing(lambda c: "/bin/" + c) == []
    assert prereqs.missing(lambda c: None if c == "git" else "/bin/zsh") == ["git"]


def test_ensure_linux_rejects_other_systems():
    prereqs.ensure_linux(lambda: "Linux")
    with pytest.raises(SystemExit):
        prereqs.ensure_linux(lambda: "Darwin")
