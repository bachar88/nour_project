"""Which embedding model finds the right ruling best? Read-only benchmark, nothing written to Supabase.

Same chunks (this branch's chunking) and same test questions for every model; only the embedding model
changes. No LLM is called: this measures the embedding step alone.

For each model:
  hit@1 / hit@3 / hit@5  share of questions whose expected sentence is in the 1 / 3 / 5 closest chunks
                         (the site sends at most 3 passages to the model, so hit@3 matters most)
  MRR                    average of 1/rank of the right chunk (1.0 = always first, 0.5 = always second…)
  in/out separation      how well the top score alone tells an answerable question from one outside the
                         books (1.0 = a threshold separates them perfectly, 0.5 = no better than chance)

With bm25=[...], each model is also scored together with BM25 keyword search (app/bm25.py): the two
rankings are merged with reciprocal rank fusion (RRF), as the site would do it.

In the admin notebook (after steps 1 and 2):
    from scripts.compare_embeddings import run
    report = run()                                  # hosted: Cloudflare + Gemini / OpenAI if their keys are set
    report = run(models=["e5-large", "minilm"])     # models run inside Colab (downloads, slower without GPU)
    report = run(models=["bge-m3", "e5-large"], bm25=["light", "root"])   # + hybrid with BM25
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import httpx
import numpy as np

from app.bm25 import BM25, rrf
from app.chunking import build_corpus, find_quote_spans
from app.config import settings
from scripts.compare_chunking import PROPOSED

BACKEND = Path(__file__).resolve().parents[1]
GOLDEN = BACKEND / "eval" / "golden.jsonl"
RETRIEVAL_SET = BACKEND / "eval" / "retrieval_set.jsonl"   # 70 more questions, tagged by style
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
    # Arabic models trained for retrieval (run in Colab)
    "muffakir-v2": dict(kind="local", model="mohamed2811/Muffakir_Embedding_V2",
                        note="Arabic, BGE-M3 fine-tuned for RAG"),
    "aragemma": dict(kind="local", model="Omartificial-Intelligence-Space/AraGemma-Embedding-300m",
                     note="Arabic, EmbeddingGemma fine-tuned"),
    "arabic-retrieval": dict(kind="local", model="omarelshehy/Arabic-Retrieval-v1.0", note="Arabic, retrieval"),
    "silma": dict(kind="local", model="silma-ai/silma-embeddding-matryoshka-v0.1", note="Arabic"),
    "sa-retrieval": dict(kind="local", model="Omartificial-Intelligence-Space/SA-Retrieval-Embeddings-0.2B",
                         note="Arabic (Saudi dialect), retrieval"),
}
ARABIC = ["muffakir-v2", "aragemma", "arabic-retrieval", "silma", "sa-retrieval"]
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
        if "q" not in self.cfg and hasattr(self.model, "encode_query"):   # the model's own query prompt, if any
            return self.model.encode_query(texts, batch_size=16)
        return self.model.encode([self.cfg.get("q", "") + t for t in texts], batch_size=16)

    def docs(self, texts):
        if "d" not in self.cfg and hasattr(self.model, "encode_document"):
            return self.model.encode_document(texts, batch_size=16)
        return self.model.encode([self.cfg.get("d", "") + t for t in texts], batch_size=16)


KINDS = {"cloudflare": Cloudflare, "gemini": Gemini, "openai": OpenAI, "local": Local}


def _read(path):
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()] if path.exists() else []


def test_set(chunks, extended: bool = True):
    """Questions with their expected sentences, mapped to the chunks that contain them.
    extended=False: only the first 30 (golden.jsonl + PROPOSED); True: + eval/retrieval_set.jsonl."""
    golden = _read(GOLDEN)
    cases = [(c["question"], c.get("expected_groups") or [c["expected_evidence"]], "first 30")
             for c in golden if not c.get("out_of_scope")]
    seen = {q for q, *_ in cases}
    cases += [(q, g, "first 30") for q, g in PROPOSED if q not in seen]
    oos = [c["question"] for c in golden if c.get("out_of_scope")] + EXTRA_OUT_OF_SCOPE
    if extended:
        extra = _read(RETRIEVAL_SET)
        cases += [(c["question"], c.get("expected_groups") or [c["expected_evidence"]], c.get("style", "?"))
                  for c in extra if not c.get("out_of_scope")]
        oos += [c["question"] for c in extra if c.get("out_of_scope")]
    out, skipped = [], []
    for q, groups, style in cases:
        rel = [{i for i, c in enumerate(chunks) if any(find_quote_spans(c.text, e) for e in g)} for g in groups]
        (out if all(rel) else skipped).append({"question": q, "relevant": rel, "style": style})
    return out, oos, skipped


def ranks_of_right(orders, cases) -> np.ndarray:
    """orders[i]: doc indexes for question i, best first. Rank of the right chunk (every group needed)."""
    out = []
    for order, case in zip(orders, cases):
        pos = {d: r + 1 for r, d in enumerate(order)}
        out.append(max(min(pos.get(d, 10**6) for d in grp) for grp in case["relevant"]))
    return np.array(out)


def metrics(ranks, separation=None) -> dict:
    return {"hit@1": float(np.mean(ranks <= 1)), "hit@3": float(np.mean(ranks <= 3)),
            "hit@5": float(np.mean(ranks <= 5)), "MRR": float(np.mean(np.where(ranks <= 10, 1.0 / ranks, 0.0))),
            "separation": separation, "ranks": ranks.tolist()}


def separation(top_in, top_out) -> float:
    return float(np.mean([[1.0 if a > b else 0.5 if a == b else 0.0 for b in top_out] for a in top_in]))


def score(q_vecs, d_vecs, cases, n_oos):
    sims = q_vecs @ d_vecs.T                      # cosine (all vectors normalized)
    top = sims.max(axis=1)
    r = metrics(ranks_of_right(np.argsort(-sims, axis=1)[:len(cases)], cases),
                separation(top[:len(cases)], top[len(cases):len(cases) + n_oos]))
    return {**r, "top_in": top[:len(cases)].tolist(), "top_out": top[len(cases):].tolist(), "_sims": sims}


def _table(results, title):
    line = "─" * 92
    print(f"\n{title}\n{line}\n{'retrieval':26s} {'dim':>5s} {'hit@1':>7s} {'hit@3':>7s} {'hit@5':>7s} {'MRR':>6s} "
          f"{'in/out sep.':>12s}   note\n{line}")
    for name, r in sorted(results.items(), key=lambda kv: (-kv[1]["hit@3"], -kv[1]["MRR"])):
        sep = f"{r['separation']:.2f}" if r.get("separation") is not None else "—"
        dim = str(r["dim"]) if r.get("dim") else "—"
        note = MODELS.get(name, {}).get("note", r.get("note", ""))
        print(f"{name:26s} {dim:>5s} {r['hit@1']:7.0%} {r['hit@3']:7.0%} {r['hit@5']:7.0%} "
              f"{r['MRR']:6.2f} {sep:>12s}   {note}")
    print(line)


def _disagreements(results, cases):
    names = list(results)
    print("\nRank of the right chunk, where they disagree (— = not in the top 10):")
    print("  " + "  ".join(f"{n[:12]:>12s}" for n in names) + "   question")
    for i, c in enumerate(cases):
        rk = [results[n]["ranks"][i] for n in names]
        if len({min(r, 4) for r in rk}) > 1:
            cells = "  ".join(f"{(str(r) if r <= 10 else '—'):>12s}" for r in rk)
            print(f"  {cells}   {c['question']}")


def _by_style(results, cases):
    styles = list(dict.fromkeys(c["style"] for c in cases))
    names = sorted(results, key=lambda n: -results[n]["hit@3"])
    print("\nhit@3 by question style (how many questions of each style):")
    print(f"  {'retrieval':26s}" + "".join(f"{s[:10]:>12s}" for s in styles))
    print(f"  {'':26s}" + "".join(f"{'(' + str(sum(c['style'] == s for c in cases)) + ')':>12s}" for s in styles))
    for n in names:
        rk = np.array(results[n]["ranks"])
        cells = [np.mean([r <= 3 for r, c in zip(rk, cases) if c["style"] == s]) for s in styles]
        print(f"  {n:26s}" + "".join(f"{v:12.0%}" for v in cells))


def run(models=None, embedders=None, bm25=None, extended: bool = True, show_disagreements: bool = False,
        bm25_weights=(1.0, 0.5)) -> dict:
    """models: names from MODELS (default: the hosted ones). embedders: {name: object with
    queries(texts) and docs(texts)} to test something else (used by the tests).
    bm25: list of stemming modes ("none", "light", "root") — adds BM25 alone and each model + BM25 (RRF).
    extended: use the 100-question set (False: the first 30 only). show_disagreements: per-question ranks.
    bm25_weights: how much BM25 counts in the merge, the embedding counting 1 (1.0 = equal, 0.5 = half)."""
    corpus = build_corpus(settings)
    chunks = corpus.chunks
    cases, oos, skipped = test_set(chunks, extended)
    print(f"{len(chunks)} chunks · {len(cases)} questions with an expected sentence · "
          f"{len(oos)} questions outside the books")
    for s_ in skipped:
        print(f"   (skipped, expected sentence not inside one chunk: {s_['question']})")
    questions = [c["question"] for c in cases] + oos
    texts = [c.embed_text for c in chunks]
    todo = embedders or {name: None for name in (models or HOSTED)}

    dense = {}
    for name, emb in todo.items():
        t0 = time.time()
        try:
            emb = emb or KINDS[MODELS[name]["kind"]](MODELS[name])
            d = _norm(emb.docs(texts))
            q = _norm(emb.queries(questions))
        except Exception as e:  # a missing key or a model that fails must not stop the others
            print(f"   {name}: skipped — {str(e)[:200]}")
            continue
        dense[name] = {**score(q, d, cases, len(oos)), "dim": d.shape[1], "seconds": time.time() - t0}
        print(f"   {name}: done in {dense[name]['seconds']:.0f} s")

    results = {k: {kk: vv for kk, vv in v.items() if kk != "_sims"} for k, v in dense.items()}
    _table(results, "Embedding alone")

    hybrid = {}
    for mode in bm25 or []:
        try:
            index = BM25(texts, stem=mode)
        except ImportError:
            print(f"   BM25 {mode}: skipped — pip install nltk")
            continue
        lex = []
        for c in cases:
            sc = np.array(index.scores(c["question"]))
            lex.append([int(i) for i in np.argsort(-sc) if sc[i] > 0])   # only passages sharing a word
        hybrid[f"BM25 {mode} alone"] = {**metrics(ranks_of_right(lex, cases)), "note": "keywords only"}
        for name, r in dense.items():
            dense_orders = np.argsort(-r["_sims"], axis=1)[:len(cases)]
            for w in bm25_weights:
                fused = [rrf(list(map(int, o)), l, weights=[1.0, w]) for o, l in zip(dense_orders, lex)]
                label = f"{name} + BM25 {mode}" + ("" if w == 1.0 else f" ×{w:g}")
                hybrid[label] = {**metrics(ranks_of_right(fused, cases)), "dim": r["dim"],
                                 "note": "RRF" if w == 1.0 else f"RRF, BM25 counts {w:g}"}
    if hybrid:
        _table(hybrid, "With BM25 (keyword search), merged by RRF")
    every = {**results, **hybrid}
    if every:
        _by_style(every, cases)
    if show_disagreements and len(every) > 1:
        _disagreements(every, cases)
    return {"cases": [c["question"] for c in cases], "styles": [c["style"] for c in cases],
            "out_of_scope": oos, "results": every}
