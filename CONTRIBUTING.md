# Contributing to DESIGN:OS Vietnamese (`CONTRIBUTING.md`)

Contributions to rules, domain glossaries, evaluation pairs (`evals/*/pairs.jsonl`), and `UKMC.v1` knowledge modules are welcome.

## Mandatory Pre-PR Verification Gates

Before opening a pull request, run the full deterministic verification suite locally:

```bash
# 1. Sync shared references & scripts across all 16 skills and rebuild examples.md
python3 tools/sync_shared.py
python3 tools/build_examples.py

# 2. Run the 228 tests, including 489 domain pairs and 86 context pairs, plus QA regression and UKMC.v1 checks
python3 -m unittest discover -s tests -v

# 3. Run the repository delivery and self-check gates
python3 scripts/self_check.py
python3 tools/verify_ukmc.py
```

All tests must exit `0` with zero warnings or drift before merging.
