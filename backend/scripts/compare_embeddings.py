"""Which embedding model finds the right ruling best? Read-only benchmark, nothing written to Supabase.

Same chunks (this branch's chunking) and same test questions for every model; only the embedding model
changes. No LLM is called: this measures the embedding step alone.

For each model:
  hit@1 / hit@3 / hit@5  share of questions whose expected sentence is in the 1 / 3 / 5 closest chunks
                         (the site sends at most 3 passages to the model, so hit@3 matters most)
  MRR                    average of 1/rank of the right chunk (1.0 = always first, 0.5 = always second…)
  in/out separation      how well the top score alone tells an answerable question from one outside the
                         books (1.0 = a threshold separates them perfectly, 0.5 = no better than chance)

In the admin notebook (after steps 1 and 2):
    from scripts.compare_embeddings import run
    report = run()                                  # hosted: Cloudflare + Gemini / OpenAI if their keys are set
    report = run(models=["e5-large", "minilm"])     # models run inside Colab (downloads, slower without GPU)
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import httpx
import numpy as np

from app.chunking import build_corpus, find_quote_spans
from app.config import settings
from scripts.compare_chunking import PROPOSED

BACKEND = Path(__file__).resolve().parents[1]
GOLDEN = BACKEND / "eval" / "golden.jsonl"
EXTRA_OUT_OF_SCOPE = ["ما مقدار زكاة الفطر؟", "ما حكم صيام يوم عاشوراء؟", "ما هي شروط صحة البيع؟"]
QWEN_INSTRUCTION = "Given a question about Maliki fiqh of prayer, retrieve the passage that answers it"

# name → how to call it. "q"/"d": text put before a question / a chunk, as each model was trained.
MODELS = {
    "bge-m3": dict(kind="cloudflare", model="@cf/baai/bge-m3", note="now on the site"),
    "qwen3-0.6b": dict(kind="cloudflare", model="@cf/qwen/qwen3-embedding-0.6b", instruction=QWEN_INSTRUCTION),
    "embeddinggemma": dict(kind="cloudflare", model="@cf/google/embeddinggemma-300m",
                           q="task: search result | query: ", d="title: none | text: "),
    "gemini-001": dict(kind="gemini", model="gemini-embedding-001", note="needs GEMINI_API_KEY"),
    "openai-3-small": dict(kind="openai", model="text-embedding-3-small", note="needs OPENAI_API_KEY (paid)"),
    "e5-large": dict(kind="local", model="intfloat/multilingual-e5-large", q="query: ", d="passage: "),
    "all-minilm-v2": dict(kind="local", model="sentence-transformers/all-MiniLM-L6-v2",
                          note="trained on English only"),
    "minilm": dict(kind="local", model="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
                   note="multilingual MiniLM"),
    "gate-arabert": dict(kind="local", model="Omartificial-Intelligence-Space/GATE-AraBert-v1",
                         note="Arabic-only, trained for similarity"),
}
HOSTED = ["bge-m3", "qwen3-0.6b", "embeddinggemma", "gemini-001", "openai-3-small"]


def _norm(m) -> np.ndarray:
    m = np.asarray(m, dtype=np.float32)
    return m / np.clip(np.linalg.norm(m, axis=1, keepdims=True), 1e-12, None)


def _post(http: httpx.Client, url: str, payload: dict, **kw) -> dict:
    for attempt in range(6):
        r = http.post(url, json=payload, **kw)
        if r.status_code in (429, 500, 502, 503) and attempt < 5:
            time.sleep(min(60, 5 * 2 ** attempt))
            continue
        if r.status_code >= 400:
            raise RuntimeError(f"{r.status_code}: {r.text[:300]}")
        return r.json()


class Cloudflare:
    def __init__(self, cfg):
        if not settings.cf_account_id or not settings.cf_api_token:
            raise RuntimeError("CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN are not set")
        self.cfg = cfg
        self.url = f"https://api.cloudflare.com/client/v4/accounts/{settings.cf_account_id}/ai/run/{cfg['model']}"
        self.http = httpx.Client(timeout=120, headers={"Authorization": f"Bearer {settings.cf_api_token}"})
        self.doc_instruction = ""  # Qwen3: questions get the instruction, chunks get none

    def _embed(self, texts, extra):
        out = []
        for i in range(0, len(texts), 50):
            body = _post(self.http, self.url, {"text": texts[i:i + 50], **extra})
            out.extend(body["result"]["data"])
        return out

    def queries(self, texts):
        extra = {"instruction": self.cfg["instruction"]} if "instruction" in self.cfg else {}
        return self._embed([self.cfg.get("q", "") + t for t in texts], extra)

    def docs(self, texts):
        texts = [self.cfg.get("d", "") + t for t in texts]
        if "instruction" not in self.cfg:
            return self._embed(texts, {})
        try:
            return self._embed(texts, {"instruction": self.doc_instruction})
        except RuntimeError:  # empty instruction refused: keep Cloudflare's default
            self.doc_instruction = "(Cloudflare default)"
            return self._embed(texts, {})


class Gemini:
    URL = "https://generativelanguage.googleapis.com/v1beta/models/{m}:batchEmbedContents"

    def __init__(self, cfg):
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not set (free key: aistudio.google.com → Get API key)")
        self.cfg, self.url = cfg, self.URL.format(m=cfg["model"])
        self.http = httpx.Client(timeout=120, headers={"x-goog-api-key": key})

    def _embed(self, texts, task):
        out = []
        for i in range(0, len(texts), 50):
            reqs = [{"model": f"models/{self.cfg['model']}", "content": {"parts": [{"text": t}]},
                     "taskType": task, "outputDimensionality": 768} for t in texts[i:i + 50]]
            out.extend(e["values"] for e in _post(self.http, self.url, {"requests": reqs})["embeddings"])
            time.sleep(2)  # free tier: 100 requests and 30,000 tokens per minute
        return out

    def queries(self, texts):
        return self._embed(texts, "RETRIEVAL_QUERY")

    def docs(self, texts):
        return self._embed(texts, "RETRIEVAL_DOCUMENT")


class OpenAI:
    URL = "https://api.openai.com/v1/embeddings"

    def __init__(self, cfg):
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("OPENAI_API_KEY is not set (platform.openai.com → API keys; needs a few cents of credit)")
        self.cfg = cfg
        self.http = httpx.Client(timeout=120, headers={"Authorization": f"Bearer {key}"})

    def _embed(self, texts):
        out = []
        for i in range(0, len(texts), 100):
            body = _post(self.http, self.URL, {"model": self.cfg["model"], "input": texts[i:i + 100]})
            out.extend(d["embedding"] for d in sorted(body["data"], key=lambda d: d["index"]))
        return out

    queries = docs = _embed   # no query/document prompts for this model


class Local:
    def __init__(self, cfg):
        from sentence_transformers import SentenceTransformer
        self.cfg, self.model = cfg, SentenceTransformer(cfg["model"])

    def queries(self, texts):
        return self.model.encode([self.cfg.get("q", "") + t for t in texts], batch_size=16)

    def docs(self, texts):
        return self.model.encode([self.cfg.get("d", "") + t for t in texts], batch_size=16)


KINDS = {"cloudflare": Cloudflare, "gemini": Gemini, "openai": OpenAI, "local": Local}


def test_set(chunks):
    """Questions with their expected sentences, mapped to the chunks that contain them."""
    golden = [json.loads(l) for l in GOLDEN.read_text(encoding="utf-8").splitlines() if l.strip()]
    cases = [(c["question"], c.get("expected_groups") or [c["expected_evidence"]])
             for c in golden if not c.get("out_of_scope")]
    seen = {q for q, _ in cases}
    cases += [(q, g) for q, g in PROPOSED if q not in seen]
    out, skipped = [], []
    for q, groups in cases:
        rel = [{i for i, c in enumerate(chunks) if any(find_quote_spans(c.text, e) for e in g)} for g in groups]
        (out if all(rel) else skipped).append({"question": q, "relevant": rel})
    oos = [c["question"] for c in golden if c.get("out_of_scope")] + EXTRA_OUT_OF_SCOPE
    return out, oos, skipped


def score(q_vecs, d_vecs, cases, n_oos):
    sims = q_vecs @ d_vecs.T                      # cosine (all vectors normalized)
    order = np.argsort(-sims, axis=1)
    ranks = []
    for i, case in enumerate(cases):
        pos = {d: r + 1 for r, d in enumerate(order[i])}
        ranks.append(max(min(pos[d] for d in grp) for grp in case["relevant"]))  # every group must be found
    ranks = np.array(ranks)
    top = sims.max(axis=1)
    inside, outside = top[:len(cases)], top[len(cases):len(cases) + n_oos]
    auc = float(np.mean([[1.0 if a > b else 0.5 if a == b else 0.0 for b in outside] for a in inside]))
    return {"hit@1": np.mean(ranks <= 1), "hit@3": np.mean(ranks <= 3), "hit@5": np.mean(ranks <= 5),
            "MRR": float(np.mean(np.where(ranks <= 10, 1.0 / ranks, 0.0))), "separation": auc,
            "ranks": ranks.tolist(), "top_in": inside.tolist(), "top_out": outside.tolist()}


def run(models=None, embedders=None) -> dict:
    """models: names from MODELS (default: the hosted ones). embedders: {name: object with
    queries(texts) and docs(texts)} to test something else (used by the tests)."""
    corpus = build_corpus(settings)
    chunks = corpus.chunks
    cases, oos, skipped = test_set(chunks)
    print(f"{len(chunks)} chunks · {len(cases)} questions with an expected sentence · "
          f"{len(oos)} questions outside the books")
    for s in skipped:
        print(f"   (skipped, expected sentence not inside one chunk: {s['question']})")
    questions = [c["question"] for c in cases] + oos
    todo = embedders or {name: None for name in (models or HOSTED)}

    results = {}
    for name, emb in todo.items():
        t0 = time.time()
        try:
            emb = emb or KINDS[MODELS[name]["kind"]](MODELS[name])
            d = _norm(emb.docs([c.embed_text for c in chunks]))
            q = _norm(emb.queries(questions))
        except Exception as e:  # a missing key or a model that fails must not stop the others
            print(f"   {name}: skipped — {e}")
            continue
        results[name] = {**score(q, d, cases, len(oos)), "dim": d.shape[1], "seconds": time.time() - t0}
        print(f"   {name}: done in {results[name]['seconds']:.0f} s")

    line = "─" * 84
    print(f"\n{line}\n{'model':16s} {'dim':>5s} {'hit@1':>7s} {'hit@3':>7s} {'hit@5':>7s} {'MRR':>6s} "
          f"{'in/out sep.':>12s}   note\n{line}")
    for name, r in sorted(results.items(), key=lambda kv: (-kv[1]["hit@3"], -kv[1]["MRR"])):
        note = MODELS.get(name, {}).get("note", "")
        print(f"{name:16s} {r['dim']:5d} {r['hit@1']:7.0%} {r['hit@3']:7.0%} {r['hit@5']:7.0%} "
              f"{r['MRR']:6.2f} {r['separation']:12.2f}   {note}")
    print(line)

    if len(results) > 1:  # where the models disagree: rank of the right chunk per question
        names = list(results)
        print(f"\nRank of the right chunk, where the models disagree (— = not in the top 10):")
        print("  " + "  ".join(f"{n[:10]:>10s}" for n in names) + "   question")
        for i, c in enumerate(cases):
            rk = [results[n]["ranks"][i] for n in names]
            if len({min(r, 4) for r in rk}) > 1:
                cells = "  ".join(f"{(str(r) if r <= 10 else '—'):>10s}" for r in rk)
                print(f"  {cells}   {c['question']}")
    return {"cases": [c["question"] for c in cases], "out_of_scope": oos, "results": results}
