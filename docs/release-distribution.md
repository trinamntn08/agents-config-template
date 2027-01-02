# Release distribution

## Untagged snapshots

The `v0.0.x` series is for untagged development snapshots. When the series began, [v1.4.0](https://github.com/trinamntn08/agents-config-template/releases/tag/v1.4.0) was the latest published stable release. See [GitHub Releases](https://github.com/trinamntn08/agents-config-template/releases) for the current stable release.

Use [local sync](../tools/agent_config/README.md#compare-and-update-projects) from a reviewed commit on `main`. Preview the changes, run the target project's checks and offline verification, and open a separate PR for each adopting project. Its lock records the version and exact source commit.

- For existing 1.x installations, first follow the [2.0.0 migration instructions](https://github.com/trinamntn08/agents-config-template/blob/67a3080d921906adf85046abc18806131eeb0768/tools/agent_config/README.md#rename-the-developer-roles) from a clean checkout of that template commit. Verify the intermediate installation.
- For a 2.x pin, use a clean checkout of commit `a09b3c198ec15e0fbf5191a6653d30c81ad16395` and follow its [three-role upgrade](https://github.com/trinamntn08/agents-config-template/blob/a09b3c198ec15e0fbf5191a6653d30c81ad16395/tools/agent_config/README.md#upgrade-from-2x). This produces a 0.0.3 pin. For a four-field 3.0.0 preview lock, follow the [recovery procedure](../tools/agent_config/README.md#recover-a-preview-installation).
- For an existing `0.0.x` pin, check out `v0.1.0` and run the [local sync procedure](../tools/agent_config/README.md#compare-and-update-projects). Merge the verified project update before using automated distribution, which requires an existing tagged pin.

## Compare installed snapshots

Run [Compare project snapshots](../.github/workflows/compare-projects.yml) from `main`. Leave **tag** blank to compare with the current `main` commit, or enter a release tag that contains `tools/agent_config/targets.toml`. Select an enabled project, `all` or the legacy alias `both`. For an older tag without a registry, use that tag's documented local verification procedure.

The workflow runs sync with `--check` at the selected revision. A project with a different pin or changed managed files fails comparison. For a proposed update, run [local sync with `--dry-run`](../tools/agent_config/README.md#compare-and-update-projects).

## Stable releases

A published stable GitHub Release triggers the [distribution workflow](../.github/workflows/distribute-release.yml) in `trinamntn08/agents-config-template`. It proposes updates to the enabled repositories in [targets.toml](../tools/agent_config/targets.toml), with one job per project. A failure in one job leaves the others free to finish.

### One-time setup

1. As `trinamntn08`, [register a private GitHub App](https://github.com/settings/apps/new?name=trinamntn08-agents-config-bot&url=https%3A%2F%2Fgithub.com%2Ftrinamntn08%2Fagents-config-template&public=false&webhook_active=false&contents=write&pull_requests=write). Use **Only on this account**, disable webhooks and allow read and write for **Contents** and **Pull requests**. Leave Metadata at read-only and all other permissions unset.
2. In **Install App**, choose **Only select repositories**. Select **SmartFlow-Sandbox**, **SmartSmash** and **SmartScene**. For an existing installation, add SmartScene to the selected repositories and save.
3. In the template's **Settings → Secrets and variables → Actions**, add the numeric App ID as the [repository variable](https://github.com/trinamntn08/agents-config-template/settings/variables/actions) `AGENT_BOT_APP_ID`. Generate a private key in the App settings and store the complete PEM, including its header, footer and line breaks, as the [repository secret](https://github.com/trinamntn08/agents-config-template/settings/secrets/actions) `AGENT_BOT_PRIVATE_KEY`. Keep keys out of Git, logs and chat. Remove the downloaded copy once stored securely.
4. To rotate the key, create a replacement, update the secret, verify an authenticated publication or retry, then revoke the old key. A preview never requests write access.

Limit write access to the template to trusted release maintainers. The workflow pins its actions and grants its own token read-only access. For SmartScene, the workflows first request a short-lived token limited to reading that private repository, including for previews and snapshot comparisons. Public projects use the workflow token for checkout. Only a verified update outside preview mode requests a write token for one target. The template runs its own tools on project data. Each project runs its own PR checks without template access.

### Preview and publish

Automated distribution requires a compatible tagged pin. If a release retires managed paths, use [local sync](../tools/agent_config/README.md#compare-and-update-projects) to inspect and stage those removals before applying the update.

1. Review the [changes](../CHANGELOG.md), [snapshot list](../tools/agent_config/verify.py), [generated files](../tools/agent_config/generate.py) and [target list](../tools/agent_config/targets.toml). Run the [configuration checks](../README.md#check-the-configuration). Push the reviewed release branch and merge it into `main`. Push an annotated tag on the merged commit that matches [VERSION](../tools/agent_config/VERSION).
2. From **Actions → Distribute agent release → Run workflow**, select `main`, enter the tag, leave **Preview only** checked and use `all` or one repository name such as `SmartScene`. The legacy selector `both` means all enabled projects for the selected tag. Inspect the file lists for public projects and the changed file count for SmartScene in the run summary. For the full diff, [apply locally](../tools/agent_config/README.md#compare-and-update-projects) in disposable copies. Check that the release is suitable for public distribution.
3. Publish a stable GitHub Release for that tag. Each project must already have a valid lock. [Preparation](../tools/agent_config/distribute.py) compares the project with its previously tagged snapshot, updates managed files in a disposable checkout and verifies the result. A project already at this version needs no PR.
4. [Publication](../tools/agent_config/publish.py) creates a branch such as `automation/agents-config-v1.1.0` and opens a PR against `main`. The description uses the version numbers, managed paths, checks, rollback instructions and references to older open update PRs. Keep private release notes out of public releases and PRs. Review local policies, the diff and project CI before merging. The workflow never requests auto-merge.
5. After merging each project PR, [compare its installed snapshot](#compare-installed-snapshots) with the release tag.

### Retry or recover

- **Changed publication inputs**. Preparation records the digest and Git mode of each outgoing file. The publisher checks the bytes and modes before making GitHub writes. Discard incomplete or stale plans and rerun preparation at the same release. Keep the preparation and publication scripts from the same revision.

- **Missing App configuration**. SmartScene checkout requires the App even for a preview. Public projects require it only to publish an update. If credentials are rejected, check the secret and installation. After setup, run the workflow on `main` for the published tag with **Preview only** unchecked.
- **Partial failure**. Retry the affected project. The job reuses an identical branch and PR, including an unchanged branch left behind if opening a PR failed. If the branch has changed, its base has advanced or the PR was closed, inspect the existing work manually. The job never overwrites a branch or reopens a closed PR.
- **Drift or downgrade**. Check the project's lock and run `python -B tools/agent_config/verify.py` there. Reconcile local changes through a separate review. Keep project-specific rules outside the managed block. Never move a published tag.
- **Rollback**. Close an unmerged PR or revert the merged PR as a unit. Publish a higher patch version with the correction. Review and close superseded PRs separately.
- **Change targets**. Adopt and pin a project [manually](../tools/agent_config/README.md#adopt-in-an-existing-repository) before enabling it. Update the App installation and the registry together. Each release reads its own tagged registry. To stop access for older releases too, remove the repository from the installation.
