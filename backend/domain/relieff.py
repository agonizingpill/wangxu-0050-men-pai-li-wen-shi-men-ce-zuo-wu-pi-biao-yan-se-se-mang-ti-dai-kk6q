"""ReliefF feature weighting and comparable local reference vote."""
from hashlib import sha256
import json

import numpy as np

from core.errors import DomainError
from domain.designs import FEATURES

# The colour-blind fallback drops the ink channel so a print must still be told
# apart on shape and contrast alone; the ordinary pass keeps every channel.
VARIANTS = {
    "with_ink": FEATURES,
    "without_ink": tuple(name for name in FEATURES if name != "ink_saturation"),
}
THRESHOLD = .6


def screen(design, records, k=5, variant="with_ink"):
    names = VARIANTS.get(variant)
    if names is None:
        raise DomainError(422, "Unknown screening variant")
    y = np.array([row["recognized"] for row in records], dtype=bool)
    if len(y) < 24 or min(int(y.sum()), int((~y).sum())) <= k:
        raise DomainError(409, "Recognition corpus needs both outcomes and at least 24 measurements")
    raw = np.array([[row[name] for name in names] for row in records], dtype=float)
    smallest = raw.min(axis=0)
    span = np.where(np.ptp(raw, axis=0)>1e-8, np.ptp(raw, axis=0), 1)
    baseline = (raw-smallest)/span
    totals = np.zeros(len(names))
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
    distances = np.abs(baseline-(np.array([design[name] for name in names])-smallest)/span) @ (positive/positive.sum())
    neighbors = np.argsort(distances, kind="stable")[:k]
    vote = float(np.mean(y[neighbors]))
    return {
        "variant": variant, "features": list(names),
        "weights": {name: round(float(value), 6) for name,value in zip(names,weights,strict=True)},
        "neighborhood_vote": vote, "threshold": THRESHOLD, "eligible": vote >= THRESHOLD,
        "sample_count": len(records),
        "training_sha256": sha256(json.dumps(records,sort_keys=True).encode()).hexdigest(),
    }
