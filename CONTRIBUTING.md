# Contributing

Use a dedicated test store and keep source data and checkpoints outside Git. Run `python bench/verify.py` to recompute both generations of results offline. For the optional profiles install the profiles extra and verified code, multi and int8 files, then set `SPLICAIRN_TEST_PROFILES=1`. Browser checks use Playwright and installed Chrome. `python bench/browser_test.py ../capture` refreshes the tracked demo and screenshots, so review those changes before committing. Use a fresh output directory.

Open an issue describing a reproducible use case. Use synthetic inputs. For security issues follow SECURITY.md. Use Python 3.12 and a new virtual environment.

```sh
python -m pip install -e ".[test]"
splicairn models
ruff format --check src tests bench packaging
ruff check src tests bench packaging
python -m pytest
```

Set SPLICAIRN_MODELS to the absolute model cache path and SPLICAIRN_TEST_MODELS=1 to exercise genuine inference. Without the flag the explicit neural test skips. Include a regression test with behavior changes. Keep user data local and dependencies small. Show the measurements behind ranking changes. Do not tune on the public test split. New corpora need license, provenance and checksum records. Contributions are under the MIT license.

## Engineering notes

Design notes, retrieval experiments and their limitations are kept in [research/](research/).
