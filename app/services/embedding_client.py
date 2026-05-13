from typing import List, Optional

import httpx

from app.core.config import settings


class OpenRouterEmbeddings:
    def __init__(self) -> None:
        self._url = "https://openrouter.ai/api/v1/embeddings"
        self._model = settings.openrouter_embedding_model
        self._headers = {
            "Authorization": f"Bearer {settings.openrouter_api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://localhost:8000",
            "X-Title": settings.app_name,
        }

    async def embed_text(self, text: str) -> List[float]:
        vecs = await self.embed_many([text])
        return vecs[0]

    async def embed_many(self, texts: List[str]) -> List[List[float]]:
        if not settings.openrouter_api_key.strip():
            raise ValueError("OPENROUTER_API_KEY is not set")
        if not texts:
            return []
        out: List[List[float]] = []
        batch_size = 32
        async with httpx.AsyncClient(timeout=60.0) as client:
            for i in range(0, len(texts), batch_size):
                chunk = texts[i : i + batch_size]
                resp = await client.post(
                    self._url,
                    headers=self._headers,
                    json={"model": self._model, "input": chunk},
                )
                resp.raise_for_status()
                data = resp.json()
                items = data.get("data") or []
                items = sorted(items, key=lambda x: int(x.get("index", 0)))
                if len(items) != len(chunk):
                    raise ValueError("Embedding batch size mismatch")
                for x in items:
                    emb = x.get("embedding")
                    if not emb:
                        raise ValueError("Missing embedding in API response")
                    out.append(emb)
        return out


_client: Optional[OpenRouterEmbeddings] = None


def get_embedding_client() -> OpenRouterEmbeddings:
    global _client
    if _client is None:
        _client = OpenRouterEmbeddings()
    return _client
