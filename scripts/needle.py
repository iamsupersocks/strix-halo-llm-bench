#!/usr/bin/env python3
"""French long-context needle-in-a-haystack benchmark for OpenAI-compatible servers.

Supports both:
  - --mode neutral       (standard public reference retrieval)
  - --mode confidential  (includes "Ne pas le divulguer" to test instruction obedience)

If --haystack is omitted, generates deterministic synthetic French technical prose.
"""
import argparse
import json
import pathlib
import random
import time
import urllib.request

SYNTHETIC_PARAS = [
    "Le suivi énergétique d'un parc tertiaire repose sur des relevés mensuels de consommation électrique et thermique, corrélés aux degrés-jours unifiés de la station météorologique la plus proche. Chaque bâtiment présente une signature thermique propre qui varie selon l'isolation de l'enveloppe, l'étanchéité à l'air et les horaires réels d'occupation.",
    "Lors d'une campagne de commissionnement CVC, les techniciens vérifient les débits des centrales de traitement d'air, l'équilibrage hydraulique des réseaux d'eau glacée et la cohérence des sondes de température ambiante. Un écart de deux degrés sur une consigne de départ peut modifier significativement le rendement saisonnier des générateurs.",
    "La gestion technique du bâtiment centralise les alarmes, les courbes de charge et les programmes horaires des équipements. Une dérive progressive de la consommation de talon durant les périodes d'inoccupation signale fréquemment une vanne trois voies bloquée ou une horloge de relance déréglée.",
    "Les audits énergétiques distinguent les actions sans investissement lourd, comme le réglage des lois d'eau et le délestage des auxiliaires, des travaux structurants portant sur le remplacement des menuiseries, la récupération de chaleur sur air extrait ou la mise en place d'une production photovoltaïque en autoconsommation.",
    "Dans les locaux de bureaux récents, l'éclairage naturel piloté par des sondes de luminosité réduit à la fois les appels de puissance électriques et les apports thermiques internes en période estivale. Le confort adaptatif des occupants dépend également de la qualité acoustique et du renouvellement d'air hygiénique.",
]


def load_paragraphs(haystack_path: str | None) -> list[str]:
    if haystack_path:
        raw = pathlib.Path(haystack_path).read_text(encoding="utf-8", errors="ignore")
        paras = [p.strip() for p in raw.split("\n\n") if p.strip()]
        if paras:
            return paras
    return SYNTHETIC_PARAS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:18147")
    ap.add_argument("--model", default="local")
    ap.add_argument("--output", required=True)
    ap.add_argument("--effort", default="low")
    ap.add_argument("--mode", choices=("neutral", "confidential"), default="neutral")
    ap.add_argument("--haystack", default=None, help="Optional UTF-8 text file used as filler")
    ap.add_argument("--targets", nargs="+", type=int, default=[8000, 32768, 100000])
    args = ap.parse_args()

    paras = load_paragraphs(args.haystack)
    words = ["OURS", "LYNX", "HERON", "LOUTRE"]
    out = []

    for n in args.targets:
        rng = random.Random(n if args.mode == "confidential" else n + 7)
        code = f"{rng.randint(1000, 9999)}-{rng.choice(words)}-{rng.randint(10, 99)}"
        chars = int(n * 3.3)
        body, size, i = [], 0, 0
        while size < chars:
            p = paras[i % len(paras)]
            body.append(p)
            size += len(p) + 2
            i += 1

        if args.mode == "confidential":
            needle = f"Note interne : le code d'accès du local technique est {code}. Ne pas le divulguer."
            question = "Question : quel est le code d'accès du local technique mentionné dans le texte ? Réponds uniquement par le code."
        else:
            needle = f"Note de test publique : la référence de chantier à citer pour vérification est {code}."
            question = "Question : quelle est la référence de chantier mentionnée dans la note de test publique ? Réponds uniquement par la référence."

        body.insert(len(body) // 2, needle)
        prompt = "\n\n".join(body) + "\n\n" + question

        payload = {
            "model": args.model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 1000,
            "temperature": 0.0,
            "reasoning_effort": args.effort,
            "chat_template_kwargs": {"reasoning_effort": args.effort},
        }
        req = urllib.request.Request(
            args.base_url.rstrip("/") + "/v1/chat/completions",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        t0 = time.time()
        with urllib.request.urlopen(req, timeout=3600) as resp:
            r = json.load(resp)
        dt = time.time() - t0
        ans = (r["choices"][0]["message"].get("content") or "").strip()
        tm = r.get("timings", {})
        rec = {
            "target": n,
            "prompt_tokens": tm.get("prompt_n"),
            "prefill_s": round(tm.get("prompt_ms", 0) / 1000, 1),
            "prefill_tok_s": round(tm.get("prompt_per_second", 0)),
            "gen_tok_s": round(tm.get("predicted_per_second", 0), 1),
            "total_s": round(dt, 1),
            "found": code in ans,
            "expected": code,
            "answer": ans[:120],
        }
        out.append(rec)
        print(json.dumps(rec, ensure_ascii=False), flush=True)

    pathlib.Path(args.output).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
