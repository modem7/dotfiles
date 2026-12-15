"""Interactive prompts that turn a preset into a customised answer set."""
from __future__ import annotations

import copy
import re
import shutil

from catalogue import ALIAS_NAME_RE, ENV_NAME_RE
from resolve import available


class Prompter:
    def __init__(self, input_fn=input, print_fn=print):
        self._input = input_fn
        self.say = print_fn

    def ask(self, prompt: str) -> str:
        try:
            return self._input(prompt).strip()
        except EOFError:
            return ""

    def yes_no(self, prompt: str, default: bool = False) -> bool:
        suffix = " [Y/n] " if default else " [y/N] "
        while True:
            answer = self.ask(prompt + suffix).lower()
            if not answer:
                return default
            if answer in ("y", "yes"):
                return True
            if answer in ("n", "no"):
                return False
            self.say("Please answer y or n.")

    def text(self, prompt: str, default: str = "") -> str:
        answer = self.ask(f"{prompt} [{default}] " if default else f"{prompt} ")
        return answer or default

    def choose_one(self, title, options, default=None, allow_none=False):
        ids = [oid for oid, _ in options]
        while True:
            self.say(f"\n{title}")
            for i, (oid, label) in enumerate(options, 1):
                self.say(f" {'*' if oid == default else ' '}{i}) {label}")
            if allow_none:
                self.say("  0) none")
            answer = self.ask("Choice (Enter keeps *): ")
            if not answer:
                if default is not None or allow_none:
                    return default
                self.say("Please choose one.")
                continue
            if allow_none and answer in ("0", "none"):
                return None
            if answer.isdigit() and 1 <= int(answer) <= len(ids):
                return ids[int(answer) - 1]
            if answer in ids:
                return answer
            self.say(f"Not a valid choice: {answer}")

    def choose_many(self, title, options, defaults):
        ids = [oid for oid, _ in options]
        while True:
            self.say(f"\n{title}")
            for i, (oid, label) in enumerate(options, 1):
                self.say(f" [{'x' if oid in defaults else ' '}] {i}) {label}")
            answer = self.ask("Numbers or ids, comma-separated, replaces the list ('none' for nothing, Enter keeps [x]): ")
            if not answer:
                return [oid for oid in ids if oid in defaults]
            if answer == "none":
                return []
            picked, ok = set(), True
            for token in re.split(r"[,\s]+", answer):
                if not token:
                    continue
                if token.isdigit() and 1 <= int(token) <= len(ids):
                    picked.add(ids[int(token) - 1])
                elif token in ids:
                    picked.add(token)
                else:
                    self.say(f"Not a valid choice: {token}")
                    ok = False
                    break
            if ok:
                return [oid for oid in ids if oid in picked]

    def pairs(self, title, existing, name_re):
        out = dict(existing)
        self.say(f"\n{title} (name=value, Enter to finish)")
        while True:
            answer = self.ask("> ")
            if not answer:
                return out
            if "=" not in answer:
                self.say("Use name=value")
                continue
            name, value = answer.split("=", 1)
            name = name.strip()
            if not name_re.fullmatch(name):
                self.say(f"Invalid name: {name!r}")
                continue
            out[name] = value.strip()


def _label(entry: dict, which) -> str:
    text = f"{entry['id']}: {entry['desc']}"
    absent = [c for c in entry.get("needs_cmd", []) if not which(c)]
    return text + (f" (needs {', '.join(absent)}, not found)" if absent else "")


def run_wizard(cat, p: Prompter, preset=None, which=shutil.which) -> dict:
    if preset is None:
        options = [(n, f"{n}: {pr['desc']}") for n, pr in cat.presets.items()]
        options.append(("custom", "custom: start from a minimal base and choose everything"))
        preset = p.choose_one("Start from a preset", options, default="minimal")
    base = "minimal" if preset == "custom" else preset
    if base not in cat.presets:
        raise KeyError(f"unknown preset {preset!r}")
    a = copy.deepcopy(cat.presets[base])
    a["name"] = preset
    if preset == "custom":
        a["desc"] = "Custom selection"

    old_theme = a["theme"]
    tid = p.choose_one(
        "Prompt theme",
        [(t, f"{t}: {e['desc']}") for t, e in cat.themes.items()],
        default=old_theme["id"],
    )
    theme = {"id": tid}
    if cat.themes[tid].get("p10k"):
        keep_repo = old_theme.get("id") == "p10k" and old_theme.get("p10k_config") == "repo"
        theme["p10k_config"] = "repo" if keep_repo else "wizard"
    a["theme"] = theme

    visible = [e for e in cat.plugins.values() if not e.get("hidden")]
    defaults = {e["id"] for e in visible if e["id"] in a["plugins"] and available(e, which)}
    a["plugins"] = p.choose_many("Plugins", [(e["id"], _label(e, which)) for e in visible], defaults)

    groups = [g for g in cat.aliases.values() if available(g, which)]
    shown = {g["id"] for g in groups}
    chosen = p.choose_many(
        "Alias groups",
        [(g["id"], f"{g['id']}: {g['desc']}") for g in groups],
        set(a["aliases"].get("groups", [])) & shown,
    )
    env = dict(a.get("env", {}))
    for gid in chosen:
        for var in cat.aliases[gid].get("needs_env", []):
            env[var] = p.text(f"Value for {var} (used by the {gid} aliases)", env.get(var, ""))
    custom = p.pairs("Custom aliases", a["aliases"].get("custom", {}), ALIAS_NAME_RE)
    a["aliases"] = {"groups": chosen, "custom": custom}
    a["env"] = p.pairs("Extra environment variables", env, ENV_NAME_RE)

    options = dict(a.get("options", {}))
    for cname, spec in sorted(cat.options.items(), key=lambda kv: kv[1]["order"]):
        choices = [(b["id"], f"{b['id']}: {b['desc']}") for b in spec["bundles"]]
        if spec["multi"]:
            options[cname] = p.choose_many(spec["title"], choices, set(options.get(cname, [])))
        else:
            options[cname] = p.choose_one(spec["title"], choices, default=options.get(cname), allow_none=True)
    a["options"] = options
    return a
