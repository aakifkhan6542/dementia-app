"""Small helpers shared by the services."""
import math

import numpy as np


def to_jsonable(value):
    """Recursively convert numpy types / NaN / inf into plain JSON-safe values."""
    if value is None or isinstance(value, (str, bool)):
        return value
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (int, np.integer)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        f = float(value)
        return f if math.isfinite(f) else None
    if isinstance(value, np.ndarray):
        return to_jsonable(value.tolist())
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(v) for v in value]
    return str(value)


def downsample(seq, max_points):
    """Evenly thin a list down to at most max_points items (keeps first and last)."""
    n = len(seq)
    if n <= max_points or max_points < 2:
        return list(seq)
    step = (n - 1) / float(max_points - 1)
    return [seq[int(round(i * step))] for i in range(max_points)]
