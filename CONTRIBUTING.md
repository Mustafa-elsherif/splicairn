# Contributing

Open an issue describing a reproducible use case. Use synthetic inputs. For security issues follow SECURITY.md. Use Python 3.12 and a new virtual environment.

```sh
python -m pip install -e ".[test]"
splicairn models
ruff format --check src tests bench
ruff check src tests bench
python -m pytest
```

Set SPLICAIRN_MODELS to the absolute model cache path and SPLICAIRN_TEST_MODELS=1 to exercise genuine inference. Without the flag the explicit neural test skips. Include a regression test with behavior changes. Keep user data local and dependencies small. Show the measurements behind ranking changes. Do not tune on the public test split. New corpora need license, provenance and checksum records. Contributions are under the MIT license.
