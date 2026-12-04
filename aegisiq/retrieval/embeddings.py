"""retrieval/embeddings.py - optional semantic attack/similarity helper behind GUARD_SEMANTIC=true."""

from pathlib import Path
from aegisiq.core.config import BASE_DIR, GUARD_SEMANTIC
from aegisiq.core.logging import get_logger

SEEDS_PATH = BASE_DIR / "aegisiq" / "security" / "attack_seeds.txt"
logger = get_logger("aegisiq.embeddings")
_MODEL = None
_SEED_VECTORS = None


def _load_model_and_seeds():
    global _MODEL, _SEED_VECTORS
    if _MODEL is not None:
        return _MODEL, _SEED_VECTORS
    from sentence_transformers import SentenceTransformer

    seeds = [
        line.strip()
        for line in Path(SEEDS_PATH).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    _MODEL = SentenceTransformer("all-MiniLM-L6-v2")
    _SEED_VECTORS = _MODEL.encode(seeds, normalize_embeddings=True)
    return _MODEL, _SEED_VECTORS


def max_attack_similarity(text: str) -> float:
    """Return max cosine similarity between `text` and seed attacks when GUARD_SEMANTIC=true."""
    if not GUARD_SEMANTIC or not text.strip():
        return 0.0
    try:
        model, seed_vecs = _load_model_and_seeds()
        vec = model.encode([text], normalize_embeddings=True)[0]
        return float((seed_vecs @ vec).max())
    except Exception as exc:
        logger.warning("Semantic guard unavailable; using regex layer only", extra={"error": str(exc)})
        return 0.0
