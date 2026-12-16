"""Cross-encoder reranker.

The embedder looks at question and passage separately, which is fast but approximate. A
cross-encoder reads both together, which is slower but much more accurate, so it only scores
the few best candidates.
"""

from pathlib import Path

import numpy as np

from app.retrieval.onnx_model import OnnxModel

_REPO = "Xenova/ms-marco-MiniLM-L-6-v2"
_REVISION = "a09144355adeed5f58c8ed011d209bf8ee5a1fec"


class Reranker:
    def __init__(self, cache_dir: Path):
        self._model = OnnxModel(_REPO, _REVISION, cache_dir)

    def score(self, question: str, passages: list[str]) -> list[float]:
        """Relevance of each passage between 0 (unrelated) and 1 (clear match)."""
        if not passages:
            return []
        logits = self._model.run([(question, passage) for passage in passages]).reshape(-1)
        return (1 / (1 + np.exp(-logits.astype(np.float64)))).tolist()
