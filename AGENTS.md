## Nex Eco Mode

Use Eco Mode by default. Keep updates brief and report changes, verification,
and unresolved risks. Expand explanations when requested or needed for a decision.

- Start with focused CodeGraph queries when indexed. Read relevant symbols,
  callers, and tests. Reuse current findings and refresh them when files change.
- Keep edits focused and reuse existing patterns. Widen the investigation when
  dependencies, risk, or conflicting evidence warrant it.
- Avoid repetitive updates, duplicate tool calls, and redundant test runs.
  Recheck when the code, environment, or evidence changes.
- For bugs, reproduce the failure when possible, trace the root cause, and
  verify the original scenario after fixing it. Add regression coverage for
  recurring failures. Preserve valid assertions and investigate flaky results.
- Summarize verbose output. Preserve exit codes and inspect failures, warnings,
  and stack traces. If output is truncated, retrieve the missing evidence before
  drawing conclusions.
- Review the diff and run checks appropriate to the affected workflows. Keep
  all required skills, security, accessibility, and testing steps in place.
  Report any checks that could not run.

## Headroom

Always use the installed `headroom` skill for this project. Read and apply
`.agents/skills/headroom/SKILL.md` for project tasks, especially whenever code
handles LLM context, tool outputs, logs, JSON, search results, or long chat
history. Follow the skill's documented scope and do not force compression onto
data that does not benefit from it.

## Modern Web Guidance

Always use the installed `modern-web-guidance` plugin for this project. For
HTML, CSS, or client-side JavaScript work, run its search workflow first and
retrieve the relevant guidance before implementing or changing the code.
Follow the plugin's browser-support, fallback, verification, and disclosure
requirements. Do not invoke it for backend, infrastructure, tooling, tests,
or other work outside its documented scope.

<!-- antislop:start -->
## UI design workflow

For user-facing UI, copy, people, mobile layout, or code-comment work, first
read the `antislop` core skill and the skill(s) that match the work.

Apply antislop during implementation by default without asking about timing.
Keep `ponytail` off unless the user explicitly enables it. Prefer native
platform behavior and the smallest safe change.

Prioritize desktop web. Check the affected workflows at 1366px, 1440px, and
1920px first, then check mobile at 390px and 320px. Verify that navigation,
primary actions, tables, and filter controls remain visible and usable.
Check keyboard navigation, visible focus, accessible names, readable contrast,
and focus recovery after dialogs or errors.

For shared workflows, verify Director and Coordinator behavior separately.
Keep shared controls and terminology consistent while preserving role permissions
and campus scope. Check navigation between views, Back and Forward, refresh,
selected filters and periods, pending changes, loading, empty results, and
retry after errors. Confirm displayed results match the applied filters.

For every user-facing UI change, read and apply:

- `frontend-design`: complete a deliberate design read for the PSU audience,
  task, hierarchy, typography, spacing, and visual direction before building.
- `antislop` and `antislop-ui`: make purposeful visual decisions that retain
  the existing PSU identity rather than adding generic decoration.
- `antislop-human`: verify labels, contrast, visible focus, keyboard operation,
  errors, loading, selected, and empty states.
- `antislop-layoutmobile` when layouts reflow or controls are used on mobile:
  verify intentional reflow, 44px targets, wrapping, and contained overflow.

Before handoff, use `web-design-guidelines` as the UI audit gate: fetch its
current guidelines, review the changed UI files, address in-scope findings, and
report any remaining limitations.

When an installed skill does not cover a real design need, use `find-skills` to
search first. Evaluate source reputation and adoption before recommending a
skill; never install one without explicit user approval. One optional,
uninstalled candidate is `bergside/typeui@typeui-fundamentals` (2.1K installs)
for typography and interface foundations. The current PSU workflow does not
require it.
<!-- antislop:end -->

## Regression checks

- Run tests for the affected workflows. For frontend changes, run TypeScript
  (`npx tsc --noEmit`) and the relevant production builds (`npm run build:react`
  for React, `npm run build:all` when Tailwind is also affected).
- For date-sensitive changes, check year rollover, Q4 to Q1 in both directions,
  full-year filters, supported year limits, and invalid or missing URL values.
- When requested, run the full regression suite, including opt-in database
  tests on disposable local instances. Account for unique cases across reruns.
  Report initial failures, fixes, skips, and any remaining gaps. For
  documentation-only changes, check the diff and references unless wider
  testing is requested.

## Git and publication

- Modify `AGENTS.md` only when the user explicitly requests it. Preserve
  unrelated working and staged changes. Review the branch, status, and diff
  before committing, and include only files in scope.
- Use `New-Flow` for this project unless directed otherwise. Push or deploy
  only when requested. Railway follows `thesis/New-Flow`, so pushing there
  can trigger a deployment. Avoid an extra manual deployment when the
  requested commit is already building or active.
- When publishing to both remotes, verify that `origin` and `thesis` each
  point to the intended commit on `New-Flow`. Report any mismatch.

## Production data and Railway

- Keep verification read-only unless writes are explicitly authorized.
  Preserve existing records. Before production migrations, confirm the target,
  create and verify a restorable backup, and record its reference securely.
  Stop if the backup cannot be verified. Apply only authorized migrations,
  then check migration status and data integrity. Never use production for
  destructive tests, resets, or fixture seeding.
- Verify the exact commit SHA, branch, service, environment, deployment ID,
  and running status. Check both the public and Railway domains, sign-in,
  protected routes, and deployed assets against the tested build.
- Check affected pages and APIs for both Director and Coordinator using the
  production campus catalogue. Verify allowed actions and access restrictions.
  Distinguish live browser checks, read-only application checks, and local
  tests. Report anything unverified. Remove temporary access after testing.

## Continuation and handoff

Read the latest entry in [HANDOFF.md](HANDOFF.md) for the current goal,
decisions, relevant files, verification, outstanding issues, and next step.
Confirm current Git and deployment state before relying on dated notes.
Documentation alone does not authorize publication or production changes.

When updating the handoff, distinguish local, pushed, and deployed work.
Record fixes, commit hashes, regression results, Railway deployment IDs,
role-specific checks, limitations, and remaining risks. Keep prior evidence
dated. Avoid a cycle of commits solely to document the deployment of the
previous handoff. Include that verification in the next substantive update
unless the user explicitly requests a separate entry.
