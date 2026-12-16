"""Runs small transformer models with ONNX Runtime.

The usual choice, sentence-transformers, pulls in PyTorch, which does not fit into the 512 MB of
memory of a free Render server. These are the same models, converted to ONNX and 8-bit numbers.
"""

from pathlib import Path

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

_MODEL_FILE = "onnx/model_quantized.onnx"
_MAX_TOKENS = 512


class OnnxModel:
    def __init__(self, repo_id: str, revision: str, cache_dir: Path):
        def fetch(filename: str) -> str:
            return hf_hub_download(repo_id, filename, revision=revision, cache_dir=cache_dir)

        self._tokenizer = Tokenizer.from_file(fetch("tokenizer.json"))
        self._tokenizer.enable_truncation(_MAX_TOKENS)
        self._tokenizer.no_padding()

        options = ort.SessionOptions()
        # By default ONNX Runtime reserves large memory blocks and keeps them. Turn that off.
        options.enable_cpu_mem_arena = False
        options.enable_mem_pattern = False
        options.intra_op_num_threads = 1
        self._session = ort.InferenceSession(fetch(_MODEL_FILE), options, providers=["CPUExecutionProvider"])
        self._input_names = {item.name for item in self._session.get_inputs()}

    def run(self, texts: list[str] | list[tuple[str, str]]) -> np.ndarray:
        """Return the raw output of the model, one entry per text (or text pair).

        Texts run one at a time. Batches need padding to equal length, which on a CPU costs more
        than batching saves (measured: 436 ms instead of 589 ms for 12 pairs) and uses more memory.
        """
        return np.concatenate([self._run_one(text) for text in texts])

    def _run_one(self, text: str | tuple[str, str]) -> np.ndarray:
        encoding = self._tokenizer.encode(*text) if isinstance(text, tuple) else self._tokenizer.encode(text)
        inputs = {
            "input_ids": np.array([encoding.ids], dtype=np.int64),
            "attention_mask": np.array([encoding.attention_mask], dtype=np.int64),
            "token_type_ids": np.array([encoding.type_ids], dtype=np.int64),
        }
        output = self._session.run(None, {k: v for k, v in inputs.items() if k in self._input_names})[0]
        # Embedding models return one vector per token. The first token summarises the text.
        # Without copy(), the small slice would keep the whole array in memory for every chunk.
        return output[:, 0].copy() if output.ndim == 3 else output
