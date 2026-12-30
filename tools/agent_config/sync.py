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
import verify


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
    names = {**files, "tools/agent_config/sync.py": Path(__file__).read_text(encoding="utf-8")}
    for name, blob in committed_files(verify.ROOT, commit, names).items():
        if blob != names[name]:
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


def check_index_flags(root, names):
    # Status can hide edits on tracked paths with special index flags.
    for entry in git(root, "ls-files", "-v", "-z", "--", *names).split("\0"):
        if entry and (entry[0] == "S" or entry[0].islower()):
            raise ValueError(f"{root}: skip-worktree or assume-unchanged set on {entry[2:]}")


def check_edits(root, changes):
    names = sorted(path.relative_to(root).as_posix() for path, _ in changes)
    check_index_flags(root, names)
    # Missing outputs can already be ignored. Exit 1 means no ignored paths.
    ignored = git(root, "check-ignore", "--", *names, allowed=(0, 1))
    if ignored:
        raise ValueError(f"{root}: ignored release paths:\n{ignored.strip()}")

    status = git(root, "status", "--porcelain=v1", "-z", "--ignored", "--untracked-files=all",
                 "--no-renames", "--", *names)
    if status:
        name = status.partition("\0")[0][3:]
        raise ValueError(f"{root}: refusing to replace local changes in {name}")


def reject_collisions(root, names):
    collisions = sorted(name for name in names if (root / name).exists() or (root / name).is_symlink())
    if collisions:
        raise ValueError(f"{root}: path collision, preserve or relocate before synchronization:\n"
                         + "\n".join(collisions))


def migration_paths(slug, developers, readers, skills):
    """Files unique to one side of the six-to-three role migration."""
    for role in developers | readers:
        folder = "read-only" if role in readers else "agents"
        yield f".codex/{folder}/{role}.toml"
        yield f".claude/agents/{role}.md"
        yield f".agents/plugins/{slug}/agents/{role}.md"
    for skill in skills:
        yield f"{verify.CONFIG}/skills/{skill}.md"
        for directory in (".claude", ".agents"):
            yield f"{directory}/skills/{slug}-{skill}/SKILL.md"


def check_v2(root, pin, profile, retired):
    # Read the old snapshot at HEAD because the three skill sources may already
    # be staged for deletion. Never import or execute a project's pinned tools.
    guides = {".clang-format", ".codex/config.toml", "GEMINI.md", "CLAUDE.md",
              "docs/agents/workflow.md", "docs/agents/handoff_template.md"}
    skills = generate.RETIRED_SKILLS | {"orchestrate"}
    inventory = {f"{verify.CONFIG}/{name}" for name in (
        "README.md", "VERSION", "generate.py", "verify.py", "roles.md", "roles.toml"
    )} | {f"{verify.CONFIG}/files/{name}.in" for name in guides} | {
        f"{verify.CONFIG}/skills/{name}.md" for name in skills
    } | {f"tools/{name}.py" for name in (
        "check_agents", "test_check_agents", "run_read_only", "test_run_read_only", "review_git",
        "test_review_git", "agent_usage", "test_agent_usage", "test_codex_usage", "test_generate_agents")}
    templates = {name: f"{verify.CONFIG}/files/{name}.in" for name in guides - {".clang-format"}}
    for client in (".claude", ".agents"):
        for skill in skills:
            path = f"{client}/skills/{profile['slug']}-{skill}/SKILL.md"
            templates[path] = f"{verify.CONFIG}/skills/{skill}.md"
    names = inventory | templates.keys() | retired | {"AGENTS.md", verify.LOCK, "docs/agents/project.toml"}
    check_index_flags(root, sorted(names))
    files = committed_files(root, "HEAD", sorted(names))
    if verify.release({name: files[name] for name in inventory}, pin.get("commit")) != pin:
        raise ValueError(f"{root}: v2 snapshot differs from its pin")

    def expand(text):
        return generate.TOKEN.sub(lambda match: profile[match[1]], text)

    for name, source in templates.items():
        if files[name] != expand(files[source]):
            raise ValueError(f"{root}: modified v2 output {name}")
    roles = tomllib.loads(files[f"{verify.CONFIG}/roles.toml"])
    expected_roles = {"ui-developer", "core-developer", "test-developer"} | generate.RETIRED_READ_ONLY_ROLES
    generate.check_sources("v2 roles", set(roles), expected_roles)
    for role, definition in roles.items():
        description = expand(definition["description"])
        body = expand(definition["instructions"]).strip()
        for name, expected in generate.role_files(role, description, body, profile["slug"], legacy_v2=True):
            if files[name] != expected:
                raise ValueError(f"{root}: modified v2 profile {name}")
    expected = generate.update_guide(root / "AGENTS.md", expand(files[f"{verify.CONFIG}/roles.md"]))
    if files["AGENTS.md"] != expected.replace("\r\n", "\n"):
        raise ValueError(f"{root}: modified v2 shared section of AGENTS.md")


def check_installed_pin(root, pin):
    """A lock alone cannot establish that the managed paths belong to a release."""
    snapshot = {}
    for name in sorted(verify.SNAPSHOT):
        path = root / name
        if path.resolve() != path or not path.is_file():
            raise ValueError(f"{root}: missing or redirected pinned file {name}")
        snapshot[name] = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    if verify.release(snapshot, pin["commit"]) == pin:
        return  # Includes a complete installation awaiting its first commit.
    # Sync writes the lock last. After an interrupted upgrade, HEAD must still
    # hold the previous release. check_edits protects any remaining writes.
    files = committed_files(root, "HEAD", sorted(verify.SNAPSHOT | {verify.LOCK}))
    if tomllib.loads(files.pop(verify.LOCK)) != pin or verify.release(files, pin["commit"]) != pin:
        raise ValueError(f"{root}: installed snapshot differs from its pin")


def preview_migration(root, args, extra):
    """Require an explicit local between-major upgrade. Never remove a consumer's files."""
    lock = root / verify.LOCK
    if lock.resolve() != lock or (lock.exists() and lock.stat().st_nlink > 1):
        raise ValueError(f"Refusing redirected lock: {lock}")
    pin = tomllib.loads(lock.read_text(encoding="utf-8")) if lock.exists() else None
    target = extra[verify.VERSION].split(".")[0]
    if pin is not None:
        if (set(pin) != {"source", "version", "commit", "sha256"} or pin["source"] != verify.SOURCE
                or not all(isinstance(value, str) for value in pin.values())
                or not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", pin["version"])
                or not re.fullmatch(r"[a-f0-9]{40}", pin["commit"])
                or not re.fullmatch(r"[a-f0-9]{64}", pin["sha256"])):
            raise ValueError(f"{root}: invalid release pin in {verify.LOCK}")
        source = pin["version"].split(".")[0]
        if source != target and (source, target) != ("2", "3"):
            raise ValueError(f"{root}: unsupported upgrade from pinned v{source} to v{target}")
    if pin is None or source == target:
        if args.migrate_v2:
            raise ValueError("--migrate-v2 requires a pinned v2 project and a v3 template")
        if pin is not None:
            check_installed_pin(root, pin)
        return False
    if (root / verify.VERSION).read_text(encoding="utf-8").strip() != pin["version"]:
        raise ValueError(f"{root}: verify the installed v2 release before migration")
    if not (args.dry_run or args.migrate_v2):
        raise ValueError(f"{root}: preview with --dry-run before using --apply --migrate-v2")

    profile = tomllib.loads((root / "docs/agents/project.toml").read_text(encoding="utf-8"))
    slug = profile["slug"]
    if not isinstance(slug, str) or not generate.SLUG.fullmatch(slug):
        raise ValueError(f"{root}: invalid skill prefix")
    old = set(migration_paths(slug, {"ui-developer", "core-developer", "test-developer"},
                              generate.RETIRED_READ_ONLY_ROLES, generate.RETIRED_SKILLS))
    new = set(migration_paths(slug, {"developer"}, generate.READ_ONLY_ROLES,
                              {"implement", "review", "test"}))
    for guide in ("ui", "data", "testing"):
        new.update((f"docs/agents/{guide}.md", f"{verify.CONFIG}/files/docs/agents/{guide}.md.in"))
    reject_collisions(root, new)

    # Keep one reversible change. A staged removal must not conceal a replacement.
    status = git(root, "status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=all")
    for entry in status.split("\0"):
        if entry and (entry[:3] != "D  " or entry[3:] not in old):
            raise ValueError(f"{root}: local changes in {entry[3:]}. Start from a clean branch.")
    check_v2(root, pin, profile, old)
    remaining = sorted(name for name in old if (root / name).exists() or (root / name).is_symlink())
    if remaining:
        if not args.dry_run:
            raise ValueError(f"{root}: manually retire the v2 files listed by --dry-run")
        print(f"{root}: verify the installed pin, then review and stage retirement of:")
        print("\n".join(remaining))
        print("Run --dry-run again for the full diff list, then --apply --migrate-v2.")
    print("Update project-owned headings and prompts in docs/agents/project.md, AGENTS.md and setup guides. "
          "Map developers to developer, testers to tester, change-reviewer to reviewer, "
          "deliver-feature and tdd to implement, review-change to review.")
    return bool(remaining)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="List changes without writing")
    mode.add_argument("--apply", action="store_true", help="Update the listed projects")
    mode.add_argument("--check", action="store_true", help="Fail on differences without writing")
    parser.add_argument("--migrate-v2", action="store_true", help="Allow a manually prepared v2 to v3 update")
    parser.add_argument("projects", nargs="+", type=Path)
    args = parser.parse_args()
    if args.migrate_v2 and not args.apply:
        parser.error("--migrate-v2 requires --apply")
    try:
        extra = release_files()
        projects = {}
        # Validate all inputs and outputs first. Never run the target's scripts.
        for root in dict.fromkeys(path.resolve() for path in args.projects):
            if root == verify.ROOT:
                raise ValueError("The template cannot be its own target.")
            revision(root)
            if preview_migration(root, args, extra):
                continue
            pending = list(generate.differences(root, extra.items()))
            if not (root / verify.LOCK).exists():
                profile = root / "docs/agents/project.toml"
                if tomllib.loads(profile.read_text(encoding="utf-8")).get("git_protection") is not True:
                    raise ValueError(f"{profile}: set git_protection = true before initial adoption")
            if args.apply and pending:
                check_edits(root, pending)
            if not (root / verify.LOCK).exists():
                # AGENTS.md is intentionally shared. All other first-time outputs must
                # be new or already identical, including after an interrupted install.
                reject_collisions(root, (path.relative_to(root).as_posix() for path, _ in pending
                                         if path != root / "AGENTS.md"))
            projects[root] = pending
        generate.process_changes(projects, args.apply)
    except (OSError, ValueError, KeyError) as error:
        print(f"Agent synchronization failed: {error}", file=sys.stderr)
        return 1
    return int(args.check and any(projects.values()))


if __name__ == "__main__":
    sys.exit(main())
