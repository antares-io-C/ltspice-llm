<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/antares-io-C/ltspice-llm/main/docs/assets/logo-dark.svg">
    <img src="https://raw.githubusercontent.com/antares-io-C/ltspice-llm/main/docs/assets/logo-light.svg" alt="ltspice-llm" height="72">
  </picture>
</h1>

<p align="center"><a href="https://github.com/antares-io-C/ltspice-llm/blob/main/README.tr.md">Türkçe</a> · <b>English</b></p>

<p align="center"><b>Let your language model run LTspice.</b></p>

[LTspice](https://www.analog.com/en/resources/design-tools-and-calculators/ltspice-simulator.html) is Analog Devices'
free circuit simulator; it is built for a graphical interface, and its `.log`/`.raw` output is too large and raw for a
language model to read. **ltspice-llm** runs it in the background, reads the `.meas` measurements, the operating point
and the errors, and turns each waveform into a short JSON summary (min, max, mean, RMS and a 15-point trend). With the
ready-made tool schemas a model can build a circuit, simulate it, read the numbers and change values; the library
itself does not contact any model provider.

```text
LLM or Python ──(circuit)──► ltspice-llm ──► LTspice (in the background)
        ▲                                          │
        └──────── short summary (JSON) ◄───────────┘
```

## What you can do

- **Simulate a netlist and get the numbers back.** LTspice runs headless; `.meas` results, the operating point and
  errors come back as a Python dict. You also get warnings for values LTspice reads differently from what was written,
  without an error: `1M` on a resistor (milli, not mega), `4Farads` (femto), a micro sign broken by UTF-8 (`Âµ`, also
  in a schematic), and a node connected to a single pin. [examples/01_basic_simulation.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/01_basic_simulation.py)
- **Plot waveforms.** Save `.tran` traces as PNG; the plotting tools can also return the image as Base64 for
  multimodal models. [examples/02_waveform_plotting.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/02_waveform_plotting.py)
- **Give a model LTspice as tools.** 10 tool schemas in OpenAI, Anthropic, Gemini or generic format, checked offline
  against the official SDKs' type definitions;
  `handle_tool_call` runs the model's tool calls. [examples/03_llm_function_calling_demo.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/03_llm_function_calling_demo.py)
- **Run the tool loop without writing it.** `AutonomousCircuitAgent` calls your model function, runs the tools it asks
  for and stops when the model stops calling tools. The example plays the model from a script, so it needs no API key.
  [examples/08_agent_loop_with_scripted_llm.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/08_agent_loop_with_scripted_llm.py)
- **Tune a value to a target.** Bisection on one parameter until a `.meas` result is within tolerance of the target.
  [examples/04_closed_loop_tuning.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/04_closed_loop_tuning.py)
- **Follow a filter design through the tools.** A 10 kHz Sallen-Key low-pass: AC analysis with the −3 dB point, Bode
  plot, step response. The tool calls are scripted.
  [examples/05_filter_design_walkthrough.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/05_filter_design_walkthrough.py)
- **Round to standard values, sweep temperature, diagnose a failure.** E24 rounding, a `.step temp` sweep with
  min/max/mean/std per measurement, and a diagnosis of a deliberately broken circuit.
  [examples/07_quantization_sweep_and_diagnosis.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/07_quantization_sweep_and_diagnosis.py)
- **Sweep and run in parallel.** `run_sweep` runs a parameter sweep as a single LTspice `.step` run; `run_batch` runs
  independent circuits at the same time and caps the solver threads so the instances do not livelock.
  [examples/10_performance_fast_paths.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/10_performance_fast_paths.py)
- **Watch LTspice runs live in a browser.** With `LTSPICE_LLM_EVENTS=1`, `python -m ltspice_llm.monitor` serves a local
  page: running circuits with their stage, threads and growing `.raw`, the core budget, and finished runs with the thread
  count and method read from the LTspice log. [docs/GUIDE.md](https://github.com/antares-io-C/ltspice-llm/blob/main/docs/GUIDE.md#watching-runs-live-in-a-browser)
- **See your schematics in the browser.** `python -m ltspice_llm.monitor --asc <folder>` draws each `.asc` with the
  symbols from LTspice's library. It redraws within a second of a save, in LTspice or from code.
  [docs/GUIDE.md](https://github.com/antares-io-C/ltspice-llm/blob/main/docs/GUIDE.md#viewing-schematics-live)
- **Check a formula against LTspice and write a report.** A single-file HTML report with waveforms, measurement tables
  and reliability checks. [examples/15_hotplug_damping_validation.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/15_hotplug_damping_validation.py)
- **Compare two runs and export waveforms.** `compare_circuits` tells which netlist variables differ between two
  simulated circuits and gives the before/after difference of their `.meas` results; `export_waveforms_csv` writes
  `.raw` traces to CSV for Excel, MATLAB or pandas. Both are in the extended tool set (`include_extended=True`).
  [docs/GUIDE.md](https://github.com/antares-io-C/ltspice-llm/blob/main/docs/GUIDE.md#comparing-two-circuits)
- **Check the phase and gain margin of a feedback loop.** Break the loop with an AC source (Middlebrook injection) and
  run `.ac`; `raw_loop_margins` gives the gain crossover, phase margin and gain margin for each step and lists every
  crossing. The `analyze_loop_stability` tool lets a model do the same (extended set). Tested against an LTspice run of
  a three-pole loop whose margins are known in closed form. The example measures how a capacitive load lowers the
  phase margin of an op-amp follower and how an isolation resistor restores it.
  [examples/22_loop_stability_capacitive_load.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/22_loop_stability_capacitive_load.py),
  [docs/GUIDE.md](https://github.com/antares-io-C/ltspice-llm/blob/main/docs/GUIDE.md#phase-and-gain-margin-of-a-feedback-loop)
- **Read LTspice 26.2's automatic FRA (`.fra`), also for switching converters.** Each FRA device's crossover, phase
  margin and gain margin arrive in the result's `fra` field, with the reason when a margin was not measured and the
  device's errors (a run with no FRA device, which LTspice reports with exit code 0, is a failure). `fra_margins`
  recomputes the margins at full resolution from the Bode file, and `analyze_loop_stability` reads it without nodes.
  Tested on LTspice 26.2.1 logs: a three-pole loop matches the closed form, and ADI's LTC3306A example agrees with
  LTspice's own figures. The example also measures how much `loadstate` shortens later runs of a switching
  converter. [examples/24_fra_loop_gain.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/24_fra_loop_gain.py), [tests/test_fra.py](https://github.com/antares-io-C/ltspice-llm/blob/main/tests/test_fra.py)
- **Check results against specs.** Write the limits down and let the code decide: `verify_specs` compares a
  simulated circuit's `.meas` results with `min`/`max` limits and returns PASS, FAIL or UNVERIFIED per
  measurement, with the margin to the nearest limit. Every step of a stepped run is checked, and a measurement
  LTspice could not compute is never a pass. Each limit can carry an uncertainty, used as a guard band
  (JCGM 106), and a source; `numerical_check` reruns the circuit with tighter solver settings and adds the
  change to the guard band. A stepped corner run names the `.step` values of the worst step, and `model_specs`
  checks the model against its datasheet first: if it fails, a design pass becomes UNVERIFIED.
  [docs/GUIDE.md](https://github.com/antares-io-C/ltspice-llm/blob/main/docs/GUIDE.md#checking-results-against-specs)
- **Compare bench measurements with the simulation.** `compare_bench` reads the readings from the hardware (CSV or
  JSONL), puts each next to the `.meas` result of the same name and decides whether they agree within the stated
  uncertainties; a reading with no uncertainty gets no verdict. `bench_study` adds a "Measured on the hardware"
  section to the report. [docs/GUIDE.md](https://github.com/antares-io-C/ltspice-llm/blob/main/docs/GUIDE.md#comparing-bench-measurements-with-the-simulation)
- **Read trace lengths from a KiCad board.** `read_kicad_board` reads a `.kicad_pcb` file without KiCad, finds the
  shortest trace path between two pads and turns it into an R/L/C model for the netlist, with the dielectric and
  copper thickness taken from the board's stackup; the `read_board_trace` tool lets a model do the same. The reader
  only reads the board file and was checked against KiCad's own computation. The end-to-end example puts the path into
  a supply circuit and measures its DC drop and the dip at a load step in LTspice.
  [examples/21_board_trace_to_simulation.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/21_board_trace_to_simulation.py),
  [docs/GUIDE.md](https://github.com/antares-io-C/ltspice-llm/blob/main/docs/GUIDE.md#reading-a-trace-path-from-a-kicad-board)
- **Turn results into slides and animated GIFs.** Two agent skills build an editable `.pptx` deck and looping waveform
  GIFs from simulation results; the end-to-end example runs LTspice and produces the report, two GIFs and a deck.
  [examples/19_simulation_to_slides.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/19_simulation_to_slides.py),
  [agent skills](#agent-skills-slides-and-animated-gifs)

Also included: reading, editing and generating `.asc` schematics and finding unconnected pins
(see [docs/GUIDE.md](https://github.com/antares-io-C/ltspice-llm/blob/main/docs/GUIDE.md)).

## ltspice-llm or LTspice's own MCP server?

Since version 26.1.0 (August 2026) LTspice ships its own MCP server, `ltspice-mcp-bridge.exe`. It connects an AI
assistant such as Claude Code, Claude Desktop, Cursor or GitHub Copilot to the schematic you have open in LTspice: the
assistant reads and edits it, runs the simulation and reads the results while you watch, and on Windows LTspice can
set these tools up for you (*Tools > Configure Third-Party AI Assistants*; LTspice Help, "Third Party AI Tools"). If
you want to talk to an assistant about the design on your screen, use that.

ltspice-llm is for programs that drive LTspice without a window:

- Python scripts and CI jobs: parameter sweeps and parallel runs that cap the solver threads so instances do not
  livelock, closed-loop tuning, E-series rounding, convergence diagnosis and HTML reports.
- Your own agent on a model API (Anthropic, OpenAI, Gemini, or a local model), with short JSON summaries of each run
  instead of raw `.log` and `.raw` files.

## Quick start

You need Windows, Python 3.10 or newer, and LTspice installed separately
([download from Analog Devices](https://www.analog.com/en/resources/design-tools-and-calculators/ltspice-simulator.html)).

```bash
pip install ltspice-llm
```

The examples, the agent skills and the tests are in the repository, not in the package. To use them, install from a
clone:

```bash
git clone https://github.com/antares-io-C/ltspice-llm.git
cd ltspice-llm
pip install -e .
```

Simulate an RC low-pass filter and read its measurements:

```python
from ltspice_llm import LTSpiceAdapter

netlist = """* RC low-pass filter
V1 in 0 PULSE(0 5 0 1n 1n 1m 2m)
R1 in out 1k
C1 out 0 1u
.tran 5m
.meas tran v_max MAX V(out)
.meas tran v_tau FIND V(out) WHEN time=1m
.end
"""

result = LTSpiceAdapter().run_netlist(netlist, circuit_name="rc_filter")
print(result.success)        # True
print(result.measurements)   # {'v_max': 3.64623451233, 'v_tau': 3.16060549511, 'v_tau_at': 0.001}
print(result.to_llm_dict())  # the short summary you pass to a model
```

`v_tau` is the output one time constant (RC = 1 ms) after the step: 5 V × (1 − 1/e) ≈ 3.16 V.

To see a model use the tools, run the agent loop with a scripted model (no API key needed):

```bash
python examples/08_agent_loop_with_scripted_llm.py
```

LTspice is found in its usual install locations; if yours is elsewhere, set `LTSPICE_EXE` to its path. The examples
print their progress in Turkish.

### Your own schematic or netlist

```python
result = LTSpiceAdapter().run_netlist(r"C:\designs\buck\buck.asc", circuit_name="buck")
```

A circuit given as a file path runs in its own folder, as it does in the LTspice GUI, so the model files next to it
(relative `.include` and `.lib`) and your own symbols are found. During the run a temporary
`_ltspice_llm_*` copy sits in that folder; afterwards the copy and the results move to the adapter's workspace, and
your file is not changed.

## Using it with an AI model

```python
from ltspice_llm import get_ltspice_tool_schemas, handle_tool_call

tools = get_ltspice_tool_schemas("anthropic")   # "openai" | "anthropic" | "gemini" | "generic"

# Give the tools to the model. When the model calls a tool, pass on its name and arguments:
result = handle_tool_call("create_or_replace_circuit",
                          {"circuit_name": "rc_filter", "netlist_code": netlist})
# result is a dict; serialize it to JSON and return it to the model as the tool result.
```

If you would rather not write the loop yourself, `AutonomousCircuitAgent` calls your model, runs the tools it asks
for and keeps going until the model is done. It does not connect to any provider and reads no API keys; you pass the
model in as a function. A complete loop with Claude (`pip install anthropic`, then set `ANTHROPIC_API_KEY`):

```python
import anthropic

from ltspice_llm import CIRCUIT_DESIGNER_SYSTEM_PROMPT_EN, AutonomousCircuitAgent, get_ltspice_tool_schemas
from ltspice_llm.providers import from_anthropic, to_anthropic

client = anthropic.Anthropic()
tools = get_ltspice_tool_schemas("anthropic")  # built once: the tool list must not change during a conversation


def llm(history, _tools):
    system, messages = to_anthropic(history)
    response = client.beta.messages.create(
        model="claude-opus-5-5",
        max_tokens=16000,
        output_config={"effort": "high"},
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",  # if Claude declines the request, the API retries it on another Claude model
        system=system,
        tools=tools,
        messages=messages,
    )
    if response.stop_reason == "refusal":
        raise RuntimeError(f"Claude declined the request: {response.stop_details}")
    return from_anthropic(response)


agent = AutonomousCircuitAgent(system_prompt=CIRCUIT_DESIGNER_SYSTEM_PROMPT_EN)
outcome = agent.run("Design an RC low-pass filter with a 1 kHz cutoff and check the -3 dB point in LTspice.", llm)
print(outcome["final_message"])
```

`from_anthropic` keeps Claude's thinking blocks, and `to_anthropic` sends every earlier turn back unchanged: current
Claude models tie their thinking to the conversation, and an edited history loses it or is rejected. The same module
has converters for OpenAI (`to_openai`, `from_openai`) and Gemini (`to_gemini`, `from_gemini`). To try the loop without
an API key, run [examples/08_agent_loop_with_scripted_llm.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/08_agent_loop_with_scripted_llm.py), which
plays the model from a script.

The tool descriptions and the messages in tool results are in Turkish, and so is the agent's default system prompt.
`system_prompt=CIRCUIT_DESIGNER_SYSTEM_PROMPT_EN` gives the agent the English translation of that prompt.

## Examples

All 15 runnable examples are in [examples/](https://github.com/antares-io-C/ltspice-llm/tree/main/examples/). There is also an interactive terminal interface:
`python interactive_designer.py`. The code comments and the detailed documentation are in Turkish.

## Agent skills: slides and animated GIFs

Two [Agent Skills](https://agentskills.io/specification) turn simulation results into material for other people.
Their scripts don't import `ltspice_llm`; they need `pip install -e ".[media]"` (python-pptx, Pillow).

- [narrative-pptx](https://github.com/antares-io-C/ltspice-llm/blob/main/.agents/skills/narrative-pptx/SKILL.md): an editable `.pptx` deck from a JSON story spec
  (assertion headlines, seven layouts, annotated charts, speaker notes), plus a geometry and visual check.
  `python .agents/skills/narrative-pptx/scripts/deck_builder.py .agents/skills/narrative-pptx/assets/example_spec.json -o deck.pptx`
  builds the sample deck.
- [explainer-gif](https://github.com/antares-io-C/ltspice-llm/blob/main/.agents/skills/explainer-gif/SKILL.md): looping GIFs from waveforms or parameter sweeps that stay
  readable in a slide (poster frame, slow motion at edges, latched callouts, minimum text time), plus a validator.

[examples/19_simulation_to_slides.py](https://github.com/antares-io-C/ltspice-llm/blob/main/examples/19_simulation_to_slides.py) runs LTspice and produces the report,
two GIFs and a deck end to end. A third skill, [verify-review](https://github.com/antares-io-C/ltspice-llm/blob/main/.agents/skills/verify-review/SKILL.md), checks an AI
review's claims against LTspice measurements before applying them.

The skills live in `.agents/skills/`, where Antigravity and other Agent Skills clients find them. Claude Code reads
only `.claude/skills/`, so each skill has a short pointer file there with the same name and description;
`tests/test_skills.py` keeps the two in step. The skill instructions are in Turkish.

## Project layout

```text
ltspice_llm/      the library: LTspice adapter, output parsers, LLM tools, diagnosis, reports
examples/         runnable examples
docs/             detailed user guide and measurement-backed lessons (Turkish)
tests/            tests (most of them run without LTspice)
scripts/          quality gate and test tooling
.agents/skills/   agent skills: slide decks and animated GIFs
```

## Tests

```bash
pip install -e ".[dev]"
python scripts/check.py          # lint + the tests that don't need LTspice
python scripts/check.py --full   # tests and examples against a real LTspice
```

## Limitations

- Simulations have only been run on Windows, with LTspice 26.1.1 and 26.2.1. The code also looks for LTspice on macOS and accepts
  a Wine wrapper on Linux through `LTSPICE_EXE`, but neither has been tested. CI runs only the tests that do not need
  LTspice (Ubuntu and Windows; Python 3.10, 3.12 and 3.14).
- The tool layer (`handle_tool_call`, `AutonomousCircuitAgent`) rejects directives in a language model's netlist
  that write files (`.wave`, `.savebias`, `savestate`) and paths that reach outside the workspace (absolute paths,
  `..`, environment variables such as `%USERPROFILE%`); library names (`.lib standard.dio`) are allowed. If the input is trusted, pass `allow_file_access=True`.
  Code that calls `LTSpiceAdapter.run_netlist` directly is not checked. The model's netlists run in the adapter's
  workspace (by default `ltspice_llm_runs` in the temp folder); to let the model use a vendor model file, put the file
  in a folder and pass `adapter=LTSpiceAdapter(workspace_dir=that_folder)` to `handle_tool_call` or
  `AutonomousCircuitAgent`.
- The provider schema formats are generated from the providers' documentation; they are not tested automatically
  against the live APIs.

## More

- [docs/GUIDE.md](https://github.com/antares-io-C/ltspice-llm/blob/main/docs/GUIDE.md): every feature, API details, performance measurements, the livelock
  guard and the full list of known limitations (Turkish original: [docs/KILAVUZ.md](https://github.com/antares-io-C/ltspice-llm/blob/main/docs/KILAVUZ.md))
- [docs/](https://github.com/antares-io-C/ltspice-llm/tree/main/docs/) (Turkish): measurement-backed lessons on LTspice and performance
- [CHANGELOG.md](https://github.com/antares-io-C/ltspice-llm/blob/main/CHANGELOG.md): release history
- [CONTRIBUTING.md](https://github.com/antares-io-C/ltspice-llm/blob/main/CONTRIBUTING.md): how to contribute

## License

AGPL-3.0-or-later since 1.9.0; the full text is in [LICENSE](https://github.com/antares-io-C/ltspice-llm/blob/main/LICENSE). Versions up to 1.8.0 were released under
GPL-3.0-or-later and stay under it. If you run a modified version as a service over a network, the AGPL requires you
to offer its source code to the users of that service. Copyright © 2026 ltspice-llm contributors.

LTspice is a registered trademark of Analog Devices, Inc. This project is not affiliated with or endorsed by Analog
Devices. You need to install LTspice yourself; this repository does not distribute it.
