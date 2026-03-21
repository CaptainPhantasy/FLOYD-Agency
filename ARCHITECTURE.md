# FLOYD Agency — Architecture Document

Technical reference for the internal design of FLOYD Agency v2.1.

---

## Overview

FLOYD Agency is a **client-side single-page application** contained in one HTML file. It has zero server-side dependencies and runs entirely in the browser. The architecture follows a simple state-machine pattern driven by user interactions.

```
                           +──────────+
                           │   HERO   │
                           +────┬─────+
                      ┌─────────┴─────────┐
                      v                   v
              +──────────────+    +──────────────+
              │   TEMPLATE   │    │    PASTE     │
              │   SELECTOR   │    │    PROMPT    │
              +──────┬───────+    +──────┬───────+
                     │                   │
                     └──────┬────────────┘
                            v
                     +──────────────+
                     │   ANALYSIS   │
                     │  (12 Gates)  │
                     +──────┬───────+
                   ┌────────┴────────┐
                   v                 v
           All gates met    Some gates missing
                   │                 │
                   │         +───────────────+
                   │         │    WIZARD     │
                   │         │ (missing only)│
                   │         +───────┬───────+
                   │                 │
                   │         +───────────────+
                   │         │    REVIEW     │
                   │         +───────┬───────+
                   │                 │
                   └────────┬────────┘
                            v
                     +──────────────+
                     │    OUTPUT    │
                     │  (Blueprint) │
                     +──────────────+
```

---

## State Management

### Global State Object

All application state lives in a single `state` object, shallow-cloned from `INITIAL_STATE` on reset:

```javascript
{
  scenarioName: '',        // Step 1
  objective: '',           // Step 2
  environment: '',         // Step 3 (select value)
  environmentCustom: '',   // Step 3 (custom input)
  autonomyMode: '',        // Step 4 ('A', 'B', or 'C')
  riskLevel: '',           // Step 5 ('Low', 'Medium', 'High')
  tools: [],               // Step 6 (array of checked tool names)
  toolsCustom: '',         // Step 6 (freeform additions)
  inputs: '',              // Step 7
  outputs: '',             // Step 8
  hardStops: '',           // Step 9
  successChecks: '',       // Step 10
  heartbeatStore: '',      // Step 11 (select value)
  heartbeatCustom: '',     // Step 11 (custom input)
  hooks: [],               // Step 12 (array of checked hook names)
  hooksCustom: '',         // Step 12 (freeform additions)
  originalPrompt: ''       // Preserved from paste input
}
```

### Supporting Globals

| Variable | Type | Purpose |
|----------|------|---------|
| `currentStepIndex` | Number | Index into `visibleSteps` array |
| `visibleSteps` | Number[] | Ordered list of step numbers the user must visit |
| `skipAllIntake` | Boolean | True when all required gates are satisfied |
| `analysisResults` | Object[] | Array of `{gate, found, value, required}` per detector |
| `satisfiedGates` | String[] | Gate names that were found and required |

### Two-Way DOM Sync

State is synchronized with the DOM through two complementary functions:

- **`syncDOMFromState()`** — Writes `state` values to form fields, checks radios/checkboxes. Called by `showStep()` every time a step is displayed.
- **`syncStateFromDOM()`** — Reads form field values back into `state`. Called at the start of `wizardNext()`, `wizardBack()`, and `showReview()`.

This pattern means the DOM is always the source of truth for the *currently visible* step, while `state` is the source of truth for *all other steps*.

---

## Gate Detection Pipeline

### Detector Structure

Each gate detector is a pure function: `(text: string) => { found: boolean, value: string, raw?: string }`.

Detectors are organized in the `GATE_DETECTORS` array (12 entries). Each has:
- `gate` — The canonical gate name (must match a key in `STEP_MAP`)
- `detector` — The extraction function

### Detection Strategy

Most detectors follow a two-tier strategy:

1. **Primary match** — Look for an explicit heading or labeled section (e.g., `## OBJECTIVE: ...`). These are high-confidence extractions that capture section content.
2. **Fallback match** — If no explicit section is found, scan for keyword patterns with contextual guards (e.g., action verbs at start of line for Objective, or HALT/NEVER lines for Hard Stops).

### Conditional Gates

Gates 11 (State Store) and 12 (Hooks) are **conditionally required**. During analysis:

```javascript
analysisResults.forEach(r => {
  const stepNum = STEP_MAP[r.gate];
  if (stepNum === 11) r.required = needsHeartbeat;     // Mode B or C
  else if (stepNum === 12) r.required = needsHooks;     // Mode B/C or High risk
  else r.required = true;
});
```

Only `required` gates count toward the "all gates satisfied" threshold. Non-required gates display as "N/A" in the analysis table.

### Post-Detection Hydration

`hydrateStateFromAnalysis()` maps extracted values from detectors into the `state` object. Key behaviors:

- **Environment:** Matches against `<select>` option values. Falls back to "Custom" with the raw text in `environmentCustom`.
- **Tools:** Known tools (matching checkbox values) go to `state.tools`. Unknown tools go to `state.toolsCustom`.
- **State Store:** Matches against known store type keywords (JSON, SQLite, Redis, etc.). Falls back to "Custom".
- **Hooks:** Keyword-matches against the 4 known hook types. Populates `state.hooks` array.

After hydration, **ENH-19 auto-population** fills hooks with sensible defaults when none were explicitly detected:
- Mode B/C: Ralph-Wiggams + Budget
- High risk: + Safety + Escalation

---

## Wizard Navigation

### Step Visibility

`computeVisibleSteps()` calculates which steps the user must visit:

1. Start with base steps `[1, 2, 3, 4, 5, 6, 7, 8, 9, 10]`
2. If Mode B/C detected: push step 11
3. If Mode B/C or High risk: push step 12
4. Filter out steps whose gates are in `satisfiedGates`
5. If filtering removes all steps: return the unfiltered base (safety fallback)

### Navigation Guards

- **`wizardNext()`** — Syncs DOM, validates current step, recalculates visible steps, **remaps** `currentStepIndex` to the same step number in the new array (BUG-16 fix), then advances.
- **`wizardBack()`** — Same remap logic, then decrements.
- **Validators** — Per-step validation functions in the `validators` object. Only the current step's validator runs on Next.

### Index Remapping (BUG-16 Fix)

After `computeVisibleSteps()` recalculates (which can happen when autonomy/risk changes), the step at `currentStepIndex` might have shifted position:

```javascript
const currentStep = visibleSteps[currentStepIndex];
visibleSteps = computeVisibleSteps();
const newIndex = visibleSteps.indexOf(currentStep);
if (newIndex >= 0) currentStepIndex = newIndex;
```

---

## Prompt Generation Engine

`generatePrompt()` builds a markdown document from `state` using string concatenation. It applies three helper functions to sanitize output:

| Helper | Purpose | Applied To |
|--------|---------|------------|
| `flat(s)` | Replace `\n` with ` \| ` | All markdown table values |
| `yesc(s)` | Escape `"` to `\"` | All YAML string values, JSON heredocs |
| `stripBullet(s)` | Remove leading `- `, `* `, `• ` | Hard Stops and Success Checks lines |

### Output Sections

1. **Intake Summary (SOT)** — Markdown table with all field values, flattened for single-line rendering.
2. **Deterministic Prompt Pack** — Fenced code block containing a complete system prompt with identity, autonomy rules, reasoning chain (THOUGHT/ACTION/OBSERVATION/EVIDENCE/STATE_UPDATE), authorized tools, inputs, outputs, hard stops, and success checks.
3. **Agent Spec** — YAML configuration with name, slug, environment, autonomy mode, risk level, permissions (tool + scope), state store, and hooks with trigger/action definitions.
4. **Workflow Spec (The Anvil Design)** — Bash script for directory creation, JSON state schema, agent prompt file, hook definition files, heartbeat routine (for Mode B/C), and rollback strategy.
5. **Original Prompt (Reference)** — The full pasted prompt preserved in a fenced code block for context.

---

## Template System

### Built-In Templates

Stored in the `BUILT_IN_TEMPLATES` array as JavaScript objects with `{id, name, description, content}`. These are read-only and populated into `<optgroup>` elements on page load.

### User Templates

Stored in `localStorage` under key `floyd-agency-templates` as a JSON array with the same `{id, name, description, content}` structure. Loaded on page init and appended to a "My Saved Templates" optgroup.

### Template Lifecycle

```
[Select from dropdown] → loadTemplate() → paste content into textarea
                                        → show paste-prompt section
                                        → user clicks Analyze

[Create via Prompt Loader] → savePromptLoader() → write to localStorage
                                                → add <option> to dropdown

[Save from Output] → saveOutputAsTemplate() → pre-fill Prompt Loader
                                            → open modal

[Delete] → deleteSelectedTemplate() → remove from localStorage
                                    → remove <option> from dropdown
```

---

## Event System

All interactivity is wired through:

1. **`onclick` HTML attributes** — Used for buttons. Each references a global function.
2. **`DOMContentLoaded` listeners** — Radio cards, checkbox cards, select changes, keyboard navigation, drag-and-drop.
3. **CSS class toggling** — `.active` for visibility, `.selected` for card states, `.visible` for errors, `.show-toast` for copy feedback.

### Section Visibility

Only one `.section` div is `.active` at a time. `showSection(id)` removes `.active` from all sections and adds it to the target. This is the sole mechanism for "page" navigation.

### Keyboard Navigation (ENH-10)

A global `keydown` listener checks:
- Key is Enter
- Target is not a `<textarea>` (to allow multiline input)
- The wizard section is currently active

If all conditions met, it calls `wizardNext()`.

### Drag-and-Drop (ENH-17)

Attached to the paste prompt's `.wizard-card` element:
- `dragover` — Prevents default, adds `.paste-drop-active` class
- `dragleave` — Removes the class
- `drop` — Reads the first file via `FileReader.readAsText()`, accepts `.md`, `.txt`, and `text/*` MIME types

---

## Extension Points

| Extension | Where to Modify |
|-----------|-----------------|
| Add a template | `BUILT_IN_TEMPLATES` array |
| Add a gate detector | `GATE_DETECTORS` array + `STEP_MAP` + HTML step panel + validator + hydration case |
| Add a wizard step | HTML `.step-panel` + validator + state field + review row |
| Add a hook type | HTML `.checkbox-card` in `#f-hooks` + hook definition in `generatePrompt()` |
| Add an environment option | HTML `<option>` in `#f-environment` + optional mapping in Environment detector |
| Add a tool option | HTML `.checkbox-card` in `#f-tools` + add to `KNOWN_TOOLS` in hydration |
| Change theme colors | CSS `:root` custom properties |
| Add output section | `generatePrompt()` function — append to `prompt` string |

---

## Performance Characteristics

- **Initial load:** Single HTTP request (~130KB uncompressed). Two font requests to Google Fonts.
- **Analysis:** Synchronous regex evaluation. 12 detectors run in sequence. Sub-millisecond for typical prompts.
- **Output generation:** String concatenation. No DOM manipulation during generation except final `textContent` assignment.
- **Memory:** State object + template array. ~100KB JS heap for the templates. No growth over time except localStorage templates.
- **No network calls** after initial font load. Fully offline-capable.
