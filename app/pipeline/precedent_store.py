import json
import math
import re
from collections import Counter
from pathlib import Path


def terms(text: str):
    text = re.sub(r"\s+", "", text.lower())
    return Counter(text[i:i + n] for n in (2, 3) for i in range(len(text) - n + 1))


class PrecedentStore:
    def __init__(self, rows: list[dict]):
        self.rows = rows
        docs = [terms(row["text_snippet"]) for row in rows]
        df = Counter(term for doc in docs for term in doc)
        self.idf = {term: math.log((1 + len(rows)) / (1 + count)) + 1 for term, count in df.items()}
        self.vectors = [self.vector(doc) for doc in docs]

    @classmethod
    def load(cls, path: Path):
        return cls([json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()])

    def vector(self, counts):
        values = {term: count * self.idf[term] for term, count in counts.items() if term in self.idf}
        norm = math.sqrt(sum(value ** 2 for value in values.values()))
        return {term: value / norm for term, value in values.items()} if norm else {}

    def scores(self, query_text, dense_query=None, dense_rows=None):
        query = self.vector(terms(query_text))
        return [
            (row, sum(value * vector.get(term, 0) for term, value in query.items()),
             sum(a * b for a, b in zip(dense_query, dense_rows[row["precedent_id"]], strict=True))
             if dense_query is not None else 0.0)
            for row, vector in zip(self.rows, self.vectors, strict=True)
        ]

    def retrieve_gated(self, scores, domains, mode, gates, top_k=3):
        pool = []
        for row, sparse, dense in scores:
            if domains and row["risk_domain"] not in domains:
                continue
            accepted = {
                "sparse": sparse > 0 and sparse >= gates.min_sparse_score,
                "dense": dense > 0 and dense >= gates.min_dense_score,
                "hybrid": (dense > 0 and dense >= gates.hybrid_min_dense)
                          or (sparse > 0 and sparse >= gates.hybrid_min_sparse),
            }[mode]
            if accepted:
                pool.append((row, sparse, dense))
        ranks = Counter()
        for index in {"sparse": (1,), "dense": (2,), "hybrid": (1, 2)}[mode]:
            ordered = sorted((item for item in pool if item[index] > 0),
                             key=lambda item: (-item[index], item[0]["precedent_id"]))
            for rank, (row, _, _) in enumerate(ordered, 1):
                ranks[row["precedent_id"]] += 1 / (60 + rank)

        def key(item):
            row, sparse, dense = item
            identifier = row["precedent_id"]
            if mode == "hybrid":
                return -ranks[identifier], -dense, -sparse, identifier
            return (-sparse if mode == "sparse" else -dense), identifier

        pool.sort(key=key)
        selected = pool[:top_k]
        if len(selected) >= 2 and len({row["is_positive"] for row, _, _ in selected}) == 1:
            base = -key(selected[-1])[0]
            for item in pool[top_k:]:
                score = -key(item)[0]
                if item[0]["is_positive"] != selected[0][0]["is_positive"] and score > 0 and score >= base * 0.9:
                    selected[-1] = item
                    break
        details = [
            dict(precedent_id=row["precedent_id"], sparse_score=sparse, dense_score=dense,
                 fusion_score=ranks[row["precedent_id"]] if mode == "hybrid" else None)
            for row, sparse, dense in selected
        ]
        return [row for row, _, _ in selected], details

    def retrieve(self, query_text: str, candidate_domains, top_k: int = 3) -> list[dict]:
        if top_k <= 0:
            return []
        query = self.vector(terms(query_text))
        ranked = []
        for row, vector in zip(self.rows, self.vectors):
            if candidate_domains and row["risk_domain"] not in candidate_domains:
                continue
            score = sum(value * vector.get(term, 0) for term, value in query.items())
            ranked.append((score, row))
        ranked.sort(key=lambda item: (-item[0], item[1]["precedent_id"]))
        selected = ranked[:top_k]
        if len(selected) >= 2 and len({row["is_positive"] for _, row in selected}) == 1:
            for score, row in ranked[top_k:]:
                if row["is_positive"] != selected[0][1]["is_positive"] and score > 0 and score >= selected[-1][0] * 0.9:
                    selected[-1] = score, row
                    break
        return [row for _, row in selected]
