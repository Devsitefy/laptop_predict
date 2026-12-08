import re

import pandas as pd
import numpy as np

CAT = ["brand", "cpu", "gpu"]
NUM = ["ram_gb", "ssd_gb", "screen_in"]
FEATURES = CAT + NUM
EXTRA_CAT = ["cpu_line", "cpu_suffix", "gpu_line"]
EXTRA_NUM = ["cpu_tier", "cpu_gen", "cpu_variant", "gpu_gen", "gpu_variant"]


def cpu_parts(value):
    s = str(value).lower().replace("-", " ")
    apple = re.search(r"\b(m[1-9])\s*(pro|max|ultra)?", s)
    if "apple" in s and apple:
        return "Apple M", apple[2] or "", 0, int(apple[1][1]), 0
    m = re.search(r"(core ultra|core|ryzen ai|ryzen|core i|intel i)\s*i?([3579])\s*(?:pro\s*)?(\d{3,5})([a-z]*)", s)
    if m:
        line, tier, number, suffix = m.groups()
        if line.startswith("intel") or line == "core i":
            line = "core"
        if len(number) == 3:
            return line, suffix, int(tier), int(number[0]), int(number[1:])
        if line.startswith("ryzen"):
            return line, suffix, int(tier), int(number[:2]), int(number[2:])
        n = 2 if len(number) == 5 else 1
        return line, suffix, int(tier), int(number[:n]), int(number[n:])
    line = next((name for name in ("celeron", "pentium", "snapdragon", "athlon", "intel", "amd") if name in s), "other")
    m = re.search(r"\b[nr]?(\d{3,5})[a-z]*\b", s)
    return line, "", 0, 0, int(m[1]) if m else 0


def gpu_parts(value):
    s = str(value).lower()
    m = re.search(r"\b(rtx|gtx|rx)\s*(\d{3,4})\s*(ti|xt)?", s)
    if m:
        line, number, variant = m.groups()
        return line + (variant or ""), int(number[:-2]), int(number[-2:])
    line = next((x for x in ("iris", "arc", "radeon", "uhd", "apple", "adreno", "geforce") if x in s), "other")
    m = re.search(r"\b(\d{2,3})[mv]?\b", s)
    return line, 0, int(m[1]) if m else 0


def enrich(frame):
    out = frame[FEATURES].copy().reset_index(drop=True)
    for col in CAT:
        out[col] = out[col].str.lower().str.replace(r"\s+", " ", regex=True).str.strip()
    out[["cpu_line", "cpu_suffix", "cpu_tier", "cpu_gen", "cpu_variant"]] = pd.DataFrame(
        [cpu_parts(v) for v in out["cpu"]])
    out[["gpu_line", "gpu_gen", "gpu_variant"]] = pd.DataFrame([gpu_parts(v) for v in out["gpu"]])
    return out


def predict_prices(artifact, frame):
    inputs = enrich(frame) if artifact.get("enriched") else frame[FEATURES]
    prices = artifact["pipeline"].predict(inputs)
    return np.exp(prices) if artifact.get("use_log") else prices
