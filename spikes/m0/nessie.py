"""Minimal Nessie v2 REST client for the spike: branch, merge, assign, delete."""
import requests

API = "http://127.0.0.1:19120/api/v2"


def _ok(r):
    if not r.ok:
        raise RuntimeError(f"{r.request.method} {r.url} -> {r.status_code}: {r.text[:600]}")
    return r.json() if r.content else None


def head(name):
    return _ok(requests.get(f"{API}/trees/{name}"))["reference"]["hash"]


def branches():
    return {b["name"]: b["hash"] for b in _ok(requests.get(f"{API}/trees"))["references"]}


def create(name, source="main"):
    h = head(source)
    _ok(requests.post(f"{API}/trees", params={"name": name, "type": "BRANCH"},
                      json={"type": "BRANCH", "name": source, "hash": h}))
    return h


def merge(source, into="main", expected=None):
    """Merge source at its current hash; fails if `into` is not at `expected`."""
    expected = expected or head(into)
    return _ok(requests.post(f"{API}/trees/{into}@{expected}/history/merge",
                             json={"fromRefName": source, "fromHash": head(source)}))


def assign(name, to_hash):
    """Point a branch back at an earlier commit (rollback)."""
    return _ok(requests.put(f"{API}/trees/{name}@{head(name)}", params={"type": "BRANCH"},
                            json={"type": "BRANCH", "name": "main", "hash": to_hash}))


def delete(name):
    _ok(requests.delete(f"{API}/trees/{name}@{head(name)}", params={"type": "BRANCH"}))
