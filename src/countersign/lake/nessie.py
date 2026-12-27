"""Branches, merges and rollbacks in the Nessie catalog."""

from __future__ import annotations

import requests

# The commit id of a branch without any commit (`noAncestorHash` in Nessie's own configuration).
NO_COMMITS = "2e1cfa82b035c26cbbbdae632cea070514eb8b773f616aaeaf668e2f0be8f10d"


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
        self._bring(source, into, verified_base)
        return self.head(into)

    def take_in(self, source: str, into: str) -> None:
        """Bring what is new on `source` into `into`, which nobody else may be writing to. Can be repeated."""
        self._bring(source, into, self.head(into))

    def _bring(self, source: str, into: str, at: str) -> None:
        new = self.head(source)
        if at == NO_COMMITS:  # A new catalog: there is nothing to merge with, so the branch simply starts at `source`.
            self._call("PUT", f"trees/{into}@{at}", params={"type": "BRANCH"},
                       json={"type": "BRANCH", "name": source, "hash": new})  # fmt: skip
            return
        self._call("POST", f"trees/{into}@{at}/history/merge", json={"fromRefName": source, "fromHash": new})

    def reset(self, branch: str, to_hash: str) -> None:
        """Point `branch` back at an earlier commit."""
        self._call("PUT", f"trees/{branch}@{self.head(branch)}", params={"type": "BRANCH"},
                   json={"type": "BRANCH", "name": branch, "hash": to_hash})  # fmt: skip

    def delete(self, name: str) -> None:
        if name == "main":
            raise ValueError("refusing to delete main")
        self._call("DELETE", f"trees/{name}@{self.head(name)}", params={"type": "BRANCH"})
