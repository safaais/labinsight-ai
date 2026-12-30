"""
Small curated knowledge base for educational lab/test explanations.

Deliberately NOT a general medical corpus (per the original spec: "do not
build a huge medical knowledge base unnecessarily; prefer high-quality
sources"). Retrieval uses TF-IDF cosine similarity rather than an external
embeddings API, so this works fully offline with no additional API key.

Every returned passage carries a `source` field so the agent can tell the
user where the information came from, and the search function returns
nothing (rather than a weak guess) when similarity is too low.
"""
from __future__ import annotations

from dataclasses import dataclass

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

SIMILARITY_THRESHOLD = 0.12


@dataclass
class KnowledgeEntry:
    topic: str
    content: str
    source: str


# Curated, hand-written educational entries. In a real deployment these would
# be drawn from vetted sources (e.g. MedlinePlus, Lab Tests Online) with
# proper attribution and periodic review - kept short here for the MVP.
KNOWLEDGE_BASE: list[KnowledgeEntry] = [
    KnowledgeEntry(
        topic="Creatinine",
        content=(
            "Creatinine is a waste product from normal muscle activity, "
            "removed from the blood by the kidneys. Its level in blood is "
            "commonly used, alongside other tests, as one indicator of how "
            "well the kidneys are filtering waste, but it can be affected by "
            "muscle mass, hydration, and other factors as well."
        ),
        source="LabInsight AI curated reference (educational)",
    ),
    KnowledgeEntry(
        topic="BUN",
        content=(
            "Blood Urea Nitrogen (BUN) measures the amount of urea nitrogen, "
            "a waste product from protein breakdown, in the blood. It is "
            "often reviewed together with Creatinine, since both relate to "
            "how the kidneys clear waste from the bloodstream."
        ),
        source="LabInsight AI curated reference (educational)",
    ),
    KnowledgeEntry(
        topic="Sodium",
        content=(
            "Sodium is an electrolyte that helps regulate the amount of "
            "water in and around cells, and supports nerve and muscle "
            "function. Levels can be affected by hydration, diet, medications, "
            "and various organ systems."
        ),
        source="LabInsight AI curated reference (educational)",
    ),
    KnowledgeEntry(
        topic="Potassium",
        content=(
            "Potassium is an electrolyte important for heart and muscle "
            "function. Because both unusually high and unusually low levels "
            "can affect the heart, potassium results are generally reviewed "
            "carefully alongside other electrolytes."
        ),
        source="LabInsight AI curated reference (educational)",
    ),
    KnowledgeEntry(
        topic="Glucose",
        content=(
            "Glucose is the main sugar found in blood and the body's primary "
            "energy source. A single glucose value reflects blood sugar at "
            "the moment of the test and can be affected by recent food "
            "intake, timing, stress, and other factors."
        ),
        source="LabInsight AI curated reference (educational)",
    ),
    KnowledgeEntry(
        topic="Reference range",
        content=(
            "A reference range is the interval of values a laboratory "
            "considers typical for a healthy population, usually based on "
            "statistical distributions from a reference group. Ranges can "
            "differ between laboratories and instruments, which is why "
            "LabInsight AI always uses the range supplied with your result "
            "rather than a fixed built-in range."
        ),
        source="LabInsight AI curated reference (educational)",
    ),
    KnowledgeEntry(
        topic="Hemoglobin",
        content=(
            "Hemoglobin is a protein in red blood cells that carries oxygen "
            "from the lungs to the rest of the body and carries carbon "
            "dioxide back to the lungs. It's a core component of a Complete "
            "Blood Count (CBC)."
        ),
        source="LabInsight AI curated reference (educational)",
    ),
]

_vectorizer = TfidfVectorizer(stop_words="english")
_corpus = [f"{e.topic} {e.content}" for e in KNOWLEDGE_BASE]
_matrix = _vectorizer.fit_transform(_corpus)


def search(query: str, top_k: int = 2) -> list[KnowledgeEntry]:
    query_vec = _vectorizer.transform([query])
    similarities = cosine_similarity(query_vec, _matrix).flatten()

    ranked = sorted(zip(KNOWLEDGE_BASE, similarities), key=lambda x: x[1], reverse=True)
    results = [entry for entry, score in ranked[:top_k] if score >= SIMILARITY_THRESHOLD]
    return results
