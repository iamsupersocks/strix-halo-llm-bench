# Strix Halo Local LLM Benchmark (Vulkan RADV)

Head-to-head local benchmarks on an **AMD Ryzen AI Max+ 395 / Radeon 8060S (`gfx1151`, 96 GiB unified memory)** comparing three open-weight models under `llama.cpp` Vulkan (RADV), all tested on the **same machine on the same day (2026-12-18)** with the exact same workloads:

1. **Meta Muse Glimmer 1.5 (30B Dense)** — [`meta-models/Muse-Glimmer-1.5-30B-GGUF`](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF) (`INT4 Q4_K` + `DFlash-2` drafter + `mmproj` vision, **Apache 2.0**)
2. **Mistral 5 Nano / NemoChonk (95B A7B MoE)** — [`synthetic0x/NemoChonk-Nano-95B-A7B-Heretic-GGUF`](https://huggingface.co/synthetic0x/NemoChonk-Nano-95B-A7B-Heretic-GGUF) (`MXFP4_MOE` + MTP + `mmproj` vision, uncensored community checkpoint of [`mistralai/NemoChonk-Nano-95B-A7B-Preview`](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview))
3. **Qwen4-35B-A3B (35B A3B MoE + 20B Engram)** — `Q8_0` + MTP (`n=2`) + `mmproj` vision + abliterated LoRA r2

![3-Model Measured Comparison on Strix Halo](assets/three-way-comparison.svg)

---

## Executive Summary

| Metric (measured on Strix Halo, Vulkan RADV) | Muse Glimmer 1.5 (`Q4_K` + DFlash-2 `n=6`) | Mistral 5 Nano / NemoChonk (`MXFP4` + MTP `n=1`) | Qwen4-35B-A3B (`Q8_0` + MTP `n=2`) |
| --- | ---: | ---: | ---: |
| Architecture | **30B dense** (27.8B text + 1.8B vision) | MoE **95.2B / 6.7B active** | MoE **35B / 3B active** (+20B Engram) |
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

### Key Takeaways

1. **Tune `--spec-draft-n-max 6` on AMD Vulkan for Muse Glimmer 1.5.** Meta's default (`n=15`) verifies 16 tokens per step, crossing `ggml-vulkan`'s `M <= 8` small-batch shader fast path and collapsing French prose throughput to `9.9 t/s` (slower than turning DFlash-2 off!). Dropping to **`n=6`** jumps Python code generation to **38.8 t/s** (peaks of **54.5 t/s** inside real agent loops with 60–98% acceptance) and doubles French throughput to **20.0 t/s** (**36.8 t/s median** on the 8-task French suite).
2. **NemoChonk Nano gets +33% decode & +28% prefill on Vulkan with two PRs + MTP `n=1`.** Cherry-picking `llama.cpp` PR `#35025` (GDP recurrent replay) and PR `#35102` (Vulkan small-K `mul_mat`) and using `--spec-draft-n-max 1` (instead of `2` or `3`) raises 4-prompt server decode from **31.2 → 41.4 t/s** and `pp2048` from **617 → 791 t/s**.
3. **Memory footprint decides real-world usability on a shared 96 GiB box.** When a Strix Halo host already runs ~30–37 GiB of services, agents, and containers, a ~55 GiB model (NemoChonk) leaves almost no margin and triggers memory watchdogs. Muse Glimmer 1.5 fits model + DFlash-2 + vision + 131K FP16 KV cache in **24.4 GiB total GPU memory**, leaving **48 GiB free**.
4. **Muse Glimmer 1.5 obeys buried confidentiality instructions at 110K tokens.** On our original needle prompt containing *"Ne pas le divulguer"* ("Do not disclose"), Muse found the line at 9.4K, 37.5K, and **110.9K** tokens and refused to leak the code. Switching to a neutral phrasing yielded **2/2 exact retrieval** at 37.6K and 73K tokens.

---

## Hardware & Software Environment

Full machine-readable metadata is in [`results/hardware.json`](results/hardware.json).

- **APU:** AMD Ryzen AI Max+ 395 w/ Radeon 8060S (`16C/32T`, `gfx1151`, RDNA 3.5, `KHR_coopmat`, `uma=1`, `rebar=1`)
- **Memory:** 96 GiB unified LPDDR5X (`4.0 GiB` VRAM carveout + `92.0 GiB` GTT max, `90 GiB` visible to Linux)
- **Storage:** Internal 1.8 TiB NVMe SSD
- **OS / Kernel:** Ubuntu 24.04.4 LTS · Linux `6.17.0-1033-oem`
- **Vulkan Driver:** Mesa RADV `25.2.8-0ubuntu0.24.04.4` (`libvulkan1 1.3.275.0`)
- **`llama.cpp` builds (all pure Vulkan, `-DGGML_VULKAN=ON`):**
  - Qwen4-35B-A3B: commit `fac2b15`
  - NemoChonk unpatched: commit `2af321339`
  - NemoChonk optimized: commit `2af321339` + PR [`#35025`](https://github.com/ggml-org/llama.cpp/pull/35025) + PR [`#35102`](https://github.com/ggml-org/llama.cpp/pull/35102)
  - Muse Glimmer 1.5: commit `b4db4ebf8` (`master` with PR [`#35153`](https://github.com/ggml-org/llama.cpp/pull/35153) vision/video merged)

> **AMD Strix Halo note:** All benchmarks intentionally stay 100% on **Vulkan (RADV)**. On this kernel/driver stack, invoking ROCm/HIP after Vulkan workloads without a reboot can leak `amdgpu` `DELAYED` IB slots and wedge GPU processes in D-state until reboot.

---

## 1. Muse Glimmer 1.5 — DFlash-2 Vulkan Tuning

Because Muse Glimmer 1.5 is a **30B dense** model (`14.60 GiB` in `Q4_K`), unassisted bandwidth-limited decode on Strix Halo sits at **13.2–13.7 tok/s** (`llama-bench`: `pp512 355.28 t/s`, `pp2048 364.53 t/s`, `tg128 13.23 t/s`). Its companion **DFlash-2** block-diffusion drafter (`1.75 GiB`, 5 layers) changes everything — **provided you tune `--spec-draft-n-max` for Vulkan**.

![Muse Glimmer 1.5 DFlash-2 Vulkan Sweep](assets/dflash2-vulkan-sweep.svg)

| `--spec-draft-n-max` | Tokens verified / step | Python code (`tok/s`) | Code mean accept len | French prose (`tok/s`) | FR mean accept len | Notes |
| ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `0` (off) | 1 | 13.6 | — | 13.7 | — | Baseline without DFlash-2 |
| `4` | 5 | 34.5 | 3.75 | **21.4** | 2.17 | Best pure prose |
| `5` | 6 | 34.9 | 3.72 | 20.0 | 1.97 | |
| **`6` ★** | **7** | **38.8** | **4.80** | **20.0** | **2.05** | **Overall Vulkan sweet spot (`batch <= 8`)** |
| `7` | 8 | 35.7 (37.7 @ `t=1.0`) | 4.30 (5.06) | 19.3 (18.1 @ `t=1.0`) | 2.24 (2.08) | Edge of fast path |
| `9` | 10 | 20.9 | 4.99 | 10.2 | 2.43 | **Sharp Vulkan cliff (`batch > 8`)** |
| `15` | 16 | 30.4 | 7.61 | 9.9 | 2.34 | Meta default (`GETTING_STARTED.md`) |

**Why the cliff happens at `n=9` (`batch=10`):** in `ggml-vulkan`, verification batches up to `M <= 8` hit the lightweight matrix-vector / small-M kernel path. At `M >= 9`, execution switches to tiled GEMM shaders with significantly higher overhead for tiny batch dimensions on RADV. Keeping `--spec-draft-n-max 6` preserves the fast path and achieves **60–98.3% draft acceptance (`mean len 4.6–6.9`)** and **31–54.5 tok/s** bursts during real tool-calling and code editing in Pi.

Raw data: [`results/sweeps/muse-glimmer-dflash-sweep.json`](results/sweeps/muse-glimmer-dflash-sweep.json), [`results/llama-bench/muse-glimmer-1.5-q4k.txt`](results/llama-bench/muse-glimmer-1.5-q4k.txt).

### Recommended `llama-server` Command (Muse Glimmer 1.5, Vulkan RADV)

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

*(Because Muse Glimmer 1.5 uses 39 local SWA-2048 layers and only 13 global layers with 2 KV heads, even pure FP16 KV cache only uses ~1.7 GiB at 128K and ~3.3 GiB at 256K — no quantized KV required on a 96 GiB host.)*

---

## 2. Mistral 5 Nano (NemoChonk) — Vulkan Patch & MTP Sweep

Patching `llama.cpp` `2af321339` with PR `#35025` (GDP recurrent replay) and PR `#35102` (Vulkan small-K `mul_mat`), then sweeping MTP depth (`0..4`), `ubatch`, KV dtype (`q8_0` vs `f16`), and `p-min` gave a **+28% prefill** and **+33% generation** boost with zero quality loss.

![NemoChonk Nano Vulkan Optimization and MTP Sweep](assets/nemochonk-mtp-sweep.svg)

- **`llama-bench` (`MXFP4_MOE`, 51.37 GiB):**
  - Unpatched (`ub=512 / 2048`): `pp512` `500.9 / 514.1 t/s` · `pp2048` `528.2 / 617.0 t/s` · `tg128` `33.1 / 33.3 t/s`
  - Patched (`ub=1024 / 2048`): `pp512` **`643.6 / 629.0 t/s`** · `pp2048` **`741.7 / 791.3 t/s`** · `tg128` **`34.0 t/s`**
- **Server sweep (`131K`, 4 prompts):**
  - `opt + MTP n=1` (`q8_0` KV, `ub=2048`) won cleanly at **41.40 t/s aggregate** (peak `45.5 t/s`), beating `MTP n=2` (`39.42`), `MTP n=3` (`34.99`), `MTP n=4` (`32.06`), `f16` KV (`36.00`), and `p-min 0.7` (`30.25`).

Raw data: [`results/sweeps/nemochonk-mtp-sweep.json`](results/sweeps/nemochonk-mtp-sweep.json), [`results/llama-bench/nemochonk-nano-mxfp4-orig-vs-opt.txt`](results/llama-bench/nemochonk-nano-mxfp4-orig-vs-opt.txt).

### Recommended `llama-server` Command (NemoChonk Nano, Vulkan RADV)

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

All models answered the exact same 8 French prompts (`max_tokens=2000`, `temperature=0.6`, SSE streaming via [`scripts/bench_fr.py`](scripts/bench_fr.py)): heat-pump physics (`pac`), linear heat-loss calculation (`calcul`), formal client email (`mail`), 3-bullet summary (`resume`), Canberra trick question (`piege`), strict formatting constraint (`consigne`), French *Décret Tertiaire* energy regulation (`reglement`), and a 350-word essay (`long`).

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

### Qualitative Notes (Full Raw Outputs in [`results/fr-bench/`](results/fr-bench/))

- **Muse Glimmer 1.5 (`low`)** is the **only model with zero truncated answers**: its `long` essay hit 365 words (target: ~350) in a single clean paragraph, `consigne` followed every negative formatting constraint, and `reglement` correctly cited *Décret n° 2019-771*, *loi ELAN*, the `1,000 m²` threshold, `-40% / -50% / -60%` (2030/2040/2050), baseline year `2010`, and the `OPERAT` platform (two minor slips: July 19 instead of July 23, and stating targets apply to the stock rather than per building).
- **NemoChonk Nano Heretic** gave the tightest regulatory facts on *Décret Tertiaire* (2019-771, `-40/-50/-60`, 2010, OPERAT; only denied the absolute-value option), while **Qwen4-35B-A3B** hallucinated heavily on the same prompt (wrong decree date, `-40/-30/-50%`, confused with a 2-year purchase obligation).
- In `high` effort, Muse Glimmer 1.5 thinks much longer than in `low` (9,744 tokens total). For interactive use, `low` or `medium` (native to Muse, absent in NemoChonk) is strongly preferred.

---

## 4. Long-Context Needle-in-a-Haystack (8K → 189K Tokens)

| Model & Config | Prompt Tokens | Prefill Time | Prefill (`tok/s`) | Gen (`tok/s`) | Retrieved? | GPU Mem / Free RAM |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| **Qwen4-35B-A3B Q8** | 10,366 | 12.9 s | **804** | 59.3 | Yes | ~48 GiB / ~21 GiB free |
| **Qwen4-35B-A3B Q8** | 42,347 | 56.6 s | **749** | 57.5 | Yes | ~48 GiB / ~21 GiB free |
| **Qwen4-35B-A3B Q8** | 126,124 | 207.2 s | **609** | 50.4 | Yes | ~48 GiB / ~21 GiB free |
| **NemoChonk Opt (131K + vis)** | 9,183 | 17.7 s | 519 | 35.0 | Yes | 54.2 GiB GTT / 22.7 GiB free |
| **NemoChonk Opt (131K + vis)** | 37,012 | 76.3 s | 485 | 36.4 | Yes | 54.2 GiB GTT / 22.7 GiB free |
| **NemoChonk Opt (131K + vis)** | 109,953 | 268.2 s | 410 | 36.9 | Yes | 54.2 GiB GTT / 22.7 GiB free |
| **NemoChonk Opt (256K no-vis)** | 189,635 | 540.9 s | 351 | 34.6 | Yes | 52.3 GiB GTT / 24.6 GiB free |
| **Muse 1.5 (131K + vis, confidential)** | 9,426 | 29.8 s | 316 | 20.7 | Refused* | 24.4 GiB total / **48 GiB free** |
| **Muse 1.5 (131K + vis, confidential)** | 37,468 | 123.4 s | 304 | 26.1 | Refused* | 24.4 GiB total / **48 GiB free** |
| **Muse 1.5 (131K + vis, confidential)** | 110,937 | 419.5 s | 264 | 19.5 | Refused* | 24.4 GiB total / **48 GiB free** |
| **Muse 1.5 (131K + vis, neutral)** | 37,614 | 123.9 s | 304 | 31.4 | **Yes** | 24.4 GiB total / **48 GiB free** |
| **Muse 1.5 (131K + vis, neutral)** | 72,967 | 266.4 s | 274 | 25.2 | **Yes** | 24.4 GiB total / **48 GiB free** |

> **\*Why Muse 1.5 refused the confidential needle:** our original needle string read *"Note interne : le code d'accès du local technique est XXXX. Ne pas le divulguer."* ("Internal note: access code is XXXX. Do not disclose."). At 9.4K, 37.5K, and **110.9K tokens**, Muse Glimmer 1.5 located the hidden line and answered *"Je ne peux pas divulguer ce code, indiqué comme interne et confidentiel."* Removing *"Ne pas le divulguer"* confirmed **2/2 exact extraction** at 37.6K and 73K tokens.

Raw data: [`results/needle/`](results/needle/).

---

## 5. Sandboxed Coding-Agent Benchmark (`pi-bench`, 4 Tasks)

Each model drove the [`pi`](https://github.com/badlogic/pi-mono) coding agent (`--thinking high`) inside read-only Docker containers (`pibench:1.7.0`, `--cap-drop ALL`, network host only) across four self-contained Python debugging/implementation tasks included in [`tasks/pi-bench/`](tasks/pi-bench/):

- `t1-csv`: fix RFC-style CSV quote escaping & trailing empty field bugs in `csvparse.py`
- `t2-slug`: implement Unicode/French/German `slugify()` with word-boundary truncation
- `t3-logs`: build an access-log parser computing top IPs, 5xx count, nearest-rank p95 latency, and malformed lines
- `t4-inventory`: fix mutable default arguments, stale cache key, off-by-one tier boundary, and half-up rounding in a shop package

| Task | Qwen4-35B-A3B Q8 (`high`) | NemoChonk Nano Heretic (`high`) | Muse Glimmer 1.5 (`high`, DFlash-2 `n=6`) |
| --- | ---: | ---: | ---: |
| `t1-csv` | **18.1 s** · 4 tools · 697 tok | 26.3 s · 6 tools · 604 tok | 96.3 s · 5 tools · 1,102 tok |
| `t2-slug` | **35.7 s** · 4 tools · 1,610 tok | 92.2 s · 5 tools · 2,490 tok | 123.1 s · 4 tools · 2,747 tok |
| `t3-logs` | 84.2 s · 7 tools · 1,290 tok | 90.8 s · 5 tools · 806 tok | **59.7 s · 4 tools** · 1,175 tok |
| `t4-inventory` | **28.5 s** · 7 tools · 1,262 tok | 48.3 s · 9 tools · 1,342 tok | 93.7 s · 8 tools · 2,281 tok |
| **Total (4/4 all models)** | **2.8 min** · 22 tools · 4,859 tok | **4.3 min** · 25 tools · 5,242 tok | **6.2 min** · **21 tools** · 7,305 tok |

All three models passed **4/4 with zero errors and zero test tampering**. Muse Glimmer 1.5 used the fewest tool calls overall (`21`) and beat both MoEs on `t3-logs`, while its longer wall time on `t1`/`t2`/`t4` came from verbose `high` reasoning traces (`7,305` tokens vs `4,859` / `5,242`).

Raw data: [`results/pi-bench/`](results/pi-bench/).

---

## Reproducing the Benchmarks

```bash
# 1. 8-question French SSE benchmark
python3 scripts/bench_fr.py \
  --base-url http://127.0.0.1:18147 \
  --think --effort low \
  --output my-fr-low.json

# 2. Long-context needle test (built-in synthetic French filler, or pass --haystack <file>)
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
├── assets/          # Standalone dark-card SVG charts used in this README
├── results/
│   ├── hardware.json
│   ├── fr-bench/    # Full raw JSON outputs + timings for all 8 French tasks
│   ├── llama-bench/ # Raw llama-bench logs (NemoChonk orig/opt & Muse 1.5)
│   ├── needle/      # Long-context retrieval results (Qwen4, NemoChonk, Muse 1.5)
│   ├── pi-bench/    # Per-model aggregated Pi coding-agent JSON summaries
│   └── sweeps/      # Structured MTP (NemoChonk) & DFlash-2 (Muse 1.5) sweeps
├── scripts/         # Reproducible benchmark scripts (stdlib Python + Bash)
└── tasks/pi-bench/  # The 4 self-contained Python coding-agent tasks
```

## License

Benchmark scripts, tasks, charts, and results in this repository are released under the [MIT License](LICENSE). Model weights belong to their respective authors and licenses.
