"""Branches, merges and rollbacks in the Nessie catalog."""

from __future__ import annotations

import requests


class CatalogError(RuntimeError):
    pass


class BaseMoved(CatalogError):
    """The target branch is no longer at the commit that was verified."""


class Nessie:
    def __init__(self, base_url: str = "http://127.0.0.1:19120", timeout: float = 30):
        self.base_url = base_url.rstrip("/")
        self._api = f"{self.base_url}/api/v2"
        self._timeout = timeout

    def _call(self, method: str, path: str, **kw):
        r = requests.request(method, f"{self._api}/{path}", timeout=self._timeout, **kw)
        if not r.ok:
            raise CatalogError(f"{method} {path}: {r.status_code} {r.text[:400]}")
        return r.json() if r.content else {}

    def branches(self) -> dict[str, str]:
        return {b["name"]: b["hash"] for b in self._call("GET", "trees")["references"] if b["type"] == "BRANCH"}

    def head(self, branch: str) -> str:
        return self._call("GET", f"trees/{branch}")["reference"]["hash"]

    def create(self, name: str, source: str = "main") -> str:
        if name != name.lower():
            raise ValueError("branch names must be lowercase: some Iceberg clients lowercase the catalog URL")
        at = self.head(source)
        self._call("POST", "trees", params={"name": name, "type": "BRANCH"},
                   json={"type": "BRANCH", "name": source, "hash": at})  # fmt: skip
        return at

    def merge(self, source: str, into: str, verified_base: str) -> str:
        """Merge `source` as one commit, only if `into` is still at `verified_base`. Returns the new head.

        Nessie's own expected-hash check looks only for conflicting tables, so the comparison is made here (ADR 0002).
        The caller must hold the pipeline lock: this is a check followed by an act, not one atomic step.
        """
        if (now := self.head(into)) != verified_base:
            raise BaseMoved(f"{into} is at {now[:12]}, but {verified_base[:12]} was verified")
        self._call("POST", f"trees/{into}@{verified_base}/history/merge",
                   json={"fromRefName": source, "fromHash": self.head(source)})  # fmt: skip
        return self.head(into)

    def take_in(self, source: str, into: str) -> None:
        """Bring what is new on `source` into `into`, which nobody else may be writing to. Can be repeated."""
        self._call("POST", f"trees/{into}@{self.head(into)}/history/merge",
                   json={"fromRefName": source, "fromHash": self.head(source)})  # fmt: skip

    def reset(self, branch: str, to_hash: str) -> None:
        """Point `branch` back at an earlier commit."""
        self._call("PUT", f"trees/{branch}@{self.head(branch)}", params={"type": "BRANCH"},
                   json={"type": "BRANCH", "name": branch, "hash": to_hash})  # fmt: skip

    def delete(self, name: str) -> None:
        if name == "main":
            raise ValueError("refusing to delete main")
        self._call("DELETE", f"trees/{name}@{self.head(name)}", params={"type": "BRANCH"})
