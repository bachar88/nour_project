"""Fiqh glossary: only the terms of the text are sent, for en / fr only."""
import re

from app.chunking import build_corpus, normalize_ar
from app.config import settings
from app.glossary import _COMPILED, glossary_prompt, terms_in
from app.rag import TRANSLATION_RE, RagEngine

FARAID = ("فرائض الصلاة: نية الصلاة المعينة، وتكبيرة الإحرام والقيام لها، والركوع والرفع منه، والاعتدال، "
          "والطمانينة، والسلام وجلوسه الذي يقارنه (وشرط) النية مقارنتها لتكبيرة الإحرام")


def test_terms_of_the_screenshot_are_found():
    found = {ar for ar, _ in terms_in(FARAID, "fr")}
    assert {"تكبيرة الإحرام", "القيام لها", "الرفع منه", "الاعتدال", "الطمأنينة", "السلام",
            "يقارن / مقارنة", "فرض / فريضة"} <= found
    assert "المسبوق" not in found and "الدلك" not in found


def test_whole_words_only():
    assert {ar for ar, _ in terms_in("ومن لم يقدر على الحاضرة", "en")} == {"الحاضرة"}   # not الحاضر
    assert glossary_prompt("كلام لا مصطلح فيه", "fr") == ""


def test_every_term_exists_in_the_books():
    text = normalize_ar(" ".join(u.text for u in build_corpus(settings).units.values()))
    assert [ar for ar, _, rx in _COMPILED if not rx.search(text)] == []


def test_prompts():
    p = [{"text": FARAID, "metadata": {"book": "b", "bab_title": "t"}}]
    assert "Glossary" not in RagEngine.build_messages("س", p, lang="ar")[-1]["content"]
    assert "se redresser complètement" in RagEngine.build_messages("س", p, lang="fr")[-1]["content"]


def test_translate_sends_the_glossary(make_engine):
    e, seen = make_engine(), []
    real = e.llm.complete
    e.llm.complete = lambda m, **kw: (seen.append(m[0]["content"]), real(m, **kw))[1]
    e.translate([FARAID], "en")
    assert "accompany / coincide with" in seen[0]


def test_translation_may_contain_parentheses():
    assert re.match(TRANSLATION_RE, " (c'est déconseillé (makruh) ici)").group(1) == "c'est déconseillé (makruh) ici"
