"""Combine ClassTestLinker results and calculate source-group means."""
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
RESULTS = BASE_DIR / "results"
SOURCES = ["human", "llm_zero", "llm_few", "llm_cot"]
INPUT_FILES = [RESULTS / f"{source}_results.csv" for source in SOURCES]


def main() -> None:
    missing = [str(path) for path in INPUT_FILES if not path.is_file()]
    if missing:
        raise SystemExit("Missing input CSV files: " + ", ".join(missing))

    frames = [pd.read_csv(path) for path in INPUT_FILES]
    combined = pd.concat(frames, ignore_index=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    combined.to_csv(RESULTS / "combined_results.csv", index=False)

    summary = combined.groupby("test_source").mean(numeric_only=True)
    summary.to_csv(RESULTS / "summary_table.csv")
    print(f"Combined results: {RESULTS / 'combined_results.csv'}")
    print(f"Summary table: {RESULTS / 'summary_table.csv'}")


if __name__ == "__main__":
    main()
