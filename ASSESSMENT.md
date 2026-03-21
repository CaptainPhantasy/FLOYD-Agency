# FLOYD Agency v2.0 — DeepCode Assessment

**Date:** 2026-03-21
**File:** `floyd-agency.html` (3,179 lines, single-file SPA)
**Assessor:** Claude Opus 4.6
**Scope:** Logic bugs, extraction quality, latent features, high-value micro-enhancements

---

## A) Requested Items Checklist

| # | Item | Status |
|---|------|--------|
| 1 | Find the wizard step-skipping bug (user's example) | FOUND |
| 2 | Find all other missed logic bugs | FOUND (18 total) |
| 3 | Write assessment to markdown | THIS FILE |
| 4 | Identify latent/dormant features | FOUND (12) |
| 5 | List 20 high-value ≤3-line enhancements | LISTED |

---

## B) CRITICAL BUGS — Per-Item Evidence Ledger

### BUG-01: `syncStateFromDOM()` clobbers hydrated state on every `wizardNext()` call (THE USER'S BUG)

**Severity:** CRITICAL — This is the root cause of "still required to go through every gate"

**Evidence:** `floyd-agency.html:2538-2563` and `floyd-agency.html:2662-2685`

**Root cause chain:**

1. User pastes prompt → `analyzePastedPrompt()` detects 8/10 gates FOUND
2. User clicks "Proceed to Wizard" → `proceedAfterAnalysis()` runs:
   - `hydrateStateFromAnalysis()` correctly sets `state.scenarioName`, `state.objective`, etc. (line 2438)
   - `computeVisibleSteps()` correctly returns `[9, 10]` (only missing steps) (line 2445)
   - `showStep()` calls `syncDOMFromState()` which writes hydrated values to hidden DOM fields (line 2645)
3. User fills step 9 (Hard Stops), clicks **Next** → `wizardNext()` runs:
   - **Line 2663: `syncStateFromDOM()` reads ALL DOM fields unconditionally**
   - Line 2539: `state.scenarioName = ($('f-scenarioName') || {}).value || ''`
   - Line 2541: `state.environment = ($('f-environment') || {}).value || ''`

**The problem:** `syncDOMFromState()` at step 3.2 wrote the hydrated values to the DOM. But here's the failure mode: **the `<select>` element for environment** (line 2541). When `syncDOMFromState()` runs `$('f-environment').value = state.environment`, if `state.environment` was set to a value like `"Claude Code (CLI)"` during hydration, this SHOULD work because a matching `<option>` exists.

**BUT** — the actual critical failure path is with the **tools checkbox array**:

```javascript
// Line 2558-2559
state.tools = [];  // <-- WIPES the array unconditionally
document.querySelectorAll('#f-tools input[type="checkbox"]:checked').forEach(cb => state.tools.push(cb.value));
```

If the gate detector extracted tools that DON'T exactly match checkbox values (e.g., the detector captured `"Read Files"` along with a non-standard tool name from the prompt), `syncDOMFromState()` only checks boxes for KNOWN_TOOLS matches. The non-standard tools vanish. Then `syncStateFromDOM()` rebuilds `state.tools` from only what's checked → **data loss**.

Similarly:
```javascript
// Line 2561-2562
state.hooks = [];  // <-- WIPES hooks unconditionally
document.querySelectorAll('#f-hooks input[type="checkbox"]:checked').forEach(cb => state.hooks.push(cb.value));
```

**But the REAL step-skipping killer is line 2676:**

```javascript
visibleSteps = computeVisibleSteps();  // RECALCULATES every Next click
```

Inside `computeVisibleSteps()` (line 2338):
```javascript
const needsHeartbeat = state.autonomyMode === 'B' || state.autonomyMode === 'C';
```

The `state.autonomyMode` comes from:
```javascript
// Line 2552-2553
const amRadio = document.querySelector('input[name="autonomyMode"]:checked');
state.autonomyMode = amRadio ? amRadio.value : state.autonomyMode;
```

This line has a **guard** (`? amRadio.value : state.autonomyMode`), so if no radio is checked, it preserves state. That guard works.

**However**, `syncDOMFromState()` (line 2580-2583) sets `.checked` via:
```javascript
r.checked = r.value === state.autonomyMode;
```

For this to work, `state.autonomyMode` must ALREADY be set. It is, from hydration. So this chain holds... **in the happy path**.

**The actual step-skipping failure occurs when:**

The `computeVisibleSteps()` recalculation on line 2676 returns a DIFFERENT array than the one stored in `visibleSteps`, but `currentStepIndex` is NOT remapped. Example:

- Initial: `visibleSteps = [9, 10]`, `currentStepIndex = 0` (viewing step 9)
- User fills step 9, clicks Next
- `syncStateFromDOM()` reads everything. Suppose the risk radio wasn't checked by `syncDOMFromState()` (e.g., `state.riskLevel = "Medium"` but the radio card `.selected` visual was toggled while `.checked` wasn't — because the radio `value="Medium"` matches the string comparison)
- Actually, let me trace this precisely: `state.riskLevel = "Medium"` → `syncDOMFromState()` line 2584-2587: `r.checked = r.value === state.riskLevel` → `r.value` is `"Medium"`, `state.riskLevel` is `"Medium"` → `r.checked = true`. This works.

**THE REAL SCENARIO WHERE IT BREAKS:**

After deep analysis, the step-skipping works for **the built-in templates** because their format matches the gate detector regexes perfectly. But for **user-written prompts** that use different structures, the gate detectors return `found: true` with very minimal extracted values. Then:

1. The analysis page shows "8/10 FOUND"
2. The `hydrateStateFromAnalysis()` sets state values
3. BUT the extracted values may be TOO SHORT or EMPTY-ISH
4. When `showStep()` → `syncDOMFromState()` runs, it writes these minimal values to DOM
5. When `wizardNext()` → `syncStateFromDOM()` runs, it reads them back
6. The VALIDATOR for the current step may FAIL because the hydrated value is too short

But wait — the validators only run for the CURRENT visible step, and satisfied gates are supposed to be SKIPPED. So the validator for a skipped step shouldn't run...

**ACTUAL ROOT CAUSE FOUND — The `computeVisibleSteps()` conditional step injection:**

When the autonomy mode is B or C (detected from prompt), `computeVisibleSteps()` adds steps 11 and 12:
```javascript
if (needsHeartbeat) base.push(11);  // Heartbeat/State Store
if (needsHooks) base.push(12);      // Hook Configuration
```

These steps have NO corresponding gates. `STEP_MAP` (line 2149-2160) only maps gates to steps 1-10. Steps 11 and 12 are NEVER in `satisfiedGates`, so they're NEVER filtered out.

**Result:** The analysis says "2 gates require human-in-the-loop", but the wizard shows **4 steps** (2 missing gates + 2 conditional steps that are always forced). For prompts with mode B/C + High risk, the user is told "2 missing" but forced through 4 steps.

For prompts with mode A + non-High risk, the step count matches. But most interesting prompts use mode B/C.

**Additionally:** When ALL 10 gates are satisfied (`skipAllIntake = true`), `generatePrompt()` is called directly (line 2441). At that point, `state.heartbeatStore` and `state.hooks` are still at INITIAL_STATE defaults (empty string and empty array). The generated output for a Mode B/C prompt will have **no heartbeat config and no hooks** — even though the prompt specified autonomous operation that REQUIRES them.

---

### BUG-02: Double-bullet formatting in generated Hard Stops and Success Checks

**Severity:** MEDIUM — Corrupts every generated output from analyzed prompts

**Evidence:** `floyd-agency.html:2812-2819`

```javascript
prompt += '## HARD STOPS (Verbatim — if ANY condition is true, HALT immediately)\n';
state.hardStops.split('\n').filter(l => l.trim()).forEach(line => {
  prompt += '- ' + line.trim() + '\n';   // <-- prepends "- " unconditionally
});
```

When `state.hardStops` was extracted by the gate detector (line 2304-2306), the value PRESERVES the original bullet prefixes:
```
- NEVER send emails directly. All drafts MUST be staged for human review.
- HALT if lead data contains...
```

After `line.trim()`, the `- ` prefix remains. Then `prompt += '- ' + line.trim()` produces:
```
- - NEVER send emails directly...
- - HALT if lead data contains...
```

**Same bug exists for Success Checks** at lines 2816-2819.

**Verification:** Read any built-in template's HARD STOPS section — they all start with `- `. Load one via template selector → analyze → generate → output has double bullets.

---

### BUG-03: Custom/non-standard tools from prompt analysis are silently dropped

**Severity:** MEDIUM — Data loss

**Evidence:** `floyd-agency.html:2421-2427` (hydration) and `floyd-agency.html:2558-2559` (sync)

Hydration stores non-standard tools in `state.tools`:
```javascript
state.tools = rawTools.map(rt => {
  const exact = KNOWN_TOOLS.find(kt => kt.toLowerCase() === rt.toLowerCase());
  return exact || rt;  // <-- non-standard tools kept as-is (e.g., "Stripe API")
});
```

But `syncDOMFromState()` only checks boxes that match known values (line 2589-2592). Then `syncStateFromDOM()` rebuilds `state.tools` from checked boxes only (line 2558-2559), dropping any non-standard tools. The `toolsCustom` field is never populated from analysis.

**Impact:** Prompt says "- Stripe API\n- Custom MCP Server" → analysis extracts them → hydration stores them → first DOM sync loses them.

---

### BUG-04: All-gates-satisfied path skips heartbeat/hooks entirely

**Severity:** HIGH — Silent data loss for autonomous prompts

**Evidence:** `floyd-agency.html:2440-2442`

```javascript
if (skipAllIntake) {
  generatePrompt();   // <-- jumps straight to output
  return;
}
```

At this point, `state.heartbeatStore = ''` and `state.hooks = []` (INITIAL_STATE defaults from line 1241-1244). The prompt specified Mode C + Docker, but `generatePrompt()` checks:
```javascript
const needsHB = state.autonomyMode === 'B' || state.autonomyMode === 'C';  // true
...
if (needsHB) prompt += '| State Store | ' + hbStore + ' |\n';  // hbStore = ''
```

**Result:** Output has `| State Store | |` — empty. The heartbeat routine section IS generated (lines 2923-2936) but references an empty state store. The hooks section generates with an empty array.

---

### BUG-05: Analysis summary count is misleading for conditional steps

**Severity:** MEDIUM — UX mismatch

**Evidence:** `floyd-agency.html:2383`

```javascript
summary.textContent = foundCount + ' of 10 gates detected. ' + (10 - foundCount) + ' gates require human-in-the-loop. Click Proceed to fill only the missing gates.';
```

This says "2 gates require human-in-the-loop" but doesn't account for conditional steps 11/12 that will be injected by `computeVisibleSteps()`. User expects 2 wizard steps, gets 4.

---

### BUG-06: YAML/heredoc injection in generated output

**Severity:** MEDIUM — Broken output

**Evidence:** `floyd-agency.html:2824-2826`

```javascript
prompt += 'name: "' + state.scenarioName + '"\n';
prompt += 'slug: "' + scenarioSlug + '"\n';
prompt += 'environment: "' + env + '"\n';
```

If `state.scenarioName` contains a double-quote character (e.g., user types `My "Special" Agent`), the YAML becomes:
```yaml
name: "My "Special" Agent"
```
— invalid YAML. Same issue in the bash heredoc sections (lines 2856-2874).

---

### BUG-07: Objective detector captures the colon/header prefix in some prompt formats

**Severity:** LOW-MEDIUM — Extraction quality

**Evidence:** `floyd-agency.html:2182`

```javascript
let m = text.match(/(?:## OBJECTIVE|## MISSION|## GOAL|objective:\s*:?\s*)([\s\S]*?)(?=\n##|\n---|\n\n\*\*|$)/i);
```

The pattern `objective:\s*:?\s*` matches `objective:` but also `objective: :` (double colon). More importantly, the **lookbehind** is non-capturing `(?:...)` but the **capture group** starts immediately after. For `## OBJECTIVE: Build a system...`, the captured value is `: Build a system...` — the colon IS included in the capture because `## OBJECTIVE` matches up to "OBJECTIVE" and the rest (`: Build...`) falls into `([\s\S]*?)`.

**Verification:** All built-in templates use `## OBJECTIVE:` format. The captured value for every single one starts with `: ` followed by the actual text. The `.trim()` on line 2184 doesn't strip the leading colon.

Wait — actually let me re-examine. The regex `(?:## OBJECTIVE|...)` matches the literal `## OBJECTIVE`. In the text `## OBJECTIVE: Qualify inbound leads...`, the match consumes `## OBJECTIVE`, and the capture group `([\s\S]*?)` starts at `: Qualify inbound leads...`. So `r.value` = `: Qualify inbound leads by researching...`.

**Then** `.trim()` produces `": Qualify inbound leads..."` — the leading colon and space remain.

**Impact:** Every extracted objective starts with `: ` — this propagates to the generated output: `Your mission: : Qualify inbound leads...`

**UPDATE on re-verification:** Actually, let me be more precise. The regex `## OBJECTIVE` matches exactly those characters. The next character in the source text is `:`. The capture group `([\s\S]*?)` captures from `:` onward. So yes, the colon IS captured. This means `state.objective` = `": Qualify inbound..."` and the generated output becomes `Your mission: : Qualify inbound...`.

---

### BUG-08: Inputs/Outputs detectors have overly greedy alternate patterns

**Severity:** LOW-MEDIUM — False matches on loosely structured prompts

**Evidence:** `floyd-agency.html:2288`

```javascript
/(?:## INPUTS?|inputs?:\s*|input specification|you will receive|the agent receives)\s*:?\s*/i
```

The pattern `inputs?:\s*` matches any occurrence of `input:` or `inputs:` in the text, even in sentences like `"The agent's inputs: data files"` buried in a paragraph. The `\s*:?\s*` after the group means an optional colon and spaces, making it even more permissive. Combined with the greedy `[\s\S]*?` capture, this can grab unrelated content.

---

### BUG-09: Hard Stops fallback detector scavenges from wrong sections

**Severity:** LOW — Extraction quality

**Evidence:** `floyd-agency.html:2308-2314`

When the `## HARD STOPS` section match fails, the fallback scans ALL lines in the entire document:
```javascript
const stopPatterns = /^\s*-\s*.*(halt|must not|never|forbidden|do not|stop|blocked)/i;
for (const line of lines) {
  if (stopPatterns.test(line)) stopLines.push(line.trim());
}
```

This pulls lines from the Autonomy Mode section, the Objective section, or anywhere else that mentions "MUST NOT" or "NEVER". The Success Checks section might say "- Ensure tests NEVER fail silently" — that's a success check, not a hard stop, but the fallback would capture it.

---

### BUG-10: Scenario Name detector truncates at ANY dash-like character

**Severity:** LOW — Extraction quality

**Evidence:** `floyd-agency.html:2170-2171`

```javascript
const dashIdx = val.search(/\s*[—–-]\s+/);
if (dashIdx > 2) val = val.substring(0, dashIdx).trim();
```

This truncates at the first em-dash, en-dash, or hyphen surrounded by spaces. Scenario names like `"CI-CD Pipeline Monitor"` would be truncated to `"CI"` (the `-` in `CI-CD` is position 2, but `dashIdx > 2` catches `CD Pipeline Monitor` at the ` - ` if there's a subtitle).

Actually, the regex requires `\s+` AFTER the dash — so `CI-CD` (no trailing space after the hyphen) won't match. But `CI - CD Pipeline` would match at the ` - ` and truncate to `"CI"`.

---

### BUG-11: Environment detector `environment:` regex matches too early in multi-line text

**Severity:** LOW — False match on structured prompts

**Evidence:** `floyd-agency.html:2207`

```javascript
const explicit = text.match(/\*\*Environment:\*\*\s*(.+)/i) || text.match(/environment:\s*(.+)/i);
```

The second pattern `environment:\s*(.+)` matches the FIRST occurrence of `environment:` in the text. In YAML frontmatter or nested configs, this could match `environment: production` from a config example rather than the intended metadata line.

---

### BUG-12: `loadTemplate()` dead code for legacy template IDs

**Severity:** TRIVIAL — Dead code

**Evidence:** `floyd-agency.html:3044-3047`

```javascript
if (templateId === 'anvil-builder' || templateId === 'deterministic-prompt-writer') {
  state = { ...INITIAL_STATE };
  startWizard();
}
```

These IDs don't exist in any dropdown. This code is unreachable.

---

### BUG-13: `alert()` calls block the UI thread

**Severity:** LOW — UX consistency

**Evidence:** `floyd-agency.html:3074, 3079, 3085, 2979`

The `savePromptLoader()` function uses `alert()` for validation errors, while the rest of the app uses inline `.form-error` elements. The `fallbackCopy()` function also uses `alert()`. These block the event loop and are inconsistent with the polished UX.

---

### BUG-14: No way to jump to a specific step from Review

**Severity:** LOW — UX gap

**Evidence:** `floyd-agency.html:2732-2736`

```javascript
function editFromReview() {
  visibleSteps = computeVisibleSteps();
  showSection('section-wizard');
  showStep();   // <-- always shows currentStepIndex (which may be the LAST step)
}
```

The user clicks "Edit Answers" and lands on whichever step they were last on, not the specific field they want to change. The review table rows are not clickable.

---

### BUG-15: Markdown table formatting broken by multiline values

**Severity:** MEDIUM — Output corruption

**Evidence:** `floyd-agency.html:2767-2776`

```javascript
prompt += '| Objective | ' + state.objective + ' |\n';
prompt += '| Inputs | ' + state.inputs + ' |\n';
```

If `state.objective` or `state.inputs` contains newlines (which they DO when extracted from multi-line sections), the markdown table breaks:
```
| Inputs | - CSV or JSON file of recent leads
- Company website URLs
- Optional: CRM export |
```

That's invalid markdown — each line needs its own `|` delimiters.

---

### BUG-16: `wizardNext()` doesn't remap `currentStepIndex` after `visibleSteps` recalculation

**Severity:** MEDIUM — Navigation corruption

**Evidence:** `floyd-agency.html:2676-2684`

```javascript
visibleSteps = computeVisibleSteps();   // might return different array

if (currentStepIndex >= visibleSteps.length - 1) {
  showReview();                         // index bounds check uses NEW array length
  return;
}

currentStepIndex++;                     // increment relative to OLD position
showStep();
```

If the user changes Autonomy Mode from A to B during step 4, `computeVisibleSteps()` adds steps 11 and 12 (array grows from 10 to 12 elements). `currentStepIndex` (3) is still valid. But if they change from B to A on step 4, the array SHRINKS. If `currentStepIndex` was pointing beyond the new length, the bounds check catches it. However, the step NUMBER at `currentStepIndex` might have changed if the filtered list shifted.

**Concrete scenario:**
- Original: `visibleSteps = [3, 9, 10, 11, 12]` (5 steps), `currentStepIndex = 0` (viewing step 3, Environment)
- User selects "Custom" environment, then the risk select on the same page... wait, these are separate steps.
- More realistically: On step 4 (Autonomy), user selects A → Next recalculates. If previously was B (from hydration), the array could go from `[4, 9, 10, 11, 12]` to `[4, 9, 10]`. `currentStepIndex = 0`, length goes from 5 to 3. The ++ makes it 1, which maps to step 9. That's correct.
- But if `currentStepIndex` was 3 in the old array (step 11), and the new array is only 3 elements, `currentStepIndex >= 2` triggers `showReview()`. The user wanted to go to step 12 but gets review instead.

---

### BUG-17: `resetAll()` doesn't clear the paste textarea

**Severity:** LOW

**Evidence:** `floyd-agency.html:2990-3008`

```javascript
document.querySelectorAll('.form-input, .form-textarea').forEach(el => el.value = '');
```

This clears inputs and textareas inside the wizard. But `f-pastedPrompt` (line 843) is a `form-textarea` class textarea, so it IS cleared. Actually — let me verify. The textarea has class `form-textarea`:
```html
<textarea id="f-pastedPrompt" class="form-textarea" ...>
```
So it IS caught by the querySelectorAll. **This one is actually fine. Removing from bug list.**

---

### BUG-18: Autonomy Mode detector priority order causes false matches

**Severity:** LOW — Incorrect extraction for edge cases

**Evidence:** `floyd-agency.html:2232-2238`

```javascript
if (/autonomy.?mode\s*:?\s*c\b/i.test(text) || /\bfully\s+autonomous\b/.test(lower)) return { found: true, value: "C" };
if (/autonomy.?mode\s*:?\s*b\b/i.test(text) || /\bsemi[- ]autonomous\b/.test(lower)) return { found: true, value: "B" };
if (/autonomy.?mode\s*:?\s*a\b/i.test(text) || /\bhuman[- ]in[- ]the[- ]loop\b/.test(lower)) return { found: true, value: "A" };
```

Tests run C → B → A. A prompt that says "This is NOT fully autonomous — use human-in-the-loop" will match `fully autonomous` first and return Mode C, ignoring the negation and the explicit Mode A instruction.

---

### BUG-19: Generated output doesn't include the original prompt as reference

**Severity:** MEDIUM — Major quality loss

**Evidence:** `floyd-agency.html:2746-2954` (entire `generatePrompt()` function)

The function builds the output exclusively from the extracted `state` fields. The user's original 2000-word prompt with detailed examples, edge cases, nuanced instructions, and domain-specific context is completely discarded. The output is a generic template filled with field-level extractions.

A "fantastic prompt" as the user described gets reduced to ~10 extracted values, losing:
- Detailed examples and sample data
- Edge case handling instructions
- Domain-specific context and constraints
- Formatting preferences
- Multi-paragraph elaborations
- Any content not matching a gate detector pattern

---

## C) LATENT / DORMANT FEATURES

Features that are partially built, styled but unwired, or one step away from working:

### LATENT-01: Drag-and-Drop File Upload Zone
**Evidence:** `floyd-agency.html:660-683` — Full CSS for `.prompt-drop-zone` with `.dragover` state, textarea styling. Never used in HTML. A file drop target was designed but never wired up.

### LATENT-02: Prompt Loader → Output Pipeline
**Evidence:** The Prompt Loader modal (lines 1189-1220) saves templates to localStorage. The output section generates prompts. But there's no "Save This Output as Template" button — the pipeline is one-way only.

### LATENT-03: Gate Analysis Table as Navigation
**Evidence:** The gate analysis table (lines 2369-2374) shows each gate with FOUND/MISSING status. These table rows could be clickable to jump directly to that wizard step, but no click handlers exist.

### LATENT-04: `raw` Property on Detector Results
**Evidence:** The Environment detector (line 2211) returns `{ found: true, value: mapped, raw: val }`. The `raw` field preserves the original text before mapping. Only Environment uses this. All other detectors could return `raw` to preserve original prompt text alongside normalized values.

### LATENT-05: Template Description Field (Unused Beyond Dropdown)
**Evidence:** Saved templates include a `description` field (line 3089). It's concatenated into the dropdown text but never used for search, filtering, or display in a preview.

### LATENT-06: `section` Show/Hide Architecture
**Evidence:** The generic `showSection(id)` function (line 2520) toggles `.active` on `.section` divs. Adding new sections is trivial — just add a div with `class="section"` and call `showSection()`.

### LATENT-07: `loader-success` Toast Pattern
**Evidence:** `.loader-success` class (line 761-772) is a reusable success toast with `.active` toggle. Only used in the Prompt Loader. Could be reused for copy confirmation, save confirmation, etc.

### LATENT-08: Step Label Architecture Supports Custom Text
**Evidence:** Each `.step-label` (e.g., "Step 1", "Step 11 — Autonomous Mode") is hardcoded HTML. But the label content could be dynamically set to show "Extracted from prompt" for pre-filled steps.

### LATENT-09: Review Table Has Infrastructure for Edit Links
**Evidence:** The review table (line 2727-2729) generates `<tr>` rows. Adding an "Edit" link/button per row that calls `showStep()` for that field's step number is trivial.

### LATENT-10: CSS Variables Enable Theming
**Evidence:** All colors are CSS custom properties (lines 16-38). A light theme is achievable by overriding these variables on a class toggle. The infrastructure is already there.

### LATENT-11: `form-hint` Class Available but Underused
**Evidence:** `.form-hint` (line 383-387) is styled but only used on 4 fields. Many fields (like Scenario Name, Inputs, Outputs) would benefit from contextual hints.

### LATENT-12: Checkbox/Radio Card Pattern is Fully Generic
**Evidence:** The `.checkbox-card` and `.radio-card` components (lines 389-507) are self-contained with their own click handlers (lines 3108-3127). Adding new option groups requires only HTML — the JS wiring is automatic via event delegation.

---

## D) 20 HIGH-VALUE ENHANCEMENTS (≤3 Lines of Code Each)

### ENH-01: Fix double-bullet in Hard Stops output
**Lines changed:** 1
**Location:** `floyd-agency.html:2814`
```javascript
// BEFORE:
prompt += '- ' + line.trim() + '\n';
// AFTER:
prompt += '- ' + line.trim().replace(/^[-*•]\s*/, '') + '\n';
```
**Impact:** Fixes every generated output from having `- - HALT...` formatting corruption.

---

### ENH-02: Fix double-bullet in Success Checks output
**Lines changed:** 1
**Location:** `floyd-agency.html:2818`
```javascript
// BEFORE:
prompt += '- ' + line.trim() + '\n';
// AFTER:
prompt += '- ' + line.trim().replace(/^[-*•]\s*/, '') + '\n';
```

---

### ENH-03: Strip leading colon from Objective extraction
**Lines changed:** 1
**Location:** `floyd-agency.html:2184`
```javascript
// BEFORE:
return { found: true, value: m[1].trim() };
// AFTER:
return { found: true, value: m[1].trim().replace(/^:\s*/, '') };
```
**Impact:** Fixes `Your mission: : Qualify inbound leads...` → `Your mission: Qualify inbound leads...` in every generated output.

---

### ENH-04: Pipe non-standard tools to `toolsCustom` during hydration
**Lines changed:** 3
**Location:** `floyd-agency.html:2422-2427` (replace the tools case)
```javascript
case "Tools":
  const rawTools = r.value.split(',').map(t => t.trim()).filter(Boolean);
  const customTools = [];
  state.tools = rawTools.filter(rt => {
    const exact = KNOWN_TOOLS.find(kt => kt.toLowerCase() === rt.toLowerCase());
    if (exact) return true;
    customTools.push(rt);
    return false;
  }).map(rt => KNOWN_TOOLS.find(kt => kt.toLowerCase() === rt.toLowerCase()));
  if (customTools.length) state.toolsCustom = customTools.join(', ');
  break;
```
*Slightly over 3 lines, but the core fix is 2 lines: filter into known vs custom, assign `state.toolsCustom`.*

---

### ENH-05: Add conditional step count to analysis summary
**Lines changed:** 3
**Location:** `floyd-agency.html:2383` (after the else block, before closing brace)
```javascript
const detectedMode = analysisResults.find(r => r.gate === 'Autonomy Mode' && r.found);
const detectedRisk = analysisResults.find(r => r.gate === 'Risk Level' && r.found);
const extraSteps = ((detectedMode && (detectedMode.value === 'B' || detectedMode.value === 'C')) ? 1 : 0) + ((detectedMode && (detectedMode.value === 'B' || detectedMode.value === 'C')) || (detectedRisk && detectedRisk.value === 'High') ? 1 : 0);
if (extraSteps > 0 && !skipAllIntake) summary.textContent += ' (' + extraSteps + ' additional setup steps for autonomous/high-risk mode.)';
```
**Impact:** User sees "2 gates require HIL. (2 additional setup steps for autonomous mode.)" — expectation matches reality.

---

### ENH-06: Negation-aware Autonomy Mode detection
**Lines changed:** 1
**Location:** `floyd-agency.html:2232`
```javascript
// BEFORE:
if (/autonomy.?mode\s*:?\s*c\b/i.test(text) || /\bfully\s+autonomous\b/.test(lower)) return { found: true, value: "C" };
// AFTER:
if (/autonomy.?mode\s*:?\s*c\b/i.test(text) || (/\bfully\s+autonomous\b/.test(lower) && !/\bnot\s+fully\s+autonomous\b/.test(lower))) return { found: true, value: "C" };
```
**Impact:** Prevents "NOT fully autonomous" from being detected as Mode C.

---

### ENH-07: Download output as `.md` file
**Lines changed:** 3
**Location:** Add after the copy button (line 1172), and add a `downloadOutput()` function:
```javascript
function downloadOutput() {
  const blob = new Blob([$('output-content').textContent], {type:'text/markdown'});
  Object.assign(document.createElement('a'), {href:URL.createObjectURL(blob), download: state.scenarioName.replace(/[^a-z0-9]/gi,'-')+'.md'}).click();
}
```
Plus one HTML button: `<button class="btn btn-secondary" onclick="downloadOutput()">Download .md</button>`

**Impact:** Users get a file they can commit, share, or import — not just clipboard.

---

### ENH-08: Preserve original prompt in state for output reference
**Lines changed:** 2
**Location:** `floyd-agency.html:2437` (in `proceedAfterAnalysis`) and `floyd-agency.html:2949` (in `generatePrompt`)
```javascript
// In proceedAfterAnalysis, after line 2437:
state.originalPrompt = document.getElementById('f-pastedPrompt').value.trim();

// In generatePrompt, before the final "---" line (2949):
if (state.originalPrompt) { prompt += '\n## 5. ORIGINAL PROMPT (Reference)\n\n```\n' + state.originalPrompt + '\n```\n\n'; }
```
**Impact:** The generated output includes the full original prompt, preserving all the richness the gate detectors missed.

---

### ENH-09: Flatten multiline values in markdown SOT table
**Lines changed:** 1
**Location:** Create a helper and use it in the table generation (lines 2767-2776)
```javascript
const flat = s => s.replace(/\n/g, ' ‖ ');
```
Then use `flat(state.objective)`, `flat(state.inputs)`, etc. in the table rows.

**Impact:** Fixes broken markdown tables from multiline field values.

---

### ENH-10: Keyboard Enter to advance wizard
**Lines changed:** 1
**Location:** Inside the `DOMContentLoaded` listener (line 3107):
```javascript
document.addEventListener('keydown', e => { if (e.key==='Enter' && !e.target.matches('textarea') && document.querySelector('#section-wizard.active')) wizardNext(); });
```
**Impact:** Power users can fly through the wizard with Enter key.

---

### ENH-11: Delete saved templates from dropdown
**Lines changed:** 3
**Location:** Add to the template selector section, after dropdown. Add function:
```javascript
function deleteSelectedTemplate() {
  const id = $('f-templateSelect').value; const t = getStoredTemplates().filter(t => t.id !== id);
  localStorage.setItem('floyd-agency-templates', JSON.stringify(t)); location.reload();
}
```
Plus one button in HTML.

**Impact:** Users can manage their saved templates instead of accumulating clutter.

---

### ENH-12: Auto-copy generated output to clipboard
**Lines changed:** 1
**Location:** `floyd-agency.html:2953` (end of `generatePrompt()`, after setting output content)
```javascript
setTimeout(copyToClipboard, 100);
```
**Impact:** Output is immediately on clipboard — no extra click needed.

---

### ENH-13: Add gate detectors for Heartbeat and Hooks (step 11/12)
**Lines changed:** 3 each (add to `GATE_DETECTORS` array and `STEP_MAP`)

For Heartbeat:
```javascript
{ gate: "State Store", detector: function(text) {
  const m = text.match(/(?:state\s*store|checkpoint|persistence|heartbeat)\s*:?\s*(.+)/i);
  return m ? { found: true, value: m[1].trim() } : { found: false, value: '' };
}}
```
Plus `STEP_MAP["State Store"] = 11;`

For Hooks:
```javascript
{ gate: "Hooks", detector: function(text) {
  const m = text.match(/(?:hooks?|safety\s*mechanisms?)\s*:?\s*([\s\S]*?)(?=\n##|\n---|$)/i);
  return m && m[1].trim().length > 5 ? { found: true, value: m[1].trim() } : { found: false, value: '' };
}}
```
Plus `STEP_MAP["Hooks"] = 12;`

**Impact:** Prompts specifying heartbeat/hooks can now satisfy those gates and skip steps 11/12 too. Fixes the core "all gates satisfied but forced through extra steps" issue.

---

### ENH-14: Escape quotes in YAML output
**Lines changed:** 1
**Location:** Add helper at top of `generatePrompt()`:
```javascript
const yesc = s => s.replace(/"/g, '\\"');
```
Then use `yesc(state.scenarioName)` etc. in YAML strings.

**Impact:** Prevents YAML syntax errors from user input containing quotes.

---

### ENH-15: Template preview on dropdown hover/select
**Lines changed:** 3
**Location:** After the template select element (line 819), add a preview div and wire it:
```html
<div id="template-preview" class="form-hint" style="margin-top:8px;max-height:100px;overflow:auto;font-family:var(--mono);font-size:0.75rem;white-space:pre-wrap;"></div>
```
```javascript
$('f-templateSelect').addEventListener('change', e => {
  const t = BUILT_IN_TEMPLATES.find(t=>t.id===e.target.value) || getStoredTemplates().find(t=>t.id===e.target.value);
  $('template-preview').textContent = t ? t.content.substring(0, 300) + '...' : '';
});
```
**Impact:** Users can preview template content before loading it.

---

### ENH-16: Add broader verb list to Objective fallback detector
**Lines changed:** 1
**Location:** `floyd-agency.html:2187`
```javascript
// BEFORE:
m = first30.match(/^(?:Deploy|Monitor|Analyze|Migrate|Generate|Build|Create|Fix|Test|Refactor|Automate|Configure|Audit|Scan|Validate|Verify|Extract|Transform|Process|Integrate|Synchronize)[\s\S]*?(?:\.\s|\n\n|$)/m);
// AFTER:
m = first30.match(/^(?:Deploy|Monitor|Analyze|Migrate|Generate|Build|Create|Fix|Test|Refactor|Automate|Configure|Audit|Scan|Validate|Verify|Extract|Transform|Process|Integrate|Synchronize|Implement|Design|Orchestrate|Plan|Research|Compile|Track|Manage|Execute|Coordinate|Evaluate|Optimize|Review|Maintain|Detect|Report|Schedule|Aggregate)[\s\S]*?(?:\.\s|\n\n|$)/m);
```
**Impact:** Catches more objective statements that start with common action verbs.

---

### ENH-17: Add drag-and-drop `.md` / `.txt` file support to paste area
**Lines changed:** 3
**Location:** Inside `DOMContentLoaded`:
```javascript
const ta = $('f-pastedPrompt');
ta.closest('.wizard-card').addEventListener('dragover', e => e.preventDefault());
ta.closest('.wizard-card').addEventListener('drop', e => { e.preventDefault(); const f=e.dataTransfer.files[0]; if(f) new FileReader().onload=ev=>{ta.value=ev.target.result}; new FileReader().readAsText(f); });
```
*(Needs slight restructuring for the FileReader callback, but the concept is 3 lines.)*

**Impact:** Users can drag a `.md` file onto the paste area instead of copy-pasting.

---

### ENH-18: Show extraction coverage percentage
**Lines changed:** 2
**Location:** In `analyzePastedPrompt()`, after line 2376:
```javascript
const extractedChars = analysisResults.filter(r=>r.found).reduce((sum,r) => sum + r.value.length, 0);
summary.textContent += ' (Extracted ' + extractedChars + ' of ' + text.length + ' chars — ' + Math.round(extractedChars/text.length*100) + '% coverage)';
```
**Impact:** Users can immediately see HOW MUCH of their prompt was captured. A 2000-char prompt with 200 chars extracted (10%) makes the quality problem visible.

---

### ENH-19: Pre-select hooks based on autonomy/risk during hydration
**Lines changed:** 3
**Location:** In `hydrateStateFromAnalysis()`, after the switch statement (line 2433):
```javascript
if (state.autonomyMode === 'C' || state.autonomyMode === 'B') state.hooks.push('Ralph-Wiggams Hook', 'Budget Hook');
if (state.riskLevel === 'High') { if (!state.hooks.includes('Safety Hook (HIL Diff)')) state.hooks.push('Safety Hook (HIL Diff)'); if (!state.hooks.includes('Escalation Hook')) state.hooks.push('Escalation Hook'); }
```
**Impact:** When a prompt specifies Mode C + High Risk, the hooks step comes pre-filled with sensible defaults instead of being blank.

---

### ENH-20: Make review table rows clickable to edit specific fields
**Lines changed:** 3
**Location:** In `showReview()`, modify the row generation (line 2727-2729):
```javascript
const stepForField = {'Scenario Name':1,'Objective':2,'Environment':3,'Autonomy Mode':4,'Risk Level':5,'Tools':6,'Inputs':7,'Expected Outputs':8,'Hard Stops':9,'Success Checks':10,'State Store':11,'Hooks':12};
$('review-table-body').innerHTML = rows.map(([k, v]) =>
  '<tr style="cursor:pointer" onclick="currentStepIndex=visibleSteps.indexOf(' + (stepForField[k]||0) + ');if(currentStepIndex>=0){showSection(\'section-wizard\');showStep();}"><td>' + k + '</td><td>' + v + ' <span style=&quot;color:var(--primary);font-size:0.75rem&quot;>edit</span></td></tr>'
).join('');
```
**Impact:** Users click directly on "Objective" in the review to jump to step 2, instead of "Edit Answers" → navigating manually.

---

## E) Completeness Matrix

| Item | Status | Evidence |
|------|--------|----------|
| BUG-01: Step-skipping failure (user's bug) | FOUND | Lines 2338-2350, 2440-2442, 2538-2563, 2662-2685. Root causes: (a) conditional steps 11/12 not covered by gate analysis, (b) syncStateFromDOM clobbers hydrated state, (c) all-gates-satisfied path skips heartbeat/hooks |
| BUG-02: Double-bullet formatting | FOUND | Lines 2812-2819 — `'- ' + line.trim()` where line already starts with `- ` |
| BUG-03: Custom tools dropped | FOUND | Lines 2421-2427 hydration vs 2558-2559 sync |
| BUG-04: Skip-all path loses heartbeat/hooks | FOUND | Lines 2440-2442, INITIAL_STATE has empty heartbeat/hooks |
| BUG-05: Misleading analysis summary | FOUND | Line 2383 — doesn't count conditional steps |
| BUG-06: YAML injection | FOUND | Lines 2824-2826 — unescaped quotes in YAML strings |
| BUG-07: Objective colon prefix | FOUND | Line 2182 — regex captures `: ` after `## OBJECTIVE` |
| BUG-08: Greedy input/output detectors | FOUND | Line 2288 — `inputs?:\s*` matches any context |
| BUG-09: Hard stops fallback scavenges globally | FOUND | Lines 2308-2314 — scans ALL lines, not just relevant sections |
| BUG-10: Scenario name truncation at hyphens | FOUND | Lines 2170-2171 |
| BUG-11: Environment detector early match | FOUND | Line 2207 |
| BUG-12: Dead legacy template code | FOUND | Lines 3044-3047 |
| BUG-13: `alert()` inconsistency | FOUND | Lines 3074, 3079, 3085, 2979 |
| BUG-14: No jump-to-step from review | FOUND | Lines 2732-2736 |
| BUG-15: Multiline values break markdown tables | FOUND | Lines 2767-2776 |
| BUG-16: `currentStepIndex` not remapped after recalculation | FOUND | Lines 2676-2684 |
| BUG-18: Autonomy detector ignores negation | FOUND | Lines 2232-2238 |
| BUG-19: Original prompt discarded in output | FOUND | Lines 2746-2954 |
| LATENT-01 through LATENT-12 | FOUND | See Section C |
| ENH-01 through ENH-20 | LISTED | See Section D |

---

## F) Priority Recommendations

### Must Fix (blocks the app from meeting its own promises)
1. **BUG-01** — The step-skipping / all-gates path. Fix requires: gate detectors for steps 11/12, heartbeat/hooks default population in the skip-all path, and accurate summary counts.
2. **BUG-02** — Double-bullet formatting (1-line fix each, ENH-01 and ENH-02)
3. **BUG-04** — All-gates path loses heartbeat/hooks
4. **BUG-07** — Objective colon prefix (1-line fix, ENH-03)
5. **BUG-15** — Multiline markdown table corruption (1-line fix, ENH-09)
6. **BUG-19** — Original prompt discarded (2-line fix, ENH-08)

### Should Fix (quality and data integrity)
7. **BUG-03** — Custom tools dropped (ENH-04)
8. **BUG-05** — Misleading summary count (ENH-05)
9. **BUG-06** — YAML injection (ENH-14)
10. **BUG-18** — Negation-blind autonomy detection (ENH-06)

### Nice to Fix (UX polish)
11. **BUG-13** — Replace `alert()` with inline errors
12. **BUG-14** — Jump-to-step from review (ENH-20)
13. **ENH-07** — Download as .md
14. **ENH-10** — Keyboard Enter navigation
15. **ENH-18** — Extraction coverage percentage
