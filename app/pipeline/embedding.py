import asyncio
import hashlib
import json
import math
import os
from pathlib import Path
from time import perf_counter
from uuid import uuid4

import httpx
from pydantic import BaseModel, ConfigDict, Field

from app.schemas import NodeCost


NORM_VERSION = "l2-raw-text-v1"


class RetrievalConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")
    backend: str
    embedding_model: str
    embedding_dim: int = Field(gt=0)
    min_sparse_score: float
    min_dense_score: float
    hybrid_min_dense: float
    hybrid_min_sparse: float
    embedding_cny_per_million: float | None = Field(default=None, ge=0)
    model_fingerprint: str | None = None


def normalize(vector, dim):
    if not isinstance(vector, list) or len(vector) != dim or not all(
        type(value) in (int, float) and math.isfinite(value) for value in vector
    ):
        raise ValueError("invalid embedding")
    norm = math.hypot(*vector)
    if not norm:
        raise ValueError("zero embedding")
    return [value / norm for value in vector]


class EmbeddingClient:
    def __init__(self, config, api, cache: Path, *, transport=None):
        self.config, self.api, self.cache = config, api, cache
        self.transport = transport
        self.lock = asyncio.Lock()
        self.local_model = None

    def cache_key(self, query):
        parts = [self.config.backend, self.config.embedding_model, self.config.model_fingerprint,
                 self.config.embedding_dim, NORM_VERSION, hashlib.sha256(query.encode()).hexdigest()]
        if self.config.backend == "compatible":
            parts.append(hashlib.sha256(self.api.base_url.rstrip("/").encode()).hexdigest())
        return hashlib.sha256(json.dumps(parts).encode()).hexdigest()

    def local_encode(self, query):
        if self.local_model is None:
            from sentence_transformers import SentenceTransformer

            model_path = os.environ["CAMPUSGUARD_EMBEDDING_MODEL_PATH"]
            self.local_model = SentenceTransformer(model_path, local_files_only=True, device="cpu")
        return self.local_model.encode(query, show_progress_bar=False).tolist()

    async def embed(self, query):
        path = self.cache / f"{self.cache_key(query)}.json"
        async with self.lock:
            try:
                return normalize(json.loads(path.read_text(encoding="utf-8")), self.config.embedding_dim), None, None, True
            except (OSError, ValueError):
                pass
            start = perf_counter()
            cost = NodeCost(node="embedding", attempt=1, latency_ms=0)
            try:
                if self.config.backend == "local":
                    vector = await asyncio.to_thread(self.local_encode, query)
                else:
                    async with httpx.AsyncClient(
                        transport=self.transport, trust_env=False, timeout=self.api.timeout_s,
                        headers={"Authorization": "Bearer " + self.api.api_key.get_secret_value()},
                    ) as client:
                        response = await client.post(self.api.base_url.rstrip("/") + "/embeddings", json={
                            "input": query, "model": self.config.embedding_model,
                        })
                        response.raise_for_status()
                    body = response.json()
                    usage = body.get("usage") or {}
                    tokens = usage.get("prompt_tokens", usage.get("total_tokens", 0))
                    if type(tokens) is int and tokens >= 0:
                        cost.input_tokens = tokens
                        cost.cost_cny = tokens * (self.config.embedding_cny_per_million or 0) / 1_000_000
                    vector = body["data"][0]["embedding"]
                vector = normalize(vector, self.config.embedding_dim)
            except httpx.TimeoutException:
                return None, "embedding_timeout", cost, False
            except httpx.HTTPStatusError:
                return None, "embedding_http_error", cost, False
            except httpx.RequestError:
                return None, "embedding_network_error", cost, False
            except (ValueError, TypeError, KeyError, IndexError, AttributeError):
                return None, "embedding_invalid_result", cost, False
            except (ImportError, RuntimeError, OSError):
                return None, "embedding_backend_unavailable", cost, False
            finally:
                cost.latency_ms = (perf_counter() - start) * 1000
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(f".{uuid4().hex}.tmp")
            temporary.write_text(json.dumps(vector, separators=(",", ":")), encoding="utf-8")
            temporary.replace(path)
            return vector, None, cost, False
