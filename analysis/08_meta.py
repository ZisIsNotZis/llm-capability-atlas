"""Build the structured model-metadata layer: data/curated/model_meta.csv

Why this exists: everything the atlas knows about a model that is *not* a benchmark
score (parameters, active parameters, context, price, license, modality, speed) belongs
in one typed, diff-friendly table — not smeared across prose, regexes and name strings.
The dashboard, the updater and any later analysis read this file.

Precedence per field:
    1. data/curated/meta_manual.csv   (hand-checked; params_source/license_source recorded)
    2. BenchLM bulk files             (pricing.json / speed.json / models.json)
    3. deterministic derivation       (parameters parsed from the model name, license and
                                       modality inferred from the creator/family)

Nothing is invented. A field that cannot be established stays empty and says so via its
*_source column ("unknown"), so a missing value can never be mistaken for a measured one.
"""
import json
import re
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data/raw"
CUR = ROOT / "data/curated"
OUT = CUR / "model_meta.csv"
MANUAL = CUR / "meta_manual.csv"

TODAY = date.today().isoformat()


def load_items(fn):
    d = json.load(open(RAW / fn))
    return d.get("items") or d.get("models") or []


raw = {r["canonicalModelKey"]: r for r in load_items("models.json")}
price = {r["canonicalModelKey"]: r for r in load_items("pricing.json")}
speed = {r["canonicalModelKey"]: r for r in load_items("speed.json")}
study = pd.read_csv(CUR / "models.csv")
extra = []
if (CUR / "manual_scores.csv").exists():
    extra = pd.read_csv(CUR / "manual_scores.csv")["model"].unique().tolist()
ids = sorted(set(study.canonicalModelKey) | set(extra))

# ---------------------------------------------------------------- parameters
PARAM_RE = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)\s?B(?:\s*[-–]A(\d+(?:\.\d+)?)\s?B)?")
# names where the vendor-stated size is not in the string; only entries we are sure about
KNOWN_PARAMS = {
    "deepseek-v3": (671.0, 37.0), "deepseek-v3-1": (671.0, 37.0), "deepseek-v3-2": (671.0, 37.0),
    "deepseek-r1": (671.0, 37.0), "deepseek-r1-0528": (671.0, 37.0),
    "gpt-oss-20b": (21.0, 3.6), "gpt-oss-120b": (117.0, 5.1),
    "command-a": (111.0, None), "command-a-plus": (111.0, None),
    "qwen3-235b-a22b": (235.0, 22.0), "qwen3-coder-480b-a35b": (480.0, 35.0),
    "nemotron-3-ultra-500b": (500.0, None),
    "llama-3-1-405b": (405.0, None), "llama-3-1-70b": (70.0, None), "llama-3-1-8b": (8.0, None),
    "mixtral-8x7b": (46.7, 12.9), "mixtral-8x22b": (141.0, 39.0),
    "gemma-3-27b": (27.0, None), "gemma-3-12b": (12.0, None), "gemma-3-4b": (4.0, None),
    "phi-4": (14.7, None), "mistral-small-3-1": (24.0, None),
    "minimax-text-01": (456.0, 45.9), "qwen2-5-vl-32b": (32.0, None),
    "llama-4-scout": (109.0, 17.0), "llama-4-maverick": (400.0, 17.0),
}


def from_name(name):
    """Total / active params stated in the model name itself ("Qwen4-35B-A3B", "8x22B")."""
    m = re.search(r"(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)\s?B", name)
    if m:
        per, n = float(m.group(1)), float(m.group(2))
        return round(per * n, 1), None
    hits = PARAM_RE.findall(name)
    if not hits:
        return None, None
    tot, act = hits[-1]
    tot = float(tot)
    if not (0.3 <= tot <= 2500):
        return None, None
    return tot, (float(act) if act else None)


# ---------------------------------------------------------------- license / modality
LICENSE_BY_CREATOR = {
    "Alibaba": "Apache-2.0", "DeepSeek": "MIT", "Google": "Gemma Terms of Use",
    "Meta": "Llama Community License", "Mistral": "Apache-2.0", "Microsoft": "MIT",
    "NVIDIA": "NVIDIA Open Model License", "OpenAI": "Apache-2.0", "Z.AI": "MIT",
    "Zhipu AI": "MIT", "Moonshot AI": "Modified MIT", "MiniMax": "Apache-2.0",
    "Xiaomi": "Apache-2.0", "Tencent": "Tencent Hunyuan Community License",
    "StepFun": "Apache-2.0", "Amazon": "Apache-2.0", "Cohere": "CC-BY-NC-4.0",
    "InclusionAI": "Apache-2.0", "Meituan": "Apache-2.0", "Arcee AI": "Apache-2.0",
    "LG AI Research": "Apache-2.0", "Sarvam": "Apache-2.0", "Prism ML": "Apache-2.0",
}
MODALITY_RULES = [
    (r"omni|audio|speech|voice", ["text", "image", "video", "audio"]),
    (r"-vl\b|vision|multimodal|grounding", ["text", "image", "video"]),
    (r"coder|code", ["text"]),
]


def infer_modality(name, creator, family):
    s = f"{name} {family}".lower()
    for pat, mods in MODALITY_RULES:
        if re.search(pat, s):
            return ";".join(mods), "name-rule"
    if creator in ("Anthropic", "OpenAI", "Google", "xAI", "Moonshot AI", "DeepSeek",
                   "Alibaba", "Z.AI", "MiniMax", "Meta", "Mistral", "StepFun"):
        return "text;image", "creator-default"
    return "", "unknown"


def price_tier(pin, pout):
    p = pout if pout is not None else pin
    if p is None:
        return ""
    if p == 0:
        return "free"
    if p <= 0.5:
        return "cheap"
    if p <= 3:
        return "mid"
    if p <= 15:
        return "premium"
    return "frontier"


manual = pd.read_csv(MANUAL) if MANUAL.exists() else pd.DataFrame()
manual = manual.set_index("id") if len(manual) else manual

rows = []
for mid in ids:
    r, pr, sp = raw.get(mid, {}), price.get(mid, {}), speed.get(mid, {})
    man = manual.loc[mid].to_dict() if len(manual) and mid in manual.index else {}
    name = man.get("name") or r.get("model") or mid
    creator = man.get("creator") or r.get("creator") or ""
    fam = (r.get("family") or {}).get("familyKey") or ""

    tot, act = from_name(name)
    p_src = "name" if tot else "unknown"
    if mid in KNOWN_PARAMS:
        tot, act = KNOWN_PARAMS[mid]
        p_src = "vendor"
    for k, src in (("params_total_b", "params_source"), ("params_active_b", None)):
        if isinstance(man.get(k), (int, float)) and not pd.isna(man.get(k)):
            tot = float(man["params_total_b"]) if k == "params_total_b" else tot
            act = float(man["params_active_b"]) if k == "params_active_b" else act
            p_src = man.get("params_source") or "manual"

    ctx = r.get("contextWindowTokens") or pr.get("contextWindowTokens") or man.get("ctx_tokens") or None
    pin = pr.get("inputPrice") if pr else man.get("price_in")
    pout = pr.get("outputPrice") if pr else man.get("price_out")
    if man.get("price_in") == man.get("price_in") and man.get("price_in") is not None:
        pin = man.get("price_in")
    if man.get("price_out") == man.get("price_out") and man.get("price_out") is not None:
        pout = man.get("price_out")
    open_w = 1 if (r.get("sourceType") == "Open Weight" or man.get("open_weight") == 1) else 0
    lic = man.get("license") or (LICENSE_BY_CREATOR.get(creator) if open_w else "proprietary")
    lic_src = "manual" if man.get("license") else ("creator-default" if open_w and creator in LICENSE_BY_CREATOR else ("proprietary" if not open_w else "unknown"))
    mod, mod_src = infer_modality(name, creator, fam)
    if man.get("modality_in"):
        mod, mod_src = man["modality_in"], "manual"
    rows.append(dict(
        id=mid, name=name, creator=creator,
        family_key=fam or man.get("family_key") or "",
        variant_type=(r.get("family") or {}).get("variantType") or "",
        release_date=r.get("releaseDate") or man.get("release_date") or "",
        source_type=r.get("sourceType") or ("Open Weight" if open_w else ""),
        open_weight=open_w,
        reasoning_type=r.get("reasoningType") or "",
        params_total_b=tot, params_active_b=act,
        params_source=p_src if (tot or act) else "unknown",
        ctx_tokens=int(ctx) if ctx else None,
        ctx_raw_text=r.get("contextWindow") or "",
        price_in_usd_per_mtok=pin if pin is not None else None,
        price_out_usd_per_mtok=pout if pout is not None else None,
        price_cached_in_usd_per_mtok=pr.get("cachedInputPrice"),
        price_tier=price_tier(pin, pout),
        price_source=("benchlm-pricing" if pr.get("hasNumericPricing") or pr.get("inputPrice") else ("manual" if man.get("price_out") is not None else "")),
        speed_tps=sp.get("tokensPerSecond"),
        ttft_s=sp.get("ttft"),
        speed_source=sp.get("source") or "",
        license=lic, license_source=lic_src,
        modality_in=mod, modality_source=mod_src,
        homepage_url=r.get("url") or "",
        notes=man.get("notes") or "",
        updated_at=TODAY,
    ))

df = pd.DataFrame(rows)
if len(manual):
    # hand-written columns not produced above are carried through untouched
    for c in manual.columns:
        if c not in df.columns:
            df[c] = [manual.loc[i, c] if i in manual.index else None for i in df.id]
df.to_csv(OUT, index=False)
print(f"wrote {OUT.relative_to(ROOT)}  rows={len(df)} cols={len(df.columns)}")
for c in ("params_source", "license_source", "modality_source", "price_tier"):
    print("  ", c, dict(df[c].value_counts(dropna=False).head(6)))
print("   params known:", int(df.params_total_b.notna().sum()), "/", len(df),
      "| ctx:", int(df.ctx_tokens.notna().sum()),
      "| price:", int(df.price_out_usd_per_mtok.notna().sum()),
      "| speed:", int(df.speed_tps.notna().sum()))
