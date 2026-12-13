## What and why


## How it was checked

- [ ] `python scripts/check.py` passes (paste the summary line)
- [ ] With LTspice, the affected tests or `python scripts/check.py --full` (LTspice version: )
- [ ] A bug fix comes with a test that fails without the fix, and a "revert the fix" mutant in `scripts/mutants.py`
- [ ] Expected values come from a source (datasheet page, ADI reference, hand calculation, an LTspice measurement), not from the code's output
- [ ] No test was deleted, skipped or loosened to make it pass
- [ ] Numbers in docs and reports come from `.meas` / `.raw`
- [ ] User-visible change: README "What you can do" (and `README.tr.md`) and `CHANGELOG.md` updated
