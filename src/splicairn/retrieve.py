"""Hybrid ranking, graph evidence, and extractive budget allocation."""

import math
import re
import time
from collections import defaultdict

import numpy as np

from . import neural
from .focus import focused
from .packet import build
from .policy import plan, support
from .relations import graph
from .security import clean
from .store import Store

# Arabic, Persian and Urdu letters; a query with any of them is not English.
ARABIC = re.compile(r"[\u0600-\u06ff\u0750-\u077f]")
STOP = {
    "a",
    "an",
    "to",
    "be",
    "in",
    "is",
    "on",
    "of",
    "the",
    "for",
    "it",
    "how",
    "can",
    "what",
    "where",
    "which",
    "do",
    "and",
    "or",
    "our",
    "by",
    "i",
    "we",
    "with",
    "should",
    "are",
    "was",
}


def words(text):
    return (
        set(re.findall(r"[^\W_]+", re.sub("([a-z])([A-Z])", r"\1 \2", text).lower()))
        - STOP
    )


def render(r):
    return f"{r['topic']} {r['anchor']}\n{r['body']}"


class Engine(Store):
    def model(self):
        if self.models == "auto":
            return neural.load()
        return self.models

    def multilingual(self):
        """The optional multilingual encoder, when installed and verified."""
        if self.models == "auto":
            return neural.multilingual()
        return getattr(self.models, "multilingual", None)

    def network(self, *, limit: int | None = None):
        if limit is not None and (type(limit) is not int or limit < 1):
            raise ValueError("Invalid graph limit")
        with self.db() as db:
            rows, partial = self._window(db, limit)
            return self._network(db, rows, partial)

    def _window(self, db, limit):
        if limit is None:
            return self.rows(db), False
        ids = [
            i
            for (i,) in db.execute(
                "SELECT id FROM docs ORDER BY id DESC LIMIT ?",
                (min(limit + 1, 2**63 - 1),),
            )
        ]
        # Revalidate competing claims even when their peers are off-screen.
        subset = ids[:limit]
        valid = self.rows(db, subset)
        return {i: valid[i] for i in subset}, len(ids) > limit

    def fieldbook(self):
        """One coherent read snapshot. Bound display work and label partial graphs."""
        with self.db() as db:
            rows, partial = self._window(db, 1200)
            return {
                "status": {**self._status(db, rows), "partial": partial},
                "rows": list(rows.values()),
                "graph": self._network(db, rows, partial),
            }

    @staticmethod
    def _network(db, rows: dict, partial: bool) -> dict:

        nodes = [
            {"id": i, "name": r["topic"], "kind": r["kind"], "status": r["status"]}
            for i, r in rows.items()
        ]
        edges: list[tuple[int | str, int | str, str]] = list(
            graph(rows, db, restricted=partial)
        )
        extra = set()
        for i, r in rows.items():
            if r["kind"] != "code" and "/" in r["topic"]:
                child = i
                parts = r["topic"].split("/")[:-1][:8]
                for depth in range(len(parts), 0, -1):
                    name = "/".join(parts[:depth])
                    uid = "scope:" + name
                    if uid not in extra:
                        nodes.append(
                            {
                                "id": uid,
                                "name": name,
                                "kind": "scope",
                                "status": "reference",
                            }
                        )
                        extra.add(uid)
                    edges.append((child, uid, "belongs to"))
                    child = uid
            for key, role in (
                ("anchor", "file"),
                ("rev", "commit"),
                ("session", "session"),
            ):
                if r[key]:
                    uid = role + ":" + r[key]
                    if uid not in extra:
                        nodes.append(
                            {
                                "id": uid,
                                "name": r[key][:36],
                                "kind": role,
                                "status": "reference",
                            }
                        )
                        extra.add(uid)
                    edges.append((i, uid, role))
        return {"nodes": nodes, "edges": edges}

    def _vectors(self, model):
        """Return the dequantized vector cache for one encoder profile.

        Stored vectors are immutable per (doc id, profile) and doc ids are never
        reused (AUTOINCREMENT), so the count and id sum of the stored rows move
        whenever a vector is added or cascade-deleted. A mismatch reloads.
        """
        key = model.cache_key
        caches = self.__dict__.setdefault("_vector_cache", {})
        with self.db() as db:
            mark = tuple(
                db.execute(
                    "SELECT count(*), total(id) FROM vectors WHERE model=?", (key,)
                ).fetchone()
            )
            cached = caches.get(key)
            if cached is not None and cached[0] == mark:
                return cached
            found = db.execute(
                "SELECT id,value FROM vectors WHERE model=? ORDER BY id", (key,)
            ).fetchall()
        dim = len(found[0][1]) if found else 0
        matrix = np.frombuffer(b"".join(r[1] for r in found), dtype=np.int8)
        matrix = matrix.reshape(len(found), dim).astype(np.float32)
        norms = np.linalg.norm(matrix, axis=1) if found else np.zeros(0, np.float32)
        matrix.flags.writeable = False
        norms.flags.writeable = False
        cached = (mark, {r[0]: n for n, r in enumerate(found)}, matrix, norms)
        caches[key] = cached
        return cached

    def _query(self, model, q):
        text = (
            "Represent this sentence for searching relevant passages: "
            if model.encoder == "bge"
            else ""
        ) + q
        queries = self.__dict__.setdefault("_query_cache", {})
        token = (model.cache_key, text)
        vector = queries.pop(token, None)
        if vector is None:
            vector = np.array(model.run([text])[0])
            vector.flags.writeable = False
            if len(queries) >= 64:
                queries.pop(next(iter(queries)))
        queries[token] = vector
        return vector

    def _dense(self, model, q, rows):
        ids = list(rows)
        if not ids:
            return {}
        _, index, stored, lengths = self._vectors(model)
        fresh = {}
        missing = [i for i in ids if i not in index]
        for start in range(0, len(missing), 128):
            block = missing[start : start + 128]
            vectors = model.run([render(rows[i]) for i in block])
            quant = np.clip(np.rint(vectors * 127), -127, 127).astype(np.int8)
            with self.db(True) as db:
                for i, v in zip(block, quant):
                    fresh[i] = v.astype(np.float32)
                    db.execute(
                        "INSERT OR IGNORE INTO vectors SELECT id,?,? FROM docs WHERE id=?",
                        (model.cache_key, v.tobytes(), i),
                    )
        if fresh:
            matrix = np.stack(
                [fresh[i] if i in fresh else stored[index[i]] for i in ids]
            )
            norms = np.linalg.norm(matrix, axis=1)
            scores = (matrix @ self._query(model, q)) / np.maximum(norms, 1e-9)
        else:
            picks = np.fromiter((index[i] for i in ids), dtype=np.intp, count=len(ids))
            query = self._query(model, q)
            if 4 * len(ids) >= len(index):
                # Scoring every cached row and picking avoids copying the matrix.
                scores = ((stored @ query) / np.maximum(lengths, 1e-9))[picks]
            else:
                scores = (stored[picks] @ query) / np.maximum(lengths[picks], 1e-9)
        return dict(zip(ids, scores.tolist()))

    def search(
        self,
        q: str,
        k: int = 8,
        *,
        mode="full",
        kind=None,
        session=None,
        since=0,
        scope=None,
        graph_on=True,
        temporal=True,
        rerank=True,
        consolidate=True,
    ):
        q = clean(q, 1000)
        if scope is not None:
            scope = clean(scope, 160).casefold().rstrip("/")
        if (
            type(k) is not int
            or not 1 <= k <= 100
            or mode not in {"lexical", "dense", "hybrid", "full", "adaptive"}
        ):
            raise ValueError("Invalid rank options")
        routing = plan(q) if mode == "adaptive" else None
        if routing:
            if routing.identifier and kind in (None, "code"):
                direct = self.search(
                    routing.identifier,
                    100,
                    mode="lexical",
                    kind="code",
                    session=session,
                    since=since,
                    scope=scope,
                )
                exact_hits = [r for r in direct if r["topic"] == routing.identifier]
                if exact_hits:
                    for hit in exact_hits:
                        hit["trace"]["route"] = "exact symbol"
                    return exact_hits[:k]
            graph_on = graph_on and routing.graph
            rerank = rerank and routing.rerank
            mode = "full"
        model = None if mode == "lexical" else self.model()
        if not model and mode in {"dense", "hybrid"}:
            raise ValueError("Install models first with splicairn models")
        tokens = sorted(words(q))[:40]
        if not tokens:
            return []
        match = " OR ".join('"' + w + '"' for w in tokens)
        with self.db() as db:
            sparse = {
                i: -s
                for i, s in db.execute(
                    "SELECT rowid,bm25(terms,2.5,1,1.3) AS score FROM terms WHERE terms MATCH ? ORDER BY score,rowid DESC",
                    (match,),
                )
            }
            # Scope large lexical searches to FTS matches. Never take a
            # top-k cut before checking status, conflicts and user filters.
            limited = not model and (
                mode == "lexical"
                or db.execute("SELECT 1 FROM docs LIMIT 1 OFFSET 512").fetchone()
                is not None
            )
            rows = {
                i: r
                for i, r in self.rows(db, sparse if limited else None).items()
                if (
                    r["status"] == "current"
                    or (not consolidate and r["status"] == "superseded")
                )
                and (not kind or r["kind"] == kind)
                and (not session or r["session"] == session)
                and r["created"] >= since
                and (
                    scope is None
                    or r["topic"] == scope
                    or r["topic"].startswith(scope + "/")
                )
            }
            if not rows:
                return []
            sparse = {i: s for i, s in sparse.items() if i in rows}
        profile = getattr(model, "profile", None)
        if model and profile is None and ARABIC.search(q):
            # Arabic and mixed questions rank with the multilingual encoder.
            # The cross-encoder is English-only, so it is skipped for them.
            profile = self.multilingual()
            rerank = rerank and profile is None
        selected = profile or model
        if (
            routing
            and profile
            and profile.encoder == "code"
            and all(r["kind"] == "code" for r in rows.values())
        ):
            mode = "dense"
        elif (
            routing
            and profile
            and profile.encoder == "code"
            and not any(r["kind"] == "code" for r in rows.values())
        ):
            profile = None
            selected = model
        dense = self._dense(selected, q, rows) if selected else {}
        # For a mixed workspace the optional code encoder owns symbol recall.
        # Keep the default natural-language encoder on decisions and history.
        if profile and profile.encoder == "code" and mode != "dense":
            memories = {i: r for i, r in rows.items() if r["kind"] != "code"}
            if memories:
                dense.update(self._dense(model, q, memories))
        ranks: defaultdict[int, float] = defaultdict(float)
        exact = any("_" in w or "." in w for w in q.split())
        for scores, weight in (
            (
                sparse,
                0
                if mode == "dense"
                else (1.4 if exact else (0.13 if profile else (0.32 if model else 1))),
            ),
            (dense, 1.15),
        ):
            if weight:
                for rank, i in enumerate(
                    sorted(scores, key=scores.__getitem__, reverse=True)[: max(48, k)]
                ):
                    if scores is dense and scores[i] < (
                        0.38 if model and model.encoder == "bge" else 0.18
                    ):
                        continue
                    ranks[i] += weight * 8 / (8 + rank)
                    if scores is dense and mode != "dense":
                        ranks[i] += 1.8 * scores[i]
        if mode == "full":
            # Split identifiers at snake/camel boundaries and reward complete matches.
            for i, r in rows.items():
                fragments = words(r["topic"])
                overlap = fragments.intersection(tokens)
                if not overlap:
                    continue
                boost = (0.08 if profile else 0.20) * len(overlap) / len(fragments)
                if r["topic"].casefold() in q.casefold() and len(r["topic"]) >= 4:
                    boost += 0.40
                ranks[i] += boost
        paths: defaultdict[int, list[list[int | str]]] = defaultdict(list)
        if mode == "full" and graph_on:
            top = sorted(ranks, key=ranks.__getitem__, reverse=True)[:5]
            with self.db() as db:
                links = graph(rows, db, restricted=limited)
            for a, b, role in links:
                for i, j in [(a, b), (b, a)]:
                    if i in top and len(paths[j]) < 3:
                        ranks[j] += (0.025 if role == "file" else 0.14) / (
                            1 + top.index(i)
                        )
                        paths[j].append([i, role])
        logits = {}
        if mode == "full":
            if temporal:
                for i in ranks:
                    ranks[i] += (
                        0.16 * (rows[i]["importance"] - 0.5)
                        + 0.09 * rows[i]["confidence"]
                        + 0.08
                        * math.exp(-max(0, time.time() - rows[i]["created"]) / 2592000)
                    )
            if model and rerank and ranks:
                block = sorted(ranks, key=ranks.__getitem__, reverse=True)[
                    : max(10, min(k, 16))
                ]
                block.sort(key=lambda i: len(rows[i]["body"]))
                logits = dict(
                    zip(
                        block,
                        map(float, model.run([render(rows[i]) for i in block], q)),
                    )
                )
                for i, v in logits.items():
                    ranks[i] += (0.18 if profile else 0.45) / (1 + math.exp(-v / 3))
        return [
            dict(
                rows[i],
                score=round(ranks[i], 5),
                trace={
                    "route": (
                        "standalone"
                        if routing and mode == "dense"
                        else routing.intent
                        if routing
                        else mode
                    ),
                    "lexical": sparse.get(i),
                    "cosine": dense.get(i),
                    "logit": logits.get(i),
                    "edges": paths[i],
                    "backend": (
                        model.encoder
                        if model
                        and profile
                        and profile.encoder == "code"
                        and rows[i]["kind"] != "code"
                        and mode != "dense"
                        else selected.encoder
                        if selected
                        else "lexical"
                    ),
                },
            )
            for i in sorted(ranks, key=ranks.__getitem__, reverse=True)[:k]
        ]

    def context(
        self,
        q: str,
        budget: int = 512,
        *,
        compress=True,
        strict=False,
        compact=False,
        **options,
    ):
        if type(budget) is not int or not 32 <= budget <= 32768:
            raise ValueError("Budget must be between 32 and 32768")
        q = clean(q, 1000)
        if options.get("mode") == "focus":
            if compact or options.keys() - {"mode", "scope"}:
                raise ValueError(
                    "Focus accepts only a topic scope and an intact packet"
                )
            return focused(
                self, q, budget, words, scope=options.get("scope"), strict=strict
            )
        depth = plan(q).depth if options.get("mode") == "adaptive" else 20
        hits = self.search(q, k=depth, **options)
        return self._assemble(
            q,
            budget,
            hits,
            compress=compress,
            strict=strict,
            compact=compact,
            **options,
        )

    def _assemble(self, q, budget, hits, *, compress=True, **options):
        with self.db() as db:
            live = self.rows(db, (h["id"] for h in hits), packet=True)
        model = self.model()
        rows = list(live.values())

        def pack(matches, limit):
            return build(
                rows,
                matches,
                q,
                limit,
                model,
                words,
                compress,
                options.get("consolidate", True),
            )

        effective = budget
        if options.get("compact"):
            pins = pack([], budget)
            effective = min(budget, max(104, pins["reserved"] + 64))
        packet = pack(hits, effective)
        diagnostic = support(q, packet, live, words)
        if options.get("strict") and diagnostic["review_required"]:
            safe = pack([], budget)
            safe["omissions"] = packet["omissions"] + [
                [i, "withheld"] for i in packet["ids"] if i not in safe["ids"]
            ]
            packet = safe
        packet["support"] = diagnostic
        packet["requested_budget"] = budget
        return packet
