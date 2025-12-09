# Імпорти та конфігурація
import os
from typing import List, Dict
import spacy
from langdetect import detect_langs, DetectorFactory
from transformers import pipeline
import re
import math
from collections import Counter, defaultdict
# Вимикаємо попередження HF
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
DetectorFactory.seed = 0

# Розміри чанків(символів)
CHUNK_SIZE_EMO = 400  # для емоційного аналізу
CHUNK_SIZE_SUM = 800  # для резюме

# Lazy-змінні NLP та HF
_nlp_en = None  # англійська модель spaCy
_nlp_uk = None  # українська модель spaCy
_pipe_emotion_en = None  # англ. модель емоцій
_pipe_emotion_multi = None  # мультимовна модель емоцій
_pipe_summarizer = None  # модель резюме
_pipe_translator_en_uk = None  # перекладач en->uk

# Кешування поточного запуску
_CACHE_ANALYZE: Dict[int, str] = {}  # кеш аналізу
_CACHE_SENT: Dict[int, str] = {}     # кеш емоцій
_CACHE_SUM: Dict[int, str] = {}      # кеш резюме

# Переклад міток емоцій англ -> укр
_EMOTION_UA = {
    "neutral": "нейтральна",
    "joy": "радість",
    "joyful": "радість",
    "love": "любов",
    "sadness": "сум",
    "sad": "сум",
    "anger": "злість",
    "angry": "злість",
    "fear": "страх",
    "disgust": "огида",
    "surprise": "здивування",
    "positive": "позитивна",
    "negative": "негативна",
    "trust": "довіра",
    "anticipation": "очікування",
    "approval": "підтвердження",
    "curiosity": "цікавість",
    "confusion": "спантеличеність",
    "realization": "усвідомлення",
    "annoyance": "роздратування",
    "disapproval": "незгода",
    "optimism": "оптимізм",
}

# Переклад POS(частин мови) англ -> укр
_POS_UA = {
    #Справжні частини мови (традиційно в граматиці):
    "NOUN": "Іменник",
    "VERB": "Дієслово",
    "ADJ": "Прикметник",
    "ADV": "Прислівник",
    "PRON": "Займенник",
    "ADP": "Прийменник",
    "NUM": "Числівник",
    "CCONJ": "Сполучник сурядності",
    "SCONJ": "Сполучник підрядності",
    "PART": "Частка",
    "INTJ": "Вигук",
    #Технічні категорії NLP / допоміжні елементи:
    "PROPN": "Власна назва",
    "AUX": "Допоміжне дієслово",
    "DET": "Детермінант",
    "SYM": "Символ",
    "X": "Інше",
}


# Helper functions
def _clean_text_keep_emoji(text: str) -> str:
    # Очищення тексту, зберігаючи емодзі
    if not text:
        return ""
    t = re.sub(r"[\r\t\f\v]+", " ", text)
    t = re.sub(r"\s{2,}", " ", t)
    return t.strip()

def _safe_detect_lang(text: str) -> str:
    # Визначення мови тексту
    if not text or not text.strip():
        return "uk"
    try:
        langs = detect_langs(text)
        if not langs:
            return "uk"
        primary = langs[0].lang
        if primary.startswith("en"):
            return "en"
        if primary.startswith("uk") or primary.startswith("ukr"):
            return "uk"
        # heuristic: латиниця > 30% -> en
        latin_ratio = sum(1 for ch in text if 'a' <= ch.lower() <= 'z') / max(1, len(text))
        return "en" if latin_ratio > 0.3 else "uk"
    except Exception:
        return "uk"
# Хеш тексту для кешу
def _hash(text: str) -> int:
    return hash(text)

def _chunk_text_by_sentences(text: str, max_chars: int) -> List[str]:
    # Розбивка тексту на чанки за реченнями
    text = text.strip()
    if len(text) <= max_chars:
        return [text]
    paras = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
    chunks = []
    for p in paras:
        if len(p) <= max_chars:
            chunks.append(p)
            continue
        sents = re.split(r'(?<=[\.\?\!])\s+', p)
        cur = ""
        for s in sents:
            if not s:
                continue
            if len(cur) + len(s) + 1 <= max_chars:
                cur = (cur + " " + s).strip() if cur else s
            else:
                if cur:
                    chunks.append(cur)
                cur = s
        if cur:
            chunks.append(cur)
    # остаточний поділ довгих чанків
    final = []
    for c in chunks:
        if len(c) <= max_chars:
            final.append(c)
        else:
            for i in range(0, len(c), max_chars):
                final.append(c[i:i+max_chars])
    return final


# --- Lazy spaCy ---
def _get_nlp(lang: str):
    # Завантаження spaCy-моделі за потребою
    global _nlp_en, _nlp_uk
    if lang == "uk":
        if _nlp_uk is None:
            _nlp_uk = spacy.load("uk_core_news_sm", disable=["parser", "ner"])
            if "sentencizer" not in _nlp_uk.pipe_names:
                _nlp_uk.add_pipe("sentencizer")
        return _nlp_uk
    else:
        if _nlp_en is None:
            _nlp_en = spacy.load("en_core_web_sm", disable=["parser", "ner"])
            if "sentencizer" not in _nlp_en.pipe_names:
                _nlp_en.add_pipe("sentencizer")
        return _nlp_en

# --- Lazy HF pipelines ---
def _get_emotion_en():
    # Завантаження англ. моделі емоцій
    global _pipe_emotion_en
    if _pipe_emotion_en is None:
        _pipe_emotion_en = pipeline(
            "text-classification",
            model="j-hartmann/emotion-english-distilroberta-base",
            top_k=6, device=-1
        )
    return _pipe_emotion_en

def _get_emotion_multi():
    # Завантаження мультимовної моделі емоцій
    global _pipe_emotion_multi
    if _pipe_emotion_multi is None:
        # стабільна публічна модель
        _pipe_emotion_multi = pipeline(
            "text-classification",
            model="SamLowe/roberta-base-go_emotions",
            top_k=6, device=-1
        )
    return _pipe_emotion_multi

def _get_summarizer():
    # Завантаження моделі резюме
    global _pipe_summarizer
    if _pipe_summarizer is None:
        _pipe_summarizer = pipeline("summarization", model="facebook/bart-large-cnn", device=-1)
    return _pipe_summarizer

def _get_translator_en_uk():
    # Завантаження перекладача en->uk
    global _pipe_translator_en_uk
    if _pipe_translator_en_uk is None:
        _pipe_translator_en_uk = pipeline("translation", model="Helsinki-NLP/opus-mt-en-uk", device=-1)
    return _pipe_translator_en_uk

# --- Core: analyze_text ---
def analyze_text(text: str, top_examples_per_pos: int = 5) -> str:
    """
    Лінгвістичний аналіз тексту українською.
    Повертає:
    - визначену мову
    - довжину тексту, кількість слів і речень
    - псевдо-метрику якості лематизації
    - блок частин мови з прикладами
    - ключові слова (леми) з частотою
    - іменні словосполучення (noun chunks)
    """
    text = _clean_text_keep_emoji(text)  # очищення тексту
    if not text:
        return "⚠️ Поле тексту порожнє."

    cache_key = _hash(text)  # хеш для кешу
    if cache_key in _CACHE_ANALYZE:
        return _CACHE_ANALYZE[cache_key]

    lang = _safe_detect_lang(text)  # визначення мови
    nlp = _get_nlp("uk" if lang == "uk" else "en")  # завантаження spaCy

    if not any(ch.isalpha() for ch in text):
        return "⚠️ У тексті немає слів для аналізу."

    try:
        doc = nlp(text)  # обробка тексту NLP
    except Exception as e:
        return f"⚠️ Помилка NLP: {e}"

    tokens = [t for t in doc if t.is_alpha]  # токени-слова
    if not tokens:
        return "⚠️ Не вдалося виділити слова у тексті."

    words = [t.text for t in tokens]  # список слів

    # підготовка ключових лем
    preferred = {"NOUN", "PROPN", "VERB", "ADJ"}
    lemmas = [t.lemma_.lower() for t in tokens if (not t.is_stop) and (t.pos_ in preferred)]
    common = Counter(lemmas).most_common(10)

    # оцінка якості лематизації
    same_count = sum(1 for t in tokens if t.lemma_.lower() == t.text.lower())
    lemma_quality = 1.0 - (same_count / max(1, len(tokens)))

    # групування токенів по POS
    pos_groups: Dict[str, List[str]] = defaultdict(list)
    for t in tokens:
        pos_groups[t.pos_].append(t.text)

    # формування блока POS з прикладами
    pos_lines = []
    show_order = ["VERB", "AUX", "NOUN", "PROPN", "ADJ", "ADV", "PRON", "ADP", "DET", "NUM"]
    for pos in show_order:
        items = pos_groups.get(pos, [])
        if not items:
            continue
        seen = []
        for w in items:
            if w not in seen:
                seen.append(w)
            if len(seen) >= top_examples_per_pos:
                break
        pos_name_ua = _POS_UA.get(pos, pos)
        pos_lines.append(f"{pos_name_ua}: {', '.join(seen)}")

    # додаткові POS, що залишились
    others = [p for p in pos_groups.keys() if p not in show_order]
    for pos in others:
        items = pos_groups.get(pos, [])
        if not items:
            continue
        seen = []
        for w in items:
            if w not in seen:
                seen.append(w)
            if len(seen) >= 3:
                break
        pos_name_ua = _POS_UA.get(pos, pos)
        pos_lines.append(f"{pos_name_ua}: {', '.join(seen)}")

    # іменні словосполучення
    noun_chunks = []
    try:
        for nc in doc.noun_chunks:
            tnc = nc.text.strip()
            if 1 < len(tnc) <= 60:
                noun_chunks.append(tnc.lower())
    except Exception:
        noun_chunks = []

    # формування текстового звіту
    lines = []
    lines.append(f"🗣 Мова (визначено): {'українська' if lang == 'uk' else 'англійська'}")
    lines.append(f"📏 Довжина: {len(text)} символів")
    lines.append(f"📚 Слів (токенів): {len(words)}")
    lines.append(f"🧩 Речень: {len(list(doc.sents))}")
    lines.append(f"🔬 Якість лематизації (псевдо-метрика): {lemma_quality:.2%}")
    lines.append("")
    lines.append("🔤 Частини мови (показові приклади):")
    lines.extend(pos_lines)
    lines.append("🔑 Ключові слова (леми, частота):")
    for w, f in common[:10]:
        lines.append(f"— {w}: {f}")
    if noun_chunks:
        lines.append("")
        lines.append("🧾 Іменні словосполучення (noun chunks):")
        for nc in noun_chunks[:7]:
            lines.append(f"— {nc}")

    report = "\n".join(lines)
    _CACHE_ANALYZE[cache_key] = report
    return report


# --- Core: sentiment_text ---
def sentiment_text(text: str) -> str:
    """
    Емоційний аналіз тексту.
    Повертає:
    - основну емоцію
    - топ-3 емоції
    - всі зафіксовані емоції з середніми ймовірностями
    - полярність та інтенсивність емоцій
    """
    text = _clean_text_keep_emoji(text)  # очищення тексту
    if not text:
        return "⚠️ Текст порожній."

    cache_key = _hash(text)  # хеш для кешу
    if cache_key in _CACHE_SENT:
        return _CACHE_SENT[cache_key]

    lang = _safe_detect_lang(text)  # визначення мови
    model = _get_emotion_en() if lang == "en" else _get_emotion_multi()  # вибір моделі

    chunks = _chunk_text_by_sentences(text, CHUNK_SIZE_EMO)  # розбивка на чанки

    agg = defaultdict(float)  # накопичення сумарних оцінок
    counts = defaultdict(int)  # кількість повторів

    for ch in chunks:
        try:
            res = model(ch)  # оцінка емоцій
        except Exception:
            continue
        # нормалізація формату результату
        entries = []
        if isinstance(res, list) and res:
            if isinstance(res[0], list):
                for sub in res:
                    if isinstance(sub, list):
                        entries.extend([it for it in sub if isinstance(it, dict)])
            else:
                entries = [it for it in res if isinstance(it, dict)]
        for item in entries:
            lbl = str(item.get("label", "")).lower()
            score = float(item.get("score", 0.0))
            if not lbl:
                continue
            agg[lbl] += score
            counts[lbl] += 1

    if not agg:
        return "⚠️ Емоційний аналіз недоступний (модель не повернула результатів)."

    # обчислення середніх ймовірностей
    scores = []
    for lbl, total in agg.items():
        avg = total / max(1, counts.get(lbl, 1))
        scores.append((lbl, avg))
    scores.sort(key=lambda x: x[1], reverse=True)
    top3 = scores[:3]

    # формування текстового звіту
    lines = []
    lines.append("💬 Емоційний аналіз (зведення):")
    main_lbl, main_sc = top3[0]
    lines.append(f"• Основна емоція: {_EMOTION_UA.get(main_lbl, main_lbl)} ({main_sc*100:.2f}%)")
    lines.append("")
    lines.append("🔎 Топ-3 емоції:")
    for lbl, sc in top3:
        lines.append(f"— {_EMOTION_UA.get(lbl, lbl)}: {sc*100:.2f}%")
    lines.append("")
    lines.append("📊 Усі зафіксовані емоції (середні ймовірності):")
    for lbl, sc in scores:
        lines.append(f"— {_EMOTION_UA.get(lbl, lbl)}: {sc*100:.2f}%")

    # полярність та інтенсивність
    positive_keys = {"joy", "love", "positive", "optimism", "trust"}
    negative_keys = {"sadness", "anger", "fear", "disgust", "negative", "pessimism"}
    pos = sum(sc for lbl, sc in scores if lbl in positive_keys)
    neg = sum(sc for lbl, sc in scores if lbl in negative_keys)
    polarity = pos - neg
    intensity = sum(sc for _, sc in scores)

    lines.append("")
    lines.append(f"📈 Полярність (позитив - негатив): {polarity:.3f}")
    lines.append(f"⚡ Інтенсивність емоцій (сума середніх ймовірностей): {intensity:.3f}")

    report = "\n".join(lines)
    _CACHE_SENT[cache_key] = report
    return report


# --- Core: summarize_text ---
def summarize_text(text: str) -> str:
    """
    Генерація резюме тексту.
    Алгоритм:
    1. Розбивка на речення
    2. Токенізація
    3. Обчислення TF
    4. Обчислення IDF
    5. Оцінка важливості речень
    6. Вибір ключових речень
    """
    text = _clean_text_keep_emoji(text).strip()  # очищення тексту
    if not text:
        return "⚠️ Поле тексту порожнє."

    cache_key = _hash(text)
    if cache_key in _CACHE_SUM:
        return _CACHE_SUM[cache_key]

    sentences = re.split(r'(?<=[.!?…])\s+', text)  # розбивка на речення
    sentences = [s.strip() for s in sentences if len(s.strip()) > 5]
    if len(sentences) < 2:
        return "🧾 Резюме:\n" + text

    def tokenize(t):
        return re.findall(r"[A-Za-zА-Яа-яЇїІіЄєҐґ0-9]+", t.lower())  # токенізація

    tokenized = [tokenize(s) for s in sentences]

    tf = [Counter(tok) for tok in tokenized]  # частота слів
    df = defaultdict(int)
    for words in tokenized:  # кількість речень з словом
        for w in set(words):
            df[w] += 1

    N = len(sentences)
    idf = {w: math.log(N / (df[w] + 1e-9)) for w in df}  # зворотна частота

    scores = []
    for i, sent_tf in enumerate(tf):  # оцінка речень
        score = 0
        for w, c in sent_tf.items():
            score += c * idf.get(w, 0)
        scores.append((score, i))

    summary_size = max(1, N // 3)  # обсяг резюме ~30–40%
    top = sorted(scores, reverse=True)[:summary_size]

    top_sorted = sorted(top, key=lambda x: x[1])  # порядок речень
    summary_sentences = [sentences[i] for _, i in top_sorted]

    final_summary = " ".join(summary_sentences).strip()
    out = f"🧾 Резюме:\n{final_summary}"
    _CACHE_SUM[cache_key] = out
    return out



