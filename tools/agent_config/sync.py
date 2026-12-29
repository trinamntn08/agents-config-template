"""Preview, apply or check a committed template release in initialized projects."""

import argparse
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import tomllib

sys.dont_write_bytecode = True
import generate
import verify


PREVIOUS_ROLES = {
    "domain-tester": "graph-tester",
    "ui-tester": "workspace-tester",
    "ui-developer": "ui-builder",
    "core-developer": "domain-builder",
    "test-developer": "tdd-engineer",
}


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


def compare_blobs(commit, files):
    # Git status alone skips files flagged assume-unchanged or skip-worktree.
    names = {**files, "tools/agent_config/sync.py": Path(__file__).read_text(encoding="utf-8")}
    requests = "".join(f"{commit}:{name}\n" for name in names).encode()
    result = subprocess.run(["git", "--no-replace-objects", "cat-file", "--batch"],
                            cwd=verify.ROOT, input=requests, capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace"))
    stream = BytesIO(result.stdout)
    for name, actual in names.items():
        header = stream.readline().split()
        if len(header) != 3 or header[1] != b"blob":
            raise ValueError(f"{name} missing from template commit {commit}")
        blob = stream.read(int(header[2])).replace(b"\r\n", b"\n")
        if stream.read(1) != b"\n" or blob != actual.encode():
            raise ValueError(f"{name} differs from template commit {commit}")


def release_files():
    root = verify.ROOT
    commit = revision(root)
    if git(root, "status", "--porcelain"):
        raise ValueError("Use a clean, committed template checkout.")
    files = verify.snapshot()
    compare_blobs(commit, files)
    lock = verify.release(files, commit)
    # The generator already emits the shared checker, launcher, guard, usage report and their tests.
    extra = {name: files[name] for name in sorted(verify.EXTRA)}
    extra[verify.LOCK] = "".join(f'{key} = "{value}"\n' for key, value in lock.items())
    return extra


def check_edits(root, changes):
    names = sorted(path.relative_to(root).as_posix() for path, _ in changes)
    # Status can hide edits on tracked paths with special index flags.
    for entry in git(root, "ls-files", "-v", "-z", "--", *names).split("\0"):
        if entry and (entry[0] == "S" or entry[0].islower()):
            raise ValueError(f"{root}: skip-worktree or assume-unchanged set on {entry[2:]}")
    # Missing outputs can already be ignored. Exit 1 means no ignored paths.
    ignored = git(root, "check-ignore", "--", *names, allowed=(0, 1))
    if ignored:
        raise ValueError(f"{root}: ignored release paths:\n{ignored.strip()}")

    # Include the old paths so Git can report exact, staged role renames.
    previous = {}
    for name in names:
        path = Path(name)
        if path.stem in PREVIOUS_ROLES:
            previous[name] = path.with_stem(PREVIOUS_ROLES[path.stem]).as_posix()
    status = git(root, "status", "--porcelain=v1", "-z", "--ignored", "--untracked-files=all",
                 "--find-renames=100%", "--", *names, *sorted(previous.values()))
    entries = iter(status.split("\0"))
    for entry in entries:
        if not entry:
            continue
        name = entry[3:]
        if entry[:2] == "R " and next(entries) == previous.get(name):
            continue
        raise ValueError(f"{root}: refusing to replace local changes in {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="List changes without writing")
    mode.add_argument("--apply", action="store_true", help="Update the listed projects")
    mode.add_argument("--check", action="store_true", help="Fail on differences without writing")
    parser.add_argument("projects", nargs="+", type=Path)
    args = parser.parse_args()
    try:
        extra = release_files()
        projects = {}
        # Validate all inputs and outputs first. Never run the target's scripts.
        for root in dict.fromkeys(path.resolve() for path in args.projects):
            if root == verify.ROOT:
                raise ValueError("The template cannot be its own target.")
            revision(root)
            pending = list(generate.differences(root, extra.items()))
            if not (root / verify.LOCK).exists():
                profile = root / "docs/agents/project.toml"
                if tomllib.loads(profile.read_text(encoding="utf-8")).get("git_protection") is not True:
                    raise ValueError(f"{profile}: set git_protection = true before initial adoption")
            if args.apply and pending:
                check_edits(root, pending)
            projects[root] = pending
        generate.process_changes(projects, args.apply)
    except (OSError, ValueError, KeyError) as error:
        print(f"Agent synchronization failed: {error}", file=sys.stderr)
        return 1
    return int(args.check and any(projects.values()))


if __name__ == "__main__":
    sys.exit(main())
