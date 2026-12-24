"""Hybrid BM25 + FAISS evidence chunking and Reciprocal Rank Fusion retriever."""

from __future__ import annotations

import hashlib
import os
import re
from typing import Sequence

import faiss
import numpy as np
from rank_bm25 import BM25Okapi

from research.schemas import EvidenceItem


_TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokenizer for BM25 and feature hashing."""
    return _TOKEN_RE.findall(text.lower())


def chunk_text(text: str, chunk_size: int = 500, overlap: int = 80) -> list[str]:
    """Split long text into overlapping character-bounded chunks on word boundaries."""
    clean = " ".join(text.split())
    if not clean:
        return []
    if len(clean) <= chunk_size:
        return [clean]

    chunks: list[str] = []
    start = 0
    step = max(1, chunk_size - overlap)
    while start < len(clean):
        end = min(len(clean), start + chunk_size)
        if end < len(clean):
            space_idx = clean.rfind(" ", start, end)
            if space_idx > start + chunk_size // 2:
                end = space_idx
        piece = clean[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(clean):
            break
        start = max(end - overlap, start + step)
    return chunks


class _HashingEmbedder:
    """Fast, zero-dependency L2-normalized dense vector embedder for FAISS."""

    def __init__(self, dim: int = 384):
        self.dim = dim

    def embed_documents(self, texts: Sequence[str]) -> np.ndarray:
        mat = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row_idx, text in enumerate(texts):
            tokens = tokenize(text)
            if not tokens:
                continue
            # Unigrams + character trigrams for subword similarity
            features = list(tokens)
            for tok in tokens:
                if len(tok) >= 4:
                    features.extend(tok[i : i + 3] for i in range(len(tok) - 2))
            for feat in features:
                digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
                h = int.from_bytes(digest[:4], "little")
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                mat[row_idx, h % self.dim] += sign
            norm = float(np.linalg.norm(mat[row_idx]))
            if norm > 0.0:
                mat[row_idx] /= norm
        return mat

    def embed_query(self, query: str) -> np.ndarray:
        return self.embed_documents([query])


def _get_embedder():
    """Return optional Gemini embedder when configured, else deterministic hashing embedder."""
    emb_model = os.getenv("GEMINI_EMBEDDING_MODEL", "").strip()
    api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if emb_model and api_key:
        try:
            from langchain_google_genai import GoogleGenerativeAIEmbeddings

            return GoogleGenerativeAIEmbeddings(model=emb_model, google_api_key=api_key)
        except Exception:
            pass
    return _HashingEmbedder(dim=384)


class HybridRetriever:
    """Combines BM25Okapi lexical search and FAISS cosine similarity via RRF."""

    def __init__(self, chunk_size: int = 500, overlap: int = 80, rrf_k: int = 60):
        self.chunk_size = chunk_size
        self.overlap = overlap
        self.rrf_k = rrf_k
        self._embedder = _get_embedder()
        self._fallback_embedder = _HashingEmbedder(dim=384)

    def rank_evidence(
        self,
        query: str,
        evidence_items: Sequence[EvidenceItem],
        top_k: int = 10,
    ) -> list[EvidenceItem]:
        """Chunk evidence items, index with BM25 + FAISS, and return top_k ranked items."""
        if not evidence_items:
            return []

        chunked_records: list[tuple[EvidenceItem, str]] = []
        for item in evidence_items:
            chunks = chunk_text(item.excerpt, chunk_size=self.chunk_size, overlap=self.overlap)
            if not chunks:
                continue
            for chunk in chunks:
                chunked_records.append((item, chunk))

        if not chunked_records:
            return list(evidence_items[:top_k])

        texts = [rec[1] for rec in chunked_records]
        tokenized_corpus = [tokenize(t) or ["empty"] for t in texts]
        bm25 = BM25Okapi(tokenized_corpus)
        q_tokens = tokenize(query) or ["empty"]
        bm25_scores = bm25.get_scores(q_tokens)
        bm25_order = np.argsort(-np.asarray(bm25_scores, dtype=np.float32))

        # Dense vectors + FAISS IndexFlatIP (cosine similarity on L2-normalized vectors)
        doc_vecs, q_vec = self._embed_texts_and_query(texts, query)
        index = faiss.IndexFlatIP(doc_vecs.shape[1])
        index.add(doc_vecs)
        _, faiss_indices = index.search(q_vec, len(texts))
        faiss_order = faiss_indices[0]

        # Reciprocal Rank Fusion (RRF)
        rrf_scores: dict[int, float] = {}
        for rank, idx in enumerate(bm25_order):
            i = int(idx)
            rrf_scores[i] = rrf_scores.get(i, 0.0) + 1.0 / (self.rrf_k + rank + 1)
        for rank, idx in enumerate(faiss_order):
            i = int(idx)
            if i >= 0:
                rrf_scores[i] = rrf_scores.get(i, 0.0) + 1.0 / (self.rrf_k + rank + 1)

        ranked_chunk_indices = sorted(rrf_scores.keys(), key=lambda i: rrf_scores[i], reverse=True)

        # Return best-scoring chunk per unique (source_url, chunk_prefix) up to top_k
        selected: list[EvidenceItem] = []
        seen_keys: set[tuple[str, str]] = set()
        for chunk_idx in ranked_chunk_indices:
            parent_item, chunk_body = chunked_records[chunk_idx]
            key = (parent_item.source_url, chunk_body[:120])
            if key in seen_keys:
                continue
            seen_keys.add(key)
            # Combine RRF score with source credibility
            fused_rel = round(min(1.0, 0.4 + rrf_scores[chunk_idx] * 18.0), 2)
            selected.append(
                EvidenceItem(
                    id=parent_item.id,
                    task_id=parent_item.task_id,
                    query=parent_item.query,
                    source_url=parent_item.source_url,
                    source_title=parent_item.source_title,
                    excerpt=chunk_body,
                    credibility_score=parent_item.credibility_score,
                    relevance_score=max(parent_item.relevance_score, fused_rel),
                    is_scraped_fulltext=parent_item.is_scraped_fulltext,
                )
            )
            if len(selected) >= top_k:
                break

        return selected

    def _embed_texts_and_query(
        self, texts: list[str], query: str
    ) -> tuple[np.ndarray, np.ndarray]:
        try:
            doc_raw = self._embedder.embed_documents(texts)
            q_raw = self._embedder.embed_query(query)
            doc_vecs = np.asarray(doc_raw, dtype=np.float32)
            q_vec = np.asarray(q_raw, dtype=np.float32)
            if q_vec.ndim == 1:
                q_vec = q_vec.reshape(1, -1)
            faiss.normalize_L2(doc_vecs)
            faiss.normalize_L2(q_vec)
            return doc_vecs, q_vec
        except Exception:
            doc_vecs = self._fallback_embedder.embed_documents(texts)
            q_vec = self._fallback_embedder.embed_query(query)
            return doc_vecs, q_vec
