"""Shared utilities for seeding, SQL parsing, and forecasting evaluation metrics."""

from __future__ import annotations

import random
import re
from pathlib import Path
from typing import Dict

import numpy as np


def set_global_seed(seed: int = 42) -> None:
    """Set Python and NumPy random seeds for reproducibility."""
    random.seed(seed)
    np.random.seed(seed)


def load_named_queries(sql_path: Path) -> Dict[str, str]:
    """Parse `-- name: <query_name>` blocks from a SQL file."""
    text = sql_path.read_text(encoding="utf-8")
    pattern = re.compile(r"^--\s*name:\s*([A-Za-z0-9_]+)\s*$", re.MULTILINE)
    matches = list(pattern.finditer(text))
    queries: Dict[str, str] = {}
    for idx, match in enumerate(matches):
        name = match.group(1)
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        q = text[start:end].strip().rstrip(";")
        if q:
            queries[name] = q
    return queries


def compute_rmsse(
    y_train: np.ndarray, y_true: np.ndarray, y_pred: np.ndarray
) -> float:
    """
    Compute M5 Root Mean Squared Scaled Error (RMSSE) for a single item series.

    Denominator uses naive 1-step squared differences over the training window
    after the first non-zero sale (matching official M5 active-period scaling).
    """
    y_train = np.asarray(y_train, dtype=float)
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)

    nz = np.flatnonzero(y_train > 0)
    active = y_train[nz[0] :] if len(nz) > 0 else y_train
    if len(active) < 2:
        scale = 1.0
    else:
        scale = float(np.mean(np.diff(active) ** 2))
        if scale <= 1e-12:
            scale = 1.0

    mse = float(np.mean((y_true - y_pred) ** 2))
    return float(np.sqrt(mse / scale))
