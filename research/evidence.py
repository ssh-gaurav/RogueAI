"""Evidence collection, deduplication, quality scoring, and citation verification."""

from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from research.schemas import EvidenceItem, ResearchState, SourceMetadata
from tools import sanitize_external_text

_TRACKING_PARAMS = frozenset({
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "fbclid", "gclid", "ref", "source",
})

_HIGH_CREDIBILITY_SUFFIXES = (".gov", ".edu", ".ac.uk", ".org")
_HIGH_CREDIBILITY_DOMAINS = frozenset({
    "arxiv.org", "nature.com", "science.org", "ieee.org", "acm.org",
    "nih.gov", "who.int", "wikipedia.org", "en.wikipedia.org",
    "reuters.com", "apnews.com", "bbc.com", "mit.edu", "stanford.edu",
})


def normalize_url(url: str) -> str:
    """Normalize URL for deduplication (strip fragments, tracking params, trailing slash)."""
    parsed = urlparse(url.strip())
    scheme = parsed.scheme.lower() or "https"
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = parsed.path.rstrip("/") or ""
    clean_qs = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in _TRACKING_PARAMS
    ]
    query = urlencode(sorted(clean_qs))
    return urlunparse((scheme, netloc, path, "", query, ""))


def normalize_query(query: str) -> str:
    """Normalize search query string for deduplication."""
    return " ".join(query.lower().strip().split())


def score_source_credibility(url: str, domain: str) -> float:
    """Heuristic credibility score in [0.0, 1.0] based on domain authority."""
    d = domain.lower()
    if d in _HIGH_CREDIBILITY_DOMAINS or any(d.endswith(f".{dom}") for dom in _HIGH_CREDIBILITY_DOMAINS):
        return 0.9
    if any(d.endswith(suffix) for suffix in _HIGH_CREDIBILITY_SUFFIXES):
        return 0.85
    if url.lower().startswith("https://"):
        return 0.65
    return 0.45


def score_relevance(query: str, title: str, text: str) -> float:
    """Compute lexical overlap relevance score in [0.0, 1.0]."""
    q_tokens = {w for w in normalize_query(query).split() if len(w) > 2}
    if not q_tokens:
        return 0.5
    haystack = f"{title} {text}".lower()
    hits = sum(1 for tok in q_tokens if tok in haystack)
    return round(min(1.0, max(0.2, hits / len(q_tokens))), 2)


class EvidenceManager:
    """Manages deduplicated queries, sources, and sanitized evidence items."""

    @staticmethod
    def is_duplicate_query(state: ResearchState, query: str) -> bool:
        return normalize_query(query) in state.executed_queries

    @staticmethod
    def record_query(state: ResearchState, query: str) -> str:
        norm = normalize_query(query)
        state.executed_queries.add(norm)
        return norm

    @staticmethod
    def add_evidence(
        state: ResearchState,
        task_id: str,
        query: str,
        url: str,
        title: str | None,
        excerpt: str,
        provider: str = "web",
        is_scraped_fulltext: bool = False,
    ) -> tuple[EvidenceItem | None, SourceMetadata | None, bool]:
        """Sanitize, score, deduplicate, and store an evidence item and its source.

        Returns (evidence_item, source_metadata, is_new_source).
        """
        if not url or not url.strip().startswith(("http://", "https://")):
            return None, None, False

        norm_url = normalize_url(url)
        clean_title = sanitize_external_text(title or "", max_length=250) or None
        clean_excerpt = sanitize_external_text(excerpt, max_length=3500)
        if not clean_excerpt:
            return None, None, False

        domain = urlparse(norm_url).netloc
        credibility = score_source_credibility(norm_url, domain)
        relevance = score_relevance(query, clean_title or "", clean_excerpt)

        is_new_source = norm_url not in state.sources
        if is_new_source:
            source_meta = SourceMetadata(
                url=url.strip(),
                title=clean_title,
                domain=domain,
                provider=provider,
                credibility_score=credibility,
                relevance_score=relevance,
                freshness_note="recent" if "2025" in clean_excerpt or "2026" in clean_excerpt else "unspecified",
            )
            state.sources[norm_url] = source_meta
        else:
            source_meta = state.sources[norm_url]
            if relevance > source_meta.relevance_score:
                source_meta.relevance_score = relevance

        # Deduplicate identical (normalized_url, scraped_flag, excerpt prefix)
        prefix = clean_excerpt[:160]
        for existing in state.evidence:
            if (
                normalize_url(existing.source_url) == norm_url
                and existing.is_scraped_fulltext == is_scraped_fulltext
                and existing.excerpt[:160] == prefix
            ):
                return None, source_meta, is_new_source

        item = EvidenceItem(
            task_id=task_id,
            query=query,
            source_url=source_meta.url,
            source_title=source_meta.title,
            excerpt=clean_excerpt,
            credibility_score=credibility,
            relevance_score=relevance,
            is_scraped_fulltext=is_scraped_fulltext,
        )
        state.evidence.append(item)
        return item, source_meta, is_new_source

    @staticmethod
    def verify_citations(report_text: str, state: ResearchState) -> list[str]:
        """Return only URLs that actually exist in collected state sources (never fabricated)."""
        valid_urls = {normalize_url(s.url): s.url for s in state.sources.values()}
        verified: list[str] = []
        seen: set[str] = set()
        for norm, original in valid_urls.items():
            if norm not in seen:
                seen.add(norm)
                verified.append(original)
        return verified
