"""Select release targets and prepare reviewable updates in isolated checkouts."""

import argparse
import ctypes
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib

sys.dont_write_bytecode = True
import generate
import publish
import sync
from sync import git
import verify


ROOT = verify.ROOT
REGISTRY = "tools/agent_config/targets.toml"
ALL_PROJECTS = {"all", "both"}  # Older workflows use "both" for every enabled project.
STABLE = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")


def long_names(path):
    """Expand Windows short names without following links. A short name is an alias, not a redirect."""
    if sys.platform != "win32":
        return path
    buffer = ctypes.create_unicode_buffer(32768)
    size = ctypes.windll.kernel32.GetLongPathNameW(str(path), buffer, len(buffer))
    return Path(buffer.value) if 0 < size < len(buffer) else path


def version(tag):
    match = STABLE.fullmatch(tag)
    if not match:
        raise ValueError("Expected a stable tag like v1.1.0")
    return tuple(map(int, match.groups()))


def tagged(tag):
    return git(ROOT, "rev-parse", "--verify", f"refs/tags/{tag}^{{commit}}").strip()


def on_main(commit):
    return commit in git(ROOT, "rev-list", "--first-parent", "refs/remotes/origin/main").splitlines()


def validate_source(tag):
    head = sync.revision(ROOT)
    if tag is None:
        anchor = tagged(f"v{publish.SNAPSHOT_VERSION}")
        if not on_main(head) or git(ROOT, "merge-base", anchor, head).strip() != anchor:
            raise ValueError("Snapshot must be on origin/main after the snapshot version tag")
        expected = publish.SNAPSHOT_VERSION
    else:
        if version(tag)[:2] == (0, 0):
            raise ValueError("WIP snapshots require local sync from a reviewed commit")
        if tagged(tag) != head:
            raise ValueError("Release tag must point to template HEAD")
        if git(ROOT, "merge-base", head, "refs/remotes/origin/main").strip() != head:
            raise ValueError("Release must be on origin/main")
        expected = tag[1:]
    if (ROOT / verify.VERSION).read_text(encoding="utf-8").strip() != expected:
        raise ValueError(f"Expected VERSION {expected}")
    if git(ROOT, "status", "--porcelain"):
        raise ValueError("Use a clean template checkout")
    # Status alone can miss edits to the target allowlist or shared files.
    registry = (ROOT / REGISTRY).read_text(encoding="utf-8")
    sync.compare_blobs(head, {**verify.snapshot(), REGISTRY: registry})
    return tomllib.loads(registry)["targets"]


def targets(registry, project):
    seen = set()
    selected = []
    for item in registry:
        repo = item["repository"]
        if not isinstance(repo, str) or not re.fullmatch(r"trinamntn08/[a-zA-Z0-9][a-zA-Z0-9_.-]*", repo):
            raise ValueError("Invalid target repository")
        name = repo.split("/")[1]
        if (repo.lower() in seen | {verify.SOURCE.lower()} or name.lower() in ALL_PROJECTS
                or item["branch"] != "main" or not isinstance(item["enabled"], bool)):
            raise ValueError(f"Invalid or duplicate target: {repo}")
        seen.add(repo.lower())
        if item["enabled"] and (project in ALL_PROJECTS or project == name):
            selected.append(dict(repository=repo, name=name, branch="main"))
    if not selected:
        raise ValueError("No matching enabled project")
    return selected


def synchronize(source, mode, target):
    # Execute only a trusted template's code, including when checking an older pin.
    result = subprocess.run([sys.executable, "-BE", source / verify.CONFIG / "sync.py", mode, target],
                            cwd=source, capture_output=True, encoding="utf-8")
    if result.returncode:
        raise ValueError(f"Sync {mode} failed (drift or invalid input): {result.stderr or result.stdout}")


def check_pin(target, expected, head, *, snapshot):
    lock = tomllib.loads((target / verify.LOCK).read_text(encoding="utf-8"))
    old = lock["version"]
    if version(f"v{old}") > version(f"v{expected}"):
        raise ValueError("Refusing to downgrade the installed release")
    if snapshot and old != expected:
        raise ValueError(f"Install the tagged v{expected} baseline before syncing development snapshots")
    anchor = tagged(f"v{old}")
    commit = lock["commit"]
    if lock["source"] != verify.SOURCE or not isinstance(commit, str) or not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("Invalid lock source or commit")
    if commit != anchor:
        # Only the fixed development version may use a pin beyond its tagged baseline.
        if (old != publish.SNAPSHOT_VERSION or not on_main(commit)
                or git(ROOT, "merge-base", anchor, commit).strip() != anchor):
            raise ValueError("Lock commit is neither the version tag nor a trusted main snapshot")
    if git(ROOT, "merge-base", commit, head).strip() != commit:
        raise ValueError("Pinned commit is not an ancestor of the selected template revision")
    if commit == head:
        synchronize(ROOT, "--check", target)
    else:
        # A local clone uses only the template's objects and leaves its worktrees untouched.
        with tempfile.TemporaryDirectory() as directory:
            previous = Path(directory)
            git(ROOT, "clone", "--shared", "--no-checkout", str(ROOT), str(previous))
            git(previous, "checkout", "--detach", commit)
            synchronize(previous, "--check", target)
    return old, commit


def local_rules(target):
    guide = (target / "AGENTS.md").read_bytes()
    return (guide.partition(b"<!-- shared-agents:start -->")[0],
            guide.partition(b"<!-- shared-agents:end -->")[2])


def prepare(target, tag, repository):
    head = sync.revision(target)
    remote = git(target, "remote", "get-url", "origin").strip().removesuffix(".git")
    if remote not in {f"https://github.com/{repository}", f"git@github.com:{repository}"}:
        raise ValueError("Target origin does not match the selected repository")
    if git(target, "rev-parse", "refs/remotes/origin/main").strip() != head:
        raise ValueError("Expected target HEAD at origin/main")
    status = ("status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames")
    if git(target, *status):
        raise ValueError("Use a clean target checkout")
    for relative in ("docs/agents/project.toml", verify.LOCK, "AGENTS.md"):
        path = target / relative
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"Invalid or redirected project input: {relative}")
    source = sync.revision(ROOT)
    expected = publish.SNAPSHOT_VERSION if tag is None else tag[1:]
    old, installed = check_pin(target, expected, source, snapshot=tag is None)
    before = local_rules(target)
    allowed = verify.SNAPSHOT | {verify.LOCK} | {name for name, _ in generate.render(target)}
    if installed != source:
        synchronize(ROOT, "--apply", target)
        synchronize(ROOT, "--check", target)
    entries = git(target, *status).split("\0")
    files = sorted(entry[3:] for entry in entries if entry)
    if (any(entry[:3] not in (" M ", "?? ") for entry in entries if entry)
            or set(files) - allowed or local_rules(target) != before
            or (installed != source and verify.LOCK not in files)):
        raise ValueError("Unexpected change outside the managed update")
    manifest = {name: publish.read_file(target, name)[0] for name in files}
    plan = dict(repository=repository, branch="main", base_sha=head, version=expected,
                previous_version=old, files=files, manifest=manifest)
    if tag is None:
        plan["snapshot_commit"] = source
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("targets", "prepare", "compare-targets"):
        command = commands.add_parser(name, allow_abbrev=False)
        if name == "compare-targets":
            command.add_argument("--registry", type=Path, required=True)
        else:
            source = command.add_mutually_exclusive_group(required=True)
            source.add_argument("--tag")
            source.add_argument("--snapshot", action="store_true", help="Distribute this reviewed main commit")
        command.add_argument("--project", required=True)
        if name == "prepare":
            command.add_argument("--target", type=Path, required=True)
            command.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "compare-targets":
            if args.registry.resolve() != long_names(args.registry.absolute()):
                raise ValueError("Refusing redirected target registry")
            registry = tomllib.loads(args.registry.read_text(encoding="utf-8"))["targets"]
        else:
            registry = validate_source(args.tag)
        selected = targets(registry, args.project)
        if args.command != "prepare":
            print(json.dumps({"include": selected}))
            return 0
        if args.project in ALL_PROJECTS:
            raise ValueError("Prepare one named project at a time")
        target = args.target.resolve()
        output = args.output.resolve()
        if (output.is_relative_to(ROOT) or output.is_relative_to(target)
                or output.exists() or not output.parent.is_dir() or args.output.is_symlink()):
            raise ValueError("Choose a new report path outside both checkouts")
        result = prepare(target, args.tag, selected[0]["repository"])
        with output.open("x", encoding="utf-8") as report:
            print(json.dumps(result), file=report)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f"Distribution failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
