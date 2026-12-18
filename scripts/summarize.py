#!/usr/bin/env python3
"""Deterministic report verifier and summary generator from raw JSON artifacts in results/.

Usage:
  python3 scripts/summarize.py          # Print Markdown summary tables
  python3 scripts/summarize.py --check  # Verify all JSONs, SVGs, and expected counts (CI mode)
"""
import argparse
import glob
import json
import pathlib
import statistics
import sys
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_json(path: pathlib.Path):
    return json.loads(path.read_text(encoding="utf-8"))


def summarize_fr():
    print("## 8-Task French Benchmark (from results/fr-bench/*.json)\n")
    print("| Run | Median tok/s | Min–Max tok/s | Wall (s) | Tokens | Capped (>=2000) |")
    print("| --- | ---: | ---: | ---: | ---: | --- |")
    files = sorted((ROOT / "results" / "fr-bench").glob("*.json"))
    assert len(files) >= 6, f"Expected >=6 fr-bench files, got {len(files)}"
    for p in files:
        rows = load_json(p)
        assert len(rows) == 8, f"{p.name}: expected 8 prompts, got {len(rows)}"
        ts = sorted(r["tok_s"] for r in rows)
        med = ts[len(ts) // 2]
        wall = sum(r["total_s"] for r in rows)
        toks = sum(r["completion_tokens"] for r in rows)
        capped = [r["key"] for r in rows if r["completion_tokens"] >= 2000]
        print(f"| `{p.stem}` | {med:.1f} | {ts[0]:.1f} – {ts[-1]:.1f} | {wall:.0f} | {toks:,} | {capped} |")
    print()


def summarize_needle():
    print("## Long-Context Needle Retrieval (from results/needle/*.json)\n")
    print("| Suite | Prompt Tokens | Prefill (t/s) | Gen (t/s) | Found | Answer (truncated) |")
    print("| --- | ---: | ---: | ---: | --- | --- |")
    for p in sorted((ROOT / "results" / "needle").glob("*.json")):
        rows = load_json(p)
        for r in rows:
            ans = (r.get("answer") or "").replace("|", "/").replace("\n", " ")[:48]
            print(
                f"| `{p.stem}` | {r['prompt_tokens']:,} | {r['prefill_tok_s']} | "
                f"{r['gen_tok_s']:.1f} | {r['found']} | {ans} |"
            )
    print()


def summarize_pi():
    print("## Sandboxed Pi Coding-Agent Benchmark (from results/pi-bench/*.json)\n")
    print("| Model | Score | Total Time | Tool Calls | Turns | Output Tokens |")
    print("| --- | ---: | ---: | ---: | ---: | ---: |")
    for p in sorted((ROOT / "results" / "pi-bench").glob("*.json")):
        d = load_json(p)
        assert d["passed"] == d["total_tasks"] == 4, f"{p.name}: unexpected score"
        assert all(t["tampered"] == 0 for t in d["tasks"]), f"{p.name}: tampering detected"
        print(
            f"| {d['model']} | {d['passed']}/{d['total_tasks']} | "
            f"{d['total_seconds']/60:.1f} min ({d['total_seconds']:.1f} s) | "
            f"{d['total_tool_calls']} | {d['total_turns']} | {d['total_output_tokens']:,} |"
        )
    print()


def check_integrity():
    json_files = sorted(glob.glob(str(ROOT / "results" / "**" / "*.json"), recursive=True))
    for jf in json_files:
        load_json(pathlib.Path(jf))
    svg_files = sorted((ROOT / "assets").glob("*.svg"))
    assert len(svg_files) >= 5, f"Expected >=5 SVG charts, got {len(svg_files)}"
    for sf in svg_files:
        ET.parse(sf)
    print(f"Integrity OK: {len(json_files)} JSON files and {len(svg_files)} SVG charts validated.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="Run integrity checks and summary assertions")
    args = ap.parse_args()
    summarize_fr()
    summarize_needle()
    summarize_pi()
    if args.check:
        check_integrity()


if __name__ == "__main__":
    main()
