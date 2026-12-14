"""Hybrid search (BM25 + vectors, merged by RRF) as the API runs it."""
import dataclasses

from app.config import settings
from app.dev_fakes import DEMO_OVERRIDES, FakeEmbedder, FakeLLM
from app.rag import RagEngine


def engine(corpus, store, **overrides):
    s = dataclasses.replace(settings, **{**DEMO_OVERRIDES, **overrides})
    return RagEngine(corpus, s, FakeEmbedder(), store, FakeLLM("quote"))


def test_bm25_brings_the_keyword_ruling(corpus, store):
    q = "متى يكون القنوت في صلاة الصبح؟"
    hybrid = engine(corpus, store, use_bm25=True).retrieve(q, "maliki")
    assert any("القنوت" in p["text"] for p in hybrid["passages"])
    assert len(hybrid["passages"]) <= settings.max_k


def test_every_candidate_keeps_its_cosine_and_top_is_the_best(corpus, store):
    r = engine(corpus, store, use_bm25=True).retrieve("ما حكم من تكلم في الصلاة ساهيا؟", "maliki")
    assert len(r["candidates"]) == len(store.rows)              # all chunks scored by the vectors
    assert all(isinstance(c["score"], float) for c in r["candidates"])
    assert r["top_score"] == max(c["score"] for c in r["candidates"])


def test_gate_still_on_the_cosine(corpus, store):
    e = engine(corpus, store, use_bm25=True, min_cosine_score=1.01)   # nothing can pass
    assert e.retrieve("متى يكون القنوت في صلاة الصبح؟", "maliki")["passages"] == []


def test_falls_back_to_vectors_when_bm25_cannot_load(corpus, store):
    class Broken(type(store)):
        def select(self, table, **params):
            raise RuntimeError("Supabase down")
    broken = Broken.__new__(Broken)
    broken.__dict__.update(store.__dict__)
    r = engine(corpus, broken, use_bm25=True).retrieve("ما هي مسافة قصر الصلاة للمسافر أربعة برد", "maliki")
    assert r["passages"] and "أربعة برد" in r["passages"][0]["text"]


def test_switch_off_is_the_old_behaviour(corpus, store):
    r = engine(corpus, store, use_bm25=False).retrieve("ما هي مسافة قصر الصلاة للمسافر أربعة برد", "maliki")
    assert len(r["candidates"]) <= settings.fetch_k
    assert [c["score"] for c in r["candidates"]] == sorted((c["score"] for c in r["candidates"]), reverse=True)
