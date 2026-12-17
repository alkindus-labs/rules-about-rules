"""Stable hash sampling: order ids by sha256(key + id) and take the first n."""
import hashlib


def hsample(ids, n, key):
    ids = sorted(set(ids), key=lambda i: hashlib.sha256((key + str(i)).encode()).hexdigest())
    return ids[:n]
