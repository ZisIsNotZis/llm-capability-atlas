"""Manual (hand-transcribed) scores for models that are not yet in the BenchLM
aggregation, with provenance. Ingested with the same benchmark keys so they enter
the same fitted matrix.

Qwen3.8-27B calibration check: 6 of the 10 Alibaba launch-chart values for
Qwen3.8-27B reproduce BenchLM's stored values *exactly* (deepSwe 42.2, nl2Repo
42.3, aaAutomationBench 48.2, aaBriefcaseElo 1391, gpqa 89.2, aaTerminalBench4 5.6),
so the chart is measured on BenchLM-comparable harnesses for those keys.
"""
import csv

MODELS = {
    "qwen4-35b-a3b": dict(
        model="Qwen4-35B-A3B",
        creator="Alibaba (Qwen)",
        sourceType="Open Weight",
        reasoningType="Hybrid reasoning (effort: off/low/high/xhigh)",
        releaseDate="2026-12-04",
        contextWindowTokens=1048576,
        familyKey="qwen4-35b-a3b",
        variantType="base",
        note=("35B total / ~3B active MoE, Apache-2.0, native 1M context, "
              "text+image+video input. Vendor launch chart, reasoning_effort=high."),
        inputPrice=0.06, outputPrice=0.48,
        modality="text, image, video (input) -> text",
        source="https://huggingface.co/Qwen/Qwen4-35B-A3B + Alibaba launch chart",
    ),
}

SCORES = [
    # (model, benchmark, score, harness note)
    ("qwen4-35b-a3b", "deepSwe", 61.8, "DeepSWE v1.1"),
    ("qwen4-35b-a3b", "terminalBench41", 21.2, "Terminal-Bench 4.1"),
    ("qwen4-35b-a3b", "frontierCode2", 16.1, "FrontierCode-AA 2.0"),
    ("qwen4-35b-a3b", "nl2Repo", 51.7, "NL2Repo"),
    ("qwen4-35b-a3b", "apexAgents", 59.0, "APEX-Agents v1.1"),
    ("qwen4-35b-a3b", "aaBriefcaseElo", 1486, "AA-Briefcase v1.1 (Elo)"),
    ("qwen4-35b-a3b", "aaAutomationBench", 57.9, "AutomationBench-AA"),
    ("qwen4-35b-a3b", "gpqa", 86.9, "GPQA Diamond"),
    ("qwen4-35b-a3b", "chartography", 27.8, "Chartography"),
]


def write(path="data/curated/manual_scores.csv"):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["model", "benchmark", "score", "harness"])
        for r in SCORES:
            w.writerow(r)
    return path


if __name__ == "__main__":
    print(write())
