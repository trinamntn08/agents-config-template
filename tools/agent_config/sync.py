"""Preview, apply or check a committed template release in initialized projects."""

import argparse
from io import BytesIO
from pathlib import Path
import re
import subprocess
import sys
import tomllib

sys.dont_write_bytecode = True
import generate
import migrate_v2
import verify


# A pinned file is a plain relative path. Every part needs more than dots.
PART = r"[A-Za-z0-9._-]*[A-Za-z0-9_-][A-Za-z0-9._-]*"
PINNED_NAME = re.compile(rf"{PART}(?:/{PART})*")


def git(root, *args, allowed=(0,)):
    result = subprocess.run(["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
                            cwd=root, capture_output=True, encoding="utf-8")
    if result.returncode not in allowed:
        raise ValueError(f"{root}: {result.stderr.strip()}")
    return result.stdout


def revision(root):
    top, commit = git(root, "rev-parse", "--show-toplevel", "HEAD").splitlines()
    if Path(top).resolve() != root:
        raise ValueError(f"Expected a Git checkout root: {root}")
    return commit


def committed_files(root, commit, names):
    requests = "".join(f"{commit}:{name}\n" for name in names).encode()
    result = subprocess.run(["git", "--no-replace-objects", "cat-file", "--batch"],
                            cwd=root, input=requests, capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace"))
    stream = BytesIO(result.stdout)
    files = {}
    for name in names:
        header = stream.readline().split()
        if len(header) != 3 or header[1] != b"blob":
            raise ValueError(f"{name} missing from {root} at {commit}")
        files[name] = stream.read(int(header[2])).replace(b"\r\n", b"\n").decode("utf-8")
        if stream.read(1) != b"\n":
            raise ValueError(f"Incomplete Git output for {name}")
    return files


def compare_blobs(commit, files):
    # Git status alone skips files flagged assume-unchanged or skip-worktree.
    # The private tools run during synchronization but are not part of the snapshot.
    private = {f"{verify.CONFIG}/{name}": Path(__file__).with_name(name).read_text(encoding="utf-8")
               for name in ("sync.py", "migrate_v2.py")}
    names = {**files, **private}
    for name, blob in committed_files(verify.ROOT, commit, names).items():
        if blob != names[name]:
            raise ValueError(f"{name} differs from template commit {commit}")


def lock_text(pin):
    # Put one path on each line so a changed set reads well in a diff.
    return "".join(f'{key} = "{value}"\n' if isinstance(value, str)
                   else f"{key} = [\n" + "".join(f'  "{name}",\n' for name in value) + "]\n"
                   for key, value in pin.items())


def release_files():
    """Return the template commit, its snapshot and the part that projects receive as plain copies."""
    root = verify.ROOT
    commit = revision(root)
    if git(root, "status", "--porcelain"):
        raise ValueError("Use a clean, committed template checkout.")
    files = verify.snapshot()
    compare_blobs(commit, files)
    # The generator already emits the shared checker, launcher, guard, usage report and their tests.
    return commit, files, {name: files[name] for name in sorted(verify.EXTRA)}


def check_index_flags(root, names):
    # Status can hide edits on tracked paths with special index flags.
    for entry in git(root, "ls-files", "-v", "-z", "--", *names).split("\0"):
        if entry and (entry[0] == "S" or entry[0].islower()):
            raise ValueError(f"{root}: skip-worktree or assume-unchanged set on {entry[2:]}")


def check_ignored(root, names):
    # An identical file from a partial installation still needs to survive a fresh clone.
    ignored = git(root, "check-ignore", "--", *sorted(names), allowed=(0, 1))
    if ignored:
        raise ValueError(f"{root}: ignored release paths:\n{ignored.strip()}")


def check_edits(root, names):
    status = git(root, "status", "--porcelain=v1", "-z", "--ignored", "--untracked-files=all",
                 "--no-renames", "--", *names)
    if status:
        name = status.partition("\0")[0][3:]
        raise ValueError(f"{root}: refusing to replace local changes in {name}")


def present(root, names):
    return sorted(name for name in names if (root / name).exists() or (root / name).is_symlink())


def reject_collisions(root, names):
    collisions = present(root, names)
    if collisions:
        raise ValueError(f"{root}: path collision, preserve or relocate before synchronization:\n"
                         + "\n".join(collisions))


def check_installed_pin(root, pin):
    """A lock alone cannot establish that the managed paths belong to a release."""
    # Check the paths the pin lists. This release can manage a different set.
    names, outputs = pin.get("files"), pin.get("outputs")
    for required, listed in ((verify.VERSION, names), ("AGENTS.md", outputs)):
        if (not isinstance(listed, list) or required not in listed
                or not all(isinstance(name, str) and PINNED_NAME.fullmatch(name)
                           for name in listed)
                or listed != sorted(set(listed))):
            raise ValueError(f"{root}: invalid release pin in {verify.LOCK}")
    snapshot = {}
    for name in names:
        path = root / name
        if name not in verify.SNAPSHOT and not present(root, [name]):
            continue  # This release retires the file and it is already removed. HEAD must still hold it.
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"{root}: missing or redirected pinned file {name}")
        snapshot[name] = path.read_bytes().decode("utf-8").replace("\r\n", "\n")

    def pinned(files):
        # The digest also covers the list of outputs, so an edited list is not trusted.
        return verify.release(files, pin["commit"], outputs) == pin

    if pinned(snapshot):
        return  # Includes a complete installation awaiting its first commit.
    # Sync writes the lock last. After an interrupted upgrade, HEAD must still
    # hold the previous release. check_edits protects any remaining writes.
    try:
        files = committed_files(root, "HEAD", sorted({*names, verify.LOCK}))
    except ValueError as error:
        # For example the removal of a retired file was committed before this run.
        raise ValueError(f"{error}. HEAD must hold the complete pinned release") from None
    if tomllib.loads(files.pop(verify.LOCK)) != pin or not pinned(files):
        raise ValueError(f"{root}: installed snapshot differs from its pin")


def installed_paths(root, args, extra):
    """Return verified ownership, or None when a migration preview needs manual retirements."""
    lock = root / verify.LOCK
    if lock.resolve() != lock or (lock.exists() and lock.stat().st_nlink > 1):
        raise ValueError(f"Refusing redirected lock: {lock}")
    pin = tomllib.loads(lock.read_text(encoding="utf-8")) if lock.exists() else None
    version = extra[verify.VERSION].strip()
    target = version.split(".")[0]
    wip = version.startswith("0.0.")
    if pin is not None:
        # Inventory pins also list their files and outputs. check_installed_pin validates both lists.
        text = {key: value for key, value in pin.items() if key not in ("files", "outputs")}
        if (set(text) != {"source", "version", "commit", "sha256"} or pin["source"] != verify.SOURCE
                or not all(isinstance(value, str) for value in text.values())
                or not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", pin["version"])
                or not re.fullmatch(r"[a-f0-9]{40}", pin["commit"])
                or not re.fullmatch(r"[a-f0-9]{64}", pin["sha256"])):
            raise ValueError(f"{root}: invalid release pin in {verify.LOCK}")
        source = pin["version"].split(".")[0]
        if source == "2" and (target == "3" or wip):
            return migrate_v2.preview(sys.modules[__name__], root, args, pin)
        # The unreleased 3.0.0 inventory uses the same format as the renamed WIP series.
        if source != target and not (wip and pin["version"] == "3.0.0"):
            raise ValueError(f"{root}: unsupported upgrade from pinned v{source} to v{target}")
    if args.migrate_v2:
        raise ValueError("--migrate-v2 requires a pinned v2 project and a compatible template")
    if pin is None:
        return {"AGENTS.md"}
    if pin["version"] == "3.0.0" and "files" not in pin and "outputs" not in pin:
        raise ValueError(f"{root}: invalid release pin from 3.0.0 preview. "
                         "Follow Recover a preview installation in the template tools/agent_config/README.md")
    check_installed_pin(root, pin)
    return {*pin["files"], *pin["outputs"], verify.LOCK}


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="List changes without writing")
    mode.add_argument("--apply", action="store_true", help="Update the listed projects")
    mode.add_argument("--check", action="store_true", help="Fail on differences without writing")
    parser.add_argument("--migrate-v2", action="store_true", help="Allow a manually prepared upgrade from v2")
    parser.add_argument("projects", nargs="+", type=Path)
    args = parser.parse_args()
    if args.migrate_v2 and not args.apply:
        parser.error("--migrate-v2 requires --apply")
    try:
        commit, snapshot, extra = release_files()
        projects = {}
        # Validate all inputs and outputs first. Never run the target's scripts.
        for root in dict.fromkeys(path.resolve() for path in args.projects):
            if root == verify.ROOT:
                raise ValueError("The template cannot be its own target.")
            revision(root)
            before = installed_paths(root, args, extra)
            if before is None:
                continue
            outputs = verify.outputs(root)
            # Never remove a consumer's files. A retired skill or role would otherwise stay active.
            managed = {*verify.SNAPSHOT, *outputs, verify.LOCK}
            # Hidden index entries can mask edits even when no write is pending, or leave
            # retired paths tracked in a fresh checkout. Check both inventories.
            profile = "docs/agents/project.toml"
            check_index_flags(root, sorted(before | managed | {profile}))
            retired = present(root, before - managed)
            if retired:
                if not args.dry_run:
                    raise ValueError(f"{root}: this release retires files. Remove those listed by --dry-run")
                print(f"{root}: this release retires these files. Review and remove them without committing, "
                      "then run --dry-run again:")
                print("\n".join(retired))
                continue
            lock = lock_text(verify.release(snapshot, commit, outputs))
            pending = list(generate.differences(root, {**extra, verify.LOCK: lock}.items()))
            if not (root / verify.LOCK).exists():
                if tomllib.loads((root / profile).read_text(encoding="utf-8")).get("git_protection") is not True:
                    raise ValueError(f"{profile}: set git_protection = true before initial adoption")
            changed = {path.relative_to(root).as_posix() for path, _ in pending}
            check_ignored(root, managed | changed | {profile})
            if args.apply and changed:
                check_edits(root, sorted(changed))
            # New paths must be absent or already identical after an interrupted run.
            reject_collisions(root, changed - before)
            projects[root] = pending
        generate.process_changes(projects, args.apply)
    except (OSError, ValueError, KeyError) as error:
        print(f"Agent synchronization failed: {error}", file=sys.stderr)
        return 1
    return int(args.check and any(projects.values()))


if __name__ == "__main__":
    sys.exit(main())
