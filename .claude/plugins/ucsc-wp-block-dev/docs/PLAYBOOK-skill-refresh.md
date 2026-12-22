# WordPress development plugin skill refresh

Tracking plan for the `ucsc-wp-block-dev` refresh. Update the checkboxes as
work is completed and record evidence, decisions, and remaining gaps here.

## Current state — 2026-12-21

- Working branch: the local skill-refresh branch, created from
  freshly fetched `origin/main` at `c49d229`.
- Check Git status for the current state. Preserve unrelated local Finder and
  tool metadata when preparing changes.
- The latest maintainer battery passed: 175 tests passed, three skipped;
  reference and strict plugin validation passed. Installed-plugin cache tests
  were skipped because that cache did not match the checkout. The existing
  non-executable Jest example and missing plugin icon produced warnings.
- Upstream comparison source: `ucsc-laravel-vue-dev` at `50edaea`.
  An earlier WordPress audit branch is available for comparison.
- The global skills-directory link points to the separate, dirty standalone
  checkout (base `918f459`). A local-scope marketplace registration now reads
  this workspace's plugin source and takes precedence here; Claude's plugin
  details list all 15 prefixed skills. Laravel's user-scope registration also
  reads its source checkout. `wp-maintainer` provides `scripts/source-links.py`
  to check both registrations and conservatively repair missing ones.
  Codex's plugin directory uses a symlink to this checkout's skills; prompt input
  contains the renamed names but does not by itself prove live invocation.
- The standalone checkout already has WordPress-specific board, backlog,
  review and release work. Reconcile those workflows before adding equivalents
  so the refresh builds on existing work rather than duplicating it.

## 1. Complete and review the initial refresh

- [x] Prefix the existing top-level skill commands with `wp-`, including
  discovery directories, inventory, references, tests, and generated docs.
- [x] Add initial `wp-audit`, `wp-log-analysis`, `wp-release`, `wp-security`,
  `wp-spec`, `wp-standup`, and `wp-user-docs` workflows.
- [x] Adapt the upstream documentation-sync script for Git repositories and
  test linked-document drift without publishing.
- [ ] Review the renamed commands and references end to end, including actual
  Claude and Codex discovery after refreshing the installed plugin cache.
- [ ] Compare the new workflows with the Laravel/Vue implementation and the
  existing WordPress audit branch; identify missing useful behavior and port
  applicable code and scripts. The current workflows are mostly instructions,
  not yet equivalent to the upstream toolkits.
- [x] Adapt the newer standalone WordPress audit bug-hunt scanner and its
  detector tests, retaining its candidate-only and read-only boundaries.
- [x] Check the WordPress and Laravel source-backed marketplace registrations;
  add a conservative check/repair helper and tests. WordPress is locally scoped
  to this checkout. Reload the Claude session after editing plugin components.
- [x] Address the plugin-dev review: verify marketplace entries before repair,
  update renamed command handoffs, fix documentation helper paths, fail on a
  mismatched installed plugin, and provide a portable stand-up fallback.
- [ ] Add focused behavioral tests for adapted scripts and realistic workflow
  examples; rerun the maintainer battery and document any remaining gaps.

## 2. Skills plus reusable scripts

Reuse code from `ucsc-laravel-vue-dev` when it fits. Adapt repository layouts,
GitHub/Bitbucket conventions, WordPress targets, and local authentication;
do not assume Laravel's `common/` framework or its branch names. Prefer
read-only collection and reviewable outputs. Follow the repository's no-push
rule and require explicit authorization for external messages or publication.

- [ ] **Jira boards:** inventory relevant upstream board workflows and helpers;
  adapt board and ticket discovery, current status, pagination, and evidence
  links. Use the established local Atlassian connection and distinguish an
  unavailable source from an empty board.
- [ ] **Pull requests:** adapt PR inventory, review and follow-up workflows for
  GitHub WordPress repositories and Bitbucket where relevant. Verify current
  heads, comments, reviewers, checks, and links before reporting or acting.
- [ ] **Backlogs:** adapt useful backlog collection and prioritization helpers;
  reconcile issue, PR, ADR, and local worklist evidence without duplicating or
  silently changing records.
- [ ] **Release management:** extend the initial `wp-release` workflow with
  reusable range, PR, issue and risk inventory scripts, release audit and
  integration checks. Resolve release refs explicitly and verify upgrade paths.
- [ ] For each workflow, document triggers and boundaries, test scripts with
  representative fixtures and failure cases, and sync the hub and docs.

## 3. Stand-up and status

- [x] Add `wp-standup` as a portfolio-wide, evidence-based entry point that
  follows the user's existing shared stand-up process.
- [x] Point the status workflow at the existing shared evidence and session
  collectors, with explicit incomplete-source and pagination checks.
- [ ] Review and adapt the upstream status/board helpers and existing shared
  stand-up collectors; cover journals, session history, Jira, Bitbucket,
  GitHub, and other available sources with accurate attribution and freshness.
- [ ] Keep ServiceNow as a future optional source. When a connection is ready,
  discover its supported read capabilities and add ticket evidence and tests;
  until then report the source as unavailable rather than inventing status.
- [ ] Validate the Y/T/B preview and posting flow with the user's actual
  sources. Posting or sending requires explicit authorization.

## 4. Finish and hand off

- [ ] Reconcile inventories and generated docs, run focused and full maintainer
  checks, and inspect the complete diff for unintended changes.
- [ ] Record remaining limitations and the commands or steps needed to refresh
  installed plugins. Prepare conventional commit wording if requested.
- [ ] Keep changes local unless the user explicitly requests a commit. Do not
  push; provide the user with the command or PR URL when appropriate.

Email and video skills are out of scope for this refresh. Video may be revisited
later at the user's request.
