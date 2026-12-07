"""Shared input schema and feature extraction for inference and training."""
import re
from numbers import Real

import numpy as np
import pandas as pd

LABELS = {
    "Model": "Модель ноутбука",
    "Generation": "Процессор",
    "Core": "Ядра и потоки",
    "Ram": "Оперативная память",
    "SSD": "Накопитель",
    "Display": "Экран",
    "Graphics": "Видеокарта",
    "OS": "Операционная система",
    "Warranty": "Гарантия",
}
CATEGORICAL = tuple(LABELS)
DERIVED = ("ram_gb", "ssd_gb", "gpu_gb", "cores", "threads")
NUMERICAL = (*DERIVED, "Rating")
FIELDS = (*CATEGORICAL, *NUMERICAL)
CAPACITY = re.compile(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*(TB|GB|ТБ|ГБ)\b", re.I)
CORE = re.compile(r"\b(\d+)\s*(?:cores?\b|ядер\b|ядра?\b)", re.I)
THREAD = re.compile(r"\b(\d+)\s*(?:threads?\b|поток(?:а|ов)?\b)", re.I)
COUNT_WORDS = {"dual": 2, "quad": 4, "hexa": 6, "octa": 8, "deca": 10}

def normal(text):
    """Use normalized text for comparison; preserve the model's exact categories."""
    return " ".join(str(text).casefold().replace("×", "x").split())

def valid_text(column, value):
    if not isinstance(value, str) or not value.strip() or normal(value) == "missing":
        return False
    text = normal(value)
    if column == "Ram":
        return bool(CAPACITY.search(text)) and ("ram" in text or "озу" in text)
    if column == "SSD":
        return bool(CAPACITY.search(text)) and bool(re.search(r"\b(ssd|hdd|hard disk|emmc|ufs)\b", text))
    if column == "Display":
        return bool(re.search(r"\b(inches|inch|pixels|дюйм\w*)\b", text))
    if column == "OS":
        return bool(re.match(r"(windows|mac\s?os|chrome\s?os|linux|ubuntu|dos|free\s?dos|no os|without os)\b", text))
    if column == "Warranty":
        return bool(re.search(r"\bwarranty\b", text))
    if column == "Graphics":
        return bool(re.search(r"intel|amd|nvidia|geforce|radeon|\biris\b|\bgpu\b|graphics|adreno|mali|arc\b|apple", text))
    if column == "Core":
        return bool(CORE.search(text) or THREAD.search(text)
                    or re.search(r"\b(dual|quad|hexa|octa|deca)\s*[- ]?\s*cores?\b", text))
    return True

def capacity(value):
    match = CAPACITY.search(str(value))
    if not match:
        return np.nan
    amount = float(match[1].replace(",", "."))
    return amount * (1024 if match[2].upper() in {"TB", "ТБ"} else 1)

def cpu_counts(value):
    text = normal(value)
    core, thread = CORE.search(text), THREAD.search(text)
    named = re.search(r"\b(dual|quad|hexa|octa|deca)\s*[- ]?\s*cores?\b", text)
    return (int(core[1]) if core else COUNT_WORDS[named[1]] if named else np.nan,
            int(thread[1]) if thread else np.nan)

def parse_rating(value, *, bounds=(0, 100)):
    if value is None or pd.isna(value) or value == "":
        return np.nan
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError("Рейтинг должен быть числом.")
    result = float(value)
    if not np.isfinite(result) or not bounds[0] <= result <= bounds[1]:
        raise ValueError(f"Допустимый рейтинг: {bounds[0]}–{bounds[1]}.")
    return result

def build_features(raw, *, bounds=(0, 100)):
    result = {name: raw.get(name) if valid_text(name, raw.get(name)) else np.nan
              for name in CATEGORICAL}
    result["ram_gb"] = capacity(result["Ram"])
    result["ssd_gb"] = capacity(result["SSD"])
    result["gpu_gb"] = capacity(result["Graphics"])
    result["cores"], result["threads"] = cpu_counts(result["Core"])
    result["Rating"] = parse_rating(raw.get("Rating"), bounds=bounds)
    return result
