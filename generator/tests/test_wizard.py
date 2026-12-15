import pytest

import catalogue
import resolve
import wizard
from catalogue import ALIAS_NAME_RE


@pytest.fixture(scope="module")
def cat():
    return catalogue.load()


def scripted(*answers):
    it = iter(answers)
    said = []
    return wizard.Prompter(input_fn=lambda _p: next(it, ""), print_fn=said.append), said


OPTS = [("a", "A"), ("b", "B"), ("c", "C")]
ALL = lambda c: "/usr/bin/" + c  # noqa: E731


def test_choose_one_by_number_id_and_default():
    assert scripted("2")[0].choose_one("t", OPTS, default="a") == "b"
    assert scripted("c")[0].choose_one("t", OPTS, default="a") == "c"
    assert scripted("")[0].choose_one("t", OPTS, default="a") == "a"


def test_choose_one_reprompts_on_invalid_and_supports_none():
    p, said = scripted("9", "x", "1")
    assert p.choose_one("t", OPTS) == "a"
    assert any("Not a valid choice" in s for s in said)
    assert scripted("none")[0].choose_one("t", OPTS, default="a", allow_none=True) is None
    assert scripted("")[0].choose_one("t", OPTS, allow_none=True) is None


def test_choose_many_numbers_ids_none_and_default():
    assert scripted("1, c")[0].choose_many("t", OPTS, {"b"}) == ["a", "c"]
    assert scripted("none")[0].choose_many("t", OPTS, {"b"}) == []
    assert scripted("")[0].choose_many("t", OPTS, {"b", "c"}) == ["b", "c"]
    p, said = scripted("zzz", "2")
    assert p.choose_many("t", OPTS, set()) == ["b"]
    assert any("Not a valid choice" in s for s in said)


def test_pairs_validates_names():
    p, said = scripted("bad name=x", "no-equals", "ll=ls -l", "")
    assert p.pairs("t", {"keep": "1"}, ALIAS_NAME_RE) == {"keep": "1", "ll": "ls -l"}
    assert len([s for s in said if "Use name=value" in s or "Invalid name" in s]) == 2


def test_yes_no_defaults_and_answers():
    assert scripted("")[0].yes_no("q", default=True) is True
    assert scripted("")[0].yes_no("q", default=False) is False
    assert scripted("y")[0].yes_no("q") is True
    assert scripted("maybe", "n")[0].yes_no("q", default=True) is False


def test_run_wizard_custom_selection_is_valid(cat):
    p, _ = scripted(
        "custom",                           # preset
        "none",                             # theme
        "omz-git, zsh-syntax-highlighting", # plugins
        "zsh",                              # alias groups
        "ll=ls -l", "",                     # custom aliases
        "FOO=bar", "",                      # env
        "basic",                            # history
        "none",                             # shell
        "",                                 # completion (keeps preset default)
        "none",                             # extras
        "none",                             # highlight
        "",                                 # keys
    )
    a = wizard.run_wizard(cat, p, which=ALL)
    assert a["name"] == "custom"
    assert a["theme"] == {"id": "none"}
    assert a["plugins"] == ["omz-git", "zsh-syntax-highlighting"]
    assert a["aliases"] == {"groups": ["zsh"], "custom": {"ll": "ls -l"}}
    assert a["env"] == {"FOO": "bar"}
    assert a["options"]["history"] == "basic"
    assert a["options"]["highlight"] is None
    assert resolve.validate_answers(cat, a) == []


def test_run_wizard_asks_for_needed_env_and_keeps_repo_p10k(cat):
    p, _ = scripted("", "", "docker, compose-project", "/srv/compose")
    a = wizard.run_wizard(cat, p, preset="modem7", which=ALL)
    assert a["theme"] == {"id": "p10k", "p10k_config": "repo"}
    assert a["env"]["DC_PROJECT_DIR"] == "/srv/compose"
    assert "compose-project" in a["aliases"]["groups"]
    assert resolve.validate_answers(cat, a) == []


def test_run_wizard_hides_unavailable_alias_groups(cat):
    no_docker = lambda c: None if c == "docker" else "/usr/bin/" + c  # noqa: E731
    p, said = scripted()
    a = wizard.run_wizard(cat, p, preset="modem7", which=no_docker)
    listing = "\n".join(said)
    assert "compose-project:" not in listing
    assert "docker" not in a["aliases"]["groups"]
