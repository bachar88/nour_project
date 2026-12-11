import pytest

from app.bm25 import BM25, rrf, tokenize

DOCS = [
    "فضائل الصلاة: رفع اليدين عند الإحرام والقنوت سرا قبل الركوع وبعد السورة في ثانية الصبح",
    "ومن تكلم ساهيا سجد بعد السلام",
    "ومن تكلم بين الشفع والوتر ساهيا فلا شيء عليه",
    "ولا يتنفل من عليه القضاء",
]


def test_light_stemming_removes_prefixes_and_suffixes():
    assert tokenize("والسجود", "light") == ["سجود"]
    assert tokenize("ما هي فرائض الوضوء؟", "light") == ["فرائض", "وضوء"]   # stopwords dropped


def test_rare_word_wins():
    s = BM25(DOCS, "light").scores("متى يكون القنوت في صلاة الصبح؟")
    assert max(range(len(DOCS)), key=s.__getitem__) == 0


def test_extra_question_word_breaks_a_tie():
    bm = BM25(DOCS, "light")
    s = bm.scores("ما حكم من تكلم في الصلاة ساهيا؟")
    assert s[1] == s[2] > 0                                    # same words in both rulings: a tie
    s = bm.scores("من تكلم ساهيا هل يسجد؟")
    assert s[1] > s[2]                                         # «يسجد» ~ «سجد» only in the first


def test_root_links_word_forms():
    pytest.importorskip("nltk")
    assert BM25(DOCS, "none").scores("من عليه فوائت هل يصلي النوافل؟")[3] == 0   # no word in common
    assert BM25(DOCS, "root").scores("من عليه فوائت هل يصلي النوافل؟")[3] > 0    # يتنفل ~ النوافل


def test_rrf_rewards_agreement():
    assert rrf([1, 2, 3], [3, 1, 2])[0] == 1          # 1st and 2nd beats 3rd and 1st
    assert set(rrf([1, 2], [3])) == {1, 2, 3}


def test_rrf_weights():
    assert rrf([1, 2], [2, 1])[0] in (1, 2)                       # equal weights: a tie
    assert rrf([1, 2], [2, 1], weights=[1.0, 0.5])[0] == 1        # first list counts more
