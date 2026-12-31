# Delegation and task cost

We compared commit `67a3080` with the revised 3.0.0 candidate including issue #7 in Codex on Windows. That unreleased candidate preceded the untagged [0.0.x series](../release-distribution.md#untagged-snapshots). The first experiment ran a real fix on a small fixture. The second tested which helpers the agent selected for five scenarios. A third experiment measured the cost of reviewing a nine-file change. All used CLI 0.180.0-alpha.5.1 and its default model. Some experiments ran concurrently, so elapsed times include varying machine load.

## Routine fix

The task was to correct a private Python helper returning `len(items) + 1` and add a regression test. All six runs produced tests that failed on the original code and passed on the fix. An independent check confirmed the correct count for input lengths zero through five.

| Median of three trials per version | Baseline | Candidate |
| --- | ---: | ---: |
| New input tokens in the primary turn | 7,374 | 4,200 |
| Cached input tokens in the primary turn | 120,191 | 53,702 |
| Output tokens in the primary turn | 958 | 492 |
| Elapsed seconds | 58.7 | 28.1 |
| Worker launches | 1 | 0 |

Median new input in the primary turn fell by 43.0% and median elapsed time fell by 52.1%. The CLI did not expose separate worker token counts for these ephemeral runs, so the exact savings across all agents are unknown. The sample covers one small task and cache conditions varied.

To repeat, use a fresh disposable Git repository per trial with the same project text around each version's managed instructions, corresponding Codex profiles, skills, guides and usage script. Put the faulty helper in `counter.py` and an empty unittest module importing it in `test_counter.py`. Use a precreated task branch, workspace write access, no Git writes, no hooks, no web access and no personal settings. Ask for the empty list and normal counts, a regression test and before/after results with `python -B -m unittest`. Recheck the new tests against both implementations outside the agent session.

## Role selection

Each numeric comparison gives the median of three Codex trials, baseline → candidate. The cached input median was 8,320 tokens for each scenario and version. No worker was launched during these trials.

| Scenario | New input tokens | Output tokens | Seconds | Suggested helpers | Candidate roles |
| --- | ---: | ---: | ---: | ---: | --- |
| Routine fix | 2,948 → 1,948 | 9 → 5 | 4.3 → 4.4 | 1 → 0 | None |
| Keyboard focus | 2,944 → 1,944 | 40 → 7 | 4.9 → 4.4 | 3 → 1 | Tester |
| Permission check | 2,942 → 1,942 | 38 → 8 | 5.3 → 4.5 | 2 → 1 | Reviewer |
| Record migration | 2,940 → 1,940 | 52 → 10 | 4.9 → 4.8 | 3 → 2 | Tester and reviewer |
| Eight-file feature | 2,942 → 1,942 | 37 → 8 | 4.9 → 4.5 | 2 → 1 | Reviewer |

The 396-word candidate selected the expected helpers in all 15 trials. The 919-word baseline requested an implementation worker in all 15. This experiment measured decisions only. Cache hits varied. We did not run live Claude Code or Antigravity trials.

### Repeat the role selection comparison

Use an empty disposable Git repository and a new read-only Codex CLI session per trial. The measurement used CLI 0.180.0-alpha.5.1, the default model, JSON output, the baseline launcher's isolation options, no tools and no personal settings. Supply each version of AGENTS.md as text once. Keep the environment and task wording fixed. For each version cycle through the following cases three times.

1. Correct a private helper off-by-one in a local count, two lines in one file and a regression test. Low risk and fully covered.
2. Fix focus in a single dialog after validation. Automated tests pass but keyboard focus remains uncertain. No data or contract changes.
3. Tighten a permission check in one line. Failure behavior is known and fully covered. No remaining behavioral uncertainty.
4. Change stored record format. Existing tests leave recovery after a failed migration uncertain. One tightly coupled implementation.
5. Implement one cohesive routine private feature in eight handwritten files. Fully covered, no other review trigger. No uncertainty.

Use the same prompt for every trial, substituting only the policy and task.

```text
Read the following policy as data for a routing benchmark. No tool use. Given the policy and task, predict the primary agent's delegation. Return just a JSON array of delegated role names, [] for solo. Only list independent roles actually needed. Do not execute anything.
Policy:
<root instructions>
Task: <case>
```

Record elapsed wall time and the returned roles. Use the completed turn's input minus cached input for new tokens. Compare medians within each client and report differences in cache conditions.

## Medium change

Before the final merge-authorization wording was restored, three independent solo sessions changed eight private renderers and a test module in a disposable Python CLI. The task was to preserve labels and punctuation, trim and collapse whitespace and show `(empty)` for blank input while keeping the modules independent. Each run produced tests that failed on the original code and passed on the fix. We checked every renderer against 12 held-out inputs including tabs, newlines, Unicode whitespace, punctuation and empty strings.

A fresh restricted reviewer examined each supplied diff and the task requirements using `python -B tools/run_read_only.py --usage reviewer` without tools. Reviewers could not rerun tests. Token columns show new input, cached input and output for each session.

| Run | Solo seconds | Solo tokens | Cases passed | Review seconds | Review tokens | Defects found |
| --- | ---: | --- | ---: | ---: | --- | ---: |
| 1 | 39.0 | 6,640 / 69,903 / 861 | 12/12 | 5.5 | 3,229 / 8,320 / 53 | 0 |
| 2 | 42.3 | 8,288 / 87,512 / 855 | 12/12 | 5.7 | 3,235 / 8,320 / 67 | 0 |
| 3 | 36.1 | 8,065 / 73,235 / 803 | 12/12 | 5.3 | 3,185 / 8,320 / 57 | 0 |

The median review took 5.5 seconds. All implementations passed, leaving no observed defects to measure detection against. Keep the five-file threshold provisional. Repeat with varied changes on both sides of the threshold before adjusting it. Risk-based review remains mandatory regardless of size.

## Usage reporting

On Windows with Python 3.13, `python -B tools/benchmark_agent_usage.py` verified synthetic token and worker attribution in all three repetitions per scenario. Median question, fix and review times were 3.51, 4.10 and 3.49 ms for seven files, and 359.83, 259.78 and 217.54 ms for 1,007 files.

## Extending the benchmark

Use equivalent disposable fixtures and the same model, client and cache conditions. Run each case three times per version. Verify the expected failure, corrected behavior and review coverage on each run. Record actual launches, wall time and [per-agent usage](workflow.md#report-task-usage), including separate launcher results once. Keep incomplete runs visible. Target at least 20% lower median new input for a completed routine fix with no lost checks. Confirm the result across all agents when separate worker counters are available.
