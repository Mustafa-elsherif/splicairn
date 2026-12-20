# Model ledger

Weights are downloaded separately. Revision IDs and file digests are pinned in [models.json](../src/splicairn/models.json). Read the upstream model cards and applicable terms before use.

| Alias | Source | License | Weight bytes | Use |
|---|---|---|---:|---|
| mini | [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | Apache-2.0 | 90,868,376 | Default mean pooled embeddings |
| bge | [bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) | MIT | 133,466,304 | Alternative CLS embeddings |
| tiny | [MS MARCO TinyBERT](https://huggingface.co/cross-encoder/ms-marco-TinyBERT-L2-v2) | Apache-2.0 | 17,552,980 | Default passage relevance logits |
| rank | [MS MARCO MiniLM](https://huggingface.co/cross-encoder/ms-marco-MiniLM-L-6-v2) | Apache-2.0 | 90,870,598 | Development cross-encoder comparison |
| code | [Jina embeddings v2 base code](https://huggingface.co/jinaai/jina-embeddings-v2-base-code) | Apache-2.0 | 161,895,621 | Optional quantized ONNX code profile |
| multi | [Multilingual MiniLM L12](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) | Apache-2.0 | 118,453,870 | Optional quantized ONNX profile |
| int8 | [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) | Apache-2.0 | 23,046,789 | Optional quantized ONNX profile |
| qwen | [Qwen2.5 0.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) | Apache-2.0 | 988,097,824 | Optional local answer wording, off by default |

The default English models were trained for text semantics and passage ranking. Code handling also uses syntax, identifiers and graph edges. They can miss domain terms, multilingual instructions, negation and long-range dependencies. The reranker sees at most 320 WordPieces per pair. Encoder inputs stop at 256. Extraction avoids generating replacement instructions. No relevance score is a probability of truth. The experimental reader has no tool access.

## Optional profiles

Download the wheel from the [latest release](https://github.com/Mustafa-elsherif/splicairn/releases/latest) and install it with the profiles extra, or use `".[profiles]"` from a source checkout. Choose one alias from code, multi and int8. The example uses PowerShell.

```powershell
python -m pip install "./splicairn-VERSION-py3-none-any.whl[profiles]"
splicairn models mini tiny code
$env:SPLICAIRN_PROFILE = "code"
splicairn doctor
splicairn --root Dispatch search "retry policy"
```

In a POSIX shell use `export SPLICAIRN_PROFILE=code`. Set the value back to `mini` for the default. The quantized ONNX encoders run on CPU with four intra-op threads, a 192-token limit and normalized vectors. Full code-profile retrieval uses MiniLM for memories, the code encoder for symbols and TinyBERT for reranking. Dense-only mode uses the selected encoder throughout. Corpus scores with mixed encoders have different distributions. A separate vector cache is kept per encoder. Multi and int8 are optional and not tuned for every language. Inspect the model manifests before deployment.

## Arabic questions

With the multilingual encoder installed, Splicairn understands Arabic and English questions. Under the default profile, a question that contains Arabic script ranks with the multilingual encoder and skips the English-only reranker, while English questions keep the default models. Without the encoder, Arabic questions use the default models. `splicairn doctor` reports `"multilingual": true` when the encoder is ready.

```powershell
python -m pip install "./splicairn-VERSION-py3-none-any.whl[profiles]"
splicairn models mini tiny multi
splicairn doctor
```

The first Arabic question in a project embeds its stored records with the multilingual encoder once, and later questions reuse those vectors.
