# Prompt Extraction Methodology — Lessons from the NEXUS-SDLC Failure

A working reference for building resilient prompt analysis systems that handle arbitrary document formats, not just the ones you built your templates around.

---

## The Core Problem

The v2.1 gate detectors were regex patterns hardcoded against a single document shape:

```
## OBJECTIVE: verb phrase here
## TOOLS:
- Read Files
- Write Files
## HARD STOPS:
- HALT if X
- NEVER do Y
**Autonomy Mode:** B — Semi-Autonomous
```

When a production-quality prompt arrived using Roman numerals, inline labels, prose paragraphs, and domain-specific terminology (the NEXUS-SDLC MetaPrompt), every assumption broke:

| What the detector expected | What the prompt actually used |
|---------------------------|------------------------------|
| `## OBJECTIVE:` heading | `Executive Summary:` and `Core Vision:` |
| `- Read Files` checkbox names | `ESLint`, `Docker`, `Kubernetes`, `Pytest` |
| `- HALT if X` bullet lines | `"Agents are prohibited from..."` in prose |
| `## HARD STOPS` section | `VII. SMA INTERNAL CONSTRAINTS` |
| `**Autonomy Mode:** C` | `Initiative Levels: Level 4 (Autonomous Action with Logging)` |

The result: 5 of 12 gates found. The Scenario Name detector consumed half the document via `([^\n]+)` on collapsed whitespace. Coverage reported 107% because extracted values overlapped.

---

## Three-Tier Extraction Architecture

The fix is not "better regex." It's a tiered architecture where each tier handles a different class of prompt.

### Tier 1: Structural Detection (Current v2.1 — Regex)

**When it works:** Prompts that use the expected heading format (`## SECTION`, bullet lists, `**Key:** Value` metadata).

**When it fails:** Any format that deviates — Roman numerals, numbered sections, prose, YAML frontmatter, nested agent definitions.

**Role in the architecture:** First-pass fast scan. If a prompt matches the expected template shape, Tier 1 handles it entirely with zero latency. This covers the 20 built-in templates and any user prompts that follow the same conventions.

**Keep it because:** It's instant, zero-dependency, and perfect for the happy path.

### Tier 2: Semantic Heuristic Scoring (The index.html Engine — Vanilla JS)

**When it works:** Unstructured prompts where intent lives in keyword clusters rather than formatting. Handles Roman numerals, prose constraints, arbitrary section labels.

**How it works:**
1. **Chunk** the document at paragraph boundaries (double newlines, heading markers, numeral prefixes)
2. **Score** each chunk against keyword intent clusters (e.g., Hard Stops cluster: `["must not", "never", "halt", "forbidden", "prohibited", "stop"]`)
3. **Select** the highest-scoring chunk per gate
4. **Truncate** to a character limit to prevent one gate from swallowing the document

**Key design decisions:**
- No anchoring to line positions (`^`, `$`) — chunks are scored by content density
- No assumption about bullet format — prose sentences containing constraint keywords score equally
- Tool detection scans the entire document for known names rather than requiring a `## TOOLS` section
- Character-limited extraction prevents the 107% coverage bug

**Limitations:** Keyword clusters are still handcrafted. A chunk about "database performance validation" might score high on both "State Store" (database) and "Success Checks" (validation) — ambiguity is resolved by which cluster scores higher, not by true understanding.

### Tier 3: NLP Vector Embeddings (Python Backend — spaCy + sentence-transformers)

**When it works:** Any document format. Handles synonyms, paraphrasing, domain jargon, and implicit intent that no keyword list would catch.

**How it works:**
1. **Sentence segmentation** via spaCy's dependency parser (not regex `split`)
2. **Embed** each sentence into a vector using `all-MiniLM-L6-v2`
3. **Compare** against pre-computed centroid vectors for each gate (e.g., the Hard Stops centroid is the embedding of: "constraints, what the agent must not do, forbidden actions, halt conditions")
4. **Threshold** at cosine similarity > 0.65 to claim a match
5. **NER extraction** for Tools — identify `ORG`/`PRODUCT` entities rather than string-matching a fixed list

**Architecture:**
```
Browser (index.html)
    │
    │  POST /api/analyze  { raw_text: "..." }
    │
    ▼
FastAPI Server (main.py)
    │
    ├── nlp_engine.py (SemanticExtractor class)
    │     ├── spaCy: sentence boundaries + NER
    │     └── sentence-transformers: cosine similarity
    │
    ├── models.py (Pydantic schemas)
    │     ├── PromptInput(raw_text: str)
    │     └── AnalysisResponse(results: List[GateResult])
    │
    └── lifespan context manager
          └── Load models ONCE at startup into app.state
```

**Requirements:**
```
fastapi>=0.104
uvicorn>=0.24
pydantic>=2.0
spacy>=3.7
sentence-transformers>=2.2
```

Plus: `python -m spacy download en_core_web_sm`

---

## Decision Matrix: Which Tier to Use

```
Input arrives
    │
    ├─ Has ## headings + bullet lists + **Key:** metadata?
    │     YES → Tier 1 (regex, instant, client-side)
    │
    ├─ Has identifiable section boundaries + keyword-rich prose?
    │     YES → Tier 2 (semantic scoring, client-side)
    │
    └─ Freeform prose, jargon-heavy, no structural cues?
          YES → Tier 3 (NLP embeddings, server-side)
```

In practice, you can run Tier 1 first. If it gets < 60% gate coverage, fall through to Tier 2. If Tier 2 gets < 60%, call the Tier 3 API. This cascading approach keeps the common case fast and only invokes the heavy machinery when needed.

---

## Implementation Strategy

### Phase 1: Current State (Shipped)
- `floyd-agency.html` — Tier 1 regex detectors (20 built-in templates, markdown-formatted prompts)
- `index.html` — Tier 2 semantic heuristic engine (standalone proof-of-concept)

### Phase 2: Unified Client (Merge Tier 1 + Tier 2)
Integrate the `SemanticEngine` class into `floyd-agency.html` as a fallback. When the regex detectors return < 60% coverage, automatically re-run with the semantic scorer. This is a pure client-side change — no backend needed.

### Phase 3: Python Backend (Add Tier 3)
Build the FastAPI server per the reference architecture below. The frontend detects low coverage from Tiers 1+2 and offers: "Low extraction confidence. Run deep semantic analysis?" which sends the prompt to `/api/analyze`.

### Phase 4: Adaptive Learning
The Python backend logs which gate centroids matched and at what similarity scores. Over time, these logs reveal which centroid phrases need tuning. The centroids evolve from handcrafted phrases to data-driven averages of successfully extracted content.

---

## Python Backend Reference Architecture

### main.py
```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from models import PromptInput, AnalysisResponse
from nlp_engine import SemanticExtractor

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load models ONCE at startup — not per-request
    app.state.extractor = SemanticExtractor()
    yield

app = FastAPI(lifespan=lifespan)

@app.post("/api/analyze", response_model=AnalysisResponse)
async def analyze(payload: PromptInput):
    results = app.state.extractor.extract(payload.raw_text)
    return AnalysisResponse(results=results)

# Serve the HTML frontend
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def root():
    return FileResponse("static/index.html")
```

### nlp_engine.py
```python
import spacy
from sentence_transformers import SentenceTransformer, util
from models import GateResult

class SemanticExtractor:
    # Gate centroid definitions — the "meaning" of each gate
    CENTROIDS = {
        "Scenario Name": "The name, codename, or title of this agent or project.",
        "Objective": "The primary goal, mission, or purpose this agent must accomplish.",
        "Environment": "The runtime platform: Docker, cloud, CLI, CI/CD, serverless.",
        "Autonomy Mode": "How much independence the agent has: human approval, semi-auto, full auto.",
        "Risk Level": "The blast radius and danger level: read-only, staging writes, production mutations.",
        "Tools": "Software tools, libraries, APIs, and capabilities the agent can use.",
        "Inputs": "What data, files, or context the agent receives when it starts.",
        "Outputs": "What the agent must produce: reports, code, notifications, deployments.",
        "Hard Stops": "Conditions that must immediately halt execution: budget limits, forbidden actions.",
        "Success Checks": "How to verify the agent completed its mission: test results, file existence.",
        "State Store": "Where persistent state is stored: database, JSON, Redis, checkpoint files.",
        "Hooks": "Safety mechanisms: loop detection, budget caps, escalation triggers, diff review.",
    }

    def __init__(self):
        self.nlp = spacy.load("en_core_web_sm")
        self.model = SentenceTransformer("all-MiniLM-L6-v2")
        # Pre-compute centroid embeddings
        self.centroid_embeddings = {
            gate: self.model.encode(desc, convert_to_tensor=True)
            for gate, desc in self.CENTROIDS.items()
        }

    def extract(self, text: str) -> list[GateResult]:
        doc = self.nlp(text)
        sentences = [sent.text.strip() for sent in doc.sents if len(sent.text.strip()) > 20]
        if not sentences:
            return [GateResult(gate=g, found=False, value="") for g in self.CENTROIDS]

        sentence_embeddings = self.model.encode(sentences, convert_to_tensor=True)
        results = []

        for gate, centroid_emb in self.centroid_embeddings.items():
            similarities = util.cos_sim(centroid_emb, sentence_embeddings)[0]
            max_idx = similarities.argmax().item()
            max_score = similarities[max_idx].item()

            if max_score > 0.45:
                value = sentences[max_idx][:250]
                results.append(GateResult(gate=gate, found=True, value=value))
            else:
                results.append(GateResult(gate=gate, found=False, value=""))

        return results
```

### models.py
```python
from pydantic import BaseModel, Field

class PromptInput(BaseModel):
    raw_text: str = Field(..., min_length=10)

class GateResult(BaseModel):
    gate: str
    found: bool
    value: str

class AnalysisResponse(BaseModel):
    results: list[GateResult]
```

### requirements.txt
```
fastapi>=0.104
uvicorn>=0.24
pydantic>=2.0
spacy>=3.7
sentence-transformers>=2.2
```

### Frontend fetch snippet (replaces JS SemanticEngine when backend is available)
```javascript
async function analyzeViaBackend(text) {
  try {
    const resp = await fetch('/api/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ raw_text: text })
    });
    if (!resp.ok) throw new Error('Backend unavailable');
    const data = await resp.json();
    return data.results; // Array of { gate, found, value }
  } catch (e) {
    console.warn('Tier 3 unavailable, falling back to client-side:', e);
    return null; // Caller falls back to Tier 2
  }
}
```

---

## Anti-Patterns Exposed by the NEXUS-SDLC Failure

### 1. Anchoring to Format Instead of Intent
**Bad:** `text.match(/## HARD STOPS/)` — fails if the heading says "VII. CONSTRAINTS"
**Good:** Score chunks for constraint-intent keywords regardless of heading format

### 2. Greedy Unbounded Capture
**Bad:** `([^\n]+)` on text with collapsed whitespace — swallows entire document
**Good:** Truncate all extractions to a character limit; never capture "to end of line" without a ceiling

### 3. Overlapping Extraction Without Deduplication
**Bad:** Sum all `value.length` for coverage — one gate's extraction overlaps another's, producing >100%
**Good:** Either deduplicate character ranges, or cap coverage at 100%, or track unique character positions

### 4. Fixed Tool Vocabulary
**Bad:** Only match 8 abstract names ("Read Files", "Write Files")
**Good:** Maintain a broad vocabulary AND scan for NER-detected tool/product entities

### 5. Treating Detection as Binary
**Bad:** A gate is either FOUND (any match, however weak) or MISSING
**Good:** Return a confidence score per gate; let the UI show "Low Confidence" vs "High Confidence" vs "Missing"

---

## HDL (High-Density Language) Prompt Characteristics

The NEXUS-SDLC prompt is an example of an HDL prompt — maximum semantic content per character, minimal formatting redundancy. HDL prompts share these traits:

| Trait | Impact on Detection |
|-------|-------------------|
| No markdown headings | Regex anchored to `##` fails completely |
| Inline metadata | `Input:` appears mid-paragraph, not as a section label |
| Domain jargon | "Sentient Knowledge Nexus", "Chain-of-Logic prompting" — no generic keyword match |
| Mathematical notation | `$O(n)$`, `$TestStatus == FAIL$` — regex can misparse |
| Compressed structure | Sections flow without double-newline breaks — chunking fails |
| Nested agent definitions | Each agent has its own Input/Output — flat extraction grabs wrong one |
| Self-referential constraints | "This prompt uses high-density semantic tokens" — meta-commentary |

**Methodology for HDL prompts:**
1. **Don't chunk by whitespace** — chunk by semantic shift (topic change detection)
2. **Expand the keyword vocabulary** per gate to include domain synonyms
3. **Use the full document as context** for each gate, not isolated blocks
4. **Prefer the Python Tier 3 path** — cosine similarity handles synonyms that keyword lists miss
5. **Accept partial extraction** — HDL prompts pack so much information that gate boundaries blur; extract the best-matching passage and flag confidence level rather than forcing a binary FOUND/MISSING

---

## File Manifest

```
FLOYD _THE_AGENCY/
  floyd-agency.html     # Tier 1: Regex-based extraction (v2.1, production)
  index.html            # Tier 2: Semantic heuristic engine (proof-of-concept)
  METHODOLOGY.md        # This file — extraction architecture and lessons learned
  ARCHITECTURE.md       # Application internals for floyd-agency.html
  ASSESSMENT.md         # DeepCode audit that led to v2.1
  README.md             # Public-facing documentation
  CHANGELOG.md          # Version history
  CONTRIBUTING.md       # Contributor guidelines
  LICENSE               # MIT
```
