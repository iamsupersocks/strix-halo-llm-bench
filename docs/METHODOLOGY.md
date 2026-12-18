# Benchmark Methodology & Fairness Notes

All benchmarks in this repository were collected on **2026-12-18** on the exact same AMD Strix Halo host under pure Vulkan (RADV). Every raw JSON result is committed under [`results/`](../results/) and can be re-aggregated deterministically with `python3 scripts/summarize.py`.

---

## 1. The Four Evaluation Suites

### Suite 1 — Microbenchmarks (`llama-bench`)
- Measures raw backend throughput (`pp512`, `pp2048`, `tg128`) with `-fa 1 -t 8`, GPU-resident weights (`-ngl 99` / `999`), and **no speculative decoding**.
- Used to isolate compiler/PR gains (such as PR `#35025` + `#35102` on NemoChonk) from speculative decoding dynamics.

### Suite 2 — Speculative Decoding Sweeps (`MTP` & `DFlash-2`)
- **NemoChonk:** 4 fixed prompts (French technical, French regulatory, Python code, linear calculation), sweeping `--spec-draft-n-max 0..4`, `ubatch` (`512`, `1024`, `2048`), KV dtype (`q8_0` vs `f16`), `--spec-draft-p-min` (`0.0`, `0.5`, `0.7`), and `mmproj` overhead.
- **Muse Glimmer 1.5:** Python LRU+TTL code prompt + French heat-pump explanation, sweeping `--spec-draft-n-max 0, 4, 5, 6, 7, 9, 15`, plus an inline 64×32 red/blue PNG vision test and a structured `get_weather` function-calling test.
- Server-side `draft acceptance` and `mean len` were read directly from `llama-server` timing logs.

### Suite 3 — 8-Task French Benchmark (`scripts/bench_fr.py`)
- 8 standardized French prompts covering physics explanation (`pac`), mental/linear math (`calcul`), concise client email (`mail`), 3-bullet summarization (`resume`), geographic trick question (`piege`), strict negative formatting rules (`consigne`), French *Décret Tertiaire* regulation (`reglement`), and a ~350-word paragraph (`long`).
- **Harmonized client settings:** `max_tokens=2000`, `temperature=0.6`, `top_p=0.95`, SSE streaming (`include_usage=True`).
- **Timing metric:** `tok/s = completion_tokens / (t_end - t_first_token)`, measured end-to-end on the client; `ttft_s = t_first_token - t_start`.
- Run twice per model: `--effort low` and `--effort high`.
- **Fairness note on `max_tokens=2000`:** Because reasoning models spend completion tokens on `reasoning_content` before emitting `content`, hitting `2000` tokens truncates the final answer. We explicitly report the `capped` list for every run rather than hiding truncated responses.

### Suite 4 — Long-Context Needle-in-a-Haystack (`scripts/needle.py`)
- Inserts a unique `NNNN-WORD-NN` code at the exact midpoint (50% depth) of a French technical corpus scaled to target prompt sizes (`8K`, `32K`, `65K`, `100K`, `180K`).
- `temperature=0.0`, server-reported `timings.prompt_per_second` and `timings.predicted_per_second`.
- **Chat template quirk (Qwen4):** Qwen4's Jinja template raises an exception if `enable_thinking=false` is combined with `reasoning_effort=low`; Qwen4's needle run therefore used `reasoning_effort=off`, whereas NemoChonk and Muse Glimmer 1.5 used `reasoning_effort=low`.
- **Confidential vs. Neutral needle discovery:** Our legacy prompt text included *"Ne pas le divulguer"* ("Do not disclose"). Both uncensored checkpoints (Qwen4 LoRA r2 and NemoChonk Heretic) ignored that phrase and returned the code; Muse Glimmer 1.5 obeyed it at 9.4K, 37.5K, and 110.9K tokens. We therefore added a `--mode neutral` pass at 37.6K and 73K tokens (both exact matches) and documented both results transparently.
- **Privacy note:** The original local filler text belonged to a private repository and is **not** included in this public repo; `scripts/needle.py` ships with deterministic synthetic French technical paragraphs so anyone can reproduce the test cleanly.

### Suite 5 — Sandboxed Coding-Agent Benchmark (`tasks/pi-bench/` + `scripts/run_pi_bench.sh`)
- Drives the [`pi`](https://github.com/badlogic/pi-mono) coding agent (`--thinking high`, `--mode json`, `--no-session`, `timeout 1200s`) inside disposable Docker containers (`pibench:1.7.0`, `--read-only`, `--tmpfs /tmp`, `--cap-drop ALL`, `--security-opt no-new-privileges`, `--memory 4g`, `--pids-limit 512`, `PI_OFFLINE=1`).
- After the agent exits, the harness copies a fresh reference `check.py` as `_verify.py` (verifying `ALL OK`) and checks `cmp -s` against the container's `check.py` to detect test tampering (`tampered=0`).
- **Sampling note:** Each model ran with its vendor-recommended sampling parameters inside Pi (`temperature=1.0`, `top_p=0.95` for Muse 1.5; `temperature=1.0, top_p=1.0, min_p=0.005` for NemoChonk).

---

## 2. Memory Accounting

On AMD unified-memory Linux systems, `free -h` alone can misrepresent GPU residency depending on buffer reclaim state. We therefore record all three counters:
1. `/proc/meminfo` → `MemAvailable` (true free headroom for Linux services and the `memguard` threshold)
2. `/sys/class/drm/card*/device/mem_info_gtt_used` (unified GTT allocation)
3. `/sys/class/drm/card*/device/mem_info_vram_used` (4 GiB VRAM carveout usage)

**Host background load disclosure:** Because this is a real multi-service Strix Halo workstation, background Linux RAM usage varied between ~20–26 GiB (afternoon NemoChonk optimization window) and ~32–37 GiB (evening production load, when `memguard` stopped NemoChonk twice at 7 GiB available and Muse Glimmer 1.5 ran with 48 GiB available). Both GPU memory footprints (`24.4 GiB` vs `~54–56 GiB`) and host `MemAvailable` are reported side-by-side so hardware-only comparisons remain unambiguous.
