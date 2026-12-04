#!/usr/bin/env python3
"""update.py — refresh the atlas from upstream data, then rebuild everything.

What is scripted and what is not
--------------------------------
Scripted (this file): everything BenchLM publishes as machine-readable bulk data.
They expose a manifest with sha256 per file, so "did anything change?" is answered by
a hash, not by re-downloading and diffing 11 MB of JSON. That is also what makes the
update idempotent and deduplicated: a file whose hash matches the recorded one is
skipped, a file that changed is archived before being replaced, and every run appends
a line to data/raw/_ingest/log.jsonl.

Not scripted: facts that only exist in prose — a new model's parameter counts, its
launch-day benchmark table, whether a release is Apache-2.0 or a community licence.
Those live in two hand-maintained (or agent-maintained) CSVs:
    data/curated/meta_manual.csv    metadata overrides   (see 08_meta.py)
    analysis/manual_scores.py       launch-day scores    (see its docstring)
and .agents/skills/atlas-update/SKILL.md describes the agent workflow for them.

Usage
-----
    python update.py                 # fetch, rebuild, validate, report
    python update.py --check         # only ask upstream what changed (no writes)
    python update.py --offline       # no network: rebuild from the data on disk
    python update.py --force         # ignore the "shrank by >15%" guard
    python update.py --no-build      # download only
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
INGEST = RAW / "_ingest"
ARCHIVE = RAW / "_archive"
CURATED = ROOT / "data" / "curated"
MANIFEST_URL = "https://benchlm.ai/data/manifest.json"
UA = "llm-capability-atlas/1.0 (research; +https://github.com/ZisIsNotZis/llm-capability-atlas)"
EXPECTED = ["models.json", "benchmarks.json", "leaderboard.json", "pricing.json",
            "speed.json", "comparisons.json", "price-index.json", "stats.json"]
PIPELINE = ["01_matrix.py", "08_meta.py", "09_colors.py", "manual_scores.py", "04_panel.py",
            "05_impute.py", "05_export.py", "06_build.py", "07_validate.py"]

VERBOSE = False


def say(msg: str, end: str = "\n") -> None:
    print(msg, end=end, flush=True)


def vsay(msg: str) -> None:
    if VERBOSE:
        print("   " + msg, flush=True)


# --------------------------------------------------------------------------- http
def fetch(url: str, timeout: int = 45, tries: int = 3) -> bytes:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as e:
            last = e
            wait = 2 ** i
            vsay(f"retry {i + 1}/{tries} in {wait}s: {e}")
            time.sleep(wait)
    raise RuntimeError(f"cannot fetch {url}: {last}")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


# --------------------------------------------------------------------------- state
def load_state() -> dict:
    p = INGEST / "state.json"
    if p.exists():
        return json.loads(p.read_text())
    return {"files": {}, "runs": []}


def save_state(st: dict) -> None:
    INGEST.mkdir(parents=True, exist_ok=True)
    (INGEST / "state.json").write_text(json.dumps(st, indent=1, sort_keys=True))
    with (INGEST / "log.jsonl").open("a") as fh:
        fh.write(json.dumps(st["runs"][-1]) + "\n")


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- counts
def counts_of(path: Path) -> dict:
    """Item counts of a bulk file, used to detect upstream shrinkage/breakage."""
    try:
        d = json.loads(path.read_text())
    except Exception:
        return {}
    out = {"items": len(d.get("items", []) or [])}
    for k in ("generatedAt", "sourceLastUpdated", "dataVersion"):
        if d.get(k):
            out[k] = d[k]
    if isinstance(d.get("counts"), dict):
        out.update({f"counts.{k}": v for k, v in d["counts"].items() if isinstance(v, (int, float))})
    return out


# --------------------------------------------------------------------------- fetch
def refresh(check_only: bool, force: bool) -> dict:
    st = load_state()
    say(f"manifest: {MANIFEST_URL}")
    try:
        mbytes = fetch(MANIFEST_URL)
    except RuntimeError as e:
        say(f"  ! {e}")
        say("  keeping the data already on disk; re-run when the network is back")
        return {"ok": False, "changed": [], "error": str(e)}

    man = json.loads(mbytes)
    if man.get("license") != "CC BY-NC 4.0":
        say(f"  ! licence changed: {man.get('license')!r} — re-read {man.get('termsUrl')} before republishing")
    files = {f["name"]: f for f in man.get("files", [])}
    missing = [n for n in EXPECTED if n not in files]
    if missing:
        say(f"  ! manifest no longer lists {missing} — schema drift, check the exporter")

    say(f"  upstream dataVersion {man.get('dataVersion', '?')[:23]}…  generated {man.get('generatedAt', '?')}")
    changed, skipped = [], []
    for name in [n for n in EXPECTED if n in files]:
        meta = files[name]
        rec = st["files"].get(name, {})
        if rec.get("sha256") == meta.get("sha256") and (RAW / name).exists():
            skipped.append(name)
            vsay(f"{name}: unchanged ({meta.get('bytes', 0) / 1e6:.2f} MB)")
            continue
        changed.append(name)
        if check_only:
            say(f"  would update {name}  ({rec.get('sha256', 'new')[:8]} → {meta['sha256'][:8]})")
            continue
        say(f"  updating {name} … ", end="")
        try:
            body = fetch(meta["canonicalUrl"])
        except RuntimeError as e:
            say(f"FAILED ({e})")
            continue
        got = sha(body)
        if meta.get("sha256") and got != meta["sha256"]:
            say(f"hash mismatch! manifest {meta['sha256'][:8]} got {got[:8]} — keeping the old copy")
            continue
        old = RAW / name
        if old.exists():
            ARCHIVE.mkdir(parents=True, exist_ok=True)
            day = ARCHIVE / dt.date.today().isoformat()
            day.mkdir(exist_ok=True)
            shutil.copy2(old, day / name)
        old.write_bytes(body)
        st["files"][name] = {
            "sha256": got, "bytes": len(body), "dataVersion": meta.get("dataVersion"),
            "generatedAt": meta.get("generatedAt"), "fetchedAt": utc_now(),
            "firstSeen": rec.get("firstSeen") or utc_now(),
            "counts": counts_of(old),
        }
        say(f"{len(body) / 1e6:.2f} MB  {got[:8]}")

    # the manifest itself is part of the dataset we cite
    if not check_only:
        (RAW / "manifest.json").write_bytes(mbytes)

    if check_only:
        say(f"\n{len(changed)} of {len(changed) + len(skipped)} files differ from the last build, "
            f"{len(skipped)} unchanged")
        return {"ok": True, "changed": changed, "skipped": skipped, "check": True}

    # ---- shrink / breakage guard ------------------------------------------------
    problems = []
    for name in [n for n in EXPECTED if n in files]:
        old_c = st["files"].get(name, {}).get("counts") or {}
        new_c = counts_of(RAW / name) if (RAW / name).exists() else {}
        a, b = old_c.get("items"), new_c.get("items")
        if isinstance(a, int) and isinstance(b, int) and a > 40 and b < 0.85 * a:
            problems.append(f"{name}: {a} → {b} items ({b / a:.0%})")
    if problems and not force:
        say("\n! upstream shrank sharply:")
        for p in problems:
            say("    " + p)
        say("  refusing to rebuild (pass --force if the drop is real)")
        return {"ok": False, "changed": changed, "error": "shrink guard"}

    st["runs"].append({"at": utc_now(), "changed": changed, "skipped": skipped,
                       "dataVersion": man.get("dataVersion")})
    save_state(st)
    say(f"\n{len(changed)} file(s) updated, {len(skipped)} unchanged"
        + (f"  → archived previous copies in {ARCHIVE.relative_to(ROOT)}/{dt.date.today()}" if changed else ""))
    return {"ok": True, "changed": changed, "skipped": skipped}


# --------------------------------------------------------------------------- build
def run_pipeline() -> bool:
    env = dict(os.environ, PYTHONPATH=str(ROOT / "analysis"))
    t0 = time.time()
    for step in PIPELINE:
        path = ROOT / "analysis" / step
        if not path.exists():
            say(f"  ! missing {path.relative_to(ROOT)}")
            return False
        t = time.time()
        r = subprocess.run([sys.executable, str(path)], cwd=ROOT, env=env,
                           capture_output=True, text=True)
        out = (r.stdout or "").strip().splitlines()
        tail = out[-1][:110] if out else ""
        status = "ok " if r.returncode == 0 else "FAIL"
        say(f"  {status} {step:<18} {time.time() - t:5.1f}s  {tail}")
        if r.returncode != 0:
            say("      " + "\n      ".join(((r.stderr or "").strip().splitlines() or ["?"])[-8:]))
            return False
    say(f"  pipeline finished in {time.time() - t0:.0f}s")
    return True


def snapshot() -> dict:
    """Level per model, kept between runs so the next update can report movement."""
    import csv
    p = CURATED / "theta.csv"
    if not p.exists():
        return {}
    with p.open() as fh:
        return {r["model"]: round(float(r["theta"]), 3) for r in csv.DictReader(fh)}


def diff_snapshots(old: dict, new: dict, n: int = 8) -> list[str]:
    if not old or not new:
        return []
    moved = [(k, new[k] - old[k]) for k in new if k in old and abs(new[k] - old[k]) >= 0.04]
    moved.sort(key=lambda x: -abs(x[1]))
    added = [k for k in new if k not in old]
    gone = [k for k in old if k not in new]
    lines = []
    if added:
        lines.append(f"models added: {len(added)} — " + ", ".join(sorted(added)[:12])
                     + (" …" if len(added) > 12 else ""))
    if gone:
        lines.append(f"models dropped: {len(gone)} — " + ", ".join(sorted(gone)[:12])
                     + (" …" if len(gone) > 12 else ""))
    if moved:
        lines.append("largest level moves (0.01 logit ≈ 0.16 pts): " + ", ".join(
            f"{k} {'+' if d > 0 else ''}{d:+.2f}" for k, d in moved[:n]))
    return lines


def report_manual_overlay() -> None:
    """Manual launch-day scores that the bulk feed now covers are dead weight."""
    import csv
    try:
        man = list(csv.DictReader((CURATED / "manual_scores.csv").open()))
        bulk = {(r["model"], r["benchmark"]) for r in csv.DictReader((CURATED / "scores_long.csv").open())}
    except FileNotFoundError:
        return
    now_covered = [m for m in man if (m["model"], m["benchmark"]) in bulk]
    if now_covered:
        say(f"  {len(now_covered)} manual score(s) are also in the bulk feed "
            f"(bulk wins; delete them from manual_scores.csv): "
            + ", ".join(f"{m['model']}/{m['benchmark']}" for m in now_covered[:6]))


def main() -> int:
    global VERBOSE
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="ask upstream what changed, write nothing")
    ap.add_argument("--offline", action="store_true", help="skip the network, rebuild from disk")
    ap.add_argument("--force", action="store_true", help="ignore the shrinkage guard")
    ap.add_argument("--no-build", action="store_true", help="download only, do not rebuild")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()
    VERBOSE = a.verbose
    INGEST.mkdir(parents=True, exist_ok=True)

    old_levels = snapshot()
    if not a.offline:
        say("== 1. upstream")
        res = refresh(a.check, a.force)
        if not res.get("ok"):
            return 2
        if a.check:
            return 0
        if not res["changed"] and not a.force:
            say("   nothing upstream changed")
    else:
        say("== 1. upstream: skipped (--offline)")

    if a.no_build and not a.offline:
        return 0

    say("== 2. rebuild")
    if not run_pipeline():
        return 3

    say("== 3. what moved")
    new_levels = snapshot()
    lines = diff_snapshots(old_levels, new_levels)
    say("\n".join("  " + l for l in lines) if lines else "  no previous snapshot — next run will report movement")
    report_manual_overlay()
    (INGEST / "levels.json").write_text(json.dumps(new_levels, indent=0, sort_keys=True))
    say(f"\n  dashboard/atlas.html rebuilt · {len(new_levels)} models · state in {INGEST.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
