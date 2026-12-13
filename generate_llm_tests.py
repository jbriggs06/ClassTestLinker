"""
GenerateLLMTests

Test generation tool for Classes2Test JSON samples.
The script generates unit test cases from focal methods using
LLM prompting strategies, including zero-shot, few-shot, and
chain-of-thought prompting.

It constructs prompts from dataset inputs, invokes an LLM to
produce test code, validates outputs using simple heuristics,
and writes results back into JSON format for downstream analysis.

Designed for integration with the ClassTestLinker analysis pipeline.
"""
import argparse
import json
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from openai import OpenAI


def load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

# Formats a subset of class fields into a readable prompt section.
# Limits the number of fields to avoid bloat.
def format_relevant_fields(focal_class: Dict[str, Any], max_fields: int = 8) -> str:
    fields = focal_class.get("fields", [])[:max_fields]
    if not fields:
        return "None listed."
    lines = []
    for field in fields:
        field_type = field.get("type", "").strip()
        var_name = field.get("var_name", "").strip()
        if field_type or var_name:
            lines.append(f"- {field_type} {var_name}".strip())
    return "\n".join(lines) if lines else "None listed."

# Builds a zero-shot prompt using only the focal method and minimal context.
# No examples provided to model.
def build_zero_shot_prompt(sample: Dict[str, Any]) -> str:
    focal_class = sample.get("focal_class", {})
    focal_method = sample.get("focal_method", {})

    class_name = focal_class.get("identifier", "UnknownClass")
    fields_text = format_relevant_fields(focal_class)
    method_body = focal_method.get("body", "").strip()
    method_sig = focal_method.get("full_signature", focal_method.get("signature", "")).strip()

    return f"""You are given a Java class method and limited class context.

Generate exactly one valid JUnit test method.
Return only Java code for the test method.
Do not include explanations, markdown fences, imports, or a class wrapper.

Class: {class_name}

Relevant fields:
{fields_text}

Target method signature:
{method_sig}

Target method body:
{method_body}
"""

# Builds a few-shot prompt using one example from another dataset sample.
# Encourages the model to mimic structure without copying.
def build_few_shot_prompt(sample: Dict[str, Any], few_shot_example: Dict[str, Any]) -> str:
    ex_focal_class = few_shot_example.get("focal_class", {})
    ex_focal_method = few_shot_example.get("focal_method", {})
    ex_test_case = few_shot_example.get("test_case", {})

    class_name = sample.get("focal_class", {}).get("identifier", "UnknownClass")
    fields_text = format_relevant_fields(sample.get("focal_class", {}))
    method_body = sample.get("focal_method", {}).get("body", "").strip()
    method_sig = sample.get("focal_method", {}).get(
        "full_signature",
        sample.get("focal_method", {}).get("signature", "")
    ).strip()

    return f"""You are given a Java class method and must generate exactly one valid JUnit test method.

Follow the general style of the example, but do not copy it.

EXAMPLE INPUT
Class: {ex_focal_class.get("identifier", "ExampleClass")}

Relevant fields:
{format_relevant_fields(ex_focal_class)}

Target method signature:
{ex_focal_method.get("full_signature", ex_focal_method.get("signature", "")).strip()}

Target method body:
{ex_focal_method.get("body", "").strip()}

EXAMPLE OUTPUT
{ex_test_case.get("body", "").strip()}

NOW GENERATE A TEST FOR THIS INPUT

Class: {class_name}

Relevant fields:
{fields_text}

Target method signature:
{method_sig}

Target method body:
{method_body}

Return only Java code for the test method.
Do not include explanations, markdown fences, imports, or a class wrapper.
"""

# Builds a chain-of-thought style prompt.
# The model is told to reason but only output final code.
def build_cot_prompt(sample: Dict[str, Any]) -> str:
    focal_class = sample.get("focal_class", {})
    focal_method = sample.get("focal_method", {})

    class_name = focal_class.get("identifier", "UnknownClass")
    fields_text = format_relevant_fields(focal_class)
    method_body = focal_method.get("body", "").strip()
    method_sig = focal_method.get("full_signature", focal_method.get("signature", "")).strip()

    return f"""You are given a Java class method.

Reason silently about:
1. important state and inputs,
2. edge cases and branches,
3. expected outputs and assertions.

Then generate exactly one valid JUnit test method.

Return only Java code for the final test method.
Do not include your reasoning, explanations, markdown fences, imports, or a class wrapper.

Class: {class_name}

Relevant fields:
{fields_text}

Target method signature:
{method_sig}

Target method body:
{method_body}
"""

# Selects the correct prompt
def make_prompt(
        sample: Dict[str, Any],
        strategy: str,
        few_shot_example: Optional[Dict[str, Any]] = None,
) -> str:
    if strategy == "zero":
        return build_zero_shot_prompt(sample)
    if strategy == "few":
        if few_shot_example is None:
            raise ValueError("few-shot strategy requires a few_shot_example")
        return build_few_shot_prompt(sample, few_shot_example)
    if strategy == "cot":
        return build_cot_prompt(sample)
    raise ValueError(f"Unsupported strategy: {strategy}")

# Makes generated output resemble a test by checking for
# @Test annotations or assertion-related tokens.
def is_valid_test_output(text: str) -> bool:
    """Basic validation: require @Test or some assert-like token."""
    if not text or not text.strip():
        return False
    markers = ["@Test", "assert", "Assertions.", "Assert.", "assertThat("]
    return any(marker in text for marker in markers)

# Calls LLM with retry logic.
# Retries on API errors or failed output validation.
# Prevents pipeline failure if transient issues.
def generate_test_body_with_retry(
        client: OpenAI,
        model: str,
        prompt: str,
        max_retries: int = 3,
        sleep_seconds: float = 2.0,
) -> str:
    last_error = None

    for attempt in range(1, max_retries + 1):
        try:
            response = client.responses.create(
                model=model,
                input=prompt,
            )
            output = response.output_text.strip()

            if not is_valid_test_output(output):
                raise ValueError("Model output failed validation: missing @Test/assert markers.")

            return output

        except Exception as e:
            last_error = e
            print(f"Attempt {attempt}/{max_retries} failed: {e}")
            if attempt < max_retries:
                time.sleep(sleep_seconds)

    raise RuntimeError(f"All retries failed. Last error: {last_error}")


def discover_json_files(dataset_root: Path) -> List[Path]:
    return sorted(dataset_root.rglob("*.json"))

# Selects a different sample to use as a few-shot example.
# Avoids self-referencing.
def choose_few_shot_example(files: List[Path], current_index: int) -> Path:
    return files[(current_index + 1) % len(files)]

# Checks if sample contains a usable focal method body.
# Skips incomplete dataset entries.
def has_focal_method_body(sample: Dict[str, Any]) -> bool:
    focal_method = sample.get("focal_method", {})
    body = focal_method.get("body", "")
    return bool(body and str(body).strip())

# 1. Loads dataset samples
# 2. Builds prompts based on selected strategy
# 3. Generates test cases using LLM
# 4. Validates outputs
# 5. Writes enriched JSON files for downstream analysis
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset_root", help="Folder containing Classes2Test JSON files")
    parser.add_argument("output_root", help="Folder to write generated JSON files into")
    parser.add_argument("strategy", choices=["zero", "few", "cot"])
    parser.add_argument("--model", default="gpt-5.4", help="OpenAI model name")
    parser.add_argument("--limit", type=int, default=0, help="Optional max number of files to process")
    parser.add_argument("--max-retries", type=int, default=3, help="Max retries on API/output validation errors")
    parser.add_argument("--sleep-seconds", type=float, default=2.0, help="Delay between retries")
    args = parser.parse_args()

    dataset_root = Path(args.dataset_root)
    output_root = Path(args.output_root)

    files = discover_json_files(dataset_root)
    if not files:
        raise SystemExit(f"No JSON files found under {dataset_root}")

    if args.limit > 0:
        files = files[:args.limit]

    client = OpenAI()

    processed = 0
    skipped_missing_body = 0
    failed_generation = 0

    for i, path in enumerate(files, start=1):
        sample = load_json(path)

        # Skips files with missing focal_method.body
        if not has_focal_method_body(sample):
            skipped_missing_body += 1
            print(f"[{i}/{len(files)}] skipped {path} (missing focal_method.body)")
            continue

        few_shot_example = None
        if args.strategy == "few":
            ex_path = choose_few_shot_example(files, i - 1)
            if ex_path == path and len(files) > 1:
                ex_path = files[i % len(files)]
            few_shot_example = load_json(ex_path)

            # If example lacks focal body try to find another one
            if not has_focal_method_body(few_shot_example):
                replacement_found = False
                for alt in files:
                    if alt != path:
                        candidate = load_json(alt)
                        if has_focal_method_body(candidate):
                            few_shot_example = candidate
                            replacement_found = True
                            break
                if not replacement_found:
                    print(f"[{i}/{len(files)}] failed {path} (no valid few-shot example found)")
                    failed_generation += 1
                    continue

        prompt = make_prompt(sample, args.strategy, few_shot_example)

        try:
            generated_body = generate_test_body_with_retry(
                client=client,
                model=args.model,
                prompt=prompt,
                max_retries=args.max_retries,
                sleep_seconds=args.sleep_seconds,
            )
        except Exception as e:
            print(f"[{i}/{len(files)}] failed {path} ({e})")
            failed_generation += 1
            continue

        # Replace only test_case.body and tag the output.
        #Keeps original metadata.
        sample.setdefault("test_case", {})
        sample["test_case"]["body"] = generated_body
        sample["generation_metadata"] = {
            "strategy": args.strategy,
            "model": args.model,
            "source_json": str(path),
            "prompt": prompt,
            "validation_rule": "output must contain @Test or assert-like marker",
        }

        relative = path.relative_to(dataset_root)
        out_path = output_root / relative
        save_json(out_path, sample)

        processed += 1
        print(f"[{i}/{len(files)}] wrote {out_path}")

    # Final summary statistics
    print("\nGeneration summary")
    print(f"Processed successfully: {processed}")
    print(f"Skipped (missing focal_method.body): {skipped_missing_body}")
    print(f"Failed generation: {failed_generation}")


if __name__ == "__main__":
    main()
