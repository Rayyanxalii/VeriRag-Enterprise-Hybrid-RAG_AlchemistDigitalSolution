"""Download both ONNX models. Render runs this during the build, so server starts are fast."""

from app.config import BACKEND_DIR
from app.retrieval.embedder import Embedder
from app.retrieval.reranker import Reranker

if __name__ == "__main__":
    # Does not use Settings, because the build does not need any secrets.
    cache_dir = BACKEND_DIR / ".models"
    Embedder(cache_dir)
    Reranker(cache_dir)
    print(f"Models are ready in {cache_dir}")
