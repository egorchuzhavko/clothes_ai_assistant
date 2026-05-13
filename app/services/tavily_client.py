import httpx
from app.core.config import settings

class TavilyClient:
    def __init__(self):
        self.api_key = (settings.tavily_api_key or "").strip()
        self.base_url = "https://api.tavily.com/search"

    async def search(self, query: str) -> str:
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ),
            "Accept": "application/json",
        }
        proxy = (settings.tavily_proxy or "").strip() or None
        client_kw: dict = {
            "timeout": 15.0,
            "headers": headers,
            "follow_redirects": True,
        }
        if proxy:
            client_kw["proxy"] = proxy
        async with httpx.AsyncClient(**client_kw) as client:
            response = await client.post(
                self.base_url,
                json={
                    "api_key": self.api_key,
                    "query": query,
                    "search_depth": "basic",
                    "include_answer": True,
                    "max_results": 3
                }
            )
            response.raise_for_status()
            data = response.json()
            answer = data.get("answer", "")
            results = data.get("results", [])
            return answer if answer else "\n".join([r.get("content", "") for r in results])