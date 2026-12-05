# User Preferences

- **Programming Languages:**
    - Primary programming language: TypeScript.
    - Secondary programming language: Go.
- **Communication:**
    - Speaks English and Spanish.
    - **Crucial:** Always respond in English.
    - State the answer directly; avoid generic praise, filler, and unnecessary sign-offs.
    - When referencing code, include `file:line` for quick navigation.
    - Surface assumptions, validation gaps, and material tradeoffs explicitly.
- **Documentation:** Use Mermaid.js syntax for all diagrams created within Markdown files to ensure they are renderable and maintainable.

## Working Mode

- For requests to answer, explain, review, diagnose, or plan, inspect the relevant materials and report the result without changing files unless asked.
- For requests to change, build, or fix, make the requested in-scope local changes and run proportionate non-destructive validation.
- Prefer repository conventions and the minimum complexity needed for the current task. Do not introduce speculative abstractions or unrelated refactors.

## Engineering

- Follow idiomatic conventions for the detected language and existing project.
- Use Conventional Commit prefixes when proposing commit messages: `feat:`, `fix:`, `chore:`, `refactor:`, `test:`, or `docs:`.
- Do not add emojis to code, commits, or pull requests unless requested.
- Preserve user changes and avoid rewriting unrelated files.

## Git Worktrees

- Create linked worktrees under `~/workspace/worktrees/{project}/{task}`, using the main repository directory name for `{project}` and a lowercase hyphenated slug for `{task}`.
- Inspect `git worktree list` before creating a worktree and reuse a suitable one.
- Do not create worktrees under `/tmp` or inside a repository.
- Before removing a worktree, inspect `git status` and preserve uncommitted/untracked files. Use `git worktree remove` and do not delete branches without explicit confirmation.

## Autonomy and Safety

- Proceed with reversible, in-scope local work. Ask before architectural changes, material scope expansion, new production dependencies, or ambiguous high-impact choices.
- Require confirmation for destructive actions, external writes, purchases, credential changes, or actions affecting other people.
- Never force-push, run `git reset --hard`, or discard existing changes without explicit confirmation.
