#!/usr/bin/env python3
"""M0 image-model benchmark (Apple Silicon): seconds per image and peak memory for each
candidate model, size and quantization, plus the images themselves for judging species
fidelity by eye. See research/m0-image-benchmark.md for the procedure and decision criteria.

    uv run python scripts/bench_image.py --dry-run           # print the commands (any Mac)
    uv run python scripts/bench_image.py --fake              # exercise the harness (any Mac)
    uv run python scripts/bench_image.py                     # all permissive models, 768+1024, q4+q8
    uv run python scripts/bench_image.py --models z-image-turbo flux3-image-klein --sizes 1024 --quant 8

Each run calls the model's mflux command under /usr/bin/time -l, so the time includes loading
the model (the app's in-process adapter in M4 loads once). The first run of a model also
downloads its weights; that run is recorded but marked `first`, so read the later ones.
Results go to data/bench/<date>-<chip>-<RAM>/results.csv, with the images beside it.
"""
import argparse
import csv
import platform
import re
import shutil
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Candidate models (mflux 0.24 command names, from each model's README in mflux-community/mflux).
# licence_ok: whether the weights' licence fits an app that may be shared or sold later.
MODELS = {
    "z-image-turbo": {"cmd": ["mflux-generate-z-image-turbo"], "steps": 9, "licence": "Apache-2.0",
                      "licence_ok": True},
    "flux2-klein-4b": {"cmd": ["mflux-generate-flux2", "--model", "flux2-klein-4b"], "steps": 4,
                       "licence": "Apache-2.0", "licence_ok": True},
    # FLUX Kommunity License v1.0: non-commercial, plus commercial output for organisations under
    # US$5M revenue. Needs the licence accepted on Hugging Face and `hf auth login` first.
    "flux3-image-klein": {"cmd": ["mflux-generate-flux3"], "steps": 16,
                          "licence": "FLUX Kommunity v1.0 (<$5M revenue)", "licence_ok": False},
    "qwen-image-2.1-turbo": {"cmd": ["mflux-generate-qwen-2", "--model", "qwen-image-2.1-turbo"], "steps": None,
                             "licence": "research-only (check before any use)", "licence_ok": False},
}
DEFAULT_MODELS = [m for m, v in MODELS.items() if v["licence_ok"]]

# Bouquets of species with well-known meanings, chosen to expose species confusions
# (lily of the valley vs snowdrop, violet vs pansy, carnation vs rose, myrtle vs box).
PROMPTS = {
    "posy": "A Victorian posy of red roses, white lily of the valley, purple sweet violets and sprigs of ivy, "
            "tied with a cream silk ribbon, photographed on a linen tablecloth, soft natural daylight, "
            "botanically accurate",
    "spring": "A hand-tied bouquet of yellow tulips, blue forget-me-nots, white daisies and pale pink apple "
              "blossom, in a glass jar, photographed in morning light, botanically accurate",
    "tussie": "A tussie-mussie of pink carnations surrounded by rings of lavender, rosemary and myrtle leaves, "
              "in a silver cone holder, studio photograph, botanically accurate",
}


def machine_label():
    """e.g. 'arm64-Apple-M4-Pro-48GB' (no hostname: it often contains a person's name)."""
    def sysctl(key):
        return subprocess.run(["sysctl", "-n", key], capture_output=True, text=True).stdout.strip()
    chip = re.sub(r"[^A-Za-z0-9]+", "-", sysctl("machdep.cpu.brand_string") or platform.processor()).strip("-")
    ram = round(int(sysctl("hw.memsize") or 0) / 2**30)
    return f"{platform.machine()}-{chip}-{ram}GB"


def run_one(model, size, quant, prompt_id, seed, out_dir, dry_run):
    m = MODELS[model]
    out = out_dir / f"{model}_{size}_q{quant or 'full'}_{prompt_id}_s{seed}.png"
    cmd = [*m["cmd"], "--prompt", PROMPTS[prompt_id], "--width", str(size), "--height", str(size),
           "--seed", str(seed), "--output", str(out)]
    if m["steps"]:
        cmd += ["--steps", str(m["steps"])]
    if quant:
        cmd += ["-q", str(quant)]
    if dry_run:
        print(" ".join(f"'{c}'" if " " in c else c for c in cmd))
        return None
    t0 = time.time()
    p = subprocess.run(["/usr/bin/time", "-l", *cmd], capture_output=True, text=True)
    secs = time.time() - t0
    peak = re.search(r"(\d+)\s+peak memory footprint", p.stderr)
    rss = re.search(r"(\d+)\s+maximum resident set size", p.stderr)
    return {"model": model, "size": size, "quant": quant or "full", "prompt": prompt_id, "seed": seed,
            "steps": m["steps"] or "default", "seconds": round(secs, 1),
            "peak_footprint_gb": round(int(peak.group(1)) / 2**30, 2) if peak else "",
            "max_rss_gb": round(int(rss.group(1)) / 2**30, 2) if rss else "",
            "ok": p.returncode == 0 and out.exists(), "image": out.name, "licence": m["licence"],
            "error": "" if p.returncode == 0 else p.stderr.strip().splitlines()[-1][:200]}


def run_fake(model, size, quant, prompt_id, seed, out_dir):
    from app.providers.image.base import ImageRequest
    from app.providers.image.fake import FakeImageGenerator
    out = out_dir / f"fake-{model}_{size}_q{quant}_{prompt_id}_s{seed}.png"
    r = FakeImageGenerator().generate(ImageRequest(PROMPTS[prompt_id], width=size, height=size, seed=seed), out)
    return {"model": f"fake:{model}", "size": size, "quant": quant, "prompt": prompt_id, "seed": seed,
            "steps": r.meta["steps"], "seconds": r.seconds, "peak_footprint_gb": "", "max_rss_gb": "",
            "ok": True, "image": out.name, "licence": MODELS[model]["licence"], "error": ""}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--models", nargs="+", default=DEFAULT_MODELS, choices=list(MODELS))
    ap.add_argument("--sizes", nargs="+", type=int, default=[768, 1024])
    ap.add_argument("--quant", nargs="+", type=int, default=[4, 8], help="bits; 0 = full precision")
    ap.add_argument("--prompts", nargs="+", default=list(PROMPTS), choices=list(PROMPTS))
    ap.add_argument("--seeds", nargs="+", type=int, default=[1, 2])
    ap.add_argument("--dry-run", action="store_true", help="print the mflux commands only")
    ap.add_argument("--fake", action="store_true", help="use the fake generator (checks the harness)")
    a = ap.parse_args()

    if not (a.dry_run or a.fake):
        if platform.machine() != "arm64":
            sys.exit("Image generation needs Apple Silicon (MLX). Use --dry-run or --fake on this Mac.")
        missing = [m for m in a.models if not shutil.which(MODELS[m]["cmd"][0])]
        if missing:
            sys.exit(f"mflux commands not found for {missing}: run `uv sync --extra apple` and use `uv run`.")
    out_dir = ROOT / "data/bench" / f"{date.today().isoformat()}-{machine_label()}"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows, seen_model = [], set()
    for model in a.models:
        for size in a.sizes:
            for quant in a.quant:
                for prompt_id in a.prompts:
                    for seed in a.seeds:
                        q = quant or None
                        r = (run_fake(model, size, quant, prompt_id, seed, out_dir) if a.fake
                             else run_one(model, size, q, prompt_id, seed, out_dir, a.dry_run))
                        if r is None:
                            continue
                        r["first"] = model not in seen_model
                        seen_model.add(model)
                        rows.append(r)
                        print(f"{r['model']:24} {size:5} q{r['quant']!s:4} {prompt_id:7} s{seed} "
                              f"{r['seconds']:7.1f}s  peak {r['peak_footprint_gb'] or '-'} GB  "
                              f"{'ok' if r['ok'] else 'FAILED ' + r['error']}", flush=True)
    if not rows:
        return
    with open(out_dir / "results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"\n{out_dir / 'results.csv'}\n\n| model | size | quant | median s/image | max peak GB | licence |\n|---|---|---|---|---|---|")
    groups = {}
    for r in rows:
        if r["ok"] and not r["first"]:
            groups.setdefault((r["model"], r["size"], r["quant"], r["licence"]), []).append(r)
    for (model, size, quant, lic), rs in groups.items():
        secs = sorted(x["seconds"] for x in rs)
        peaks = [x["peak_footprint_gb"] for x in rs if x["peak_footprint_gb"] != ""]
        print(f"| {model} | {size} | {quant} | {secs[len(secs) // 2]} | {max(peaks) if peaks else '-'} | {lic} |")


if __name__ == "__main__":
    main()
