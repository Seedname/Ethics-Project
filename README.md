# AI PR Guard

Reviews every pull request with Google's Gemini and flags **security vulnerabilities** and **AI-generated code anti-patterns** before they get merged. Findings appear as a single comment on the PR that updates on every push, and the check can optionally block merging until issues are fixed or a maintainer overrides it.

> 🤖 **This action uses generative AI.** The comments it posts are AI-generated and can be wrong or incomplete. See [Limitations](#limitations-and-appropriate-use).

## What it catches

- **Security issues:** injection (SQL, command, template), unsafe `eval`/deserialization, hardcoded secrets, weak crypto and insecure randomness, disabled TLS verification, path traversal, SSRF, missing auth checks.
- **AI-code anti-patterns:** hallucinated imports or APIs, swallowed errors, stubbed "TODO" code presented as finished, tests that assert nothing, dead or duplicated code, invented config keys.
- **Clear logic bugs:** off-by-one errors, unhandled `None`, resource leaks.

Each finding has a severity (`low`, `medium`, `high`, `critical`), a file and line, an explanation, and a suggested fix.

## Quick start

**1. Add your Gemini API key as a secret.**
Create a key in [Google AI Studio](https://aistudio.google.com/), then in your repo go to **Settings → Secrets and variables → Actions → New repository secret** and name it `GEMINI_API_KEY`.

**2. Add a workflow** at `.github/workflows/ai-pr-guard.yml`:

```yaml
name: AI PR Guard
on:
  pull_request:
    types: [opened, synchronize, reopened, labeled, unlabeled]

permissions:
  contents: read
  pull-requests: write

concurrency:
  group: ai-pr-guard-${{ github.event.pull_request.number }}
  cancel-in-progress: true

jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: Seedname/Ethics-Project@v1
        with:
          gemini-api-key: ${{ secrets.GEMINI_API_KEY }}
```

**3. Open a pull request.** The action runs, and comments if it finds anything. It re-runs automatically on every new commit and edits the same comment instead of adding new ones.

> Docker actions run on **Linux runners only** (`ubuntu-latest` or a self-hosted Linux runner). The first step of each run builds the action image, which takes roughly a minute.

## Inputs

| Input | Default | Description |
|---|---|---|
| `gemini-api-key` | *(required)* | Your Gemini API key. Always pass it from a secret. |
| `github-token` | `${{ github.token }}` | Token used to read the PR and post the comment. |
| `model` | `gemini-2.5-flash` | Gemini model to use. |
| `fail-on` | `high` | Fail the check at or above this severity: `low`, `medium`, `high`, `critical`, or `none` (comment only, never fail). |
| `override-label` | `ai-guard-override` | PR label that lets a blocked PR pass. |
| `ignore-paths` | lockfiles, `dist/*`, `*.min.js`, `*.map` | Comma-separated globs to skip. `*` also matches `/`, so `dist/*` covers everything under `dist/`. |
| `max-diff-chars` | `60000` | Maximum diff size sent to the model. Larger diffs are truncated, and the comment says so. |

## Blocking merges

The action fails its job when a finding meets your `fail-on` threshold. To make that stop the merge:

1. Go to **Settings → Branches** (or **Rules → Rulesets**) and add a rule for your default branch.
2. Enable **Require status checks to pass** and select the **review** job. It appears in the list after the workflow has run once.

**Overriding:** a maintainer adds the `ai-guard-override` label to the PR and the check passes on the next run (that's why the workflow listens for `labeled`/`unlabeled`). Anyone with triage access can add labels, so use repo permissions or rulesets if you need to restrict who can override. Admin bypass in the ruleset also works.


## Data and privacy

Please read this before enabling the action on a private or sensitive repository.

- **Your code is sent to Google.** The text of each pull request's changed lines (the diff, with file names) is sent to the Google Gemini API using **your** API key. Nothing else from your repo is sent.
- **Nothing is sent to the author of this action.** There is no telemetry, no analytics, and no server operated by the author. The action runs entirely inside your GitHub runner and talks only to the GitHub API and Google's Gemini API.
- **Google's terms govern that processing.** How Google stores or uses data sent to the Gemini API depends on your account and plan, and unpaid tiers may allow Google to use submitted content to improve its products. Check [Google's current Gemini API terms](https://ai.google.dev/gemini-api/terms) and choose a plan that matches your data policy.
- **Your key, your bill.** Usage is billed to your Gemini API key under Google's pricing and quotas.
- **Secrets in diffs.** If a commit contains a credential, it will be included in the diff sent to Google. Use secret scanning and push protection as well, and rotate anything that leaks.
- **Personal data.** If your diffs contain personal data, you are responsible for having a lawful basis to send it to a third-party processor and for any notices your own users need.

If you can't send source code to a third party, don't use this action. Use `ignore-paths` to exclude sensitive directories.

## Limitations and appropriate use

- **AI can be wrong.** Expect false positives (flagging safe code) and false negatives (missing real vulnerabilities). Results can vary between runs of the same diff.
- **It is not a security audit.** Use it as an extra reviewer alongside human review, tests, static analysis (for example CodeQL or Semgrep), dependency scanning, and secret scanning. A clean result does not mean the code is secure.
- **Limited context.** The model sees only the changed lines, not your whole codebase, so it can miss issues that depend on code outside the diff. Very large diffs are truncated, and binary files and very large patches that GitHub doesn't provide are skipped.
- **Untrusted input.** Diff content is treated as data and the prompt tells the model to ignore instructions inside it, but prompt injection can't be ruled out entirely. Review before acting on suggestions.
- **Fail-open.** If the Gemini API errors or times out, the action posts a warning annotation and does not block the PR.
- **Fork PRs.** GitHub doesn't pass secrets to workflows triggered by forks, so the review is skipped with a warning. Avoid switching to `pull_request_target` to get around this unless you fully understand the security implications.

**Best practices:** verify every finding before changing code, don't paste suggested fixes blindly, keep `fail-on` at a level your team trusts, and keep a human approval requirement on protected branches.

## Permissions

The workflow above grants only `contents: read` (to read the PR) and `pull-requests: write` (to post the comment). Don't grant more.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Warning: *No Gemini API key available* | The secret is missing or misnamed, or the PR is from a fork. |
| Warning: *AI review failed, skipping* | Gemini returned an error (invalid key, quota, wrong model name, outage). The message includes Google's error text. |
| Run is slow to start | The Docker image is built on each run. |

## Reporting problems and feedback

Bad, harmful, or incorrect output, bugs, or feature requests: please [open an issue](https://github.com/Seedname/Ethics-Project/issues). Include the PR comment text (with any sensitive code removed) and what you expected. Every comment the action posts also links to this page. You can also report the listing to GitHub from its Marketplace page.

For security vulnerabilities in the action itself, email **julian.dominguez@ufl.edu** instead of opening a public issue.

## License and terms

Use of this action is governed by the [License](LICENSE). It also depends on third-party services: [GitHub's Terms of Service](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service) and [Google's Gemini API terms](https://ai.google.dev/gemini-api/terms).
