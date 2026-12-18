# Model ledger

Weights are downloaded separately. Revision IDs and file digests are pinned in [models.json](../src/splicairn/models.json). Read the upstream model cards and applicable terms before use.

| Alias | Source | License | Weight bytes | Use |
|---|---|---|---:|---|
| mini | [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | Apache-2.0 | 90,868,376 | Default mean pooled embeddings |
| bge | [bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) | MIT | 133,466,304 | Development CLS embedding comparison |
| tiny | [MS MARCO TinyBERT](https://huggingface.co/cross-encoder/ms-marco-TinyBERT-L2-v2) | Apache-2.0 | 17,552,980 | Default passage relevance logits |
| rank | [MS MARCO MiniLM](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L-6-v2) | Apache-2.0 | 90,870,598 | Development cross-encoder comparison |
| code | [Jina embeddings v2 base code](https://huggingface.co/jinaai/jina-embeddings-v2-base-code) | Apache-2.0 | 161,895,621 | Optional quantized ONNX code profile |
| multi | [Multilingual MiniLM L12](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) | Apache-2.0 | 118,453,870 | Optional quantized ONNX profile |
| int8 | [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | Apache-2.0 | 23,046,789 | Optional quantized ONNX profile |
| qwen | [Qwen2.5 0.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) | Apache-2.0 | 988,097,824 | Optional downstream experiment only |

The default English models were trained for text semantics and passage ranking. Code handling also uses syntax, identifiers and graph edges. They can miss domain terms, multilingual instructions, negation and long-range dependencies. The reranker sees at most 320 WordPieces per pair. Encoder inputs stop at 256. Extraction avoids generating replacement instructions. No relevance score is a probability of truth. The experimental reader has no tool access.

## Optional profiles

Install the release wheel with the profiles extra, or use `".[profiles]"` from a source checkout. Choose one alias from code, multi and int8. The example uses PowerShell.

```powershell
python -m pip install "splicairn[profiles] @ https://github.com/Mustafa-elsherif/splicairn/releases/download/v0.4.0/splicairn-0.4.0-py3-none-any.whl"
splicairn models mini tiny code
$env:SPLICAIRN_PROFILE = "code"
splicairn doctor
splicairn --root Dispatch search "retry policy"
```

In a POSIX shell use `export SPLICAIRN_PROFILE=code`. Set the value back to `mini` for the default. The quantized ONNX encoders run on CPU with four intra-op threads, a 192-token limit and normalized vectors. Full code-profile retrieval uses MiniLM for memories, the code encoder for symbols and TinyBERT for reranking. Dense-only mode uses the selected encoder throughout. Corpus scores with mixed encoders have different distributions. A separate vector cache is kept per encoder. Multi and int8 are experimental. The [English symbol evaluation](research.md) gives no assurance of multilingual performance. Inspect the model manifests before deployment.
