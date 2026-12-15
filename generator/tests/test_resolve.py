import copy
import dataclasses

import pytest

import catalogue
import resolve


@pytest.fixture(scope="module")
def cat():
    return catalogue.load()


def ids(entries):
    return [e["id"] for e in entries]


def test_requires_are_pulled_in_before_dependants(cat):
    assert ids(resolve.resolve_plugins(cat, ["omz-git"])) == ["omz-use", "omz-lib", "omz-git"]


def test_syntax_highlighting_sorts_last(cat):
    got = ids(resolve.resolve_plugins(cat, ["zsh-syntax-highlighting", "omz-git", "zsh-autosuggestions"]))
    assert got[-1] == "zsh-syntax-highlighting"


def test_duplicates_collapse(cat):
    assert ids(resolve.resolve_plugins(cat, ["omz-git", "omz-git"])).count("omz-git") == 1


def test_theme_requires_are_included(cat):
    assert ids(resolve.resolve_plugins(cat, [], theme_requires=["omz-lib"])) == ["omz-use", "omz-lib"]


def test_conflicts_raise(cat):
    plugins = copy.deepcopy(cat.plugins)
    plugins["omz-git"]["conflicts"] = ["omz-gitfast"]
    bad = dataclasses.replace(cat, plugins=plugins)
    with pytest.raises(ValueError, match="conflict"):
        resolve.resolve_plugins(bad, ["omz-git", "omz-gitfast"])


def test_available_checks_needs_cmd(cat):
    docker = cat.aliases["docker"]
    assert resolve.available(docker, lambda c: "/bin/" + c)
    assert not resolve.available(docker, lambda c: None)
    assert resolve.available(cat.aliases["zsh"], lambda c: None)


@pytest.mark.parametrize("name", ["modem7", "minimal", "developer", "sysadmin"])
def test_presets_are_valid(cat, name):
    assert resolve.validate_answers(cat, cat.presets[name]) == []


def _mutated(cat, fn):
    a = copy.deepcopy(cat.presets["minimal"])
    fn(a)
    return a


@pytest.mark.parametrize(
    "mutate, expected",
    [
        (lambda a: a.update(plugins=["nope"]), "unknown plugin"),
        (lambda a: a.update(theme={"id": "nope"}), "unknown theme"),
        (lambda a: a.update(theme={"id": "p10k"}), "p10k_config"),
        (lambda a: a.update(env={"bad-name": "x"}), "environment variable"),
        (lambda a: a["aliases"].update(groups=["compose-project"]), "needs environment variable"),
        (lambda a: a["aliases"].update(custom={"bad name": "x"}), "invalid alias name"),
        (lambda a: a["options"].update(history=["basic"]), "option history"),
        (lambda a: a["options"].update(nope="x"), "unknown option category"),
        (lambda a: a["options"].update(history="nope"), "unknown bundle"),
    ],
)
def test_invalid_answers_are_reported(cat, mutate, expected):
    errs = resolve.validate_answers(cat, _mutated(cat, mutate))
    assert any(expected in e for e in errs), errs
