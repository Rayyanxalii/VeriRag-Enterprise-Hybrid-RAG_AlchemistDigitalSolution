"""Turns text into vectors, so that texts with similar meaning are close to each other."""

from pathlib import Path

import numpy as np

from app.retrieval.onnx_model import OnnxModel

_REPO = "Xenova/bge-small-en-v1.5"
_REVISION = "ea104dacec62c0de699686887e3f920caeb4f3e3"
# The BGE authors trained the model with this prefix on questions, but not on passages.
_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class Embedder:
    def __init__(self, cache_dir: Path):
        self._model = OnnxModel(_REPO, _REVISION, cache_dir)

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        vectors = self._model.run(texts)
        return (vectors / np.linalg.norm(vectors, axis=1, keepdims=True)).astype(np.float32)

    def embed_query(self, question: str) -> np.ndarray:
        return self.embed_passages([_QUERY_PREFIX + question])[0]
