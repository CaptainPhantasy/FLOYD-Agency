# Contributing to FLOYD Agency

FLOYD Agency is a single-file HTML application. All code — CSS, HTML, and JavaScript — lives in `floyd-agency.html`. This makes contributing straightforward but requires attention to structure.

---

## Development Setup

1. Clone the repository.
2. Open `floyd-agency.html` in a browser. That's it.

There are no build tools, no package managers, and no transpilation. You edit the file, refresh the browser, and see changes immediately.

For testing with browser automation or localhost-based tools:
```bash
python3 -m http.server 8899
# Open http://localhost:8899/floyd-agency.html
```

---

## File Structure

The single HTML file is organized into clearly delimited sections:

```
Lines     Section
──────    ──────────────────────────────
1-9       DOCTYPE, head, meta, fonts
10-810    CSS (custom properties, components, utilities)
811-1271  HTML body (hero, template selector, paste prompt, wizard,
          review, output, prompt loader modal)
1272-3532 JavaScript
  1278-1295   INITIAL_STATE
  1298-2193   BUILT_IN_TEMPLATES (20 templates)
  2195-2216   State variables, ALL_STEPS, STEP_MAP
  2218-2450   GATE_DETECTORS (12 detectors)
  2452-2466   computeVisibleSteps()
  2468-2537   analyzePastedPrompt()
  2539-2621   hydrateStateFromAnalysis()
  2623-2649   proceedAfterAnalysis()
  2651-2733   Validators (steps 1-12)
  2734-2860   DOM helpers, state sync, progress bar, showStep
  2860-2902   wizardNext(), wizardBack()
  2904-2975   showReview(), jumpToStep(), editFromReview()
  2976-3210   generatePrompt()
  3212-3268   Copy, reset, section navigation
  3269-3408   Template management (load, save, delete, prompt loader)
  3410-3531   DOMContentLoaded (event listeners, dropdown population)
3533-3536 Closing tags
```

---

## How to Add a New Built-In Template

1. Open `floyd-agency.html` and locate the `BUILT_IN_TEMPLATES` array (around line 1298).

2. Add a new object following this structure:
```javascript
{
  id: 'your-template-id',           // lowercase, hyphens only
  name: 'Your Template Name',
  description: 'One-line description for the dropdown',
  content: `# ROLE: Your Agent Name — Subtitle

## OBJECTIVE: What the agent does (start with a verb).

## TOOLS:
- Read Files
- Write Files

## INPUT:
- What the agent receives

## OUTPUT:
- What the agent produces

## HARD STOPS:
- HALT conditions
- NEVER do X

## SUCCESS CHECKS:
- Verification criteria

**Autonomy Mode:** B — Semi-Autonomous
**Risk Level:** Medium
**Environment:** Docker`
}
```

3. The template will automatically appear in the dropdown. If you add it to positions 0-9, it goes in the "Solo Developer Business" optgroup. Positions 10-19 go in "Trending Agentic Workflows".

4. To add a new optgroup category, modify the `DOMContentLoaded` listener where `builtinGroup` and `trendingGroup` are created.

**Best practice:** Structure your template content to match the gate detector patterns (use `## OBJECTIVE:`, `## TOOLS:`, `## HARD STOPS:`, etc.) so the analyzer achieves maximum extraction when users load it.

---

## How to Add a New Gate Detector

1. Locate the `GATE_DETECTORS` array (around line 2218).

2. Add a new detector object:
```javascript
{
  gate: "Your Gate Name",
  detector: function(text) {
    // Return { found: true, value: "extracted text" } or { found: false, value: '' }
    const m = text.match(/your-regex-pattern/i);
    if (m && m[1].trim().length > 5) {
      return { found: true, value: m[1].trim() };
    }
    return { found: false, value: '' };
  }
}
```

3. Add the corresponding entry to `STEP_MAP`:
```javascript
"Your Gate Name": 13  // next available step number
```

4. Add a wizard step panel in the HTML:
```html
<div class="step-panel" data-step="13">
  <div class="step-label">Step 13</div>
  <div class="step-title">Your Gate Title</div>
  <!-- form fields -->
</div>
```

5. Add a validator in the `validators` object:
```javascript
13: () => {
  if (!state.yourField) return { yourField: 'Required.' };
  return null;
}
```

6. Update `hydrateStateFromAnalysis()` with a case for your gate name.

7. If the gate is conditional (like State Store / Hooks), update `computeVisibleSteps()` to add it only when needed, and update `analyzePastedPrompt()` to mark it with `r.required = yourCondition`.

---

## Code Style

- **No frameworks, no build tools.** Keep it vanilla JS/CSS/HTML.
- **CSS custom properties** for all colors. Add new ones to the `:root` block.
- **`esc()` for user content in HTML.** Always use the `esc()` function when inserting user-supplied values into DOM via `innerHTML`.
- **`yesc()` for YAML strings.** Use when embedding user input in generated YAML output.
- **`flat()` for markdown tables.** Use when a value might contain newlines that would break table formatting.
- **Comment gates with their detector name** so `Ctrl+F` for a gate name finds both the detector and the hydration case.

---

## Testing

There is no automated test suite (the app is a single HTML file). Smoke testing is done via:

1. **Static validation:**
```bash
# Extract JS and check syntax
python3 -c "
import re
with open('floyd-agency.html') as f: content = f.read()
m = re.search(r'<script>(.*?)</script>', content, re.DOTALL)
with open('/tmp/test.js','w') as f: f.write(m.group(1))
" && node --check /tmp/test.js
```

2. **Browser testing:** Open in Chrome, test all three paths:
   - Template Select → Load → Analyze → Generate
   - Paste Prompt (partial gates) → Wizard → Generate
   - Paste Prompt (all gates) → Skip-to-Output

3. **Console error check:** Open DevTools → Console → verify zero errors across all paths.

---

## Pull Request Checklist

Before submitting a PR:

- [ ] `node --check` passes on the extracted JS
- [ ] HTML tag balance is correct (no unclosed tags)
- [ ] All `onclick` handlers reference defined functions
- [ ] All `$('id')` / `getElementById('id')` references match HTML `id` attributes
- [ ] Tested all three workflow paths in a browser
- [ ] Zero console errors
- [ ] CHANGELOG.md updated with your changes
- [ ] No `alert()` calls (use inline error elements instead)
- [ ] User-facing strings don't contain raw HTML (use `esc()`)

---

## Reporting Issues

Open an issue with:
- Browser and version
- Steps to reproduce
- Expected vs actual behavior
- The prompt text you pasted (if applicable) — this helps reproduce gate detection issues
