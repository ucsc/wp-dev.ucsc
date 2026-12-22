# UCSC WordPress Block Development

This repository contains the local WordPress environment and the
`ucsc-gutenberg-blocks` plugin.

## Primary Target

- Plugin code: `public/wp-content/plugins/ucsc-gutenberg-blocks/`
- Shared development skills:
  `.claude/plugins/ucsc-wp-block-dev/skills/`
- Codex discovers those skills through `.agents/skills/`.

## Skill Routing

Use the matching skill whenever a request falls within its scope. Read the
skill's complete `SKILL.md` before acting.

| Skill | Use for |
| --- | --- |
| `wp-audit` | This skill should be used when the user asks to Audit an entire WordPress repository or find one verified bug; use wp-review for a diff or pull request. |
| `wp-develop` | Add or modify block code (PHP, template, JS editor, REST, build).<br>- `wp-develop feature` - Defining and implementing new behavior<br>- `wp-develop fix` - Reproducing and repairing defects |
| `wp-feedback` | Report a bug or suggestion about the plugin's own skills. Collects a note plus session context and delivers it to a configured endpoint/email or saves locally; not for the WordPress feedback block. |
| `wp-hub` | List all available skills and commands. Use when unsure which skill applies. |
| `wp-log-analysis` | This skill should be used when the user asks to Summarize a WordPress build, test, Docker, PHP or runtime log and identify the next diagnostic step. |
| `wp-maintainer` | Maintain the plugin itself. Invoke as `/ucsc-wp-block-dev:wp-maintainer` for validation, skill upkeep, ADRs, docs, and release readiness; sub-workflow `maintainer/retrospective` captures session lessons. |
| `wp-release` | This skill should be used when the user asks to Report, audit, or integration-test the changes between WordPress release refs. |
| `wp-review` | Review a diff, branch, file, PR, or Jira-scoped change for bugs, regressions, security, a11y, and missing tests. |
| `wp-run` | Launch and drive the plugin in wp-dev.ucsc to see a change working. |
| `wp-security` | This skill should be used when the user asks to Triage WordPress dependency scanner findings and known CVEs with evidence of exposure and applicability. |
| `wp-spec` | This skill should be used when the user asks to Create, compare, or reconcile a WordPress block specification and its implementation or tests. |
| `wp-standup` | This skill should be used when the user asks to Prepare an evidence-based WordPress and portfolio stand-up or status from journals, sessions, tickets, pull requests and available service systems. |
| `wp-user-docs` | This skill should be used when the user asks to Check or prepare WordPress editor and administrator documentation for a requested change. |
| `wp-validate` | Create or run automated PHP, Jest, or e2e tests.<br>- `wp-validate php` - Create or run PHP tests<br>- `wp-validate jest` - Create or run Jest tests<br>- `wp-validate e2e` - Create or run end-to-end tests<br>- `wp-validate all` - Run all test suites sequentially in one battery, single-agent |
| `wp-verify` | Build and run the app to confirm a specific change in the editor or frontend without substituting tests. |

For block-specific work, resolve the target through
`develop/references/targets.md` and read only the selected target reference.

## Working Rules

- Treat `.claude/plugins/ucsc-wp-block-dev/skills/` as the canonical skill
  source. Do not duplicate skill content in `AGENTS.md` or `.agents/`.
- Keep proposed and experimental skills under
  `.claude/plugins/ucsc-wp-block-dev/contrib/`; only maintainer promotion moves
  a candidate into the live `skills/` inventory.
- Follow WordPress, Gutenberg, PHP, and `@wordpress/scripts` conventions; this
  is not a Laravel application.
- Keep changes scoped to the requested block or workflow.
- Shell safety (macOS zsh, ADR-092): the developer shell is zsh and system bash
  is 3.2. Run scripts via `bash <script>` rather than relying on the interactive
  shell, never put inline `#` comments in commands handed to the user, and avoid
  bash-4-only constructs (`${var,,}`, `declare -A`, `&>>`, `|&`).
- Preserve unrelated user changes in a dirty worktree.
- Prefer focused validation first, then broaden testing when shared behavior or
  multiple blocks are affected.
- Use conventional commit wording when suggesting or creating commits.
- Never run `git push`, `git push --force`, `git push --force-with-lease`, or
  equivalent remote-write operations. Provide the exact command or PR URL for
  the user to run instead.
