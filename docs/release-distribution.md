# Release distribution

A stable GitHub Release in the source repository proposes updates to the public projects in [targets.toml](../tools/agent_config/targets.toml). The [workflow](../.github/workflows/distribute-release.yml) runs in `trinamntn08/agents-config-template` with either public or private visibility. It uses one job per project. A failure in one job leaves the other free to finish. A tag push alone, a draft or a prerelease does not publish an update.

## One-time setup

1. As `trinamntn08`, [register a private GitHub App](https://github.com/settings/apps/new?name=trinamntn08-agents-config-bot&url=https%3A%2F%2Fgithub.com%2Ftrinamntn08%2Fagents-config-template&public=false&webhook_active=false&contents=write&pull_requests=write). Use **Only on this account**, disable webhooks and allow read and write for **Contents** and **Pull requests**. Leave Metadata at read-only and all other permissions unset.
2. In **Install App**, choose **Only select repositories**. Select **SmartFlow-Sandbox** and **SmartSmash**.
3. In the template's **Settings → Secrets and variables → Actions**, add the numeric App ID as the [repository variable](https://github.com/trinamntn08/agents-config-template/settings/variables/actions) `AGENT_BOT_APP_ID`. Generate a private key in the App settings and store the complete PEM, including its header, footer and line breaks, as the [repository secret](https://github.com/trinamntn08/agents-config-template/settings/secrets/actions) `AGENT_BOT_PRIVATE_KEY`. Keep keys out of Git, logs and chat. Remove the downloaded copy once stored securely.
4. To rotate the key, create a replacement, update the secret, verify an authenticated publication or retry, then revoke the old key. A preview never uses the App.

Limit write access to the template to trusted release maintainers. The workflow pins its actions and grants its own token read-only access. The App issues a short-lived token scoped to one target after the checks. The template runs its own tools on project data. Project tests run in public PR checks without template access.

## Preview and publish

1. Review the [changes](../CHANGELOG.md), [snapshot list](../tools/agent_config/verify.py), [generated files](../tools/agent_config/generate.py) and [target list](../tools/agent_config/targets.toml). Run the [configuration checks](../README.md#check-the-configuration). Push the reviewed release branch and merge it into `main`. Push an annotated tag on the merged commit that matches [VERSION](../tools/agent_config/VERSION).
2. From **Actions → Distribute agent release → Run workflow**, select `main`, enter the tag, leave **Preview only** checked and use `both` or one repository name such as `SmartSmash`. Inspect the file list for each project in the run summary. For the full diff, [apply locally](../tools/agent_config/README.md#compare-and-update-projects) in disposable copies. Check that the release is suitable for public distribution.
3. Publish a stable GitHub Release for that tag. Each project must already have a valid lock. [Preparation](../tools/agent_config/distribute.py) compares the project with its previously tagged snapshot, updates managed files in a disposable checkout and verifies the result. A project already at this version needs no PR.
4. [Publication](../tools/agent_config/publish.py) creates a branch such as `automation/agents-config-v1.1.0` and opens a PR against `main`. The description uses the version numbers, managed paths, checks, rollback instructions and references to older open update PRs. Keep private release notes out of public releases and PRs. Review local policies, the diff and project CI before merging. The workflow never requests auto-merge.
5. After merging, use [Compare project snapshots](../.github/workflows/compare-projects.yml) with the release tag. Until a PR merges, its project still reports the old version on `main`.

## Retry or recover

- **Missing App configuration**. A publishing run fails when an update is needed and the App ID or private key is missing. Previews and already current projects can complete without the App. If credentials are rejected, check the secret and installation. After setup, run the workflow on `main` for the published tag with **Preview only** unchecked.
- **Partial failure**. Retry the affected project. The job reuses an identical branch and PR, including an unchanged branch left behind if opening a PR failed. If the branch has changed, its base has advanced or the PR was closed, inspect the existing work manually. The job never overwrites a branch or reopens a closed PR.
- **Drift or downgrade**. Check the project's lock and run `python -B tools/agent_config/verify.py` there. Reconcile local changes through a separate review. Keep project-specific rules outside the managed block. Never move a published tag.
- **Rollback**. Close an unmerged PR or revert the merged PR as a unit. Publish a higher patch version with the correction. Review and close superseded PRs separately.
- **Change targets**. Adopt and pin a project [manually](../tools/agent_config/README.md#adopt-in-an-existing-repository) before enabling it. Update the App installation and the registry together. Each release reads its own tagged registry. To stop access for older releases too, remove the repository from the installation.
