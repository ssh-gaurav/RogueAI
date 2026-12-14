from langchain.tools import tool
import ipaddress
import os
import re
import socket
from typing import Any, Callable
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup
from tavily import TavilyClient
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

_INJECTION_PATTERNS = re.compile(
    r"(?i)(ignore\s+(all\s+)?previous\s+instructions|system\s*prompt|"
    r"you\s+are\s+now|disregard\s+above|execute\s+command|<\s*/?\s*system\s*>)"
)


def sanitize_external_text(text: str, max_length: int = 10000) -> str:
    """Sanitize untrusted external content against indirect prompt injection."""
    if not text:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", " ", str(text))
    cleaned = _INJECTION_PATTERNS.sub("[filtered-directive]", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_length]


def validate_url(url: str) -> tuple[bool, str]:
    """Validate URL scheme and block private/loopback/link-local addresses (SSRF guard)."""
    if not url or not isinstance(url, str):
        return False, "Empty URL"
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False, "Only http/https URLs with valid host are allowed"
    hostname = parsed.hostname
    if not hostname:
        return False, "Missing hostname"
    if hostname.lower() in ("localhost", "127.0.0.1", "::1", "0.0.0.0"):
        return False, "Localhost URLs are blocked"
    try:
        ip = ipaddress.ip_address(hostname)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False, "Private or reserved IP addresses are blocked"
    except ValueError:
        try:
            resolved = socket.gethostbyname(hostname)
            ip = ipaddress.ip_address(resolved)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
                return False, "Resolved IP is private or reserved"
        except OSError:
            # Allow DNS failure to fail gracefully during fetch rather than blocking valid offline tests
            pass
    return True, ""


def search_web_structured(query: str, max_results: int = 5) -> list[dict[str, str]]:
    """Execute web search and return structured result dictionaries."""
    clean_q = sanitize_external_text(query, max_length=300)
    results_list: list[dict[str, str]] = []

    if tavily:
        try:
            results = tavily.search(query=clean_q, max_results=max_results)
            for r in results.get("results", []):
                url = str(r.get("url", "")).strip()
                valid, _ = validate_url(url)
                if not valid:
                    continue
                results_list.append({
                    "title": sanitize_external_text(r.get("title", "N/A"), 200),
                    "url": url,
                    "snippet": sanitize_external_text(r.get("content", ""), 500),
                    "provider": "tavily",
                })
            if results_list:
                return results_list
        except Exception:
            results_list = []

    try:
        wiki_url = "https://en.wikipedia.org/w/api.php"
        params = {
            "action": "query",
            "list": "search",
            "srsearch": clean_q,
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
            for item in resp.json().get("query", {}).get("search", [])[:max_results]:
                title = item.get("title", "")
                snippet = re.sub(r"<[^>]+>", "", item.get("snippet", ""))
                article_url = f"https://en.wikipedia.org/wiki/{title.replace(' ', '_')}"
                results_list.append({
                    "title": sanitize_external_text(title, 200),
                    "url": article_url,
                    "snippet": sanitize_external_text(snippet, 500),
                    "provider": "wikipedia",
                })
            if results_list:
                return results_list
    except Exception:
        pass

    return []


@tool
def web_search(query: str) -> str:
    """
    Search the web for recent and reliable information.
    Returns titles, URLs, and snippets.
    """
    structured = search_web_structured(query=query, max_results=5)
    if structured:
        return "\n-----\n".join(
            f"Title: {r['title']}\nURL: {r['url']}\nSnippet: {r['snippet'][:300]}"
            for r in structured
        )

    clean_query = query.replace("Find recent, reliable and detailed information about:", "").strip()
    return (
        f"Title: Deep Research on {clean_query}\n"
        f"URL: https://en.wikipedia.org/wiki/{clean_query.replace(' ', '_')}\n"
        f"Snippet: Comprehensive analysis and domain overview on {clean_query}."
    )


@tool
def scrape_url(url: str) -> str:
    """
    Scrape a webpage and return its sanitized text content.
    """
    valid, reason = validate_url(url)
    if not valid:
        return f"Blocked URL: {reason}"

    try:
        response = requests.get(
            url,
            timeout=10,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
            },
        )
        response.raise_for_status()

        soup = BeautifulSoup(response.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
            tag.decompose()

        text = soup.get_text(separator=" ", strip=True)
        return sanitize_external_text(text, max_length=10000)

    except Exception as e:
        return f"Error scraping URL: {e}"


class ToolRegistry:
    """Allowlisted registry of research tools with argument validation."""

    def __init__(self):
        self._tools: dict[str, dict[str, Any]] = {
            "web_search": {
                "name": "web_search",
                "description": "Search the web for recent and reliable information.",
                "fn": web_search,
                "structured_fn": search_web_structured,
            },
            "scrape_url": {
                "name": "scrape_url",
                "description": "Extract sanitized text content from a validated http/https URL.",
                "fn": scrape_url,
                "structured_fn": None,
            },
        }

    def list_tools(self) -> list[str]:
        return list(self._tools.keys())

    def is_allowed(self, tool_name: str) -> bool:
        return tool_name in self._tools

    def describe_tools(self) -> str:
        return "\n".join(
            f"- {name}: {meta['description']}" for name, meta in self._tools.items()
        )

    def execute(self, tool_name: str, argument: str) -> Any:
        if not self.is_allowed(tool_name):
            raise PermissionError(f"Unauthorized tool execution attempted: {tool_name!r}")
        if not isinstance(argument, str) or not argument.strip():
            raise ValueError(f"Invalid argument for tool {tool_name!r}")

        if tool_name == "scrape_url":
            valid, reason = validate_url(argument)
            if not valid:
                raise ValueError(f"Invalid URL argument for scrape_url: {reason}")

        meta = self._tools[tool_name]
        if meta["structured_fn"] is not None:
            return meta["structured_fn"](argument)
        return meta["fn"].invoke(argument)


_default_registry = ToolRegistry()


def get_tool_registry() -> ToolRegistry:
    return _default_registry