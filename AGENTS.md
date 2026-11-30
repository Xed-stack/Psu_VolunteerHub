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

Before starting UI work, ask whether antislop applies during the work or after
it is done. If the user has already chosen during-work application in the
current conversation, apply it during the work without asking again.

For every user-facing UI change, read and apply:

- `ponytail` at full intensity: reuse existing patterns, prefer native
  platform behavior, and make the smallest safe change.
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

## Continuation Reference: 31 October 2026

[HANDOFF.md](HANDOFF.md#current-handoff-31-october-2026) records the current goal,
local versus published state, decisions/reasons, ruled-out options, next step,
relevant files, verification, and skills actually used. This reference leaves
the UI workflow above unchanged. The latest Director layout is integrated in
the original running workspace but remains uncommitted/unpushed; older QA notes
are dated evidence. Reading documentation is not an instruction to publish,
deploy, reset data, install skills, or overwrite unrelated working changes.
