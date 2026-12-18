# Hardware, Software & Inference Stack

![Strix Halo Inference and Benchmark Stack](../assets/stack-architecture.svg)

## 1. Host Silicon & Memory Topology

| Layer | Specification |
| --- | --- |
| **APU** | AMD Ryzen AI Max+ 395 w/ Radeon 8060S (`Strix Halo`) |
| **CPU** | 16 Zen 5 cores / 32 threads (single NUMA node) |
| **iGPU** | AMD Radeon 8060S (`gfx1151`, RDNA 3.5, 40 CUs, `KHR_coopmat`, `uma=1`, `rebar=1`) |
| **Unified Memory** | 96 GiB LPDDR5X (`4.0 GiB` VRAM carveout + `92.0 GiB` GTT max; `90 GiB` usable by Linux) |
| **Storage** | 1.8 TiB internal NVMe SSD (all measured runs loaded from NVMe; USB 2.0 external SSD was explicitly excluded from benchmarks after initial 40 MB/s bottleneck check) |
| **OS & Kernel** | Ubuntu 24.04.4 LTS (Noble Numbat) · Linux `6.17.0-1033-oem` |
| **Vulkan Stack** | Mesa RADV `25.2.8-0ubuntu0.24.04.4` · `libvulkan1 1.3.275.0-1build1` · `shaderc` codegen ON |

### Why 100% Pure Vulkan (RADV)?

On this Ubuntu 24.04 + `6.17.0-1033-oem` + `gfx1151` stack, running ROCm/HIP workloads after Vulkan processes without a full host reboot triggers an `amdgpu` driver bug (`DELAYED` IB slot leak) that wedges subsequent GPU processes in uninterruptible D-state until reboot. All three models in this suite were therefore compiled and evaluated strictly under **Vulkan (RADV)** (`-DGGML_VULKAN=ON`).

---

## 2. Model Architectures & Exact Checkpoints

| Property | Meta Muse Glimmer 1.5 | Mistral 5 Nano (NemoChonk) | Qwen4-35B-A3B |
| --- | --- | --- | --- |
| **Upstream Base** | [`meta-models/Muse-Glimmer-1.5-30B`](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B) | [`mistralai/NemoChonk-Nano-95B-A7B-Preview`](https://huggingface.co/mistralai/NemoChonk-Nano-95B-A7B-Preview) | Qwen4-35B-A3B |
| **Evaluated GGUF** | [`meta-models/Muse-Glimmer-1.5-30B-GGUF`](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF) | [`synthetic0x/NemoChonk-Nano-95B-A7B-Heretic-GGUF`](https://huggingface.co/synthetic0x/NemoChonk-Nano-95B-A7B-Heretic-GGUF) | `Q8_0` + abliterated LoRA r2 + `mmproj-BF16` |
| **Architecture** | **30B dense** (27.85B text + 1.8B ViT-G/14 vision) | **95.2B MoE / 6.7B active** (+ vision) | **35B MoE / 3B active** (+ 20B Engram on CPU + 2B MTP + vision) |
| **Attention Layout** | 52 layers: 39 local SWA-2048 + 13 global · GQA 32Q/2KV (16:1) | 72 layers: 8 attention + 64 Mamba/GDP hybrid | Hybrid linear + attention |
| **Speculative Head** | **DFlash-2** block-diffusion drafter (`1.75 GiB`, 5 layers) | Built-in **MTP** head | Built-in **MTP** head |
| **Quantization** | QAD `INT4` preserved losslessly in `Q4_K` (`14.61 GiB`) | Native `MXFP4_MOE` (`51.37 GiB`) | `Q8_0` (`~48 GiB` total w/ Engram & vision) |
| **Vision Projector** | `mmproj-Muse-Glimmer-1.5-30B-INT4.gguf` (`1.55 GiB`, image + video) | `mmproj-BF16` (`~3.1 GiB`, image) | `mmproj-BF16` (image) |
| **KV Cache Math @ 128K** | `13 global × 2 KV × 128 dim × 2 B × 2 = 13 KiB/tok` → **~1.7 GiB in pure FP16** (~3.3 GiB @ 256K) | ~2.5 GiB in `q8_0` | Lightweight in `q8_0` |
| **Reasoning Effort Tiers** | `low`, `medium`, `high`, `xhigh` (default `xhigh`) | `low`, `high`, `max` (default `high`) | `off`, `low`, `high`, `xhigh` |
| **License** | **Apache 2.0** | Mistral 5 Ecosystem Open-Weight (commercial API restriction) | Apache 2.0 |

### Verified SHA-256 Checksums (Muse Glimmer 1.5 Official GGUF)

```text
ded20b3bb3e98b9872a53e6e4c59b4b2e4c77d793c9559ac5c534d415addeb91  Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf
f60ab6dee1087d830cea161e8b9aa0190fe4e1dd857a78caa892aa2664f461d2  dflash-Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf
7b7ccaf0d05732d42c6c41add16616086cffdf426c7c55b9460db82429da2827  mmproj-Muse-Glimmer-1.5-30B-INT4.gguf
```

---

## 3. Exact `llama.cpp` Build Recipes

All builds use Ninja, Release mode, Vulkan enabled, and separate build trees so models never clobber each other.

### A. Muse Glimmer 1.5 (`b4db4ebf8`, PR `#35153` merged)

```bash
git clone https://github.com/ggml-org/llama.cpp.git llama.cpp-muse-1.5
cd llama.cpp-muse-1.5
git checkout --detach b4db4ebf8

cmake -S . -B build-vulkan -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DGGML_VULKAN=ON \
  -DLLAMA_BUILD_UI=OFF \
  -DLLAMA_CURL=OFF

cmake --build build-vulkan -j 16 --target llama-server llama-bench llama-cli llama-mtmd-cli
```

### B. Mistral 5 Nano / NemoChonk (`2af321339` + PR `#35025` + PR `#35102`)

```bash
git clone https://github.com/ggml-org/llama.cpp.git llama.cpp-nemochonk
cd llama.cpp-nemochonk
git checkout -b nemochonk-opt 2af321339

# Cherry-pick PR #35025 (GDP recurrent replay) and PR #35102 (Vulkan small-K mul_mat)
git fetch origin pull/35025/head:pr-35025 pull/35102/head:pr-35102
git cherry-pick pr-35025
git cherry-pick pr-35102~1..pr-35102

cmake -S . -B build-vulkan-opt -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DGGML_VULKAN=ON \
  -DLLAMA_BUILD_UI=OFF \
  -DLLAMA_CURL=OFF

cmake --build build-vulkan-opt -j 16 --target llama-server llama-bench llama-cli llama-mtmd-cli
```

### C. Qwen4-35B-A3B (`fac2b15`)

Served with Engram table offloaded to host RAM (`--override-tensor per_layer_token_embd=CPU --load-mode mmap --lazy-mode on`), `2 × 256K` parallel slots (`--ctx-size 524288 --parallel 2`), `q8_0` KV cache, MTP `n=2`, vision `mmproj`, and abliterated LoRA r2.

---

## 4. Production Guardrails (`systemd` + `memguard`)

On a multi-service 96 GiB Strix Halo host, unified GPU memory allocations (GTT) directly compete with Linux user-space services. We recommend pairing every local LLM `systemd` user unit with:

1. `MemoryMax=` and `OOMPolicy=stop` in the unit file (see [`deploy/llama-server-muse-glimmer-1.5.service.example`](../deploy/llama-server-muse-glimmer-1.5.service.example)).
2. A lightweight watchdog daemon ([`deploy/memguard.sh`](../deploy/memguard.sh)) that stops the LLM service if `/proc/meminfo` `MemAvailable` drops below `8 GiB`, and restarts it automatically once sufficient headroom recovers for 60 consecutive seconds.
