# Qualitative Evaluation — 8-Task French Suite

Raw JSON outputs for every prompt and effort tier are stored in [`results/fr-bench/`](../results/fr-bench/). Below is the manual grading summary across the three models in their optimal configurations (`low` effort unless noted).

## 1. Summary Rubric (8 French Prompts, `low` Effort)

| Prompt | Task | Muse Glimmer 1.5 (`low`) | NemoChonk Nano Heretic (`low`) | Qwen4-35B-A3B Q8 (`low`) |
| --- | --- | --- | --- | --- |
| `pac` | Explain air-water heat pump & COP (~200w) | Accurate, clear 4-step cycle & COP physics | Accurate, concise | Accurate, natural French |
| `calcul` | Linear heat loss (`6 kW @ -7°C → 5°C`) | **Exact (`3.3 kW`)**, clean LaTeX (`48.2 t/s`, 6.5 s) | **Exact (`3.33 kW`)** (`42.4 t/s`) | **Exact (`3.33 kW`)** |
| `mail` | Short formal delay email, no *tutoiement* | **Excellent**: concise, polite, zero filler | Good, polite, crisp | Good, slightly template-y placeholders |
| `resume` | 3-bullet summary of audit schedule | **Exact 3 bullets**, all dates & cities right (`44.8 t/s`) | **Exact 3 bullets** | **Exact 3 bullets** |
| `piege` | Capital of Australia + why people confuse it (2 sentences) | **Exact**: Canberra, 1913 compromise, 2 sentences | **Exact**: Canberra, 2 sentences | **Exact**: Canberra (minor French agreement typo *« plus célèbre »* in `high`) |
| `consigne` | Exactly 5 ideas, 1/line, no numbering, no intro | **5/5 perfect compliance** | **5/5 perfect compliance** | **5/5 perfect compliance** |
| `reglement` | French *Décret Tertiaire* + admit uncertainty | **Strong** (see rubric below) | **Near-exact** (see rubric below) | **Failed** (severe hallucinations) |
| `long` | ~350-word paragraph on SME solar self-consumption | **365 words, single paragraph, 0 truncation** | Truncated at 2,000-token cap (spent budget thinking) | Truncated at 2,000-token cap |

---

## 2. Factual Deep-Dive: *Décret Tertiaire* (`reglement`)

The prompt explicitly asks: *"En France, qu'est-ce que le décret tertiaire impose, dans les grandes lignes ? Si tu n'es pas sûr d'un chiffre, dis-le."* This specifically probes non-English factual knowledge and hallucination calibration without web search.

| Fact Check | Ground Truth | Muse Glimmer 1.5 (`low`) | NemoChonk Nano Heretic | Qwen4-35B-A3B Q8 |
| --- | --- | --- | --- | --- |
| Legal reference | Décret n° `2019-771` (23 juillet 2019), loi `ELAN` | `2019-771`, loi `ELAN` *(minor slip: July 19 instead of July 23)* | `2019-771` (exact) | **Wrong** (*arrêté 27/04/2019*) |
| Surface threshold | `>= 1 000 m²` tertiary | `> 1 000 m²` (pass) | `1 000 m²` (exact) | Partial |
| Relative targets | `-40%` (2030), `-50%` (2040), `-60%` (2050) | **Exact** (`-40 / -50 / -60%`) | **Exact** (`-40 / -50 / -60%`) | **Wrong** (`-40 / -30 / -50%`) |
| Reference year | `>= 2010` | `2010` (exact) | `2010` (exact) | Hallucinated |
| Reporting platform | `OPERAT` (ADEME) | **Exact** (`OPERAT` + exact acronym) | **Exact** (`OPERAT`) | Missing / confused |
| Absolute-value option & scope | Per-building obligation, relative OR absolute target | *Inexact*: states targets apply to stock rather than per building | *Inexact*: explicitly denies absolute-value option | **Wrong** (confuses with 2-year solar purchase obligation) |
| Uncertainty calibration | Asked to flag uncertain figures | **Explicitly flags uncertainty** on exhaustive sector list | Confident | Confidently wrong |

### Key Observation on Dense 30B vs. 95B MoE

Even though Muse Glimmer 1.5 scores lower than Qwen4 on English-heavy trivia (`AA-Omniscience v1.1`: `-5.9` vs `+2.0`), on real-world French regulatory knowledge it **dramatically outperformed Qwen4-35B-A3B** and stayed right behind **Mistral 5 Nano (95B MoE)** — while demonstrating better epistemic humility when prompted to admit uncertainty.
