"""ReliefF feature weighting and comparable local reference vote."""
from hashlib import sha256
import json

import numpy as np

from core.errors import DomainError
from domain.calibration_reads import features
from domain.designs import FEATURES


def screen(design, records, k=5):
    y = np.array([row["recognized"] for row in records], dtype=bool)
    if len(y) < 24 or min(int(y.sum()), int((~y).sum())) <= k:
        raise DomainError(409, "Recognition corpus needs both outcomes and at least 24 measurements")
    raw = np.array([features(row) for row in records], dtype=float)
    smallest = raw.min(axis=0)
    span = np.where(np.ptp(raw, axis=0)>1e-8, np.ptp(raw, axis=0), 1)
    baseline = (raw-smallest)/span
    totals = np.zeros(len(FEATURES))
    for index, outcome in enumerate(y):
        difference = np.abs(baseline - baseline[index])
        neighbor = np.argsort(difference.sum(axis=1), kind="stable")
        hits = [i for i in neighbor if y[i] == outcome and i != index][:k]
        misses = [i for i in neighbor if y[i] != outcome][:k]
        totals += difference[misses].mean(axis=0) - difference[hits].mean(axis=0)
    weights = totals / len(records)
    positive = np.maximum(0, weights)
    if positive.sum() <= 1e-9:
        raise DomainError(409, "Measured variables do not support a recognition screen")
    distances = np.abs(baseline-(np.array(features(design))-smallest)/span) @ (positive/positive.sum())
    neighbors = np.argsort(distances, kind="stable")[:k]
    vote = float(np.mean(y[neighbors]))
    return {
        "weights": {name: round(float(value), 6) for name,value in zip(FEATURES,weights,strict=True)},
        "neighborhood_vote": vote, "eligible": vote >= .6, "sample_count": len(records),
        "training_sha256": sha256(json.dumps(records,sort_keys=True).encode()).hexdigest(),
    }
