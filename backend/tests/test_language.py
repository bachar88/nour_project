"""Language selector: answer explanation in en / fr, Arabic quotes kept, passages translated."""
import pytest
from fastapi.testclient import TestClient

from app.rag import RagEngine


def test_arabic_prompt_unchanged():
    msgs = RagEngine.build_messages("سؤال", [], lang="ar")
    assert "Answer language" not in msgs[-1]["content"]


@pytest.mark.parametrize("lang,name", [("en", "English"), ("fr", "French")])
def test_language_instruction(lang, name):
    msgs = RagEngine.build_messages("سؤال", [], lang=lang)
    assert f"in {name}" in msgs[-1]["content"] and "«الجواب:»" in msgs[-1]["content"]


def test_english_answer_keeps_the_arabic_quote_and_its_translation(make_engine):
    e = make_engine()
    r = e.ask("ما هي مسافة قصر الصلاة للمسافر؟", "maliki", lang="en")
    assert r["lang"] == "en" and r["grounding"] == "grounded"       # the Arabic quote is still checked
    assert r["answer"].startswith("(demo) answer")
    assert r["evidence"][0]["translation"] == "demo translation of the quotation"


def test_parse_translation_only_when_present(make_engine):
    e = make_engine()
    p = e.retrieve("ما هي مسافة قصر الصلاة للمسافر؟", "maliki")["passages"]
    q = " ".join(p[0]["text"].split()[:8])
    _, ev, _ = e.parse_answer(f"الجواب: x\nالدليل: «{q}» [1] (the translation)", p)
    assert ev[0]["translation"] == "the translation"
    _, ev, _ = e.parse_answer(f"الجواب: x\nالدليل: «{q}» [1]", p)
    assert ev[0]["translation"] is None


def test_translate_is_cached(make_engine):
    e = make_engine()
    out = e.translate(["نص أول", "نص ثان"], "en")
    assert out == ["(demo) translation of text 1", "(demo) translation of text 2"]
    calls = e.llm.calls
    assert e.translate(["نص ثان", "نص أول"], "en") == [out[1], out[0]] and e.llm.calls == calls
    with pytest.raises(ValueError):
        e.translate(["نص"], "ar")


def test_api_language_and_translate(make_engine):
    from app.main import app
    app.state.engine = make_engine()
    try:
        c = TestClient(app)
        r = c.post("/api/ask", json={"question": "ما هي مسافة قصر الصلاة للمسافر؟", "lang": "fr"})
        assert r.status_code == 200 and r.json()["lang"] == "fr"
        assert c.post("/api/ask", json={"question": "سؤال ما", "lang": "de"}).status_code == 422
        r = c.post("/api/translate", json={"texts": ["نص"], "lang": "fr"})
        assert r.status_code == 200 and r.json()["translations"] == ["(demo) translation of text 1"]
        assert c.post("/api/translate", json={"texts": ["x" * 2001], "lang": "en"}).status_code == 422
    finally:
        app.state.engine = None
