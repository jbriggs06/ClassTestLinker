"""
ClassTestLinker

Static analysis tool for Classes2Test JSON samples.
The script links focal classes to their paired test classes and
extracts structural metrics from test bodies using regex-based analysis.

It performs lightweight, scalable analysis without requiring compilation
or execution, making it suitable for large-scale dataset processing.

Core functionality includes:
• assertion detection and per-type breakdown
• annotation and framework signal extraction
• mocking and interaction pattern detection
• complexity proxy computation (method calls, conditionals, literals)
• heuristic identification of potential test smells

The tool outputs a structured CSV dataset where each row represents
a test case enriched with structural metrics.

Designed as the analysis engine for comparing human-written and LLM-generated tests.
"""
import os
import json
import re
import glob
import csv
from typing import Dict, Any, List, Tuple

# --- Core assertion patterns (JUnit4/JUnit5 + common styles) ---
# These regex patterns approximate common assertion APIs across JUnit4,
# JUnit5, and matcher-based frameworks. The approach is intentionally
ASSERTION_PATTERNS = {
    "assertEquals": r"\bassertEquals\s*\(",
    "assertNotEquals": r"\bassertNotEquals\s*\(",
    "assertTrue": r"\bassertTrue\s*\(",
    "assertFalse": r"\bassertFalse\s*\(",
    "assertNull": r"\bassertNull\s*\(",
    "assertNotNull": r"\bassertNotNull\s*\(",
    "assertSame": r"\bassertSame\s*\(",
    "assertNotSame": r"\bassertNotSame\s*\(",
    "assertArrayEquals": r"\bassertArrayEquals\s*\(",
    "assertThrows": r"\bassertThrows\s*\(",
    "assertDoesNotThrow": r"\bassertDoesNotThrow\s*\(",
    "assertAll": r"\bassertAll\s*\(",
    "assertThat": r"\bassertThat\s*\(",
    "Assertions_qualified": r"\bAssertions\.\s*assert\w+\s*\(",
    "Assert_qualified": r"\bAssert\.\s*assert\w+\s*\(",
    "fail": r"\bfail\s*\(",
}

# Additional signals used to characterize test structure,
# mocking behavior, and potential complexity indicators.
OTHER_TEST_SIGNALS = {
    "mockito_verify": r"\bverify\s*\(",
    "mockito_when": r"\bwhen\s*\(",
    "mockito_mock": r"\bmock\s*\(",
    "expected_exception_junit4": r"@Test\s*\(\s*expected\s*=",
    "has_conditionals": r"\b(if|for|while|switch)\s*\(",
    "parameterized": r"@\s*ParameterizedTest\b",
    "disabled": r"@\s*(Disabled|Ignore)\b",
    "before": r"@\s*(Before|BeforeEach)\b",
    "after": r"@\s*(After|AfterEach)\b",
    "test_anno": r"@\s*Test\b",
}

COMPILED_ASSERTIONS = {k: re.compile(v) for k, v in ASSERTION_PATTERNS.items()}
COMPILED_SIGNALS = {k: re.compile(v) for k, v in OTHER_TEST_SIGNALS.items()}

def read_json(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def count_matches(rx: re.Pattern, text: str) -> int:
    return len(rx.findall(text))

def method_invocation_count(body: str) -> int:
    # Approximate count of method invocations using a simple pattern.
    # This is a heuristic proxy for test complexity.
    return len(re.findall(r"\.\s*[A-Za-z_]\w*\s*\(", body))

def string_literal_count(body: str) -> int:
    # Count of "..." string literals.
    return len(re.findall(r"\"[^\"]*\"", body))

def focal_usage_signals(body: str, focal_name: str) -> Tuple[bool, bool, bool]:
    # Heuristics: mentions class token, constructor use, static/member use
    mentions = bool(focal_name) and (focal_name in body)
    ctor = bool(focal_name) and bool(re.search(rf"\bnew\s+{re.escape(focal_name)}\s*\(", body))
    static_or_member = bool(focal_name) and bool(re.search(rf"\b{re.escape(focal_name)}\s*\.", body))
    return mentions, ctor, static_or_member

def basename_class(java_path: str) -> str:
    # src/.../Foo.java -> Foo
    if not java_path:
        return ""
    base = os.path.basename(java_path)
    if base.endswith(".java"):
        return base[:-5]
    return os.path.splitext(base)[0]

def run(dataset_root: str, out_csv: str, test_source: str) -> None:
    # Recursively discover all Classes2Test JSON samples.
    json_files = glob.glob(os.path.join(dataset_root, "**", "*.json"), recursive=True)

    rows: List[Dict[str, Any]] = []

    for fp in json_files:
        obj = read_json(fp)

        focal = obj.get("focal_class", {})
        testc = obj.get("test_class", {})
        testcase = obj.get("test_case", {})

        focal_id = focal.get("identifier", "") or ""
        focal_file = focal.get("file", "") or ""
        focal_simple = basename_class(focal_file) or focal_id

        test_id = testc.get("identifier", "") or ""
        test_file = testc.get("file", "") or ""

        body = testcase.get("body", "") or ""
        body_len = len(body)
        body_lines = body.count("\n") + (1 if body else 0)

        # Assertion breakdown
        assertion_counts = {k: count_matches(rx, body) for k, rx in COMPILED_ASSERTIONS.items()}
        total_assertions = sum(v for k, v in assertion_counts.items() if k not in ("fail",))

        # Other signals
        signal_counts = {k: count_matches(rx, body) for k, rx in COMPILED_SIGNALS.items()}
        invocations = method_invocation_count(body)
        strings = string_literal_count(body)

        mentions, ctor_use, static_use = focal_usage_signals(body, focal_simple)

        # Heuristic smell indicators.
        conditional_logic = signal_counts["has_conditionals"] > 0
        assertion_roulette_like = (total_assertions >= 5 and strings == 0)
        eager_test_like = (invocations >= 25)

        rows.append({
            "sample_json": os.path.basename(fp),
            "test_source": test_source,

            # Link fields
            "focal_class_identifier": focal_id,
            "focal_class_file": focal_file,
            "focal_class_simple": focal_simple,
            "test_class_identifier": test_id,
            "test_class_file": test_file,

            # Primary metrics
            "assertion_count": total_assertions,
            "assertion_density_per_1k_chars": (total_assertions / body_len * 1000.0) if body_len else 0.0,

            # Assertion breakdown
            **{f"count_{k}": v for k, v in assertion_counts.items()},

            # Structure + signals
            "test_annotation_count": signal_counts["test_anno"],
            "before_count": signal_counts["before"],
            "after_count": signal_counts["after"],
            "parameterized_count": signal_counts["parameterized"],
            "disabled_count": signal_counts["disabled"],

            "mockito_verify_count": signal_counts["mockito_verify"],
            "mockito_when_count": signal_counts["mockito_when"],
            "mockito_mock_count": signal_counts["mockito_mock"],
            "expected_exception_junit4": bool(signal_counts["expected_exception_junit4"]),

            # Complexity proxies
            "method_invocation_count": invocations,
            "string_literal_count": strings,
            "has_conditional_logic": conditional_logic,

            # Link validation heuristics
            "mentions_focal_token": mentions,
            "uses_focal_constructor": ctor_use,
            "uses_focal_static_or_member": static_use,

            # Smell-like heuristic flags
            "heuristic_assertion_roulette": assertion_roulette_like,
            "heuristic_eager_test": eager_test_like,

            # Body stats
            "test_body_length_chars": body_len,
            "test_body_lines": body_lines,
        })

    # Write aggregated results to CSV for downstream analysis.
    fieldnames = list(rows[0].keys()) if rows else []
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    print(f"ClassTestLinker: wrote {len(rows)} rows to {out_csv}")

def main() -> None:
    import sys

    if len(sys.argv) != 4:
        print("Usage: python class_test_linker.py <dataset_root> <out_csv> <test_source>")
        raise SystemExit(2)

    output_path = os.path.abspath(sys.argv[2])
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    run(sys.argv[1], output_path, sys.argv[3])


if __name__ == "__main__":
    main()
