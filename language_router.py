"""Real-time Indic + English language router for code-switched Voice AI transcripts."""
import re
from typing import Dict, Literal, Set

LanguageType = Literal["english", "hindi", "kannada", "telugu"]

LANGUAGE_CONFIGS: Dict[str, dict] = {
    "hi": {
        "label": "hindi",
        "script_regex": re.compile(r"[\u0900-\u097F]"),
        "transliterated_words": {
            "haan", "nahi", "kya", "kaise", "kab", "kahan", "kyun", "mera", "meri",
            "aap", "aapka", "paisa", "paise", "baaki", "kitna", "batao", "bhejo",
            "samjha", "theek", "karo", "karna", "hoga", "chahiye", "bol", "bolo",
        },
        "switch_phrases": ("hindi mein", "hindi me", "speak in hindi", "talk in hindi"),
    },
    "kn": {
        "label": "kannada",
        "script_regex": re.compile(r"[\u0C80-\u0CFF]"),
        "transliterated_words": {
            "houdu", "illa", "enu", "hege", "yaake", "elli", "yavaga", "nanna",
            "nimma", "beku", "beda", "maadi", "heli", "kalisi", "sari", "gottilla",
        },
        "switch_phrases": ("kannada alli", "in kannada", "speak kannada"),
    },
    "te": {
        "label": "telugu",
        "script_regex": re.compile(r"[\u0C00-\u0C7F]"),
        "transliterated_words": {
            "avunu", "kaadu", "emi", "ela", "eppudu", "ekkada", "enduku", "naa",
            "mee", "kaavali", "vaddu", "cheyandi", "cheppandi", "pampandi", "sari",
        },
        "switch_phrases": ("telugu lo", "in telugu", "speak telugu"),
    },
}

ENGLISH_WORDS: Set[str] = {
    "yes", "no", "please", "help", "book", "booking", "cancel", "change", "update",
    "balance", "payment", "link", "account", "status", "when", "where", "what",
    "how", "price", "cost", "today", "tomorrow", "address", "number", "confirm",
}
ENGLISH_SWITCH_PHRASES = ("in english", "speak english", "english please", "talk in english")


class IndicLanguageRouter:
    """Detects language preference per turn while avoiding flip-flopping on short fillers."""

    TOKEN_PATTERN = re.compile(r"[A-Za-z0-9']+|[\u0900-\u097F]+|[\u0C80-\u0CFF]+|[\u0C00-\u0C7F]+")

    def __init__(self, secondary_code: str = "hi", min_words_to_switch: int = 3) -> None:
        if secondary_code not in LANGUAGE_CONFIGS:
            raise ValueError(f"Unsupported language code: {secondary_code}")
        self.cfg = LANGUAGE_CONFIGS[secondary_code]
        self.secondary_label: LanguageType = self.cfg["label"]
        self.min_words_to_switch = min_words_to_switch
        self.current_lang: LanguageType = "english"

    def route(self, text: str) -> LanguageType:
        cleaned = " ".join((text or "").strip().lower().split())
        if not cleaned:
            return self.current_lang

        # 1. Explicit language switch requests always win immediately
        if any(phrase in cleaned for phrase in ENGLISH_SWITCH_PHRASES):
            self.current_lang = "english"
            return self.current_lang
        if any(phrase in cleaned for phrase in self.cfg["switch_phrases"]):
            self.current_lang = self.secondary_label
            return self.current_lang

        # 2. Native Unicode script check (strong signal even on 1-2 words)
        if self.cfg["script_regex"].search(cleaned):
            self.current_lang = self.secondary_label
            return self.current_lang

        tokens = self.TOKEN_PATTERN.findall(cleaned)
        # 3. Short utterances ('ok', 'haan') stick with active session language
        if len(tokens) < self.min_words_to_switch:
            return self.current_lang

        # 4. Dominant transliterated vs English token count
        sec_hits = sum(1 for t in tokens if t in self.cfg["transliterated_words"])
        eng_hits = sum(1 for t in tokens if t in ENGLISH_WORDS)

        if sec_hits > eng_hits:
            self.current_lang = self.secondary_label
        elif eng_hits > sec_hits:
            self.current_lang = "english"
        return self.current_lang
