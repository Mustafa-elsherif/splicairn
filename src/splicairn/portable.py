"""Optional verified quantized retrieval profiles."""

import time

import numpy as np
from tokenizers import Tokenizer

from . import neural


class Encoder:
    def __init__(self, name):
        try:
            import onnxruntime as ort  # type: ignore[import-untyped,import-not-found,unused-ignore]
        except ImportError as exc:
            raise RuntimeError(
                "Install onnxruntime to use this retrieval profile"
            ) from exc
        base = neural.directory() / name
        files = neural.SPEC[name]["files"]
        self.encoder = name
        self.cache_key = name + neural.SPEC[name]["revision"] + ":192:onnx-v1"
        if not all(neural.verified(base / k, v) for k, v in files.items()):
            raise ValueError(
                f"Install the chosen profile with splicairn models mini tiny {name}"
            )
        self.tokenizer = Tokenizer.from_file(str(base / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=192)
        self.tokenizer.enable_padding(
            pad_id=self.tokenizer.token_to_id("[PAD]")
            or self.tokenizer.token_to_id("<pad>")
            or 0
        )
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        self.session = ort.InferenceSession(
            str(base / next(k for k in files if k.endswith(".onnx"))),
            options,
            providers=["CPUExecutionProvider"],
        )

    def encode(self, texts):
        start = time.perf_counter()
        output = []
        for i in range(0, len(texts), 16):
            tokens = self.tokenizer.encode_batch(texts[i : i + 16])
            feed = {
                x.name: np.array(
                    [
                        getattr(
                            d,
                            {"input_ids": "ids", "token_type_ids": "type_ids"}.get(
                                x.name, x.name
                            ),
                        )
                        for d in tokens
                    ],
                    dtype=np.int64,
                )
                for x in self.session.get_inputs()
            }
            hidden = self.session.run(None, feed)[0]
            mask = feed["attention_mask"][:, :, None]
            vectors = (
                (hidden * mask).sum(1) / mask.sum(1) if hidden.ndim == 3 else hidden
            )
            output.append(
                vectors
                / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-8)
            )
        return np.concatenate(output).astype("float32"), time.perf_counter() - start

    def run(self, texts):
        return self.encode(texts)[0]
