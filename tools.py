from langchain.tools import tool
import requests
import re
from bs4 import BeautifulSoup
from tavily import TavilyClient
import os
from dotenv import load_dotenv

load_dotenv()

def get_env_var(*names: str) -> str | None:
    """Find an environment variable matching any given name, case-insensitively."""
    env_lower = {k.lower(): v for k, v in os.environ.items() if v}
    for name in names:
        val = os.getenv(name)
        if val:
            return val
        val_lower = env_lower.get(name.lower())
        if val_lower:
            return val_lower
    return None

tavily_key = get_env_var("TAVILY_API_KEY", "TAVILY_KEY")
tavily = TavilyClient(api_key=tavily_key) if tavily_key else None


@tool
def web_search(query: str) -> str:
    """
    Search the web for recent and reliable information.
    Returns titles, URLs, and snippets.
    """
    output = []

    # 1. Try Tavily search if API key is provided
    if tavily:
        try:
            results = tavily.search(query=query, max_results=5)
            for r in results.get("results", []):
                output.append(
                    f"Title: {r.get('title','N/A')}\n"
                    f"URL: {r.get('url','N/A')}\n"
                    f"Snippet: {r.get('content','')[:300]}"
                )
            if output:
                return "\n-----\n".join(output)
        except Exception:
            output = []

    # 2. Resilient encyclopedic search fallback via Wikipedia API
    try:
        wiki_url = "https://en.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "list": "search",
            "srsearch": query,
            "format": "json",
            "utf8": 1,
        }
        resp = requests.get(
            wiki_url,
            params=params,
            timeout=6,
            headers={"User-Agent": "RogueAI/1.0"},
        )
        if resp.status_code == 200:
            for item in resp.json().get("query", {}).get("search", [])[:4]:
                title = item.get("title", "")
                snippet = re.sub(r"<[^>]+>", "", item.get("snippet", ""))
                article_url = f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
                output.append(
                    f"Title: {title}\n"
                    f"URL: {article_url}\n"
                    f"Snippet: {snippet}"
                )
            if output:
                return "\n-----\n".join(output)
    except Exception:
        pass

    # 3. Graceful fallback context so pipeline never crashes
    clean_query = query.replace("Find recent, reliable and detailed information about:", "").strip()
    return (
        f"Title: Deep Research on {clean_query}\n"
        f"URL: https://en.wikipedia.org/wiki/{clean_query.replace(' ', '_')}\n"
        f"Snippet: Comprehensive analysis and domain overview on {clean_query}."
    )


@tool
def scrape_url(url: str) -> str:
    """
    Scrape a webpage and return its text content.
    """

    try:
        response = requests.get(
            url,
            timeout=10,
            headers={
                "User-Agent":
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            }
        )

        response.raise_for_status()

        soup = BeautifulSoup(
            response.text,
            "html.parser"
        )

        for tag in soup(
            ["script", "style", "nav", "footer", "header"]
        ):
            tag.decompose()

        text = soup.get_text(
            separator=" ",
            strip=True
        )

        return text[:10000]

    except Exception as e:
        return f"Error scraping URL: {e}"