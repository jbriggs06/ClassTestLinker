"""Regenerate publication charts from the original aggregate summary CSV.

Only descriptive, static-analysis metrics are shown; no statistical
significance or test effectiveness is inferred.
"""
from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[1]
DATA = BASE_DIR / 'results' / 'summary_table.csv'
OUTPUT = BASE_DIR / 'figures'
ORDER = ['human', 'llm_zero', 'llm_few', 'llm_cot']
LABELS = ['Human-written', 'Zero-shot', 'Few-shot', 'CoT-style']


def main():
    OUTPUT.mkdir(parents=True, exist_ok=True)
    frame = pd.read_csv(DATA).set_index('test_source').loc[ORDER]
    for field in ['assertion_count','method_invocation_count','string_literal_count']:
        if frame[field].isna().any():
            raise ValueError(f'Missing values in {field}')
    x = np.arange(len(ORDER))
    fig, ax = plt.subplots(figsize=(9, 5.25), layout='constrained')
    vals = frame['assertion_count'].to_numpy()
    bars = ax.bar(x, vals)
    ax.bar_label(bars, fmt='%.2f', padding=3)
    ax.set_xticks(x, LABELS)
    ax.set_ylabel('Mean detected assertions per test')
    ax.set_title('Assertion frequency by source')
    ax.set_ylim(0, max(vals) * 1.24)
    ax.spines[['top', 'right']].set_visible(False)
    fig.savefig(OUTPUT / 'assertion_comparison.png', dpi=175)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9.5, 5.25), layout='constrained')
    width = 0.36
    calls = frame['method_invocation_count'].to_numpy()
    strings = frame['string_literal_count'].to_numpy()
    group_a = ax.bar(x-width/2, calls, width, label='Method-invocation proxy')
    group_b = ax.bar(x+width/2, strings, width, label='String literals')
    ax.bar_label(group_a, fmt='%.2f', fontsize=9, padding=3)
    ax.bar_label(group_b, fmt='%.2f', fontsize=9, padding=3)
    ax.set_xticks(x, LABELS)
    ax.set_ylabel('Mean detections per test')
    ax.set_title('Selected structural characteristics')
    ax.legend(frameon=False)
    ax.set_ylim(0, max(calls) * 1.28)
    ax.spines[['top','right']].set_visible(False)
    fig.savefig(OUTPUT / 'structural_comparison.png', dpi=175)
    plt.close(fig)
    print('Saved charts in', OUTPUT)


if __name__ == '__main__':
    main()
