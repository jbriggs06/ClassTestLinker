# Methodology and interpretation

## Engineering motivation and research pivot

The initial research direction sought execution-based measures of human-written and LLM-generated unit tests, including JaCoCo line coverage through AgoneTest. Reproducing the required AgoneTest environment was not feasible with the available artifacts and resources. I developed an independent Python-based pipeline to compare **static structural characteristics** from Classes2Test-format JSON instead. The implemented research questions are deliberately narrower than the original coverage questions.

1. **Structural comparison:** How do the structural characteristics of LLM-generated Java unit tests compare with those of human-written unit tests?
2. **Prompting impact:** How do zero-shot, few-shot, and chain-of-thought-style generation instructions affect those observable characteristics?

## Workflow and experimental design

The archived analysis consists of four **50-record conditions** (200 records total): human-written tests, and GPT-5.4-generated tests using zero-shot, few-shot, and chain-of-thought-style instructions. Test generation saved JSON in a compatible Classes2Test structure, and the same `class_test_linker.py` implementation analyzed each condition. `test_source` labels identify each condition for the `combine_results.py` aggregation step.

- **Generator:** `generate_llm_tests.py` prepares prompts using focal method context and (for few-shot) a selected example; it saves prompt metadata alongside generated records. This is an API-dependent component.
- **Analyzer:** `class_test_linker.py` recursively discovers JSON files; reads existing focal/test mappings; counts regex-detected assertion patterns, annotations, Mockito calls, control-flow indicators, method-invocation proxies, string literals, class-reference heuristics, and two threshold-based test-smell indicators.
- **Aggregator:** `combine_results.py` merges the four labeled CSVs, then computes means for numeric metrics by `test_source` using pandas.

## Measurement definitions and interpretation

| Measurement | Implementation and caveat |
|---|---|
| Detected assertions | Counts common JUnit/assertion tokens; qualified calls may be double-counted when patterns overlap. |
| Assertion density | Detected assertions divided by test-body character count, multiplied by 1,000. |
| Method-invocation count | Regex count of dot-qualified invocations; a **proxy**, not a semantic call graph or cyclomatic complexity. |
| String-literal count | Regex count of quoted strings; does not fully parse Java escape rules. |
| Conditional logic | Boolean presence of selected `if`, `for`, `while`, `switch` tokens. Not branch coverage. |
| Focal-class signals | Heuristic evidence of references to the class already paired in the input JSON. |
| Test-smell indicators | Threshold-based *exploratory* flags for Assertion Roulette-like and Eager Test-like patterns, not ground-truth diagnoses. |

The program does not independently prove that a Classes2Test-provided focal/test mapping is correct. It operates on code snippets rather than reconstructed complete Java projects.

## Verified results

Values published in the README and figures are derived from the archived project's original `results/summary_table.csv` and cross-checked against 200 records in `combined_results.csv`. They are **descriptive means**, not significance-tested comparisons. The human baseline is 50 records; all generated groups are also 50 records. In the source archival material, some secondary narrative tables contain values inconsistent with the CSVs. CSV-derived figures are used here rather than those secondary figures.

The archive's original per-record JSON and CSV exports are **not included** in this software-only public package because the underlying dataset's redistribution permissions have not been confirmed. Therefore, this repository preserves aggregate findings but does **not** by itself reproduce the exact historic 200-record experiment from scratch. Repeating that experiment requires the original authorized sample selection, its prompting conditions, model access, and API configuration.

## Threats to validity

- **Construct validity:** More regex detections or invocations are not evidence of a more effective test or better defect detection.
- **Static-analysis precision:** Patterns may overcount, miss wrapped assertions, misinterpret comments/strings, and ignore Java semantics.
- **Incomplete context:** Inputs may omit helper methods, setup code, imports, and other runtime dependencies.
- **Generation validity:** The output check looks for recognizable test-related markers; it does not compile or execute generated tests.
- **Sample size and generalizability:** Fifty records per condition and a single evaluated LLM cannot support general conclusions about all projects or models.
- **Data contamination:** Some publicly available source code could have appeared in LLM training data.
- **Reproducibility:** Prompt details and model availability may affect new generations, and the raw historic corpus is not distributed here.
- **Statistics:** No supported claim of statistical significance or causal advantage is made.

## Future improvements

1. Validate regex metrics against manually annotated samples; consider AST-based Java parsing.
2. Build an execution/coverage evaluation only where Java repositories and build environments can be reliably reconstructed.
3. Record controlled sampling, versions, parameters, and repetition schedules for future generation experiments.
4. Compare additional model families, with appropriate statistical methods and larger sample sizes.

## External sources

- [Classes2Test and AgoneTest source repository](https://github.com/lopsandrea/classes2test) — upstream research dataset/framework. Neither component is included in this package.
- [AgoneTest research publication](https://arxiv.org/abs/2511.20403).
