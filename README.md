# FLOYD Agency v2.1 — The Multi-Prompt Orchestrator

**FLOYD Agency** is a zero-dependency, single-file HTML application that transforms loose prompt ideas into deterministic, production-grade agentic workflow blueprints. It works entirely offline in your browser — no API keys, no backend, no telemetry.

You paste a prompt (or pick a template), and The Agency dissects it through a 12-gate analysis pipeline, extracts structured values, skips intake steps for fields already covered, and generates a complete blueprint you can drop straight into Claude Code, GitHub Actions, Docker, or any LLM orchestration layer.

---

## Quick Start

1. Open `floyd-agency.html` in any modern browser.
2. Click **Select Template** to browse 20 built-in templates, or **Paste Prompt** to analyze your own.
3. The gate analyzer identifies what your prompt already covers and what's missing.
4. Fill only the missing fields in the wizard.
5. Click **Generate Anvil** to produce your blueprint.
6. Copy, download as `.md`, or save as a reusable template.

No install. No build step. No dependencies.

---

## Features

### Core Workflow
- **12-Gate Analysis Engine** — Regex-based detectors extract Scenario Name, Objective, Environment, Autonomy Mode, Risk Level, Tools, Inputs, Outputs, Hard Stops, Success Checks, State Store, and Hooks from any pasted prompt
- **Smart Step Skipping** — Only shows wizard steps for gates the analyzer couldn't satisfy. A prompt covering 10 of 12 gates means you fill only 2 fields.
- **All-Gates Fast Path** — When every required gate is satisfied, the wizard is skipped entirely and output generates instantly.
- **Conditional Steps** — Steps 11 (Heartbeat/State Store) and 12 (Hooks) only appear when Autonomy Mode B/C or High Risk is detected. Non-applicable gates display as "N/A" in the analysis.
- **Extraction Coverage Metric** — Shows what percentage of your prompt's content was captured by the gate detectors so you can judge extraction quality at a glance.

### Template Library (20 Built-In)

**Solo Developer Business (10)**
| Template | Description |
|----------|-------------|
| Solo Lead Qualifier | Lead scoring, research, outreach drafting |
| Content Marketing Pipeline | Blog, social threads, newsletter from one topic |
| CRM Data Hygiene Agent | Deduplicate, enrich, and clean CRM records |
| Product Launch Choreographer | Launch timeline, channel copy, analytics setup |
| Customer Onboarding Automator | Welcome sequences, checklists, churn signals |
| Competitive Intelligence Monitor | Track competitors, weekly briefs, threat matrix |
| Weekly Business Review Generator | Metrics, wins, blockers, priorities |
| Invoice and Payment Tracker | Cash flow, aging, overdue alerts |
| Social Proof Collector | Testimonials, case studies, review requests |
| Solo Productivity Planner | Eisenhower matrix, time-blocking, wellness |

**Trending Agentic Workflows (10)**
| Template | Description |
|----------|-------------|
| Claw-Style Personal Agent | Local-first agent with messaging + filesystem |
| Ralph Wiggum Autonomous Loop | Iterative coding agent with success criteria |
| Multi-Agent Orchestrator | Parallel agents in Git worktrees |
| Agent Skills Package | Vercel SKILL.md spec portable packages |
| Beads + Gas Town | Git-backed memory + parallel orchestration |
| Sub-Agent Architecture | Specialized instances with isolated contexts |
| Autonomous PR Machine | Jira spec to deployed PR pipeline |
| Self-Correcting CI/CD Agent | Auto-fix failing builds iteratively |
| Agentic QA / Testing | AI-designed tests + mutation testing |
| Spec-Driven Development | WRAP-framework specs driving implementation |

### User Template Management
- **Prompt Loader** — Save custom prompts as reusable templates stored in `localStorage`
- **Template Preview** — See the first 400 characters of any template before loading it
- **Delete Templates** — Remove saved user templates from the dropdown
- **Save Output as Template** — Turn any generated blueprint back into a loadable template

### Output Quality
- **4-Section Blueprint** — Intake Summary (SOT table), Deterministic Prompt Pack (system prompt), Agent Spec (YAML config), and Workflow Spec (directory structure, heartbeat, rollback)
- **Original Prompt Preserved** — Section 5 includes the full original prompt as reference so no context is lost
- **YAML-Safe Output** — Quotes in user input are escaped for valid YAML
- **Clean Markdown Tables** — Multiline values are flattened so the SOT table renders correctly everywhere
- **No Double-Bullets** — Extracted bullet lists are normalized before output generation

### UX Enhancements
- **Keyboard Navigation** — Press Enter to advance through wizard steps (textareas excluded)
- **Drag-and-Drop** — Drop a `.md` or `.txt` file onto the paste area instead of copy-pasting
- **Clickable Review Rows** — Click any field in the review table to jump directly to that wizard step
- **Auto-Copy** — Generated output is copied to clipboard automatically
- **Download as .md** — One-click download of the generated blueprint
- **Smart Hook Pre-Selection** — Autonomous/high-risk modes auto-select appropriate safety hooks

---

## How the Gate Analysis Works

When you paste a prompt, The Agency runs 12 regex-based detectors against the text:

| Gate | What It Looks For |
|------|-------------------|
| Scenario Name | `# ROLE:`, `## TITLE:`, `name:`, or the first line before an em-dash |
| Objective | `## OBJECTIVE`, `## MISSION`, `## GOAL`, or action-verb-leading paragraphs |
| Environment | `**Environment:**`, keyword matching (Docker, Claude Code, GitHub Actions, etc.) |
| Autonomy Mode | `Autonomy Mode: A/B/C`, "fully autonomous", "semi-autonomous", "human-in-the-loop" (negation-aware) |
| Risk Level | `**Risk Level:**`, "low/medium/high risk", "read-only", "blast radius", "production writes" (negation-aware) |
| Tools | `## TOOLS` section bullets, or known tool names anywhere in bullet lists |
| Inputs | `## INPUT` section or start-of-line `inputs:` labels |
| Outputs | `## OUTPUT` section or start-of-line `outputs:` labels |
| Hard Stops | `## HARD STOPS` section, or scoped fallback scanning for HALT/MUST NOT/NEVER lines |
| Success Checks | `## SUCCESS CHECKS` section, or scoped fallback for verify/validate/check lines |
| State Store | `state store:`, `checkpoint store:`, or mentions of JSON, SQLite, Redis, Supabase |
| Hooks | `## HOOKS` section, or keyword detection for Ralph-Wiggams, Budget, Safety, Escalation |

Gates 11-12 (State Store, Hooks) are **conditional** — they only appear as required when the detected Autonomy Mode is B or C, or Risk Level is High. Otherwise they show as "N/A".

---

## Generated Output Structure

```
## 1. INTAKE SUMMARY (SOT)         — Markdown table of all field values
## 2. DETERMINISTIC PROMPT PACK     — Ready-to-use system prompt with reasoning chain
## 3. AGENT SPEC (Config-Ready)     — YAML with permissions, state store, hooks
## 4. WORKFLOW SPEC — The Anvil     — Directory structure, heartbeat, rollback strategy
## 5. ORIGINAL PROMPT (Reference)   — Full original prompt preserved for context
```

---

## Browser Support

Any modern browser with JavaScript enabled:
- Chrome/Edge 80+
- Firefox 78+
- Safari 14+

No build tools, frameworks, or package managers required. The entire application is a single HTML file.

---

## File Structure

```
FLOYD _THE_AGENCY/
  floyd-agency.html     # The complete application (single file)
  README.md             # This file
  CHANGELOG.md          # Version history
  CONTRIBUTING.md       # How to contribute
  ARCHITECTURE.md       # Technical internals
  ASSESSMENT.md         # v2.1 DeepCode audit report
  LICENSE               # MIT License
```

---

## Data Privacy

- **Zero network calls** — The app makes no HTTP requests, sends no telemetry, loads no analytics
- **localStorage only** — User-created templates are stored in the browser's localStorage under the key `floyd-agency-templates`. No cookies, no server-side storage.
- **No external dependencies** — Only two Google Fonts are loaded (Inter, JetBrains Mono). The app functions fully offline after first load (fonts will fall back to system fonts).

---

## License

MIT License. See [LICENSE](LICENSE) for details.
