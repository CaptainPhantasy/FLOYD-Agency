"""
Tier 3 Semantic Extraction Engine
Uses spaCy for sentence segmentation + NER, and sentence-transformers for
cosine similarity against pre-defined gate centroid embeddings.
"""

import spacy
from sentence_transformers import SentenceTransformer, util
from models import GateResult


class SemanticExtractor:
    """Extracts structured gate data from unstructured prompts using NLP vector embeddings."""

    # Each centroid is a natural-language description of what that gate means.
    # The model embeds these once at startup; incoming sentences are compared against them.
    CENTROIDS = {
        "Scenario Name": (
            "The name, codename, title, or identifier of this agent, project, or system."
        ),
        "Objective": (
            "The primary goal, mission, purpose, or objective this system must accomplish. "
            "What it automates, builds, or delivers end-to-end."
        ),
        "Environment": (
            "The runtime platform or deployment target: Docker, Kubernetes, cloud, CLI, "
            "CI/CD pipeline, GitHub Actions, serverless, local machine."
        ),
        "Autonomy Mode": (
            "How much independence the agent has. Whether it requires human approval, "
            "operates semi-autonomously, or runs fully autonomous without intervention."
        ),
        "Risk Level": (
            "The blast radius and danger level of the agent's actions. Read-only analysis "
            "versus staging writes versus production mutations and irreversible operations."
        ),
        "Tools": (
            "Software tools, libraries, frameworks, APIs, CLIs, and technical capabilities "
            "the agent can use. Docker, ESLint, Pytest, Snyk, GitHub, databases, shells."
        ),
        "Inputs": (
            "What data, files, forms, configurations, or context the agent receives "
            "when it starts. The raw materials it works with."
        ),
        "Outputs": (
            "What the agent must produce when finished: reports, code, deployments, "
            "notifications, artifacts, test results, documentation."
        ),
        "Hard Stops": (
            "Conditions that must immediately halt execution. Forbidden actions, budget "
            "limits, security boundaries, things the agent must never do."
        ),
        "Success Checks": (
            "How to verify the agent completed its mission. Test pass rates, coverage "
            "thresholds, file existence checks, health checks, validation criteria."
        ),
        "State Store": (
            "Where persistent state, checkpoints, or memory is stored between runs. "
            "PostgreSQL, Redis, SQLite, JSON files, Notion, Supabase."
        ),
        "Hooks": (
            "Safety mechanisms and monitoring hooks: loop detection, budget enforcement, "
            "escalation triggers, diff review before writes, heartbeat checks."
        ),
    }

    # Similarity thresholds
    HIGH_CONFIDENCE = 0.55
    LOW_CONFIDENCE = 0.40

    def __init__(self):
        print("[NLP Engine] Loading spaCy model...")
        self.nlp = spacy.load("en_core_web_sm")
        print("[NLP Engine] Loading sentence-transformers model...")
        self.model = SentenceTransformer("all-MiniLM-L6-v2")
        print("[NLP Engine] Pre-computing gate centroid embeddings...")
        self.centroid_embeddings = {
            gate: self.model.encode(desc, convert_to_tensor=True)
            for gate, desc in self.CENTROIDS.items()
        }
        print(f"[NLP Engine] Ready. {len(self.CENTROIDS)} gate centroids loaded.")

    def _segment(self, text: str) -> list[str]:
        """Split text into meaningful chunks using spaCy sentence boundaries."""
        doc = self.nlp(text)
        sentences = []
        for sent in doc.sents:
            cleaned = sent.text.strip()
            if len(cleaned) > 20:
                sentences.append(cleaned)
        return sentences

    def _extract_entities(self, text: str) -> dict[str, list[str]]:
        """Extract named entities grouped by label."""
        doc = self.nlp(text)
        entities: dict[str, list[str]] = {}
        for ent in doc.ents:
            label = ent.label_
            if label not in entities:
                entities[label] = []
            if ent.text not in entities[label]:
                entities[label].append(ent.text)
        return entities

    def extract(self, text: str) -> list[GateResult]:
        """Run the full extraction pipeline against all gate centroids."""
        sentences = self._segment(text)

        if not sentences:
            return [
                GateResult(gate=g, found=False, value="", confidence=0.0)
                for g in self.CENTROIDS
            ]

        # Embed all sentences in one batch for efficiency
        sentence_embeddings = self.model.encode(sentences, convert_to_tensor=True)

        # Also extract NER for supplementary tool/entity detection
        entities = self._extract_entities(text)

        results = []
        used_indices: set[int] = set()  # Track which sentences are already claimed

        # Score each gate against all sentences
        gate_scores: list[tuple[str, int, float]] = []
        for gate, centroid_emb in self.centroid_embeddings.items():
            similarities = util.cos_sim(centroid_emb, sentence_embeddings)[0]
            max_idx = similarities.argmax().item()
            max_score = similarities[max_idx].item()
            gate_scores.append((gate, max_idx, max_score))

        # Sort by confidence descending so highest-confidence gates claim sentences first
        gate_scores.sort(key=lambda x: x[2], reverse=True)

        # Assign sentences to gates, preferring diversity (avoid one sentence claimed by all)
        gate_assignments: dict[str, tuple[int, float]] = {}
        for gate, best_idx, best_score in gate_scores:
            if best_idx not in used_indices:
                gate_assignments[gate] = (best_idx, best_score)
                used_indices.add(best_idx)
            else:
                # Best sentence already claimed — find next best unclaimed
                similarities = util.cos_sim(
                    self.centroid_embeddings[gate], sentence_embeddings
                )[0]
                sorted_indices = similarities.argsort(descending=True)
                assigned = False
                for idx in sorted_indices:
                    idx_val = idx.item()
                    score_val = similarities[idx_val].item()
                    if idx_val not in used_indices and score_val > self.LOW_CONFIDENCE:
                        gate_assignments[gate] = (idx_val, score_val)
                        used_indices.add(idx_val)
                        assigned = True
                        break
                if not assigned:
                    # Fall back to the best match even if claimed
                    gate_assignments[gate] = (best_idx, best_score)

        # Build results
        for gate in self.CENTROIDS:
            if gate in gate_assignments:
                idx, score = gate_assignments[gate]
                value = sentences[idx][:300]

                # Special handling: enrich Tools gate with NER entities
                if gate == "Tools":
                    ner_tools = []
                    for label in ("ORG", "PRODUCT", "GPE"):
                        ner_tools.extend(entities.get(label, []))
                    if ner_tools:
                        ner_str = ", ".join(set(ner_tools))
                        value = f"{value} [NER detected: {ner_str}]"

                found = score >= self.LOW_CONFIDENCE
                results.append(GateResult(
                    gate=gate,
                    found=found,
                    value=value if found else "",
                    confidence=round(score, 3),
                ))
            else:
                results.append(GateResult(
                    gate=gate, found=False, value="", confidence=0.0
                ))

        return results
