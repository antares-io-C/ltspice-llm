---
name: Bug report
about: ltspice-llm did something wrong (a wrong number, a missed error, a crash)
labels: bug
---

**What happened**


**What you expected, and where the expected value comes from** (datasheet page, ADI LTspice reference, hand calculation, an LTspice measurement)


**How to reproduce**
A minimal netlist or schematic (no proprietary vendor models), the call you made and its result (`result.to_llm_dict()` or the traceback).

```python

```

**LTspice log**
The `.log` of the run, if there was one. Remove paths you do not want to share.

**Environment**
- ltspice-llm: `python -c "import ltspice_llm; print(ltspice_llm.__version__)"`
- LTspice: `python -c "from ltspice_llm import LTSpiceAdapter; print(LTSpiceAdapter().ltspice_version())"`
- Windows version, CPU (cores / logical processors):
- Python:

Please do not attach LTspice itself or files from its installation folder: ADI's license does not allow distributing them.
