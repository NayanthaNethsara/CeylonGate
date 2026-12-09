# Multilingual Assistant Evals

Manual evaluation suite for the CeylonGate citizen assistant in Sinhala (`si`), Tamil (`ta`),
English (`en`), and Romanized Sinhala-English (`singlish`).

## Running

Requires `GOOGLE_API_KEY` (plus running Postgres and Redis from `make infra-up`):

```sh
make evals
```

Or target one language or sample size:

```sh
uv run python -m evals.run_evals --language si --limit 5
```

Reports are written to `docs/evals/report-<YYYY-MM-DD>.md` and `docs/evals/latest.md`.
This suite is run manually rather than in CI because each run invokes the live model.
