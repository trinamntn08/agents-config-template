"""Open a review-only update PR from a trusted distribution plan and isolated checkout."""

import argparse
from contextlib import closing
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import sys
import tomllib
from urllib.parse import urlencode

sys.dont_write_bytecode = True
import generate
import verify


PREFIX = "automation/agents-config-v"
SNAPSHOT_PREFIX = "automation/agents-config-snapshot-"
SNAPSHOT_VERSION = "0.1.0"
VERSION = re.compile(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}")


def github(repo, token):
    # No redirects or response bodies in errors. Never run Git or target scripts with this token.
    headers = {"Authorization": f"Bearer {token}", "User-Agent": "agents-config-bot",
               "Accept": "application/vnd.github+json", "Content-Type": "application/json"}

    def request(endpoint, data=None, *, optional=False):
        method = "GET" if data is None else "POST"
        body = json.dumps(data).encode() if data is not None else None
        with closing(http.client.HTTPSConnection("api.github.com", timeout=30)) as connection:
            connection.request(method, f"/repos/{repo}/{endpoint}", body, headers)
            response = connection.getresponse()
            if optional and response.status == 404:
                return None
            if not 200 <= response.status < 300:
                raise ValueError(f"GitHub {method} {endpoint} failed with HTTP {response.status}")
            return json.loads(response.read())

    return request


def version_number(version):
    if not VERSION.fullmatch(version):
        raise ValueError("Expected a stable release version.")
    return tuple(map(int, version.split(".")))


def read_file(target, name):
    path = target / name
    if path.resolve() != path or not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError(f"Unsafe publication path: {name}")
    with path.open("rb") as stream:
        mode = "100755" if os.fstat(stream.fileno()).st_mode & 0o100 else "100644"
        data = stream.read()
    return dict(mode=mode, sha256=hashlib.sha256(data).hexdigest()), data


def entries(target, files, manifest):
    allowed = verify.SNAPSHOT | {verify.LOCK} | {name for name, _ in generate.render(target)}
    if files != sorted(set(files)) or not set(files) <= allowed:
        raise ValueError("Unexpected paths in distribution plan.")
    for name in files:
        metadata, data = read_file(target, name)
        if manifest[name] != metadata:
            raise ValueError(f"{name} differs from the prepared update. Prepare a fresh plan.")
        yield dict(path=name, mode=metadata["mode"], type="blob", content=data.decode("utf-8"))


def same_repository(head, repository):
    full_name = (head["repo"] or {}).get("full_name") or ""
    return full_name.casefold() == repository.casefold()


def description(request, repo, previous, version, files, snapshot_commit):
    overview = f"Update the shared agent configuration from v{previous} to v{version}. "
    if snapshot_commit:
        url = f"https://github.com/{verify.SOURCE}/commit/{snapshot_commit}"
        overview = f"Sync shared agent configuration v{version} to [`{snapshot_commit}`]({url}). "
    body = (overview +
            "Project-specific rules are preserved.\n\n"
            "### Managed files\n" + "".join(f"- `{name}`\n" for name in files) +
            "\n### Verification\n"
            "Run `python -B tools/agent_config/verify.py` "
            "and review the repository checks before merging.\n\n"
            "### Rollback\n"
            "To restore the previous snapshot, revert this PR after merging.\n")
    if snapshot_commit:
        return body
    older = []
    page = 1
    while True:
        pulls = request(f"pulls?state=open&base=main&per_page=100&page={page}")
        for pr in pulls:
            head = pr["head"]
            tag = head["ref"].removeprefix(PREFIX)
            if (same_repository(head, repo) and head["ref"].startswith(PREFIX)
                    and VERSION.fullmatch(tag) and version_number(tag) < version_number(version)):
                older.append(f"#{pr['number']}")
        if len(pulls) < 100:
            break
        page += 1
    if older:
        body += "\nSupersedes " + ", ".join(older) + ".\n"
    return body


def publish(target, repository, branch, base_sha, version, previous_version, files, manifest=None,
            snapshot_commit=None):
    if (not re.fullmatch(r"trinamntn08/[A-Za-z0-9][A-Za-z0-9_.-]*", repository)
            or repository.casefold() == verify.SOURCE.casefold() or branch != "main"
            or not re.fullmatch(r"[a-f0-9]{40}", base_sha)):
        raise ValueError("Invalid publication destination.")
    if not isinstance(manifest, dict) or sorted(manifest) != files:
        raise ValueError("Incomplete publication manifest. Prepare a fresh plan.")
    head = PREFIX + version
    title = f"chore(agents): update shared configuration to v{version}"
    required = {verify.LOCK, verify.VERSION}
    if snapshot_commit is not None:
        if (version != SNAPSHOT_VERSION or previous_version != version
                or not re.fullmatch(r"[a-f0-9]{40}", snapshot_commit)):
            raise ValueError("Invalid snapshot version or commit.")
        head = SNAPSHOT_PREFIX + snapshot_commit
        title = f"chore(agents): sync v{version} snapshot {snapshot_commit[:12]}"
        required = {verify.LOCK}
    elif files and version_number(version) <= version_number(previous_version):
        raise ValueError("Expected a forward update.")
    if not files and version == previous_version:
        return
    if not required <= manifest.keys():
        raise ValueError("Missing version or lock. Prepare a fresh plan.")
    tree = list(entries(target, files, manifest))
    if snapshot_commit:
        lock = tomllib.loads(next(entry["content"] for entry in tree if entry["path"] == verify.LOCK))
        if (lock.get("source"), lock.get("version"), lock.get("commit")) != (verify.SOURCE, version, snapshot_commit):
            raise ValueError("Snapshot commit does not match the prepared lock.")
    request = github(repository, os.environ["GH_TOKEN"])
    message = f"{title}\n\nBranch: {head}"

    def check_base():
        if request("git/ref/heads/main")["object"]["sha"] != base_sha:
            raise ValueError("The main branch moved. Prepare a fresh plan.")

    check_base()
    owner = repository.split("/")[0]
    query = urlencode(dict(state="all", head=f"{owner}:{head}"))
    pulls = request("pulls?" + query)
    if pulls and (len(pulls) != 1 or pulls[0]["state"] != "open"
                  or pulls[0]["base"]["ref"] != "main" or pulls[0]["auto_merge"]):
        raise ValueError("An existing pull request is closed or incompatible. Review it manually.")

    parent_tree = request(f"git/commits/{base_sha}")["tree"]["sha"]
    expected = request("git/trees", dict(base_tree=parent_tree, tree=tree))["sha"]
    ref = request(f"git/ref/heads/{head}", optional=True)
    if ref:
        # A previous attempt can stop after creating the ref. Reuse only the exact proposed change.
        sha = ref["object"]["sha"]
        current = request(f"git/commits/{sha}")
        if (current["tree"]["sha"] != expected or current["message"].rstrip() != message
                or [p["sha"] for p in current["parents"]] != [base_sha]):
            raise ValueError("Existing update branch differs. Review it manually.")
    else:
        if pulls:
            raise ValueError("Existing pull request has lost its branch.")
        sha = request("git/commits", dict(message=message, tree=expected, parents=[base_sha]))["sha"]
        check_base()
        request("git/refs", dict(ref=f"refs/heads/{head}", sha=sha))

    if pulls:
        # The list response predates branch verification. Re-read the live PR and main.
        pr = request(f"pulls/{pulls[0]['number']}")
        check_base()
    else:
        body = description(request, repository, previous_version, version, files, snapshot_commit)
        check_base()
        if request(f"git/ref/heads/{head}")["object"]["sha"] != sha:
            raise ValueError("Update branch moved before PR creation. Review it manually.")
        pr = request("pulls", dict(head=head, base="main", title=title, body=body))
    if (pr["state"] != "open" or pr["auto_merge"] is not None
            or pr["base"]["ref"] != branch or pr["base"]["sha"] != base_sha
            or pr["head"]["ref"] != head or pr["head"]["sha"] != sha
            or not same_repository(pr["head"], repository)):
        raise ValueError("Pull request differs from the prepared update. Review it manually.")
    print(pr["html_url"])


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    try:
        publish(args.target.resolve(), **json.loads(args.plan.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, KeyError, http.client.HTTPException) as error:
        print(f"Publication failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
