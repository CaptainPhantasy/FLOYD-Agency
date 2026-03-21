# Changelog

All notable changes to FLOYD Agency are documented in this file.

---

## [2.1.0] — 2026-03-21

### Summary
Comprehensive quality overhaul based on a DeepCode audit. Fixed 18 bugs (including the critical step-skipping failure), implemented 20 enhancements, and activated 2 dormant features. Full audit report available in `ASSESSMENT.md`.

### Bug Fixes

- **BUG-01 (CRITICAL): Step-skipping failure** — Added gate detectors for Steps 11 (State Store) and 12 (Hooks) with entries in `STEP_MAP`. Conditional steps are now properly filtered when their gates are satisfied. Analysis summary accurately counts only required gates. The skip-all path now auto-populates heartbeat defaults.
- **BUG-02: Double-bullet formatting** — Hard Stops and Success Checks lines are now stripped of existing `- ` prefixes before the output generator adds its own bullet markers. Eliminates `- - HALT...` corruption in every generated output.
- **BUG-03: Custom tools silently dropped** — Non-standard tools (not matching checkbox options) are now routed to `state.toolsCustom` during hydration instead of being lost during DOM sync cycles.
- **BUG-04: All-gates path skips heartbeat/hooks** — When all gates are satisfied and the wizard is skipped, `proceedAfterAnalysis()` now auto-fills `heartbeatStore` with "JSON File (local)" if empty, and pre-selects appropriate hooks based on autonomy/risk level.
- **BUG-05: Misleading analysis summary** — Gate counts now reflect only required gates. Conditional gates (State Store, Hooks) show as "N/A" when their associated steps aren't needed (Mode A, non-High risk).
- **BUG-06: YAML/heredoc injection** — Added `yesc()` helper that escapes double-quotes. Applied to all YAML string values, JSON heredoc content, and identity statements in the generated output.
- **BUG-07: Objective colon prefix** — The Objective detector's capture group now strips the leading `: ` that was included when matching `## OBJECTIVE: ...` headings. Eliminates `Your mission: : Qualify...` in output.
- **BUG-08: Greedy input/output detectors** — Tightened the Inputs and Outputs regex patterns to require `## INPUT` headings or start-of-line `inputs:` labels, preventing false matches on mid-sentence occurrences.
- **BUG-09: Hard Stops fallback scavenges globally** — The fallback line scanner now tracks which `## Section` it's inside and skips known sections (OBJECTIVE, TOOLS, INPUT, OUTPUT, SUCCESS CHECKS) to avoid pulling lines from unrelated contexts.
- **BUG-10: Scenario Name truncation at hyphens** — Increased minimum prefix length from 2 to 4 characters before dash truncation. Separated em-dash/en-dash truncation from hyphen truncation to prevent cutting names like "CI-CD Pipeline".
- **BUG-11: Environment detector early match** — Prioritized bold-format `**Environment:**` matches over generic `environment:` patterns. Generic pattern now requires start-of-line via `^` with multiline flag.
- **BUG-12: Dead legacy template code** — Removed unreachable `anvil-builder` and `deterministic-prompt-writer` branches from `loadTemplate()`.
- **BUG-13: `alert()` blocks UI** — Replaced all `alert()` calls in `savePromptLoader()` with inline `.modal-error` div. Replaced `alert()` in `fallbackCopy()` with temporary toast text change.
- **BUG-14: No jump-to-step from Review** — Review table rows are now clickable with `onclick` handlers that call `jumpToStep()` to navigate directly to the corresponding wizard step.
- **BUG-15: Multiline values break markdown tables** — Added `flat()` helper that replaces newlines with ` | ` separators. Applied to all SOT table values in `generatePrompt()`.
- **BUG-16: `currentStepIndex` not remapped after recalculation** — Both `wizardNext()` and `wizardBack()` now locate the current step number in the new `visibleSteps` array after recalculation and remap the index accordingly.
- **BUG-18: Autonomy detector ignores negation** — Moved explicit label checks (`Autonomy Mode: C`) to highest priority. Keyword-based detection (`fully autonomous`) now includes negation guards (`&& !/\bnot\s+fully/).
- **BUG-19: Original prompt discarded** — Added `state.originalPrompt` field. Populated during `proceedAfterAnalysis()`. Rendered as Section 5 ("ORIGINAL PROMPT (Reference)") in generated output.

### New Features & Enhancements

- **ENH-07: Download as .md** — New "Download .md" button in the output section. Creates a Blob and triggers browser download with the scenario name as filename.
- **ENH-08: Original prompt preserved** — Section 5 in generated output includes the full original prompt text with explanation that it preserves context the gate detectors may have missed.
- **ENH-10: Keyboard Enter navigation** — Pressing Enter advances the wizard (unless focus is in a textarea). Attached via global `keydown` listener scoped to the wizard section.
- **ENH-11: Delete saved templates** — "Delete Saved" button in the template selector removes user-created templates from localStorage and the dropdown. Hidden for built-in templates.
- **ENH-12: Auto-copy on generate** — Generated output is automatically copied to clipboard 150ms after rendering via `setTimeout(copyToClipboard, 150)`.
- **ENH-13: Gate detectors for Steps 11/12** — State Store detector matches `state store:`, `checkpoint`, `heartbeat`, and known store types (JSON, SQLite, Redis, Notion, Supabase). Hooks detector matches `## HOOKS` sections and keyword patterns for Ralph-Wiggams, Budget, Safety, and Escalation hooks.
- **ENH-14: YAML escaping** — `yesc()` function escapes `"` to `\"` in all YAML string values throughout the generated output.
- **ENH-15: Template preview** — Selecting a template in the dropdown shows a 400-character preview in a styled box below the selector.
- **ENH-16: Broader verb list** — Objective fallback detector now recognizes 16 additional action verbs: Implement, Design, Orchestrate, Plan, Research, Compile, Track, Manage, Execute, Coordinate, Evaluate, Optimize, Review, Maintain, Detect, Report, Schedule, Aggregate.
- **ENH-17: Drag-and-drop file support** — The paste prompt area accepts `.md`, `.txt`, and text files dropped onto it via `dragover`/`drop` event listeners with visual feedback.
- **ENH-18: Extraction coverage percentage** — Analysis summary now shows extracted character count vs prompt length as a percentage (e.g., "Extracted 1200 of 2000 chars — 60% coverage").
- **ENH-19: Smart hook pre-selection** — When hooks haven't been explicitly detected, `hydrateStateFromAnalysis()` auto-selects Ralph-Wiggams + Budget for Mode B/C and adds Safety + Escalation for High risk.
- **ENH-20: Clickable review rows** — Review table rows show an "edit" hint and jump to the corresponding wizard step on click via `jumpToStep()`.

### Activated Dormant Features

- **LATENT-01: Drag-and-drop zone** — CSS for `.prompt-drop-zone` was already present; JS handlers now wired to the paste section.
- **LATENT-02: Save output as template** — "Save as Template" button in the output section pre-fills the Prompt Loader modal with the generated output.

### Internal Changes

- `INITIAL_STATE` now includes `originalPrompt` field
- `STEP_MAP` expanded from 10 to 12 entries
- `GATE_DETECTORS` expanded from 10 to 12 detectors
- `analyzePastedPrompt()` marks conditional gates as `required: true/false`
- `computeVisibleSteps()` unchanged in logic but now benefits from gates 11/12 being filterable
- Version stamp in generated output updated from v2.0 to v2.1
- New CSS classes: `.template-preview-box`, `.paste-drop-active`, `.modal-error`, `.edit-hint`
- New HTML elements: template preview div, delete template button, download button, save-as-template button, modal error div
- New functions: `downloadOutput()`, `deleteSelectedTemplate()`, `saveOutputAsTemplate()`, `jumpToStep()`

---

## [2.0.0] — 2026-03-20

### Initial Release

- Single-file HTML application with enterprise dark theme
- 10-gate analysis engine for prompt parsing
- 12-step wizard with conditional steps for autonomous modes
- 20 built-in prompt templates (10 solo business, 10 trending agentic)
- User template management via localStorage
- Prompt Loader modal for adding custom templates
- Review table with full intake summary
- 4-section generated output (SOT, Prompt Pack, Agent Spec, Workflow Spec)
- Copy-to-clipboard with toast feedback
- Responsive design with mobile breakpoints
- Noscript fallback message
- Radio card and checkbox card UI components
- Progress bar with step completion indicators
