"""How to try a change made to a skill, an agent or a hook that this machine already has installed as a plugin.

An agent that edits a skill of an installed plugin tests the old copy without knowing it: Claude Code runs the
copy it installed, not the working folder, and updating that copy reads the marketplace, which does not hold
the change until it is merged. This command says, without a model and without running anything:

- which plugin the path belongs to, and which marketplace lists it;
- whether that plugin is installed on this machine, and which copy (version, commit, date);
- whether the change is already in the base branch;
- the command that tries the working copy for one session, and the commands that update the installed copy,
  with whether updating would bring the change at all.

It reads Claude Code's own record of what is installed (`plugins/installed_plugins.json` under the Claude
folder). That file is internal to Claude Code: when it is missing or not in the shape read here, the answer is
"not known", never a guess. Nothing is written and no `claude` command is run: the installed copy serves every
session of the machine, so replacing it is the user's decision."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from typing import Any

GIT_TIMEOUT = 20
SHA_SHOWN = 12
MANIFEST = os.path.join(".claude-plugin", "plugin.json")
MARKETPLACE = os.path.join(".claude-plugin", "marketplace.json")


def _json(path: str) -> Any:
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _git(folder: str, *args: str) -> tuple[int, str]:
    try:
        done = subprocess.run(["git", "-C", folder, *args], capture_output=True, text=True, timeout=GIT_TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return 1, ""
    return done.returncode, done.stdout.strip()


def claude_home(given: str | None = None) -> str:
    return given or os.environ.get("CLAUDE_CONFIG_DIR") or os.path.join(os.path.expanduser("~"), ".claude")


def find_plugin(path: str) -> tuple[str, str] | None:
    """The nearest folder above `path` that holds a plugin manifest with a name, and that name."""
    folder = path if os.path.isdir(path) else os.path.dirname(path)
    while True:
        info = _json(os.path.join(folder, MANIFEST))
        if isinstance(info, dict) and isinstance(info.get("name"), str) and info["name"]:
            return folder, info["name"]
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent


def find_marketplace(plugin_root: str) -> str | None:
    """The name of the marketplace, at or above the plugin, whose list has an entry leading to that folder."""
    folder = plugin_root
    while True:
        listing = _json(os.path.join(folder, MARKETPLACE))
        entries = listing.get("plugins") if isinstance(listing, dict) else None
        for entry in entries if isinstance(entries, list) else []:
            source = entry.get("source") if isinstance(entry, dict) else None
            if (isinstance(source, str) and isinstance(listing.get("name"), str)
                    and os.path.realpath(os.path.join(folder, source)) == os.path.realpath(plugin_root)):
                return listing["name"]
        parent = os.path.dirname(folder)
        if parent == folder:
            return None
        folder = parent


def installed_copies(home: str, plugin: str, marketplace: str | None) -> tuple[list[dict[str, Any]] | None, str]:
    """The installed copies of the plugin, or None with the reason when the record cannot be read."""
    path = os.path.join(home, "plugins", "installed_plugins.json")
    if not os.path.isfile(path):
        return None, f"{path} does not exist"
    record = _json(path)
    plugins = record.get("plugins") if isinstance(record, dict) else None
    if not isinstance(plugins, dict):
        return None, f"{path} is not in the shape this command reads"
    wanted = f"{plugin}@{marketplace}" if marketplace else None
    copies = []
    for key, entries in plugins.items():
        if not isinstance(key, str) or not (key == wanted if wanted else key.startswith(plugin + "@")):
            continue
        for entry in entries if isinstance(entries, list) else []:
            if isinstance(entry, dict):
                copies.append({"key": key, **{k: entry.get(k) if isinstance(entry.get(k), str) else None
                                              for k in ("scope", "version", "gitCommitSha", "lastUpdated", "installPath")}})
    return copies, ""


def marketplace_source(home: str, marketplace: str | None) -> str | None:
    """Where an update reads the marketplace from, in words; None when it is not recorded."""
    known = _json(os.path.join(home, "plugins", "known_marketplaces.json"))
    entry = known.get(marketplace) if isinstance(known, dict) and marketplace else None
    source = entry.get("source") if isinstance(entry, dict) else None
    if not isinstance(source, dict):
        return None
    if source.get("source") == "directory" and isinstance(source.get("path"), str):
        return f"the folder {source['path']}, as it is checked out"
    for key in ("repo", "url"):
        if isinstance(source.get(key), str):
            return source[key]
    return None


def change_state(plugin_root: str, base: str) -> dict[str, Any]:
    """Is the working copy of the plugin the same as the base branch? None where git cannot tell."""
    code, top = _git(plugin_root, "rev-parse", "--show-toplevel")
    if code != 0 or not top:
        return {"merged": None, "why": "this folder is not in a git repository"}
    if _git(plugin_root, "rev-parse", "--verify", "--quiet", base + "^{commit}")[0] != 0:
        return {"merged": None, "why": f"{base} is not a commit this repository knows"}
    dirty = bool(_git(plugin_root, "status", "--porcelain", "--", ".")[1])
    differs = _git(plugin_root, "diff", "--quiet", base, "--", ".")[0] != 0
    if dirty:
        return {"merged": False, "why": "it has changes that are not committed"}
    if differs:
        return {"merged": False, "why": f"it differs from {base}"}
    return {"merged": True, "why": f"it is the same as {base}"}


def behind(plugin_root: str, base: str, sha: str | None) -> bool | None:
    """Is the installed commit older than the base, for this plugin's files? None when it cannot be told."""
    if not sha or _git(plugin_root, "rev-parse", "--verify", "--quiet", sha + "^{commit}")[0] != 0:
        return None
    if _git(plugin_root, "rev-parse", "--verify", "--quiet", base + "^{commit}")[0] != 0:
        return None
    return _git(plugin_root, "diff", "--quiet", sha, base, "--", ".")[0] != 0


def build(path: str, home: str, base: str) -> dict[str, Any]:
    path = os.path.abspath(path)
    found = find_plugin(path)
    if not found:
        return {"path": path, "plugin": None}
    root, name = found
    marketplace = find_marketplace(root)
    copies, why = installed_copies(home, name, marketplace)
    for copy in copies or []:
        copy["behind"] = behind(root, base, copy["gitCommitSha"])
    return {"path": path, "plugin": name, "root": root, "marketplace": marketplace, "base": base,
            "installed": copies, "installed_unknown": why, "source": marketplace_source(home, marketplace),
            "change": change_state(root, base)}


def _copy_line(copy: dict[str, Any]) -> str:
    parts = [f"{copy['scope'] or 'unknown'} scope"]
    if copy["version"]:
        parts.append(f"version {copy['version']}")
    if copy["gitCommitSha"]:
        parts.append(f"commit {copy['gitCommitSha'][:SHA_SHOWN]}")
    if copy["lastUpdated"]:
        parts.append(f"last updated {copy['lastUpdated'][:10]}")
    line = f"- {copy['key']}: " + ", ".join(parts)
    if copy["behind"] is True:
        line += " — older than the base branch for this plugin's files"
    elif copy["behind"] is False:
        line += " — the same as the base branch for this plugin's files"
    return line


def _update_lines(result: dict[str, Any]) -> list[str]:
    copies, change = result["installed"], result["change"]
    if not copies:
        return []
    lines = ["", "To update the installed copy:"]
    reads = f" It reads {result['source']}." if result["source"] else ""
    if change["merged"] is False:
        lines.append(f"- Not yet: {change['why']}. An update reads the marketplace, not this folder, so it would"
                     f" not bring the change.{reads} Merge first, or try the working copy as above.")
        return lines
    if change["merged"] is None:
        lines.append(f"- Not known whether an update would bring the change: {change['why']}.{reads}")
    for key in sorted({c["key"] for c in copies}):
        lines += [f"    claude plugin marketplace update {key.split('@', 1)[1]}", f"    claude plugin update {key}"]
    lines.append("- Then a new session. Ask the user before running them: the installed copy serves every session"
                 " of this machine, and this command runs nothing." + (reads if change["merged"] else ""))
    return lines


def render(result: dict[str, Any]) -> str:
    if not result["plugin"]:
        return (f"{result['path']} is not inside a plugin: no `.claude-plugin/plugin.json` above it.\n"
                "A skill, an agent or a rule kept in the repository itself is read from the working folder:"
                " a new session there sees the change, there is nothing to install or update.")
    lines = [f"Plugin: {result['plugin']}" + (f" (marketplace {result['marketplace']})" if result["marketplace"]
                                              else " (no marketplace lists it above this folder)"),
             f"Folder: {result['root']}", ""]
    copies = result["installed"]
    if copies is None:
        lines.append(f"Installed on this machine: not known — {result['installed_unknown']}.")
    elif not copies:
        lines.append("Installed on this machine: no.")
    else:
        lines += ["Installed on this machine: yes."] + [_copy_line(c) for c in copies]
    lines += [f"The working copy: {result['change']['why']}.", "",
              "To try the working copy for one session, without touching what is installed:",
              f"    claude --plugin-dir {result['root']}",
              "- Start it as a new session: a session already open keeps the copy it loaded."]
    return "\n".join(lines + _update_lines(result))


def build_parser(parser: argparse.ArgumentParser | None = None) -> argparse.ArgumentParser:
    p = parser or argparse.ArgumentParser(description=__doc__)
    p.add_argument("path", help="the skill, agent, hook or plugin folder that was changed")
    p.add_argument("--base", default="origin/main", help="the branch an update would install (default origin/main)")
    p.add_argument("--claude-home", default=None, help="the Claude folder (default $CLAUDE_CONFIG_DIR or ~/.claude)")
    p.add_argument("--format", choices=("md", "json"), default="md")
    return p


def main(argv: list[str] | None = None, args: argparse.Namespace | None = None) -> int:
    args = args or build_parser().parse_args(argv)
    if not os.path.exists(args.path):
        print(f"harness try: {args.path} does not exist", file=sys.stderr)
        return 2
    result = build(args.path, claude_home(args.claude_home), args.base)
    print(json.dumps(result, indent=2, ensure_ascii=False) if args.format == "json" else render(result))
    return 0
