"""Fiqh glossary for the French / English translations (reviewed by hand).

Classical terms are easy to mistranslate («يقارنه» = accompanies it, not "compares it"). Only the
terms that appear in the texts being translated are sent to the model, to save tokens.
To add a term: (Arabic shown to the model, French, English, regex that finds it in the text).
The regex is matched on whole words after normalize_ar (no diacritics, أ/إ/آ → ا); prefixes
و ف ب ل ك ال are allowed automatically."""
from __future__ import annotations

import re

from .chunking import normalize_ar

TERMS = [
    # 1. acts of prayer
    ("تكبيرة الإحرام", "le takbir d'ouverture", "the opening takbir", r"تكبيرة الاحرام"),
    ("القيام لها", "se tenir debout pour l'accomplir", "standing for it", r"قيام لها"),
    ("الرفع منه", "s'en relever", "rising from it", r"رفع منه"),
    ("الاعتدال", "se redresser complètement", "straightening up fully", r"اعتدال"),
    ("الطمأنينة", "marquer un temps d'immobilité", "being still in each position", r"طمانينة"),
    ("السلام", "le salut final (salam)", "the closing salam", r"سلام"),
    ("يقارن / مقارنة", "accompagner / coïncider avec (jamais « comparer »)",
     "accompany / coincide with (never “compare”)", r"يقارن\w*|مقارنت?\w*"),
    ("السر / الجهر", "récitation à voix basse / haute", "quiet / audible recitation", r"سر|جهر|اسر|يسر فيه|يجهر"),
    # 2. rulings
    ("فرض / فريضة", "obligation", "obligation", r"فرض|فرضا|فريضة|فرائض\w*"),
    ("سنة", "sunna", "sunnah", r"سنة|سنن\w*"),
    ("فضيلة / فضائل", "acte(s) méritoire(s)", "meritorious act(s)", r"فضيلة|فضائل\w*"),
    ("مكروه", "déconseillé (makruh)", "disliked (makruh)", r"مكروه|يكره|تكره|كره"),
    ("بطلت صلاته", "sa prière est invalide", "his prayer is invalid", r"بطلت|تبطل|بطلان"),
    ("لا شيء عليه", "rien ne lui est demandé", "nothing is required of him", r"شيء عليه"),
    ("أعاد في الوقت", "il la refait tant que son temps n'est pas sorti",
     "he repeats it if its time has not ended", r"(?:اعاد|يعيد|اعادة) في الوقت"),
    # 3. forgetfulness and make-up prayers
    ("سجود السهو", "prosternation de l'oubli", "prostration of forgetfulness", r"سهو|لسهو\w*"),
    ("القبلي / البعدي", "celle d'avant / d'après le salam", "the one before / after the salam",
     r"قبلي|قبليا|بعدي|بعديا"),
    ("ساهيا / عامدا", "par oubli / volontairement", "forgetfully / deliberately", r"ساهيا|عامدا"),
    ("تمادى", "il continue sa prière", "he carries on with his prayer", r"تمادي|تمادى|يتمادى"),
    ("ألغى الركعة", "il ne compte pas cette rak'a", "he does not count that rak'ah", r"الغى|يلغي|الغيتها"),
    ("القضاء / الفوائت", "rattrapage / prières manquées", "making up / missed prayers",
     r"قضاء|يقضيها|قضاها|فوائت|فائتة"),
    ("الحاضرة", "la prière du moment", "the current prayer", r"حاضرة|حاضرتين"),
    # 4. people and times
    ("المأموم", "celui qui prie derrière l'imam", "the one praying behind the imam", r"ماموم"),
    ("الفذ", "celui qui prie seul", "the one praying alone", r"فذ"),
    ("المسبوق", "le retardataire (a manqué une partie)", "the latecomer (missed part of the prayer)", r"مسبوق"),
    ("الحاضر", "le résident (non-voyageur)", "the resident (not travelling)", r"حاضر"),
    ("الوقت المختار / الضروري", "temps de choix / de nécessité", "preferred time / time of necessity",
     r"مختار|ضروري\w*"),
    # 5. purification
    ("الدلك", "frotter les membres", "rubbing the limbs", r"دلك"),
    ("الفور", "sans interruption", "without interruption", r"فور"),
    ("لمعة", "un endroit resté sec", "a spot left dry", r"لمعة"),
    ("الصعيد", "la surface naturelle du sol", "the natural surface of the earth", r"صعيد"),
]
_PREFIX = r"(?<!\w)(?:[وف]?[بكل]?(?:ال|ل)?)"
_COMPILED = [(ar, {"fr": fr, "en": en}, re.compile(rf"{_PREFIX}(?:{rx})(?!\w)")) for ar, fr, en, rx in TERMS]


def terms_in(text: str, lang: str) -> list[tuple[str, str]]:
    """(Arabic term, translation) for every glossary term found in `text`."""
    t = normalize_ar(text)
    return [(ar, tr[lang]) for ar, tr, rx in _COMPILED if rx.search(t)]


def glossary_prompt(text: str, lang: str) -> str:
    """Block to add to a prompt, or "" when no term is found."""
    found = terms_in(text, lang)
    if not found:
        return ""
    return ("Glossary — use these meanings, adapted to the grammar of the sentence:\n"
            + "\n".join(f"- {ar} = {tr}" for ar, tr in found))
