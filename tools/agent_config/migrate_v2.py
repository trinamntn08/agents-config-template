"""Check a pinned 2.x project before its one-time upgrade to three roles.

This module is private to the template, like sync.py, which passes itself in for the Git helpers. Delete this
module, its call in sync.py and the v2 tests once every registered project has migrated.
"""

import tomllib

import generate
import verify


DEVELOPERS = {"ui-developer", "core-developer", "test-developer"}


def role_files(name, description, body, slug):
    """Reproduce the client profiles that release 2.0.0 generated."""
    writer = name in DEVELOPERS
    antigravity = dict(subagent=True, mainAgent=False)
    if writer:
        claude = dict(tools="Read, Edit, Write, Bash, Glob, Grep")
        antigravity["tools"] = ["read_file", "edit_file", "write_file", "run_command"]
        if name != "test-developer":
            claude["tools"] += ", WebFetch, WebSearch"
            antigravity["tools"].extend(["manage_task", "search_web"])
    else:
        claude = dict(tools="Read, Glob, Grep, Bash", hooks=generate.COMMAND_GUARD)
        antigravity.update(excludeDefaultComponents=True, tools=[
            "read_file", "grep_search", "find_by_name", "list_dir", "send_message"])
    yield from generate.profile_files(name, description, body, slug, writer, claude, antigravity)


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


def check_v2(sync, root, pin, profile, retired):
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
    sync.check_index_flags(root, sorted(names))
    files = sync.committed_files(root, "HEAD", sorted(names))
    if verify.release({name: files[name] for name in inventory}, pin.get("commit")) != pin:
        raise ValueError(f"{root}: v2 snapshot differs from its pin")

    def expand(text):
        return generate.TOKEN.sub(lambda match: profile[match[1]], text)

    for name, source in templates.items():
        if files[name] != expand(files[source]):
            raise ValueError(f"{root}: modified v2 output {name}")
    roles = tomllib.loads(files[f"{verify.CONFIG}/roles.toml"])
    generate.check_sources("v2 roles", set(roles), DEVELOPERS | generate.RETIRED_READ_ONLY_ROLES)
    for role, definition in roles.items():
        description = expand(definition["description"])
        body = expand(definition["instructions"]).strip()
        for name, expected in role_files(role, description, body, profile["slug"]):
            if files[name] != expected:
                raise ValueError(f"{root}: modified v2 profile {name}")
    expected = generate.update_guide(root / "AGENTS.md", expand(files[f"{verify.CONFIG}/roles.md"]))
    if files["AGENTS.md"] != expected.replace("\r\n", "\n"):
        raise ValueError(f"{root}: modified v2 shared section of AGENTS.md")
    return names - {"docs/agents/project.toml"}


def preview(sync, root, args, pin):
    """Verify the installed 2.x release and name what the project must retire. Return its paths once ready."""
    if (root / verify.VERSION).read_text(encoding="utf-8").strip() != pin["version"]:
        raise ValueError(f"{root}: verify the installed v2 release before migration")
    if not (args.dry_run or args.migrate_v2):
        raise ValueError(f"{root}: preview with --dry-run before using --apply --migrate-v2")

    profile = tomllib.loads((root / "docs/agents/project.toml").read_text(encoding="utf-8"))
    slug = profile["slug"]
    if not isinstance(slug, str) or not generate.SLUG.fullmatch(slug):
        raise ValueError(f"{root}: invalid skill prefix")
    old = set(migration_paths(slug, DEVELOPERS, generate.RETIRED_READ_ONLY_ROLES, generate.RETIRED_SKILLS))
    # Keep one reversible change. A staged removal must not conceal a replacement.
    status = sync.git(root, "status", "--porcelain=v1", "-z", "--no-renames", "--untracked-files=all")
    for entry in status.split("\0"):
        if entry and (entry[:3] != "D  " or entry[3:] not in old):
            raise ValueError(f"{root}: local changes in {entry[3:]}. Start from a clean branch.")
    before = check_v2(sync, root, pin, profile, old)
    # Derive additions from the target release so future snapshots get the same protection.
    managed = verify.SNAPSHOT | set(verify.outputs(root, allow_retired=True))
    sync.reject_collisions(root, managed - before)
    remaining = sync.present(root, old)
    if remaining:
        if not args.dry_run:
            raise ValueError(f"{root}: manually retire the v2 files listed by --dry-run")
        print(f"{root}: verify the installed pin, then review and stage retirement of:")
        print("\n".join(remaining))
        print("Run --dry-run again for the full diff list, then --apply --migrate-v2.")
    print("Update project-owned headings and prompts in docs/agents/project.md, AGENTS.md and setup guides. "
          "Map developers to developer, testers to tester, change-reviewer to reviewer, "
          "deliver-feature and tdd to implement, review-change to review.")
    return None if remaining else before
