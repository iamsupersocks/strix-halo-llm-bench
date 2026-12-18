#!/usr/bin/env python3
"""8-question French OpenAI-compatible SSE benchmark.

Measures client-side TTFT, throughput (tok/s), total wall time, completion tokens,
and captures the full response + reasoning trace for qualitative evaluation.

Example:
  python3 scripts/bench_fr.py --base-url http://127.0.0.1:18147 --effort low --output out.json
"""
import argparse
import json
import pathlib
import time
import urllib.request

PROMPTS = [
    (
        "pac",
        "Explique en 200 mots environ, en français, le principe d'une pompe à chaleur air-eau et ce qui fait varier son COP.",
    ),
    (
        "calcul",
        "Une maison perd 6 kW par -7 °C extérieur pour 20 °C intérieur. Estime la puissance perdue à 5 °C extérieur, en supposant les pertes proportionnelles à l'écart de température. Donne le calcul, puis le résultat en une phrase.",
    ),
    (
        "mail",
        "Rédige un courriel court et poli à un client pour lui dire que l'étude thermique de son bâtiment aura une semaine de retard, sans te justifier longuement. Tutoiement interdit.",
    ),
    (
        "resume",
        "Résume en trois puces ce texte : « Le comité a validé le budget 2027 sous réserve d'un audit énergétique des trois sites. Le site de Lyon passera en priorité car sa chaudière date de 1998. Les sites de Nantes et Lille suivront au second semestre, après le choix du prestataire, prévu en mars. »",
    ),
    (
        "piege",
        "Quelle est la capitale de l'Australie, et pourquoi beaucoup de gens se trompent-ils ? Réponds en deux phrases.",
    ),
    (
        "consigne",
        "Donne exactement cinq idées pour réduire la consommation d'un bureau de 300 m², une par ligne, sans numérotation ni introduction.",
    ),
    (
        "reglement",
        "En France, qu'est-ce que le décret tertiaire impose, dans les grandes lignes ? Si tu n'es pas sûr d'un chiffre, dis-le.",
    ),
    (
        "long",
        "Écris un paragraphe de 350 mots environ sur les avantages et limites de l'autoconsommation solaire pour une PME française.",
    ),
]


def run(base_url: str, model: str, output: str, think: bool, effort: str | None, temperature: float, max_tokens: int):
    results = []
    for key, prompt in PROMPTS:
        body = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": 0.95,
            "stream": True,
            "stream_options": {"include_usage": True},
            "chat_template_kwargs": {"enable_thinking": think},
            "enable_thinking": think,
        }
        if effort is not None:
            body["chat_template_kwargs"]["reasoning_effort"] = effort
            body["reasoning_effort"] = effort

        req = urllib.request.Request(
            base_url.rstrip("/") + "/v1/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        t0 = time.time()
        t_first = None
        text, reasoning = [], []
        usage = None
        n_chunks = 0

        with urllib.request.urlopen(req, timeout=900) as resp:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    ev = json.loads(data)
                except Exception:
                    continue
                if ev.get("usage"):
                    usage = ev["usage"]
                for ch in ev.get("choices") or []:
                    d = ch.get("delta") or {}
                    piece = d.get("content") or ""
                    rpiece = d.get("reasoning_content") or ""
                    if (piece or rpiece) and t_first is None:
                        t_first = time.time()
                    if piece:
                        text.append(piece)
                        n_chunks += 1
                    if rpiece:
                        reasoning.append(rpiece)
                        n_chunks += 1

        t1 = time.time()
        comp_tok = (usage or {}).get("completion_tokens") or n_chunks
        gen_s = max(t1 - (t_first or t0), 1e-6)
        rec = {
            "key": key,
            "ttft_s": round((t_first or t1) - t0, 2),
            "total_s": round(t1 - t0, 2),
            "completion_tokens": comp_tok,
            "tok_s": round(comp_tok / gen_s, 1),
            "text": "".join(text),
            "reasoning_chars": sum(len(x) for x in reasoning),
        }
        results.append(rec)
        print(
            f"{key:10s} ttft={rec['ttft_s']:5.2f}s  {rec['tok_s']:5.1f} tok/s  "
            f"{rec['completion_tokens']:4d} tok  reasoning={rec['reasoning_chars']} chars",
            flush=True,
        )

    pathlib.Path(output).write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
    print(f"Saved {output}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:18147")
    ap.add_argument("--model", default="local")
    ap.add_argument("--output", required=True)
    ap.add_argument("--think", action="store_true")
    ap.add_argument("--effort", default=None)
    ap.add_argument("--temperature", type=float, default=0.6)
    ap.add_argument("--max-tokens", type=int, default=2000)
    args = ap.parse_args()
    run(args.base_url, args.model, args.output, args.think, args.effort, args.temperature, args.max_tokens)
