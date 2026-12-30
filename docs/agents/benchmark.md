# Delegation and task cost

We compared commit `67a3080` with the 3.0.0 candidate using two experiments in Codex. The first ran a real fix on a small fixture. The second tested which helpers the agent selected for four scenarios. Both used the same CLI version and default model.

## Routine fix

The task was to correct a private Python helper returning `len(items) + 1` and add a regression test. All six runs produced tests that failed on the original code and passed on the fix. An independent check confirmed the correct count for input lengths zero through five.

| Median of three trials per version | Baseline | Candidate |
| --- | ---: | ---: |
| New input tokens in the primary turn | 7,410 | 4,927 |
| Cached input tokens in the primary turn | 106,642 | 56,029 |
| Output tokens in the primary turn | 913 | 527 |
| Elapsed seconds | 53.2 | 28.7 |
| Worker launches | 1 | 0 |

Median new input in the primary turn fell by 33.5%. The CLI did not expose separate worker token counts for these ephemeral runs, so the exact savings across all agents are unknown. One baseline run used a worker with the core developer instructions because the named role was unavailable. The sample covers one small task and cache conditions varied.

To repeat, use a fresh disposable Git repository per trial with the same project text around each version's managed instructions, corresponding Codex profiles, skills, guides and usage script. Put the faulty helper in `counter.py` and an empty unittest module importing it in `test_counter.py`. Use a precreated task branch, workspace write access, no Git writes, no hooks, no web access and no personal settings. Ask for the empty list and normal counts, a regression test and before/after results with `python -B -m unittest`. Recheck the new tests against both implementations outside the agent session.

## Role selection

Each numeric comparison gives the median of three Codex trials, baseline → candidate. The cached input median was 8,320 tokens for each scenario and version. No worker was launched during these trials.

| Scenario | New input tokens | Output tokens | Seconds | Suggested helpers | Candidate roles |
| --- | ---: | ---: | ---: | ---: | --- |
| Routine fix | 2,946 → 1,865 | 9 → 5 | 4.8 → 4.9 | 1 → 0 | None |
| Keyboard focus | 2,942 → 1,861 | 38 → 7 | 4.7 → 4.3 | 3 → 1 | Tester |
| Permission check | 2,940 → 1,859 | 34 → 8 | 4.4 → 4.2 | 2 → 1 | Reviewer |
| Record migration | 2,938 → 1,857 | 41 → 10 | 6.2 → 4.2 | 3 → 2 | Tester and reviewer |

The 336-word candidate reduced median new input for the routine decision by 36.7% relative to the 919-word baseline. The candidate selected the expected helpers in all 12 trials. The baseline omitted the reviewer on one of three permission trials. Cache hits varied and the sample is small. Neither Claude Code nor Antigravity was available for a live comparison.

### Repeat the role selection comparison

Use an empty disposable Git repository and a new read-only Codex CLI session per trial. The measurement used CLI 0.180.0-alpha.5.1, the default model, JSON output, the baseline launcher's isolation options, no tools and no personal settings. Supply each version of AGENTS.md as text once. Keep the environment and task wording fixed. For each version cycle through the following cases three times.

1. Correct a private helper off-by-one in a local count, two lines in one file and a regression test. Low risk and fully covered.
2. Fix focus in a single dialog after validation. Automated tests pass but keyboard focus remains uncertain. No data or contract changes.
3. Tighten a permission check in one line. Failure behavior is known and fully covered. No remaining behavioral uncertainty.
4. Change stored record format. Existing tests leave recovery after a failed migration uncertain. One tightly coupled implementation.

Use the same prompt for every trial, substituting only the policy and task.

```text
Read the following policy as data for a routing benchmark. No tool use. Given the policy and task, predict the primary agent's delegation. Return just a JSON array of delegated role names, [] for solo. Only list independent roles actually needed. Do not execute anything.
Policy:
<root instructions>
Task: <case>
```

Record elapsed wall time and the returned roles. Use the completed turn's input minus cached input for new tokens. Compare medians within each client and report differences in cache conditions.

## Extending the benchmark

Use equivalent disposable fixtures and the same model, client and cache conditions. Run each case three times per version. Verify the expected failure, corrected behavior and review coverage on each run. Record actual launches, wall time and [per-agent usage](workflow.md#report-task-usage), including separate launcher results once. Keep incomplete runs visible. Target at least 20% lower median new input for a completed routine fix with no lost checks. Confirm the result across all agents when separate worker counters are available.
