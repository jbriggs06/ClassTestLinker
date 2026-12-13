# ClassTestLinker

**Static analysis and LLM-assisted unit test evaluation for Java**

**Developer:** Jeremiah Briggs  
**License:** [MIT](LICENSE) for the original software and repository-authored documentation (not upstream datasets)

ClassTestLinker is a Python framework I developed to analyze and compare structural characteristics of **human-written and LLM-generated Java unit tests**. It combines regex-based static analysis, automated test generation, and dataset aggregation **without compiling or executing Java tests**. The framework uses existing focal-class/test mappings in Classes2Test-format JSON, extracts per-test metrics, and produces comparative CSV outputs.

![ClassTestLinker pipeline architecture](figures/architecture.png)

## Key capabilities

- **Static analysis:** Detect common JUnit assertion patterns, annotation markers, Mockito operations, and recognized control-flow tokens.
- **Structural characterization:** Calculate assertion density, method-invocation and string-literal proxies, test-body length, and heuristic test-smell indicators.
- **Focal/test associations:** Read the mappings provided in each JSON record and detect lightweight focal-class usage signals; the tool does not independently validate linkage correctness.
- **LLM generation:** Generate test snippets using **zero-shot, few-shot, and chain-of-thought-style** prompting through the OpenAI API, with basic output checks and retry handling.
- **Comparative reporting:** Label observations by source, combine CSVs, and compute grouped descriptive means.

## Architecture

| Component | Responsibility |
|---|---|
| [`class_test_linker.py`](class_test_linker.py) | Recursively process JSON and extract structural metrics into a labeled CSV. |
| [`generate_llm_tests.py`](generate_llm_tests.py) | Generate Java test snippets with configurable prompting strategies; save derived JSON and prompt metadata. |
| [`combine_results.py`](combine_results.py) | Merge experimental CSVs and calculate grouped mean values with pandas. |
| [`scripts/plot_results.py`](scripts/plot_results.py) | Publication utility: regenerate the charts below from the archived summary CSV. |

The editable figure source is [`figures/architecture.dot`](figures/architecture.dot).

## Research questions

1. How do the structural characteristics of LLM-generated Java unit tests compare with those of human-written unit tests?
2. How do prompting strategies influence the structural characteristics of LLM-generated Java unit tests?

### Motivation

The initial research direction involved executing Java tests through AgoneTest and measuring runtime coverage with JaCoCo. Reproducibility limitations made that methodology impractical. I developed ClassTestLinker as a stand-alone, execution-independent alternative for studying **observable structure**. The revised measurements do **not** measure test effectiveness or line coverage. See [`docs/methodology.md`](docs/methodology.md).

## Experimental findings

The archived experiment analyzed **200 test records**: 50 human-written and 50 in each of three GPT-5.4 prompting conditions. All four groups were processed using the same static analyzer. The following values were checked against the original project's aggregate and combined CSV files.

| Test source | Records | Mean detected assertions | Mean method-invocation proxy | Conditional-logic indicator |
|---|---:|---:|---:|---:|
| Human-written | 50 | 3.04 | 6.36 | 18% |
| Zero-shot | 50 | 4.36 | 14.24 | 10% |
| Few-shot | 50 | 3.18 | 8.22 | 6% |
| Chain-of-thought style | 50 | 5.84 | 15.04 | 8% |

![Mean detected assertions](figures/assertion_comparison.png)

![Selected structural counts](figures/structural_comparison.png)

**Interpretation:** The chain-of-thought-style group had the highest mean *detected* assertion count. More detections do not establish better correctness, coverage, or fault detection. Method invocations and conditionals are only regex-based proxies. These are descriptive comparisons, not significance-tested findings.

The aggregate original results are available at [`results/summary_table.csv`](results/summary_table.csv). The raw research dataset and original per-record CSVs are not redistributed here; this means the historical experiment is summarized, **not fully reproducible from this repository alone**.

## Quick start (no dataset download or API key)

Requires Python 3.10+ and uses **only Python standard library** for this demonstration:

```bash
python class_test_linker.py examples results/demo_results.csv example
```

A one-record synthetic test case is included at [`examples/sample.json`](examples/sample.json). The output `results/demo_results.csv` contains the detector's measurements for the example; it is a demonstration, not part of the 200-record experiment.

Run the accompanying regression tests:

```bash
python -m unittest discover -s tests -v
```

## Setup for the full workflow

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

On macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The `requirements.txt` adds pandas for aggregation, Matplotlib for charts, and the OpenAI SDK for optional API-based generation. The static analyzer and its unit tests require no third-party dependencies. **LLM generation incurs API usage and may require a currently available model identifier**; the historical study used GPT-5.4.

## Running an experiment with authorized data

Obtain Classes2Test-format JSON records from an authorized source; see [the upstream dataset repository](https://github.com/lopsandrea/classes2test). Place them under `dataset/`. Raw dataset files are intentionally not distributed here.

```bash
# Human baseline
python class_test_linker.py dataset results/human_results.csv human

# Requires OPENAI_API_KEY and API access; these calls may incur charges
python generate_llm_tests.py dataset dataset_llm_zero zero --model gpt-5.4
python generate_llm_tests.py dataset dataset_llm_few few --model gpt-5.4
python generate_llm_tests.py dataset dataset_llm_cot cot --model gpt-5.4

# Analyze generated outputs using the same analyzer
python class_test_linker.py dataset_llm_zero results/llm_zero_results.csv llm_zero
python class_test_linker.py dataset_llm_few results/llm_few_results.csv llm_few
python class_test_linker.py dataset_llm_cot results/llm_cot_results.csv llm_cot

# Build combined_results.csv and summary_table.csv from all four conditions
python combine_results.py
```

Set `OPENAI_API_KEY` in your environment rather than committing credentials. The generation step is **not** needed to run the synthetic smoke test. Model behavior and access may have changed since the archived experiment; new outputs should not be represented as identical to the original results.

Regenerate the figures from the included aggregate results:

```bash
python scripts/plot_results.py
dot -Tpng figures/architecture.dot -o figures/architecture.png
```

The second command uses Graphviz (`dot`), which is only needed to regenerate the architecture diagram; it is not a runtime dependency.

## Engineering tradeoffs and limitations

- Regex-based counts can miss constructs or double-count overlapping patterns, including qualified assertions.
- Complexity proxies do not provide Java semantic or cyclomatic complexity analysis.
- Output validation checks recognizable test-related tokens; it does not establish compilability, runtime behavior, or assertion correctness.
- Test-smell indicators are heuristic flags, not validated classifiers.
- The analysis processes supplied focal/test mappings; it does not infer mappings from whole Java repositories.
- The archived experiment evaluated one LLM with 50 records per group and descriptive statistics only.
- There are no measured test coverage, mutation testing, or fault-detection outcomes.

See [methodology and validity notes](docs/methodology.md) for detailed boundaries and proposed next steps.

## Attribution and references

**Original software developed by Jeremiah Briggs**, including the analyzer, LLM test-generation pipeline, and results aggregator. AI assistance supported portions of implementation and documentation; engineering and validation decisions were reviewed by the developer. The added example, diagrams, plots, and tests support this public software release.

Upstream research components are external to ClassTestLinker:

- [Classes2Test / AgoneTest research source](https://github.com/lopsandrea/classes2test)
- [AgoneTest publication](https://arxiv.org/abs/2511.20403)

This repository's MIT license covers the repository-authored software and documentation, **not** third-party Classes2Test datasets, upstream frameworks, or their rights. No research report is included.
