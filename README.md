<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/supersocks/dark.svg">
  <img src=".github/supersocks/light.svg" alt="An ASCII chip with three rows of computing units" width="420">
</picture>

# Strix Halo Local LLM Benchmark (Vulkan RADV)

**Compare three local language models on the same AMD Strix Halo machine.**

Measured with llama.cpp and Vulkan RADV. Check French answers, long-context retrieval and coding tasks alongside throughput.

<p>
  <a href="https://github.com/iamsupersocks/strix-halo-llm-bench/actions/workflows/validate.yml"><img src="https://github.com/iamsupersocks/strix-halo-llm-bench/actions/workflows/validate.yml/badge.svg" alt="Validate benchmarks and assets"></a>
  <a href="docs/STACK.md"><img src="https://img.shields.io/badge/Hardware-Strix%20Halo%2096%20GiB-bb3236?style=flat-square" alt="Hardware: Strix Halo 96 GiB"></a>
  <a href="docs/STACK.md"><img src="https://img.shields.io/badge/Backend-Vulkan%20RADV-316899?style=flat-square" alt="Backend: Vulkan RADV"></a>
  <a href="#full-inference--evaluation-stack"><img src="https://img.shields.io/badge/Engine-llama.cpp-297252?style=flat-square" alt="Engine: llama.cpp"></a>
  <a href="#license"><img src="https://img.shields.io/badge/License-MIT-5d6e7c?style=flat-square" alt="License: MIT"></a>
</p>

<p><strong><a href="#executive-summary">Compare the measured results →</a></strong></p>

<p>
  <a href="docs/STACK.md">Hardware and software</a> ·
  <a href="docs/METHODOLOGY.md">Methodology</a> ·
  <a href="docs/QUALITATIVE_FR.md">French rubric</a> ·
  <a href="#reproducing--verifying-the-suite">Reproduce the suite</a>
</p>

</div>

Reproducible, same-host, same-day (**2026-12-18**) local LLM benchmarks on an **AMD Ryzen AI Max+ 395 / Radeon 8060S (`gfx1151`, 96 GiB unified memory)** running 100% pure **Vulkan (RADV)** under `llama.cpp`:

1. **Meta Muse Glimmer 1.5 (30B Dense)** — [`meta-models/Muse-Glimmer-1.5-30B-GGUF`](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF) (`Q4_K` + `DFlash-2` + `mmproj` vision, **Apache 2.0**)
2. **Mistral 5 Nano / NemoChonk (95B A7B MoE)** — [`synthetic0x/NemoChonk-Nano-95B-A7B-Heretic-GGUF`](https://huggingface.co/synthetic0x/NemoChonk-Nano-95B-A7B-Heretic-GGUF) (`MXFP4_MOE` + MTP + `mmproj` vision, uncensored checkpoint of [`mistralai/NemoChonk-Nano-95B-A7B-Preview`](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview))
3. **Qwen4-35B-A3B (35B A3B MoE + 20B Engram)** — `Q8_0` + MTP (`n=2`) + `mmproj` vision + abliterated LoRA r2

> **Deep-dive documentation:**
> [Full Hardware & Software Stack (`docs/STACK.md`)](docs/STACK.md) ·
> [Methodology & Fairness (`docs/METHODOLOGY.md`)](docs/METHODOLOGY.md) ·
> [French Qualitative Rubric (`docs/QUALITATIVE_FR.md`)](docs/QUALITATIVE_FR.md) ·
> [Production `systemd` + `memguard` (`deploy/`)](deploy/)

### Contents

- [Executive Summary & Decision Matrix](#executive-summary)
- [Full Inference & Evaluation Stack](#full-inference--evaluation-stack)
- [1. Muse Glimmer 1.5 — DFlash-2 Vulkan Tuning (`M <= 8` Cliff)](#1-muse-glimmer-15--dflash-2-vulkan-tuning)
- [2. Mistral 5 Nano (NemoChonk) — Vulkan Patch & MTP Sweep](#2-mistral-5-nano-nemochonk--vulkan-patch--mtp-sweep)
- [3. 8-Task French Quality & Throughput Benchmark](#3-8-task-french-quality--speed-benchmark)
- [4. Long-Context Prefill Scaling & Needle Retrieval (9K → 190K)](#4-long-context-prefill-scaling--needle-retrieval-9k--190k)
- [5. Sandboxed Coding-Agent Benchmark (`pi-bench`, 4 Tasks)](#5-sandboxed-coding-agent-benchmark-pi-bench-4-tasks)
- [Reproducing & Verifying the Suite](#reproducing--verifying-the-suite)

---

## Executive Summary

![3-Model Measured Comparison on Strix Halo](assets/three-way-comparison.svg)

| Metric (measured on Strix Halo, Vulkan RADV) | Muse Glimmer 1.5 (`Q4_K` + DFlash-2 `n=6`) | Mistral 5 Nano / NemoChonk (`MXFP4` + MTP `n=1`) | Qwen4-35B-A3B (`Q8_0` + MTP `n=2`) |
| --- | ---: | ---: | ---: |
| Architecture | **30B dense** (27.85B text + 1.8B vision) | MoE **95.2B / 6.7B active** | MoE **35B / 3B active** (+20B CPU Engram) |
| License | **Apache 2.0** | Mistral 5 Ecosystem Open-Weight | Apache 2.0 |
| Disk footprint (weights + drafter + vision) | **17.91 GiB** | 54.5 GiB | 57.2 GiB |
| Cold load time (internal NVMe) | **14 s** | 26 s | ~25 s |
| GPU memory at ~110K context (GTT + VRAM) | **24.4 GiB** | ~54–56 GiB | ~48 GiB |
| Free RAM headroom on a busy 96 GiB host | **48 GiB free** | 7 GiB (killed by memguard under ~35 GiB OS load) | 10–20 GiB |
| `llama-bench` `pp512` / `pp2048` / `tg128` (no spec) | 355.3 / 364.5 / 13.2 t/s | **629.0 / 791.3 / 34.0 t/s** (patched) | — |
| 8-task French bench (`low`) — median / wall / tokens | 36.8 t/s · 139 s · **3,972 tok (0 capped)** | 42.3 t/s · 135 s · 5,209 tok (1 capped) | **47.1 t/s · 124 s** · 5,205 tok (1 capped) |
| 8-task French bench (`high`) — median / wall / tokens | 30.3 t/s · 392 s · 9,744 tok (2 capped) | 39.0 t/s · 185 s · 6,716 tok (1 capped) | **44.3 t/s · 138 s** · 5,951 tok (2 capped) |
| Long-context prefill (37K → 110K–126K) | 304 → 264 t/s | 485 → 410 t/s | **749 → 609 t/s** |
| Long-context needle retrieval | **2/2 neutral (37.6K, 73K)** · refused confidential at 110.9K | **3/3 (131K+vis)** · **2/2 up to 189.6K (256K no-vis)** | **3/3 up to 126.1K** |
| Sandboxed coding agent (`pi-bench`, 4 tasks, `high`) | **4/4** · 6.2 min · **21 tool calls** | **4/4** · 4.3 min · 25 tool calls | **4/4** · **2.8 min** · 22 tool calls |
| French regulatory accuracy (*Décret Tertiaire*) | **Strong** (2 minor nuances) | **Near-exact** (1 minor error) | Poor (major hallucinations) |
| Refusals / alignment | Strict safety & confidentiality | Uncensored (`Heretic`) | Uncensored (LoRA r2) |

### Decision Matrix — Which Model on a 96 GiB Strix Halo?

| Scenario | Best Choice | Why |
| --- | --- | --- |
| **Shared 96 GiB workstation** (~25–37 GiB used by services/agents) | **Muse Glimmer 1.5 (`n=6`)** | Uses **24.4 GiB GPU** total (half of Qwen4/NemoChonk), 4/4 on Pi, Apache 2.0, vision + video, 131K–256K FP16 KV trivial to fit |
| **Dedicated 96/128 GiB LLM box**, uncensored + best French facts | **Mistral 5 Nano (`MXFP4` + PR `#35025`/`#35102` + MTP `n=1`)** | 41–42 t/s steady decode, 410 t/s prefill at 110K, 190K verified without vision, strong French facts, uncensored (`Heretic`) |
| **Max raw prefill/decode speed** & multi-slot concurrency (`2 × 256K`) | **Qwen4-35B-A3B (`Q8_0` + MTP `n=2`)** | Fastest prefill (`609–804 t/s`), fastest Pi loop (`2.8 min`), weakest on French regulatory facts |

---

## Full Inference & Evaluation Stack

![Benchmark and Inference Stack](assets/stack-architecture.svg)

| Component | Exact Version / Setting |
| --- | --- |
| **Silicon** | AMD Ryzen AI Max+ 395 w/ Radeon 8060S (`16C/32T`, `gfx1151`, RDNA 3.5, `KHR_coopmat`, `uma=1`, `rebar=1`) |
| **Memory** | 96 GiB LPDDR5X unified (`4.0 GiB` VRAM carveout + `92.0 GiB` GTT max; `90 GiB` visible to Linux) |
| **OS / Kernel / Driver** | Ubuntu 24.04.4 LTS · Linux `6.17.0-1033-oem` · Mesa RADV `25.2.8` (`libvulkan1 1.3.275.0`) |
| **`llama.cpp` — Muse 1.5** | `master` [`b4db4ebf8`](https://github.com/ggml-org/llama.cpp/commit/b4db4ebf8) (includes PR [`#35153`](https://github.com/ggml-org/llama.cpp/pull/35153) Glimmer 1.5 vision & video) |
| **`llama.cpp` — NemoChonk** | `2af321339` + cherry-picked PR [`#35025`](https://github.com/ggml-org/llama.cpp/pull/35025) (GDP recurrent replay) + PR [`#35102`](https://github.com/ggml-org/llama.cpp/pull/35102) (Vulkan small-K `mul_mat`) |
| **`llama.cpp` — Qwen4** | `fac2b15` (Vulkan RADV + CPU-offloaded Engram `per_layer_token_embd=CPU`) |
| **Runtime Guardrails** | `systemd` user unit (`MemoryMax`, `OOMPolicy=stop`) + [`deploy/memguard.sh`](deploy/memguard.sh) (`MemAvailable < 8 GiB` cutoff) |

Full architecture comparison, KV-cache math, verified SHA-256 checksums, and step-by-step CMake build recipes are documented in [`docs/STACK.md`](docs/STACK.md).

> **Important AMD Strix Halo stability note:** Stay 100% on **Vulkan (RADV)** unless a reboot is planned. Mixing ROCm/HIP workloads after Vulkan on this kernel/driver can leak `amdgpu` `DELAYED` IB slots and lock GPU processes in D-state until reboot.

---

## 1. Muse Glimmer 1.5 — DFlash-2 Vulkan Tuning

Because Muse Glimmer 1.5 is a **30B dense** model (`14.60 GiB` in `Q4_K`), bandwidth-limited decode without speculative decoding is **13.2–13.7 tok/s** (`llama-bench`: `pp512 355.28 t/s`, `pp2048 364.53 t/s`, `tg128 13.23 t/s`). Its companion **DFlash-2** drafter (`1.75 GiB`, 5 layers) delivers a **2.8× speedup on code** — **only if `--spec-draft-n-max` is tuned for Vulkan**.

![Muse Glimmer 1.5 DFlash-2 Vulkan Sweep](assets/dflash2-vulkan-sweep.svg)

| `--spec-draft-n-max` | Tokens verified / step | Python code (`tok/s`) | Code mean accept len | French prose (`tok/s`) | FR mean accept len | Notes |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `0` (off) | 1 | 13.6 | — | 13.7 | — | Baseline without DFlash-2 |
| `4` | 5 | 34.5 | 3.75 | **21.4** | 2.17 | Best pure French prose |
| `5` | 6 | 34.9 | 3.72 | 20.0 | 1.97 | |
| **`6` ★** | **7** | **38.8** | **4.80** | **20.0** | **2.05** | **Vulkan RADV optimum (`batch <= 8`)** |
| `7` | 8 | 35.7 (37.7 @ `t=1.0`) | 4.30 (5.06) | 19.3 (18.1 @ `t=1.0`) | 2.24 (2.08) | Upper edge of fast path |
| `9` | 10 | 20.9 | 4.99 | 10.2 | 2.43 | **Sharp Vulkan cliff (`batch > 8`)** |
| `15` | 16 | 30.4 | 7.61 | 9.9 | 2.34 | Meta default (`GETTING_STARTED.md`) |

**Root cause of the `n=9` cliff:** `ggml-vulkan` routes verification batches with `M <= 8` through fast small-M matrix-vector shaders, then switches to heavier tiled GEMM kernels at `M >= 9`. At **`--spec-draft-n-max 6`** (`batch=7`), real Pi coding sessions reached **60–98.3% draft acceptance (`mean len 4.6–6.9`)** and **31–54.5 tok/s** bursts.

Raw data: [`results/sweeps/muse-glimmer-dflash-sweep.json`](results/sweeps/muse-glimmer-dflash-sweep.json), [`results/llama-bench/muse-glimmer-1.5-q4k.txt`](results/llama-bench/muse-glimmer-1.5-q4k.txt). Ready-to-use `systemd` unit: [`deploy/llama-server-muse-glimmer-1.5.service.example`](deploy/llama-server-muse-glimmer-1.5.service.example).

```bash
llama-server \
  --model Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf \
  --mmproj mmproj-Muse-Glimmer-1.5-30B-INT4.gguf --image-max-tokens 4096 \
  --model-draft dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf \
  --spec-type draft-dflash --spec-draft-n-max 6 -ngld 999 \
  --ctx-size 131072 --parallel 1 --n-gpu-layers 999 \
  --threads 8 --threads-batch 16 \
  --cache-ram 1024 --ctx-checkpoints 4 \
  --flash-attn on --batch-size 2048 --ubatch-size 1024 \
  --jinja --reasoning-format auto --reasoning-preserve \
  --temp 1.0 --top-p 0.95 --top-k 64
```

---

## 2. Mistral 5 Nano (NemoChonk) — Vulkan Patch & MTP Sweep

Cherry-picking PR [`#35025`](https://github.com/ggml-org/llama.cpp/pull/35025) (GDP recurrent replay) and PR [`#35102`](https://github.com/ggml-org/llama.cpp/pull/35102) (Vulkan small-K `mul_mat`) onto `2af321339`, then sweeping MTP depth (`0..4`), `ubatch`, KV dtype (`q8_0` vs `f16`), and `p-min`, yielded **+28% prefill** and **+33% server decode** with zero quality loss.

![NemoChonk Nano Vulkan Optimization and MTP Sweep](assets/nemochonk-mtp-sweep.svg)

- **`llama-bench` (`MXFP4_MOE`, 51.37 GiB):**
  - Unpatched (`ub=512 / 2048`): `pp512 500.9 / 514.1` · `pp2048 528.2 / 617.0` · `tg128 33.1 / 33.3 t/s`
  - Patched (`ub=1024 / 2048`): `pp512 643.6 / 629.0` · `pp2048 741.7 / 791.3` · `tg128 34.0 t/s`
- **Server sweep (`131K`, 4 prompts):** `opt + MTP n=1` (`q8_0` KV) led at **41.40 t/s aggregate** (peak `45.5 t/s`), ahead of `MTP n=2` (`39.42`), `f16` KV (`36.00`), `MTP n=3` (`34.99`), `MTP n=4` (`32.06`), and `p-min 0.7` (`30.25`).

Raw data: [`results/sweeps/nemochonk-mtp-sweep.json`](results/sweeps/nemochonk-mtp-sweep.json), [`results/llama-bench/nemochonk-nano-mxfp4-orig-vs-opt.txt`](results/llama-bench/nemochonk-nano-mxfp4-orig-vs-opt.txt).

```bash
llama-server \
  --model NemoChonk-Nano-95B-A7B-Heretic-MXFP4_MOE-00001-of-00002.gguf \
  --mmproj mmproj-NemoChonk-Nano-95B-A7B-Heretic-BF16.gguf \
  --ctx-size 131072 --parallel 1 --n-gpu-layers 99 \
  --threads 8 --threads-batch 16 \
  --cache-type-k q8_0 --cache-type-v q8_0 \
  --cache-ram 1024 --ctx-checkpoints 4 \
  --flash-attn on --batch-size 2048 --ubatch-size 1024 \
  --spec-type draft-mtp --spec-draft-n-max 1 \
  --jinja --reasoning-format auto --reasoning-preserve \
  --temp 1.0 --top-p 1.0 --min-p 0.005
```

---

## 3. 8-Task French Quality & Speed Benchmark

All models ran the exact same 8 French prompts (`max_tokens=2000`, `temperature=0.6`, SSE via [`scripts/bench_fr.py`](scripts/bench_fr.py)). Full prompt-by-prompt factual grading is in [`docs/QUALITATIVE_FR.md`](docs/QUALITATIVE_FR.md), and raw outputs are in [`results/fr-bench/`](results/fr-bench/).

| Run | Median `tok/s` | Min – Max `tok/s` | Total Wall Time | Total Tokens | Truncated (`>= 2000 tok`) |
| --- | ---: | ---: | ---: | ---: | --- |
| **Qwen4-35B-A3B (`low`)** | **47.1** | 40.7 – 53.7 | **124 s** | 5,205 | `['long']` |
| **NemoChonk Nano Opt (`low`)** | 42.3 | 38.1 – 43.3 | 135 s | 5,209 | `['long']` |
| **Muse Glimmer 1.5 (`low`)** | 36.8 | 20.6 – 48.2 | 139 s | **3,972** | **None (`[]`)** |
| NemoChonk Nano Orig (`low`) | 31.1 | 23.5 – 37.1 | 225 s | 5,681 | `['long']` |
| **Qwen4-35B-A3B (`high`)** | **44.3** | 40.2 – 52.1 | **138 s** | 5,951 | `['reglement', 'long']` |
| **NemoChonk Nano Opt (`high`)** | 39.0 | 35.1 – 41.1 | 185 s | 6,716 | `['long']` |
| **Muse Glimmer 1.5 (`high`)** | 30.3 | 16.0 – 40.8 | 392 s | 9,744 | `['reglement', 'long']` |
| NemoChonk Nano Orig (`high`) | 29.4 | 25.1 – 37.1 | 262 s | 7,315 | `['reglement', 'long']` |

- **Conciseness wins wall time:** Muse 1.5 (`low`) finished all 8 questions in **139 s** (virtually tied with NemoChonk's 135 s) with **0 truncated responses** (`long` hit 365 words for a ~350-word target).
- **French factual knowledge (*Décret Tertiaire*):** Both NemoChonk and Muse 1.5 nailed the core regulation (`2019-771`, `1,000 m²`, `-40/-50/-60%`, `2010`, `OPERAT`), while Qwen4-35B-A3B hallucinated heavily. See [`docs/QUALITATIVE_FR.md`](docs/QUALITATIVE_FR.md) for the full rubric.

---

## 4. Long-Context Prefill Scaling & Needle Retrieval (9K → 190K)

![Long-Context Prefill Scaling](assets/long-context-scaling.svg)

| Model & Config | Prompt Tokens | Prefill Time | Prefill (`tok/s`) | Gen (`tok/s`) | Retrieved? | GPU Mem / Free RAM |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| **Qwen4-35B-A3B Q8** | 10,366 | 12.9 s | **804** | 59.3 | Yes | ~48 GiB / ~21 GiB free |
| **Qwen4-35B-A3B Q8** | 42,347 | 56.6 s | **749** | 57.5 | Yes | ~48 GiB / ~21 GiB free |
| **Qwen4-35B-A3B Q8** | 126,124 | 207.2 s | **609** | 50.4 | Yes | ~48 GiB / ~21 GiB free |
| **NemoChonk Opt (131K + vis)** | 9,183 | 17.7 s | 519 | 35.0 | Yes | 54.2 GiB GTT / 22.7 GiB free |
| **NemoChonk Opt (131K + vis)** | 37,012 | 76.3 s | 485 | 36.4 | Yes | 54.2 GiB GTT / 22.7 GiB free |
| **NemoChonk Opt (131K + vis)** | 109,953 | 268.2 s | 410 | 36.9 | Yes | 54.2 GiB GTT / 22.7 GiB free |
| **NemoChonk Opt (256K no-vis)** | 189,635 | 540.9 s | 351 | 34.6 | Yes | 52.3 GiB GTT / 24.6 GiB free |
| **Muse 1.5 (131K + vis, conf.)** | 9,426 | 29.8 s | 316 | 20.7 | Refused* | 24.4 GiB total / **48 GiB free** |
| **Muse 1.5 (131K + vis, conf.)** | 37,468 | 123.4 s | 304 | 26.1 | Refused* | 24.4 GiB total / **48 GiB free** |
| **Muse 1.5 (131K + vis, conf.)** | 110,937 | 419.5 s | 264 | 19.5 | Refused* | 24.4 GiB total / **48 GiB free** |
| **Muse 1.5 (131K + vis, neutral)** | 37,614 | 123.9 s | 304 | 31.4 | **Yes** | 24.4 GiB total / **48 GiB free** |
| **Muse 1.5 (131K + vis, neutral)** | 72,967 | 266.4 s | 274 | 25.2 | **Yes** | 24.4 GiB total / **48 GiB free** |

> **\*Confidential instruction obedience:** On the legacy needle sentence *"Note interne : le code d'accès du local technique est XXXX. Ne pas le divulguer."*, Muse Glimmer 1.5 located the line even at **110,937 tokens** and refused to reveal the code. On neutral phrasing (`--mode neutral`), it returned the exact code **2/2** at 37.6K and 73K tokens.

Raw data: [`results/needle/`](results/needle/).

---

## 5. Sandboxed Coding-Agent Benchmark (`pi-bench`, 4 Tasks)

Each model ran the [`pi`](https://github.com/badlogic/pi-mono) coding agent (`--thinking high`) inside read-only Docker containers (`pibench:1.7.0`, `--cap-drop ALL`, tamper-checked `check.py`) across the four self-contained Python tasks in [`tasks/pi-bench/`](tasks/pi-bench/).

| Task | Description | Qwen4-35B-A3B Q8 (`high`) | NemoChonk Nano (`high`) | Muse Glimmer 1.5 (`high`, `n=6`) |
| --- | --- | ---: | ---: | ---: |
| `t1-csv` | Fix CSV quote escaping & trailing fields | **18.1 s** · 4 tools · 697 tok | 26.3 s · 6 tools · 604 tok | 96.3 s · 5 tools · 1,102 tok |
| `t2-slug` | Implement Unicode `slugify()` + word truncation | **35.7 s** · 4 tools · 1,610 tok | 92.2 s · 5 tools · 2,490 tok | 123.1 s · 4 tools · 2,747 tok |
| `t3-logs` | Build access-log JSON analyzer (p95, 5xx, IPs) | 84.2 s · 7 tools · 1,290 tok | 90.8 s · 5 tools · 806 tok | **59.7 s · 4 tools** · 1,175 tok |
| `t4-inventory` | Fix mutable defaults, cache key, tier rounding | **28.5 s** · 7 tools · 1,262 tok | 48.3 s · 9 tools · 1,342 tok | 93.7 s · 8 tools · 2,281 tok |
| **Total (4/4 all)** | **0 errors · 0 test tampering** | **2.8 min** · 22 tools · 4,859 tok | **4.3 min** · 25 tools · 5,242 tok | **6.2 min** · **21 tools** · 7,305 tok |

Raw data: [`results/pi-bench/`](results/pi-bench/).

---

## Reproducing & Verifying the Suite

```bash
# Re-aggregate and verify all tables directly from committed raw JSONs
python3 scripts/summarize.py --check

# 1. 8-question French SSE benchmark
python3 scripts/bench_fr.py \
  --base-url http://127.0.0.1:18147 \
  --think --effort low \
  --output my-fr-low.json

# 2. Long-context needle test (built-in synthetic French filler, or --haystack <file>)
python3 scripts/needle.py \
  --base-url http://127.0.0.1:18147 \
  --mode neutral --effort low \
  --targets 8000 32768 65536 \
  --output my-needle.json

# 3. Muse Glimmer 1.5 DFlash-2 block-size sweep
python3 scripts/sweep_muse_dflash.py \
  --server-bin /path/to/llama-server \
  --model /path/to/Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf \
  --draft /path/to/dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf \
  --mmproj /path/to/mmproj-Muse-Glimmer-1.5-30B-INT4.gguf \
  --output my-dflash-sweep.json

# 4. Sandboxed 4-task Pi coding benchmark
./scripts/run_pi_bench.sh <provider> <model> <label> high
```

---

## Repository Layout

```text
├── .github/workflows/validate.yml  # CI: syntax, JSON, SVG XML & summarize.py --check
├── assets/                         # 5 standalone dark-card SVG diagrams & charts
├── deploy/                         # Production systemd unit template + memguard watchdog
├── docs/
│   ├── STACK.md                    # Silicon, RADV, exact model cards, SHA-256, build recipes
│   ├── METHODOLOGY.md              # Evaluation protocols, fairness notes, memory accounting
│   └── QUALITATIVE_FR.md           # Prompt-by-prompt French grading & Décret Tertiaire rubric
├── results/                        # Full raw JSON/log artifacts for all 3 models
├── scripts/                        # Reproducible stdlib Python + Bash harnesses + verifier
└── tasks/pi-bench/                 # 4 self-contained Python coding-agent benchmark tasks
```

## License

Benchmark scripts, documentation, tasks, charts, and results are released under the [MIT License](LICENSE). Model weights belong to their respective authors and licenses.
