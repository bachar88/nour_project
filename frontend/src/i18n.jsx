// Interface languages. The books (quotes, passages, the reader) always stay in Arabic;
// in English / French each quote and passage also gets a translation.
import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { load, save } from "./storage.js";

export const LANGS = [
  { code: "ar", label: "العربية", dir: "rtl", locale: "ar-TN" },
  { code: "en", label: "English", dir: "ltr", locale: "en-GB" },
  { code: "fr", label: "Français", dir: "ltr", locale: "fr-FR" },
];

const T = {
  ar: {
    brand: "نـور",
    "nav.chat": "اسأل نور", "nav.library": "مكتبتي", "nav.saved": "حفظي", newChat: "محادثة جديدة",
    "footer.madhhab": "المذهب المالكي", "footer.book": "كتاب الصلاة",
    "lang.label": "اللغة",
    "search.placeholder": "ابحث في مسائل الصلاة في الرسالة ومختصر الأخضري...", "search.label": "بحث",
    "status.connecting": "جارٍ الاتصال…", "status.offline": "الخادم غير متصل",
    "status.demo": "وضع تجريبي", "status.demoTitle": "نماذج تجريبية: الأجوبة ليست حقيقية",
    "status.preview": "معاينة · بحث بالكلمات + Claude",
    "status.previewTitle": "البحث بالكلمات المفتاحية بدل BGE-M3، والإجابة من Claude بدل gpt-oss-120b",
    "status.misconfigured": "إعداد الخادم ناقص", "status.missing": "متغيرات ناقصة: {vars}",
    "status.connected": "متصل",
    "chat.madhhab": "المذهب", "chat.soon": "قريبًا",
    "madhhab.maliki": "مالكي", "madhhab.hanafi": "حنفي", "madhhab.shafii": "شافعي", "madhhab.hanbali": "حنبلي",
    "chat.emptyTitle": "اسأل عن أحكام الصلاة",
    "chat.emptyText": ["الأجوبة مستخرجة من ", "الرسالة", " لابن أبي زيد القيرواني و", "مختصر الأخضري",
                       " فقط، مع نقل الدليل من النص."],
    "chat.typing": "جارٍ البحث في المصادر…", "chat.placeholder": "اسأل عن مسألة في الصلاة...",
    "chat.input": "سؤالك", "chat.send": "إرسال",
    "ev.found": "الاقتباس موجود في النص", "ev.foundTitle": "الاقتباس موجود حرفيًا في النص المسترجع",
    "ev.missing": "لم يُعثر عليه في النص",
    "ev.missingTitle": "لم يُعثر على هذا الاقتباس في النص: قد يكون من اختلاق النموذج",
    source: "مصدر", number: "رقم", openInBook: "افتح في الكتاب",
    "abstain.title": "لم يرد في النص ما يجيب عن هذا السؤال.",
    "abstain.retrieval": "لم نجد في الرسالة ولا في مختصر الأخضري مقطعًا قريبًا بما يكفي من سؤالك، فلم نُرسل السؤال إلى النموذج.",
    "abstain.model": "اطّلع النموذج على أقرب المقاطع ورأى أنها لا تجيب عن السؤال صراحة.",
    noQuote: "لم يذكر النموذج دليلًا منقولًا من النص، فتحقّق من المقاطع المسترجعة.",
    passages: "المقاطع المسترجعة ({n})", saved: "محفوظ", save: "حفظ", scoreTitle: "درجة الصلة بالسؤال",
    translation: "الترجمة", translating: "جارٍ الترجمة…", translationFailed: "تعذّرت الترجمة.",
    translationNote: "ترجمة آلية: المرجع هو النص العربي.",
    "fb.thanksUp": "شكرًا على تقييمك.", "fb.thanksDown": "شكرًا، وصلت ملاحظتك وستُراجَع لتحسين الأجوبة.",
    "fb.question": "هل كان الجواب صحيحًا؟", "fb.right": "جواب صحيح", "fb.wrong": "جواب خاطئ",
    "fb.comment": "ما الخطأ في الجواب؟ (اختياري)", "fb.commentLabel": "ملاحظتك",
    "fb.picked": "الجملة الصحيحة:", "fb.remove": "إزالة", "fb.pick": "اختر الجملة الصحيحة من الكتاب",
    "fb.sending": "جارٍ الإرسال…", "fb.send": "إرسال الملاحظة", cancel: "إلغاء",
    "library.title": "مكتبتي", loading: "جارٍ التحميل…",
    "saved.title": "حفظي", "saved.empty": "لا توجد أجوبة محفوظة بعد. اضغط «حفظ» تحت أي جواب لتجده هنا.",
    "saved.remove": "حذف من المحفوظات",
    "reader.label": "قارئ المصدر", "reader.back": "رجوع",
    "reader.pick": "حدّد بالفأرة (أو بإصبعك) الجملة التي تجيب عن السؤال، ثم اضغط «اعتمد هذه الجملة».",
    "reader.confirm": "اعتمد هذه الجملة", "reader.prev": "الباب السابق", "reader.next": "الباب التالي",
    "reader.quoteSpot": "موضع الدليل المقتبس",
    "reader.errShort": "حدّد جملة كاملة (ثلاث كلمات على الأقل).", "reader.errUnit": "حدّد الجملة داخل مقطع واحد.",
    "reader.errLong": "التحديد طويل جدًا: اكتفِ بالجملة التي تجيب عن السؤال.",
    "err.connect": "تعذّر الاتصال بالخادم. تأكد من تشغيل الـ backend.", "err.server": "خطأ من الخادم ({status})",
  },
  en: {
    brand: "Nour",
    "nav.chat": "Ask Nour", "nav.library": "My library", "nav.saved": "Saved", newChat: "New chat",
    "footer.madhhab": "Maliki school", "footer.book": "Book of prayer",
    "lang.label": "Language",
    "search.placeholder": "Search prayer rulings in Al-Risala and Mukhtasar al-Akhdari...", "search.label": "Search",
    "status.connecting": "Connecting…", "status.offline": "Server offline",
    "status.demo": "Demo mode", "status.demoTitle": "Demo models: the answers are not real",
    "status.preview": "Preview · keyword search + Claude",
    "status.previewTitle": "Keyword search instead of BGE-M3, answers from Claude instead of gpt-oss-120b",
    "status.misconfigured": "Server not configured", "status.missing": "Missing variables: {vars}",
    "status.connected": "Connected",
    "chat.madhhab": "School", "chat.soon": "soon",
    "madhhab.maliki": "Maliki", "madhhab.hanafi": "Hanafi", "madhhab.shafii": "Shafi'i", "madhhab.hanbali": "Hanbali",
    "chat.emptyTitle": "Ask about the rulings of prayer",
    "chat.emptyText": ["Answers come only from ", "Al-Risala", " by Ibn Abi Zayd al-Qayrawani and ",
                       "Mukhtasar al-Akhdari", ", with the evidence quoted from the text."],
    "chat.typing": "Searching the sources…", "chat.placeholder": "Ask a question about prayer...",
    "chat.input": "Your question", "chat.send": "Send",
    "ev.found": "Quote found in the text", "ev.foundTitle": "This quote appears word for word in the retrieved text",
    "ev.missing": "Not found in the text",
    "ev.missingTitle": "This quote was not found in the text: the model may have made it up",
    source: "Source", number: "no.", openInBook: "Open in the book",
    "abstain.title": "The texts do not answer this question.",
    "abstain.retrieval": "No passage of Al-Risala or Mukhtasar al-Akhdari is close enough to your question, so it was not sent to the model.",
    "abstain.model": "The model read the closest passages and found that they do not answer the question explicitly.",
    noQuote: "The model did not quote any evidence from the text: check the retrieved passages.",
    passages: "Retrieved passages ({n})", saved: "Saved", save: "Save", scoreTitle: "Relevance to the question",
    translation: "Translation", translating: "Translating…", translationFailed: "Translation failed.",
    translationNote: "Automatic translation: the Arabic text is the reference.",
    "fb.thanksUp": "Thank you for your rating.", "fb.thanksDown": "Thank you, your note was received and will be reviewed.",
    "fb.question": "Was the answer correct?", "fb.right": "Correct answer", "fb.wrong": "Wrong answer",
    "fb.comment": "What was wrong with the answer? (optional)", "fb.commentLabel": "Your note",
    "fb.picked": "Correct sentence:", "fb.remove": "Remove", "fb.pick": "Pick the correct sentence in the book",
    "fb.sending": "Sending…", "fb.send": "Send note", cancel: "Cancel",
    "library.title": "My library", loading: "Loading…",
    "saved.title": "Saved", "saved.empty": "No saved answers yet. Press “Save” under an answer to find it here.",
    "saved.remove": "Remove from saved",
    "reader.label": "Source reader", "reader.back": "Back",
    "reader.pick": "Select the sentence that answers the question with the mouse (or your finger), then press “Use this sentence”.",
    "reader.confirm": "Use this sentence", "reader.prev": "Previous chapter", "reader.next": "Next chapter",
    "reader.quoteSpot": "Where the quote is",
    "reader.errShort": "Select a whole sentence (at least three words).", "reader.errUnit": "Select the sentence inside one passage.",
    "reader.errLong": "The selection is too long: keep only the sentence that answers the question.",
    "err.connect": "Cannot reach the server. Make sure the backend is running.", "err.server": "Server error ({status})",
  },
  fr: {
    brand: "Nour",
    "nav.chat": "Demander à Nour", "nav.library": "Ma bibliothèque", "nav.saved": "Enregistrés", newChat: "Nouvelle discussion",
    "footer.madhhab": "École malikite", "footer.book": "Livre de la prière",
    "lang.label": "Langue",
    "search.placeholder": "Chercher une règle de la prière dans la Risala et le Mukhtasar d'al-Akhdari...", "search.label": "Recherche",
    "status.connecting": "Connexion…", "status.offline": "Serveur hors ligne",
    "status.demo": "Mode démo", "status.demoTitle": "Modèles de démonstration : les réponses ne sont pas réelles",
    "status.preview": "Aperçu · recherche par mots-clés + Claude",
    "status.previewTitle": "Recherche par mots-clés au lieu de BGE-M3, réponses de Claude au lieu de gpt-oss-120b",
    "status.misconfigured": "Serveur mal configuré", "status.missing": "Variables manquantes : {vars}",
    "status.connected": "Connecté",
    "chat.madhhab": "École", "chat.soon": "bientôt",
    "madhhab.maliki": "Malikite", "madhhab.hanafi": "Hanafite", "madhhab.shafii": "Chaféite", "madhhab.hanbali": "Hanbalite",
    "chat.emptyTitle": "Posez une question sur les règles de la prière",
    "chat.emptyText": ["Les réponses viennent uniquement de la ", "Risala", " d'Ibn Abi Zayd al-Qayrawani et du ",
                       "Mukhtasar d'al-Akhdari", ", avec la preuve citée du texte."],
    "chat.typing": "Recherche dans les sources…", "chat.placeholder": "Posez une question sur la prière...",
    "chat.input": "Votre question", "chat.send": "Envoyer",
    "ev.found": "Citation trouvée dans le texte", "ev.foundTitle": "Cette citation figure mot pour mot dans le texte trouvé",
    "ev.missing": "Introuvable dans le texte",
    "ev.missingTitle": "Cette citation est introuvable dans le texte : le modèle l'a peut-être inventée",
    source: "Source", number: "n°", openInBook: "Ouvrir dans le livre",
    "abstain.title": "Les textes ne répondent pas à cette question.",
    "abstain.retrieval": "Aucun passage de la Risala ni du Mukhtasar d'al-Akhdari n'est assez proche de votre question : elle n'a pas été envoyée au modèle.",
    "abstain.model": "Le modèle a lu les passages les plus proches et a jugé qu'ils ne répondent pas explicitement à la question.",
    noQuote: "Le modèle n'a cité aucune preuve du texte : vérifiez les passages trouvés.",
    passages: "Passages trouvés ({n})", saved: "Enregistré", save: "Enregistrer", scoreTitle: "Pertinence pour la question",
    translation: "Traduction", translating: "Traduction…", translationFailed: "La traduction a échoué.",
    translationNote: "Traduction automatique : seul le texte arabe fait foi.",
    "fb.thanksUp": "Merci pour votre évaluation.", "fb.thanksDown": "Merci, votre remarque a été reçue et sera examinée.",
    "fb.question": "La réponse était-elle correcte ?", "fb.right": "Réponse correcte", "fb.wrong": "Réponse fausse",
    "fb.comment": "Qu'est-ce qui n'allait pas ? (facultatif)", "fb.commentLabel": "Votre remarque",
    "fb.picked": "Phrase correcte :", "fb.remove": "Retirer", "fb.pick": "Choisir la phrase correcte dans le livre",
    "fb.sending": "Envoi…", "fb.send": "Envoyer la remarque", cancel: "Annuler",
    "library.title": "Ma bibliothèque", loading: "Chargement…",
    "saved.title": "Enregistrés", "saved.empty": "Aucune réponse enregistrée. Appuyez sur « Enregistrer » sous une réponse pour la retrouver ici.",
    "saved.remove": "Retirer des enregistrés",
    "reader.label": "Lecteur de la source", "reader.back": "Retour",
    "reader.pick": "Sélectionnez à la souris (ou au doigt) la phrase qui répond à la question, puis appuyez sur « Utiliser cette phrase ».",
    "reader.confirm": "Utiliser cette phrase", "reader.prev": "Chapitre précédent", "reader.next": "Chapitre suivant",
    "reader.quoteSpot": "Emplacement de la citation",
    "reader.errShort": "Sélectionnez une phrase entière (trois mots au moins).", "reader.errUnit": "Sélectionnez la phrase dans un seul passage.",
    "reader.errLong": "La sélection est trop longue : gardez seulement la phrase qui répond à la question.",
    "err.connect": "Impossible de joindre le serveur. Vérifiez que le backend tourne.", "err.server": "Erreur du serveur ({status})",
  },
};

// Suggested questions: the label is shown in the chosen language, the Arabic question is what is sent
// (the books are Arabic, so an Arabic question gives the best search).
export const SUGGESTIONS = [
  { ar: "ما هي فرائض الصلاة؟", en: "What are the obligatory acts of prayer?", fr: "Quelles sont les obligations de la prière ?" },
  { ar: "متى يكون سجود السهو قبل السلام؟", en: "When is the prostration of forgetfulness done before the salam?",
    fr: "Quand la prosternation de l'oubli se fait-elle avant le salam ?" },
  { ar: "ما هي مسافة قصر الصلاة للمسافر؟", en: "What distance allows a traveller to shorten prayer?",
    fr: "À partir de quelle distance le voyageur raccourcit-il la prière ?" },
  { ar: "ما حكم من ضحك في الصلاة؟", en: "What is the ruling on laughing during prayer?",
    fr: "Quel est le statut de celui qui rit pendant la prière ?" },
];

let current = load("nour.lang", "ar");
if (!T[current]) current = "ar";

/** Translate a key outside React (api.js). */
export function tr(key, vars = {}) {
  const v = T[current][key] ?? T.ar[key] ?? key;
  return typeof v === "string" ? v.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "") : v;
}

const Ctx = createContext(null);

export function LangProvider({ children }) {
  const [lang, setLang] = useState(current);
  const info = LANGS.find((l) => l.code === lang) || LANGS[0];

  useEffect(() => {
    current = lang;
    save("nour.lang", lang);
    document.documentElement.lang = lang;
    document.documentElement.dir = info.dir;
  }, [lang, info.dir]);

  const value = useMemo(() => ({
    lang, setLang, dir: info.dir, locale: info.locale,
    t: (key, vars = {}) => {
      const v = T[lang][key] ?? T.ar[key] ?? key;
      return typeof v === "string" ? v.replace(/\{(\w+)\}/g, (_, k) => vars[k] ?? "") : v;
    },
  }), [lang, info]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useI18n() {
  return useContext(Ctx);
}
