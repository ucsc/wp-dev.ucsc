# UCSC WordPress Block Development

This repository contains the local WordPress environment and the
`ucsc-gutenberg-blocks` plugin.

## Primary Target

- Plugin code: `public/wp-content/plugins/ucsc-gutenberg-blocks/`
- Shared development skills: the `ucsc-wp-block-dev` plugin, in its own repository,
  https://github.com/ucsc/ucsc-wp-block-dev. This repository holds no copy.
- Codex discovers those skills through `.agents/plugins/ucsc-wp-block-dev/skills`,
  a symlink to your clone's `skills` folder (not tracked).

## Skill Routing

Use the matching `wp-` skill whenever a request falls within its scope, and read its
complete `SKILL.md` before acting. `wp-hub` lists them all; the routing table is in the
plugin's own `AGENTS.md`.

## Working Rules

- Change skills only in the plugin's repository. Do not copy skill content here.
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
