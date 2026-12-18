#!/usr/bin/env python3
"""Sweep DFlash-2 --spec-draft-n-max on llama-server (Vulkan RADV) for Muse Glimmer 1.5."""
import argparse
import base64
import json
import os
import struct
import subprocess
import time
import urllib.request
import zlib

PROMPTS = [
    (
        "code",
        "Write a clean Python function implementing a thread-safe LRU cache with TTL expiration using only the standard library, plus 3 short unit tests.",
    ),
    (
        "fr",
        "Explique clairement en français (environ 250 mots) pourquoi une pompe à chaleur air-eau perd du rendement quand la température extérieure descend sous zéro.",
    ),
]


def make_png_red_blue() -> str:
    w, h = 64, 32
    raw = bytearray()
    for _ in range(h):
        raw.append(0)
        for x in range(w):
            raw.extend((255, 0, 0) if x < w // 2 else (0, 0, 255))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b"")
    return base64.b64encode(png).decode()


def wait_health(base: str, proc: subprocess.Popen, timeout_s: int = 120) -> bool:
    for _ in range(timeout_s * 2):
        if proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(base + "/health", timeout=2) as r:
                if json.load(r).get("status") == "ok":
                    return True
        except Exception:
            pass
        time.sleep(0.5)
    return False


def chat(base: str, payload: dict) -> tuple[dict, float]:
    req = urllib.request.Request(
        base + "/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=300) as r:
        res = json.load(r)
    return res, time.time() - t0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--server-bin", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--draft", required=True)
    ap.add_argument("--mmproj", required=True)
    ap.add_argument("--port", type=int, default=18150)
    ap.add_argument("--n-values", nargs="+", type=int, default=[0, 4, 5, 6, 7, 9, 15])
    ap.add_argument("--temperature", type=float, default=0.6)
    ap.add_argument("--output", default="dflash-sweep.json")
    args = ap.parse_args()

    base = f"http://127.0.0.1:{args.port}"
    rows = []

    for nmax in args.n_values:
        cmd = [
            args.server_bin,
            "-m", args.model,
            "--mmproj", args.mmproj, "--image-max-tokens", "4096",
            "-c", "131072", "-np", "1", "-ngl", "999", "-fa", "on",
            "-t", "8", "-tb", "16", "-b", "2048", "-ub", "1024",
            "--jinja", "--reasoning-format", "auto",
            "--host", "127.0.0.1", "--port", str(args.port),
        ]
        if nmax > 0:
            cmd += ["--model-draft", args.draft, "--spec-type", "draft-dflash", "--spec-draft-n-max", str(nmax), "-ngld", "999"]

        t0 = time.time()
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            if not wait_health(base, proc):
                raise RuntimeError(f"llama-server failed to start for n={nmax}")
            row = {"spec_draft_n_max": nmax, "load_s": round(time.time() - t0, 1), "runs": {}}
            for key, prompt in PROMPTS:
                res, dt = chat(base, {
                    "model": "local",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 500,
                    "temperature": args.temperature,
                    "top_p": 0.95,
                    "top_k": 64,
                    "reasoning_effort": "low",
                    "chat_template_kwargs": {"reasoning_effort": "low"},
                })
                tm = res.get("timings", {})
                row["runs"][key] = {
                    "tg_s": round(tm.get("predicted_per_second", 0), 1),
                    "pp_s": round(tm.get("prompt_per_second", 0), 1),
                    "dt_s": round(dt, 1),
                }
            rows.append(row)
            print(json.dumps(row, ensure_ascii=False), flush=True)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=15)
            except Exception:
                proc.kill()

    with open(args.output, "w") as f:
        json.dump(rows, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
