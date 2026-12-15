import os
import sys

# Configura les rutes de Tcl/Tk quan s'executa des d'un executable de PyInstaller
if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
    base_dir = sys._MEIPASS
    for tcl_name in ("tcl8.6", "_tcl_data"):
        tcl_path = os.path.join(base_dir, tcl_name)
        if os.path.isdir(tcl_path):
            os.environ["TCL_LIBRARY"] = tcl_path
            break
    for tk_name in ("tk8.6", "_tk_data"):
        tk_path = os.path.join(base_dir, tk_name)
        if os.path.isdir(tk_path):
            os.environ["TK_LIBRARY"] = tk_path
            break

# Activa la consciència DPI a Windows abans de crear la finestra Tkinter
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

import gzip
import io
import multiprocessing
import re
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
from collections import Counter, defaultdict

# Prevent console write crashes in --windowed PyInstaller builds (macOS/Windows)
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

# --- Explicit top-level imports for PyInstaller static analysis ---
try:
    from rapidfuzz.distance import Levenshtein as RFLevenshtein
    USE_RAPIDFUZZ = True
except ImportError:
    USE_RAPIDFUZZ = False

try:
    from lingua import Language, LanguageDetectorBuilder
    HAS_LINGUA = True
except ImportError:
    HAS_LINGUA = False

try:
    import torch
    from sentence_transformers import SentenceTransformer, util as st_util
    HAS_LABSE = True
except ImportError:
    HAS_LABSE = False

XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
TOKEN_RE = re.compile(r'\w+', re.UNICODE)

# Illegal XML 1.0 control characters (bytes 0x00-0x08, 0x0B, 0x0C, 0x0E-0x1F, 0x7F)
ILLEGAL_XML_BYTES_RE = re.compile(b'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
# Bare '&' not followed by a valid XML entity reference
BARE_AMP_BYTES_RE = re.compile(b'&(?!(?:amp|lt|gt|quot|apos|#\\d+|#x[0-9a-fA-F]+);)')
# Extract individual <tu>...</tu> blocks safely
TU_BLOCK_RE = re.compile(b'<tu\\b[^>]*>.*?</tu>', re.DOTALL)

# Strip any HTML/XML-like tags left inside plain text
INLINE_TAG_STR_RE = re.compile(r'</?[a-zA-Z][^>]*?>')

# Zero-width / directional invisible Unicode characters
INVISIBLE_CHARS_RE = re.compile(r'[\u200b-\u200f\u202a-\u202e\ufeff]')

# Placeables: URLs, numbers, alphanumeric codes (A1, b2.1), or isolated single ASCII letters
PLACEABLE_RE = re.compile(
    r'(?:'
    r'https?://[^\s<>"]+|www\.[^\s<>"]+'
    r'|(?<!\w)[a-zA-Z]{1,3}\d+(?:[.,\-/]\w+)*(?!\w)'
    r'|(?<!\w)\d+(?:[.,:/\-]\d+)*%?(?!\w)'
    r'|(?<!\w)[a-zA-Z](?!\w)'
    r')',
    re.UNICODE
)


def get_base_path() -> str:
    """Returns base path compatible with both normal Python execution and PyInstaller bundles."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


def map_lang_code_to_lingua(lang_code: str):
    """
    Maps a TMX/XLIFF language code or language name (e.g. 'en-US', 'ca-ES',
    'cat', 'zh-Hant', 'Catalan') to a Lingua Language enum.
    """
    if not HAS_LINGUA or not lang_code:
        return None

    clean = lang_code.strip().lower().replace("_", "-")
    primary = clean.split("-")[0]

    iso_map = {
        "af": "AFRIKAANS", "afr": "AFRIKAANS", "afrikaans": "AFRIKAANS",
        "sq": "ALBANIAN", "sqi": "ALBANIAN", "alb": "ALBANIAN", "albanian": "ALBANIAN",
        "ar": "ARABIC", "ara": "ARABIC", "arabic": "ARABIC",
        "hy": "ARMENIAN", "hye": "ARMENIAN", "arm": "ARMENIAN", "armenian": "ARMENIAN",
        "az": "AZERBAIJANI", "aze": "AZERBAIJANI", "azerbaijani": "AZERBAIJANI",
        "eu": "BASQUE", "eus": "BASQUE", "baq": "BASQUE", "basque": "BASQUE",
        "be": "BELARUSIAN", "bel": "BELARUSIAN", "belarusian": "BELARUSIAN",
        "bn": "BENGALI", "ben": "BENGALI", "bengali": "BENGALI",
        "nb": "BOKMAL", "nob": "BOKMAL", "no": "BOKMAL", "nor": "BOKMAL", "bokmal": "BOKMAL", "norwegian": "BOKMAL",
        "bs": "BOSNIAN", "bos": "BOSNIAN", "bosnian": "BOSNIAN",
        "bg": "BULGARIAN", "bul": "BULGARIAN", "bulgarian": "BULGARIAN",
        "ca": "CATALAN", "cat": "CATALAN", "catalan": "CATALAN",
        "zh": "CHINESE", "zho": "CHINESE", "chi": "CHINESE", "cmn": "CHINESE", "yue": "CHINESE", "chinese": "CHINESE",
        "hr": "CROATIAN", "hrv": "CROATIAN", "croatian": "CROATIAN",
        "cs": "CZECH", "ces": "CZECH", "cze": "CZECH", "czech": "CZECH",
        "da": "DANISH", "dan": "DANISH", "danish": "DANISH",
        "nl": "DUTCH", "nld": "DUTCH", "dut": "DUTCH", "dutch": "DUTCH", "flemish": "DUTCH",
        "en": "ENGLISH", "eng": "ENGLISH", "english": "ENGLISH",
        "eo": "ESPERANTO", "epo": "ESPERANTO", "esperanto": "ESPERANTO",
        "et": "ESTONIAN", "est": "ESTONIAN", "estonian": "ESTONIAN",
        "fi": "FINNISH", "fin": "FINNISH", "finnish": "FINNISH",
        "fr": "FRENCH", "fra": "FRENCH", "fre": "FRENCH", "french": "FRENCH",
        "lg": "GANDA", "lug": "GANDA", "ganda": "GANDA",
        "ka": "GEORGIAN", "kat": "GEORGIAN", "geo": "GEORGIAN", "georgian": "GEORGIAN",
        "de": "GERMAN", "deu": "GERMAN", "ger": "GERMAN", "german": "GERMAN",
        "el": "GREEK", "ell": "GREEK", "gre": "GREEK", "greek": "GREEK",
        "gu": "GUJARATI", "guj": "GUJARATI", "gujarati": "GUJARATI",
        "he": "HEBREW", "iw": "HEBREW", "heb": "HEBREW", "hebrew": "HEBREW",
        "hi": "HINDI", "hin": "HINDI", "hindi": "HINDI",
        "hu": "HUNGARIAN", "hun": "HUNGARIAN", "hungarian": "HUNGARIAN",
        "is": "ICELANDIC", "isl": "ICELANDIC", "ice": "ICELANDIC", "icelandic": "ICELANDIC",
        "id": "INDONESIAN", "in": "INDONESIAN", "ind": "INDONESIAN", "indonesian": "INDONESIAN",
        "ga": "IRISH", "gle": "IRISH", "irish": "IRISH",
        "it": "ITALIAN", "ita": "ITALIAN", "italian": "ITALIAN",
        "ja": "JAPANESE", "jpn": "JAPANESE", "japanese": "JAPANESE",
        "kk": "KAZAKH", "kaz": "KAZAKH", "kazakh": "KAZAKH",
        "ko": "KOREAN", "kor": "KOREAN", "korean": "KOREAN",
        "la": "LATIN", "lat": "LATIN", "latin": "LATIN",
        "lv": "LATVIAN", "lav": "LATVIAN", "latvian": "LATVIAN",
        "lt": "LITHUANIAN", "lit": "LITHUANIAN", "lithuanian": "LITHUANIAN",
        "mk": "MACEDONIAN", "mkd": "MACEDONIAN", "mac": "MACEDONIAN", "macedonian": "MACEDONIAN",
        "ms": "MALAY", "msa": "MALAY", "may": "MALAY", "malay": "MALAY",
        "mi": "MAORI", "mri": "MAORI", "mao": "MAORI", "maori": "MAORI",
        "mr": "MARATHI", "mar": "MARATHI", "marathi": "MARATHI",
        "mn": "MONGOLIAN", "mon": "MONGOLIAN", "mongolian": "MONGOLIAN",
        "nn": "NYNORSK", "nno": "NYNORSK", "nynorsk": "NYNORSK",
        "fa": "PERSIAN", "fas": "PERSIAN", "per": "PERSIAN", "persian": "PERSIAN", "farsi": "PERSIAN",
        "pl": "POLISH", "pol": "POLISH", "polish": "POLISH",
        "pt": "PORTUGUESE", "por": "PORTUGUESE", "portuguese": "PORTUGUESE",
        "pa": "PUNJABI", "pan": "PUNJABI", "punjabi": "PUNJABI",
        "ro": "ROMANIAN", "ron": "ROMANIAN", "rum": "ROMANIAN", "romanian": "ROMANIAN", "mo": "ROMANIAN",
        "ru": "RUSSIAN", "rus": "RUSSIAN", "russian": "RUSSIAN",
        "sr": "SERBIAN", "srp": "SERBIAN", "serbian": "SERBIAN",
        "sn": "SHONA", "sna": "SHONA", "shona": "SHONA",
        "sk": "SLOVAK", "slk": "SLOVAK", "slo": "SLOVAK", "slovak": "SLOVAK",
        "sl": "SLOVENE", "slv": "SLOVENE", "slovene": "SLOVENE", "slovenian": "SLOVENE",
        "so": "SOMALI", "som": "SOMALI", "somali": "SOMALI",
        "st": "SOTHO", "sot": "SOTHO", "sotho": "SOTHO",
        "es": "SPANISH", "spa": "SPANISH", "spanish": "SPANISH",
        "sw": "SWAHILI", "swa": "SWAHILI", "swahili": "SWAHILI",
        "sv": "SWEDISH", "swe": "SWEDISH", "swedish": "SWEDISH",
        "tl": "TAGALOG", "tgl": "TAGALOG", "fil": "TAGALOG", "tagalog": "TAGALOG", "filipino": "TAGALOG",
        "ta": "TAMIL", "tam": "TAMIL", "tamil": "TAMIL",
        "te": "TELUGU", "tel": "TELUGU", "telugu": "TELUGU",
        "th": "THAI", "tha": "THAI", "thai": "THAI",
        "ts": "TSONGA", "tso": "TSONGA", "tsonga": "TSONGA",
        "tn": "TSWANA", "tsn": "TSWANA", "tswana": "TSWANA",
        "tr": "TURKISH", "tur": "TURKISH", "turkish": "TURKISH",
        "uk": "UKRAINIAN", "ukr": "UKRAINIAN", "ukrainian": "UKRAINIAN",
        "ur": "URDU", "urd": "URDU", "urdu": "URDU",
        "vi": "VIETNAMESE", "vie": "VIETNAMESE", "vietnamese": "VIETNAMESE",
        "cy": "WELSH", "cym": "WELSH", "wel": "WELSH", "welsh": "WELSH",
        "xh": "XHOSA", "xho": "XHOSA", "xhosa": "XHOSA",
        "yo": "YORUBA", "yor": "YORUBA", "yoruba": "YORUBA",
        "zu": "ZULU", "zul": "ZULU", "zulu": "ZULU",
    }

    for candidate in (clean, primary):
        enum_name = iso_map.get(candidate)
        if enum_name and hasattr(Language, enum_name):
            return getattr(Language, enum_name)

    return None


def resolve_detector_language(primary_code: str, fallback_code: str = ""):
    """Resolves the Lingua Language enum using primary_code first, falling back to fallback_code."""
    lang = map_lang_code_to_lingua(primary_code)
    if lang is not None:
        return lang
    if fallback_code:
        return map_lang_code_to_lingua(fallback_code)
    return None


def is_gzip_file(filepath: str) -> bool:
    """Checks if a file is gzip-compressed via magic bytes."""
    try:
        with open(filepath, "rb") as f:
            return f.read(2) == b"\x1f\x8b"
    except Exception:
        return filepath.lower().endswith(".gz")


def sanitize_xml_bytes(raw_bytes: bytes) -> bytes:
    """Removes illegal XML 1.0 control bytes and escapes bare '&' symbols."""
    cleaned = ILLEGAL_XML_BYTES_RE.sub(b"", raw_bytes)
    cleaned = BARE_AMP_BYTES_RE.sub(b"&amp;", cleaned)
    return cleaned


def extract_clean_text(elem) -> str:
    """
    Extracts plain text from an XML node (<seg>, <source>, <mrk>),
    stripping all XML/HTML tags and normalizing whitespace/invisible characters.
    """
    if elem is None:
        return ""
    raw_text = "".join(elem.itertext())
    no_tags = INLINE_TAG_STR_RE.sub(" ", raw_text)
    no_invis = INVISIBLE_CHARS_RE.sub("", no_tags)
    cleaned = re.sub(r'\s+', ' ', no_invis).strip()
    return cleaned


def normalize_typography(text: str) -> str:
    """Normalizes curly quotes, dashes, and spaces for comparison."""
    replacements = {
        "“": '"', "”": '"', "«": '"', "»": '"',
        "‘": "'", "’": "'",
        "–": "-", "—": "-",
        "\u00a0": " ",
    }
    for k, v in replacements.items():
        text = text.replace(k, v)
    return text


def extract_placeables(text: str) -> list[str]:
    """Extracts ordered list of numbers, alphanumeric codes (A1, b2.1), and isolated letters."""
    return PLACEABLE_RE.findall(text)


def normalize_and_tokenize(text: str) -> tuple[list[str], list[str]]:
    """
    Normalizes a clean segment for matching:
    Replaces placeables with '__pl__' so they do not penalize fuzzy matching.
    Returns (tokens_for_matching, extracted_placeables).
    """
    if not text:
        return [], []
    placeables = extract_placeables(text)
    norm = normalize_typography(text)
    masked = PLACEABLE_RE.sub(" __pl__ ", norm)
    tokens = TOKEN_RE.findall(masked.lower())
    return tokens, placeables


def transfer_placeables_to_target(
    xliff_sl_placeables: list[str],
    tmx_sl_placeables: list[str],
    tmx_tl_text: str
) -> str:
    """
    Replaces placeables in the TMX target translation with the corresponding
    placeables from the XLIFF source segment.
    """
    if not xliff_sl_placeables or not tmx_tl_text:
        return tmx_tl_text

    if len(xliff_sl_placeables) == len(tmx_sl_placeables):
        mapping = {}
        for x_val, t_val in zip(xliff_sl_placeables, tmx_sl_placeables):
            if x_val != t_val:
                mapping[t_val] = x_val

        if not mapping:
            return tmx_tl_text

        def replacer(match):
            tok = match.group(0)
            return mapping.get(tok, tok)

        return PLACEABLE_RE.sub(replacer, tmx_tl_text)

    tl_placeables = extract_placeables(tmx_tl_text)
    if len(tl_placeables) == len(xliff_sl_placeables):
        idx = 0

        def pos_replacer(match):
            nonlocal idx
            if idx < len(xliff_sl_placeables):
                val = xliff_sl_placeables[idx]
                idx += 1
                return val
            return match.group(0)

        return PLACEABLE_RE.sub(pos_replacer, tmx_tl_text)

    return tmx_tl_text


def iter_tu_elements(byte_stream, raw_file=None, total_bytes=0, progress_cb=None, stop_event=None):
    """
    Yields parsed <tu> ElementTree objects one by one from a binary stream.
    Isolated per-<tu> parsing ensures malformed blocks are skipped gracefully.
    """
    buffer = b""
    chunk_size = 1024 * 1024  # 1 MB chunks
    tu_counter = 0

    while True:
        if stop_event and stop_event.is_set():
            break

        chunk = byte_stream.read(chunk_size)
        if chunk:
            buffer += chunk

        last_end = 0
        for match in TU_BLOCK_RE.finditer(buffer):
            if stop_event and stop_event.is_set():
                break

            last_end = match.end()
            tu_counter += 1

            if progress_cb and raw_file and total_bytes > 0 and tu_counter % 25000 == 0:
                pct = (raw_file.tell() / total_bytes) * 100.0
                progress_cb(pct, tu_counter)

            tu_bytes = sanitize_xml_bytes(match.group(0))
            try:
                elem = ET.fromstring(tu_bytes)
                yield elem, False
            except ET.ParseError:
                try:
                    repaired = re.sub(
                        b'(<seg\\b[^>]*>)(.*?)(</seg>)',
                        lambda m: m.group(1) + re.sub(b'<[^>]+>', b'', m.group(2)).replace(b'<', b'&lt;').replace(b'>', b'&gt;') + m.group(3),
                        tu_bytes,
                        flags=re.DOTALL
                    )
                    elem = ET.fromstring(repaired)
                    yield elem, False
                except Exception:
                    yield None, True

        if last_end > 0:
            buffer = buffer[last_end:]
        elif len(buffer) > 10 * 1024 * 1024:
            tu_start = buffer.rfind(b"<tu")
            if tu_start > 0:
                buffer = buffer[tu_start:]
            else:
                buffer = b""

        if not chunk:
            break


def detect_tmx_languages(tmx_path: str, max_tus: int = 3000) -> list[str]:
    """Scans the beginning of a TMX or TMX.GZ file to find distinct xml:lang / lang attributes."""
    langs = set()
    tu_count = 0
    try:
        opener = gzip.open if is_gzip_file(tmx_path) else open
        with opener(tmx_path, "rb") as f:
            for elem, is_bad in iter_tu_elements(f):
                if elem is not None:
                    for tuv in elem:
                        tuv_tag = tuv.tag.split('}')[-1] if '}' in tuv.tag else tuv.tag
                        if tuv_tag == "tuv":
                            lang = tuv.attrib.get(XML_LANG) or tuv.attrib.get("lang")
                            if lang:
                                langs.add(lang.strip())
                tu_count += 1
                if tu_count >= max_tus and len(langs) >= 2:
                    break
    except Exception:
        pass
    return sorted(langs)


def parse_xliff_segments(xliff_path: str) -> list[dict]:
    """Extracts clean source segments from an XLIFF file."""
    seen_texts = set()
    results = []

    with open(xliff_path, "rb") as f:
        raw_bytes = sanitize_xml_bytes(f.read())
        context = ET.iterparse(io.BytesIO(raw_bytes), events=("end",))

        for event, elem in context:
            tag = elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag

            if tag == "trans-unit":
                seg_texts = []
                for child in elem:
                    child_tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                    if child_tag == "seg-source":
                        for mrk in child.iter():
                            mrk_tag = mrk.tag.split('}')[-1] if '}' in mrk.tag else mrk.tag
                            if mrk_tag == "mrk" and mrk.attrib.get("mtype") == "seg":
                                clean_txt = extract_clean_text(mrk)
                                if clean_txt:
                                    seg_texts.append(clean_txt)

                if not seg_texts:
                    for child in elem:
                        child_tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
                        if child_tag == "source":
                            clean_txt = extract_clean_text(child)
                            if clean_txt:
                                seg_texts.append(clean_txt)

                for txt in seg_texts:
                    if txt in seen_texts:
                        continue
                    tokens, placeables = normalize_and_tokenize(txt)
                    non_pl_words = [t for t in tokens if t != "__pl__"]
                    if len(non_pl_words) >= 2 or (len(non_pl_words) >= 1 and len(tokens) >= 2):
                        seen_texts.add(txt)
                        results.append({
                            "clean_text": txt,
                            "tokens": tokens,
                            "placeables": placeables,
                        })

                elem.clear()

    return results


def word_levenshtein_distance(seq1: list[str], seq2: list[str], max_dist: int) -> int:
    """Computes exact word-level Levenshtein edit distance."""
    if USE_RAPIDFUZZ:
        return RFLevenshtein.distance(seq1, seq2, score_cutoff=max_dist)

    len1, len2 = len(seq1), len(seq2)
    if abs(len1 - len2) > max_dist:
        return max_dist + 1

    if len1 > len2:
        seq1, seq2 = seq2, seq1
        len1, len2 = len2, len1

    previous_row = list(range(len1 + 1))
    for i, w2 in enumerate(seq2, start=1):
        current_row = [i]
        min_in_row = i
        for j, w1 in enumerate(seq1, start=1):
            cost = 0 if w1 == w2 else 1
            val = min(
                current_row[j - 1] + 1,
                previous_row[j] + 1,
                previous_row[j - 1] + cost
            )
            current_row.append(val)
            if val < min_in_row:
                min_in_row = val
        if min_in_row > max_dist:
            return max_dist + 1
        previous_row = current_row

    return previous_row[-1]


def compute_word_similarity(tokens1: list[str], tokens2: list[str], min_sim: float) -> float:
    """Calculates similarity percentage (0.0 to 100.0) at the word level."""
    if tokens1 == tokens2:
        return 100.0

    max_len = max(len(tokens1), len(tokens2))
    if max_len == 0:
        return 0.0

    max_allowed_edits = int(max_len * (1.0 - (min_sim / 100.0)) + 1e-9)

    dist = word_levenshtein_distance(tokens1, tokens2, max_allowed_edits)
    if dist > max_allowed_edits:
        return 0.0

    return (1.0 - (dist / max_len)) * 100.0


class MTUOCTMXSelectorApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("MTUOC-TMX-selector")
        
        # Mida inicial i mínima adaptades a pantalles de portàtil amb escalat DPI
        self.root.geometry("860x680")
        self.root.minsize(680, 520)
        self.root.resizable(True, True)
        
        style = ttk.Style()
        style.configure(".", font=("Segoe UI", 10))
        style.configure("TLabelframe.Label", font=("Segoe UI", 10, "bold"))
        
        self.stop_event = threading.Event()
        self.is_running = False
        self.detected_langs = []
        
        # Cached ML models
        self._lang_detector = None
        self._lang_detector_key = None
        self._labse_model = None
        self._labse_model_name = None
        
        self._build_ui()

    def _build_ui(self):
        main_frame = ttk.Frame(self.root, padding="14")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- ACTION BUTTONS (Empaquetats PRIMER amb side=BOTTOM perquè NO desapareguin mai) ---
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(8, 0))

        self.start_btn = ttk.Button(btn_frame, text="Generate TMX Sub-memory", command=self._start_process)
        self.start_btn.pack(side=tk.RIGHT, padx=(8, 0))

        self.cancel_btn = ttk.Button(btn_frame, text="Stop", command=self._stop_process, state=tk.DISABLED)
        self.cancel_btn.pack(side=tk.RIGHT)

        # --- SECTION 1: FILES ---
        files_frame = ttk.LabelFrame(main_frame, text="1. File Selection", padding="10")
        files_frame.pack(side=tk.TOP, fill=tk.X, pady=(0, 8))
        files_frame.columnconfigure(1, weight=1)

        # XLIFF
        ttk.Label(files_frame, text="Project XLIFF File:").grid(row=0, column=0, sticky=tk.W, pady=4)
        self.xliff_var = tk.StringVar()
        ttk.Entry(files_frame, textvariable=self.xliff_var).grid(row=0, column=1, sticky=tk.EW, padx=8)
        ttk.Button(files_frame, text="Browse...", command=self._browse_xliff).grid(row=0, column=2)

        # Input TMX
        ttk.Label(files_frame, text="Input TMX / TMX.GZ File:").grid(row=1, column=0, sticky=tk.W, pady=4)
        self.tmx_in_var = tk.StringVar()
        ttk.Entry(files_frame, textvariable=self.tmx_in_var).grid(row=1, column=1, sticky=tk.EW, padx=8)
        ttk.Button(files_frame, text="Browse...", command=self._browse_tmx_in).grid(row=1, column=2)

        # Output TMX
        ttk.Label(files_frame, text="Output Sub-memory TMX:").grid(row=2, column=0, sticky=tk.W, pady=4)
        self.tmx_out_var = tk.StringVar()
        ttk.Entry(files_frame, textvariable=self.tmx_out_var).grid(row=2, column=1, sticky=tk.EW, padx=8)
        ttk.Button(files_frame, text="Save As...", command=self._browse_tmx_out).grid(row=2, column=2)

        # --- SECTION 2: LANGUAGE CODES ---
        lang_frame = ttk.LabelFrame(main_frame, text="2. Language Codes Configuration (xml:lang)", padding="10")
        lang_frame.pack(side=tk.TOP, fill=tk.X, pady=(0, 8))

        ttk.Label(lang_frame, text="Input Source Language (SL):").grid(row=0, column=0, sticky=tk.W, pady=4)
        self.sl_in_var = tk.StringVar()
        self.sl_in_combo = ttk.Combobox(lang_frame, textvariable=self.sl_in_var, width=16, state="readonly")
        self.sl_in_combo.grid(row=0, column=1, sticky=tk.W, padx=8)
        self.sl_in_combo.bind("<<ComboboxSelected>>", self._on_sl_in_selected)

        ttk.Label(lang_frame, text="→ Output SL Code:").grid(row=0, column=2, sticky=tk.W, padx=(20, 8))
        self.sl_out_var = tk.StringVar()
        self.sl_out_entry = ttk.Entry(lang_frame, textvariable=self.sl_out_var, width=18)
        self.sl_out_entry.grid(row=0, column=3, sticky=tk.W)
        self.sl_out_var.trace_add("write", lambda *_: self._refresh_lang_mapping_status())

        ttk.Label(lang_frame, text="Input Target Language (TL):").grid(row=1, column=0, sticky=tk.W, pady=4)
        self.tl_in_var = tk.StringVar()
        self.tl_in_combo = ttk.Combobox(lang_frame, textvariable=self.tl_in_var, width=16, state="readonly")
        self.tl_in_combo.grid(row=1, column=1, sticky=tk.W, padx=8)
        self.tl_in_combo.bind("<<ComboboxSelected>>", self._on_tl_in_selected)

        ttk.Label(lang_frame, text="→ Output TL Code:").grid(row=1, column=2, sticky=tk.W, padx=(20, 8))
        self.tl_out_var = tk.StringVar()
        self.tl_out_entry = ttk.Entry(lang_frame, textvariable=self.tl_out_var, width=18)
        self.tl_out_entry.grid(row=1, column=3, sticky=tk.W)
        self.tl_out_var.trace_add("write", lambda *_: self._refresh_lang_mapping_status())

        self.lang_status_lbl = ttk.Label(
            lang_frame,
            text="Select an input TMX file to populate available language codes.",
            foreground="#666666",
            font=("Segoe UI", 9, "italic")
        )
        self.lang_status_lbl.grid(row=2, column=0, columnspan=4, sticky=tk.W, pady=(4, 0))

        # --- SECTION 3: MATCHING & QUALITY VALIDATION ---
        sim_frame = ttk.LabelFrame(main_frame, text="3. Fuzzy Matching & Neural Quality Filters", padding="10")
        sim_frame.pack(side=tk.TOP, fill=tk.X, pady=(0, 8))

        # Row 0: Word similarity + length ratio
        ttk.Label(sim_frame, text="Minimum Word Similarity (%):").grid(row=0, column=0, sticky=tk.W, pady=3)
        self.sim_var = tk.DoubleVar(value=75.0)
        ttk.Spinbox(sim_frame, from_=1, to=100, increment=1, textvariable=self.sim_var, width=7).grid(row=0, column=1, sticky=tk.W, padx=8)

        self.length_check_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            sim_frame,
            text="Filter misaligned SL/TL pairs (length ratio > 3:1)",
            variable=self.length_check_var
        ).grid(row=0, column=2, columnspan=4, sticky=tk.W, padx=10)

        # Row 1: Language Identification Check (Absolute Confidence OR Top-1 Margin)
        self.lang_verify_var = tk.BooleanVar(value=HAS_LINGUA)
        lang_chk_text = (
            "Verify SL & TL languages (Lingua)"
            if HAS_LINGUA
            else "Verify SL & TL languages (pip install lingua-language-detector)"
        )
        self.lang_verify_chk = ttk.Checkbutton(
            sim_frame,
            text=lang_chk_text,
            variable=self.lang_verify_var,
            state=tk.NORMAL if HAS_LINGUA else tk.DISABLED
        )
        self.lang_verify_chk.grid(row=1, column=0, columnspan=2, sticky=tk.W, pady=3)

        ttk.Label(sim_frame, text="Min. Confidence (%):").grid(row=1, column=2, sticky=tk.W, padx=(10, 4))
        self.lang_conf_var = tk.DoubleVar(value=65.0)
        ttk.Spinbox(
            sim_frame,
            from_=1,
            to=100,
            increment=5,
            textvariable=self.lang_conf_var,
            width=7,
            state=tk.NORMAL if HAS_LINGUA else tk.DISABLED
        ).grid(row=1, column=3, sticky=tk.W, padx=(0, 12))

        ttk.Label(sim_frame, text="OR Top-1 Margin (%):").grid(row=1, column=4, sticky=tk.W, padx=(4, 4))
        self.lang_margin_var = tk.DoubleVar(value=15.0)
        ttk.Spinbox(
            sim_frame,
            from_=1,
            to=100,
            increment=5,
            textvariable=self.lang_margin_var,
            width=7,
            state=tk.NORMAL if HAS_LINGUA else tk.DISABLED
        ).grid(row=1, column=5, sticky=tk.W)

        # Row 2: LaBSE Bilingual Semantic Verification
        self.labse_verify_var = tk.BooleanVar(value=HAS_LABSE)
        labse_chk_text = (
            "Verify translation equivalence (LaBSE)"
            if HAS_LABSE
            else "Verify translation equivalence (pip install sentence-transformers)"
        )
        self.labse_verify_chk = ttk.Checkbutton(
            sim_frame,
            text=labse_chk_text,
            variable=self.labse_verify_var,
            state=tk.NORMAL if HAS_LABSE else tk.DISABLED
        )
        self.labse_verify_chk.grid(row=2, column=0, columnspan=2, sticky=tk.W, pady=3)

        ttk.Label(sim_frame, text="Min. LaBSE Similarity (%):").grid(row=2, column=2, sticky=tk.W, padx=(10, 4))
        self.labse_sim_var = tk.DoubleVar(value=70.0)
        ttk.Spinbox(
            sim_frame,
            from_=1,
            to=100,
            increment=5,
            textvariable=self.labse_sim_var,
            width=7,
            state=tk.NORMAL if HAS_LABSE else tk.DISABLED
        ).grid(row=2, column=3, sticky=tk.W)

        # Row 3: Verbose logging option
        self.verbose_ui_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            sim_frame,
            text="Show detailed language & LaBSE scores in UI log (also saved to _verification.log file)",
            variable=self.verbose_ui_var
        ).grid(row=3, column=0, columnspan=6, sticky=tk.W, pady=(4, 0))

        # --- SECTION 4: PROGRESS & LOG (Empaquetat AL FINAL amb expand=True) ---
        prog_frame = ttk.LabelFrame(main_frame, text="4. Extraction Progress", padding="10")
        prog_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        pb_row = ttk.Frame(prog_frame)
        pb_row.pack(fill=tk.X, pady=(0, 6))

        self.progress_var = tk.DoubleVar(value=0.0)
        self.progress = ttk.Progressbar(pb_row, mode="determinate", maximum=100.0, variable=self.progress_var)
        self.progress.pack(side=tk.LEFT, fill=tk.X, expand=True)

        self.pct_label = ttk.Label(pb_row, text="0.0%", width=7, anchor=tk.E, font=("Segoe UI", 10, "bold"))
        self.pct_label.pack(side=tk.RIGHT, padx=(8, 0))

        log_container = ttk.Frame(prog_frame)
        log_container.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(log_container)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.log_text = tk.Text(
            log_container,
            height=5,
            state=tk.DISABLED,
            bg="#f8f9fa",
            font=("Consolas", 9),
            yscrollcommand=scrollbar.set
        )
        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.config(command=self.log_text.yview)

    def _on_sl_in_selected(self, event=None):
        self.sl_out_var.set(self.sl_in_var.get())
        self._refresh_lang_mapping_status()

    def _on_tl_in_selected(self, event=None):
        self.tl_out_var.set(self.tl_in_var.get())
        self._refresh_lang_mapping_status()

    def _refresh_lang_mapping_status(self):
        """Shows normalized detector language mapping in real time."""
        sl_in = self.sl_in_var.get().strip()
        tl_in = self.tl_in_var.get().strip()
        if not sl_in and not tl_in:
            return
        if not HAS_LINGUA:
            self.lang_status_lbl.config(
                text=f"TMX codes: {', '.join(self.detected_langs)} (Output codes are editable)",
                foreground="#2e7d32"
            )
            return

        sl_res = resolve_detector_language(sl_in, self.sl_out_var.get().strip())
        tl_res = resolve_detector_language(tl_in, self.tl_out_var.get().strip())
        sl_name = sl_res.name if sl_res else "UNMAPPED"
        tl_name = tl_res.name if tl_res else "UNMAPPED"
        color = "#2e7d32" if (sl_res and tl_res) else "#b26a00"
        self.lang_status_lbl.config(
            text=f"Normalized detector mapping: SL '{sl_in}' → {sl_name}  |  TL '{tl_in}' → {tl_name}",
            foreground=color
        )

    def _log(self, message: str):
        def append():
            self.log_text.config(state=tk.NORMAL)
            self.log_text.insert(tk.END, message + "\n")
            self.log_text.see(tk.END)
            self.log_text.config(state=tk.DISABLED)
        self.root.after(0, append)

    def _update_progress(self, pct: float):
        def update():
            clamped = max(0.0, min(100.0, pct))
            self.progress_var.set(clamped)
            self.pct_label.config(text=f"{clamped:.1f}%")
        self.root.after(0, update)

    def _browse_xliff(self):
        path = filedialog.askopenfilename(
            title="Select Project XLIFF File",
            filetypes=[
                ("XLIFF Files", "*.xliff"),
                ("XLF Files", "*.xlf"),
                ("SDLXLIFF Files", "*.sdlxliff"),
                ("All Files", "*.*"),
            ]
        )
        if path:
            self.xliff_var.set(path)
            if not self.tmx_out_var.get():
                base, _ = os.path.splitext(path)
                self.tmx_out_var.set(base + "_submemory.tmx")

    def _browse_tmx_in(self):
        path = filedialog.askopenfilename(
            title="Select Input TMX or TMX.GZ File",
            filetypes=[
                ("TMX Files", "*.tmx"),
                ("GZIP Compressed Files", "*.gz"),
                ("All Files", "*.*"),
            ]
        )
        if path:
            self.tmx_in_var.set(path)
            self._scan_tmx_languages_async(path)

    def _scan_tmx_languages_async(self, tmx_path: str):
        self.lang_status_lbl.config(text="Scanning TMX language codes...", foreground="#0052cc")
        self.sl_in_combo.set("")
        self.tl_in_combo.set("")
        self.sl_out_var.set("")
        self.tl_out_var.set("")

        def worker():
            langs = detect_tmx_languages(tmx_path)
            def apply_langs():
                self.detected_langs = langs
                self.sl_in_combo["values"] = langs
                self.tl_in_combo["values"] = langs

                if langs:
                    self.sl_in_var.set(langs[0])
                    self.sl_out_var.set(langs[0])
                    if len(langs) > 1:
                        self.tl_in_var.set(langs[1])
                        self.tl_out_var.set(langs[1])
                    else:
                        self.tl_in_var.set(langs[0])
                        self.tl_out_var.set(langs[0])
                    self._refresh_lang_mapping_status()
                else:
                    self.lang_status_lbl.config(
                        text="No xml:lang attributes found automatically. Check TMX structure.",
                        foreground="#c62828"
                    )
            self.root.after(0, apply_langs)

        threading.Thread(target=worker, daemon=True).start()

    def _browse_tmx_out(self):
        path = filedialog.asksaveasfilename(
            title="Save Sub-memory TMX As",
            defaultextension=".tmx",
            filetypes=[("TMX Files", "*.tmx"), ("All Files", "*.*")]
        )
        if path:
            self.tmx_out_var.set(path)

    def _start_process(self):
        xliff_path = self.xliff_var.get().strip()
        tmx_in_path = self.tmx_in_var.get().strip()
        tmx_out_path = self.tmx_out_var.get().strip()

        sl_in = self.sl_in_var.get().strip()
        tl_in = self.tl_in_var.get().strip()
        sl_out = self.sl_out_var.get().strip() or sl_in
        tl_out = self.tl_out_var.get().strip() or tl_in

        if not os.path.isfile(xliff_path):
            messagebox.showerror("Error", "Please select a valid XLIFF file.")
            return
        if not os.path.isfile(tmx_in_path):
            messagebox.showerror("Error", "Please select a valid input TMX file.")
            return
        if not tmx_out_path:
            messagebox.showerror("Error", "Please specify an output TMX file path.")
            return
        if not sl_in or not tl_in:
            messagebox.showerror("Error", "Please select both Input Source (SL) and Target (TL) language codes.")
            return
        if sl_in == tl_in:
            if not messagebox.askyesno("Warning", "Input SL and TL codes are identical. Do you want to continue anyway?"):
                return

        try:
            min_sim = float(self.sim_var.get())
            lang_conf = float(self.lang_conf_var.get())
            lang_margin = float(self.lang_margin_var.get())
            labse_sim = float(self.labse_sim_var.get())
            if not (1 <= min_sim <= 100 and 1 <= lang_conf <= 100 and 0 <= lang_margin <= 100 and 1 <= labse_sim <= 100):
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "All thresholds must be valid percentages (1–100).")
            return

        params = {
            "xliff_path": xliff_path,
            "tmx_in_path": tmx_in_path,
            "tmx_out_path": tmx_out_path,
            "sl_in": sl_in,
            "tl_in": tl_in,
            "sl_out": sl_out,
            "tl_out": tl_out,
            "min_sim": min_sim,
            "check_length_ratio": self.length_check_var.get(),
            "verify_lang": self.lang_verify_var.get() and HAS_LINGUA,
            "lang_conf": lang_conf / 100.0,
            "lang_margin": lang_margin / 100.0,
            "verify_labse": self.labse_verify_var.get() and HAS_LABSE,
            "labse_sim": labse_sim / 100.0,
            "verbose_ui": self.verbose_ui_var.get(),
        }

        self.is_running = True
        self.stop_event.clear()
        self.start_btn.config(state=tk.DISABLED)
        self.cancel_btn.config(state=tk.NORMAL)
        self._update_progress(0.0)

        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)

        thread = threading.Thread(target=self._run_extraction, args=(params,), daemon=True)
        thread.start()

    def _stop_process(self):
        if self.is_running:
            self.stop_event.set()
            self._log("Stopping process... please wait.")
            self.cancel_btn.config(state=tk.DISABLED)

    def _finish_ui(self):
        def reset():
            self.is_running = False
            self.start_btn.config(state=tk.NORMAL)
            self.cancel_btn.config(state=tk.DISABLED)
        self.root.after(0, reset)

    def _ensure_language_detector(self, expected_sl=None, expected_tl=None):
        """
        Builds a focused Lingua detector with expected SL/TL plus major world/European
        distractor languages.
        """
        if not HAS_LINGUA:
            return None

        target_langs = {
            Language.ENGLISH, Language.SPANISH, Language.FRENCH, Language.GERMAN,
            Language.ITALIAN, Language.PORTUGUESE, Language.RUSSIAN, Language.CHINESE,
            Language.JAPANESE, Language.ARABIC, Language.DUTCH, Language.POLISH,
        }
        if expected_sl is not None:
            target_langs.add(expected_sl)
        if expected_tl is not None:
            target_langs.add(expected_tl)

        key = frozenset(target_langs)
        if self._lang_detector is None or self._lang_detector_key != key:
            self._log(f"Initializing focused Lingua detector ({len(target_langs)} candidate languages)...")
            self._lang_detector = (
                LanguageDetectorBuilder.from_languages(*target_langs)
                .with_preloaded_language_models()
                .build()
            )
            self._lang_detector_key = key
        return self._lang_detector

    def _ensure_labse_model(self):
        """Lazily loads LaBSE SentenceTransformer model (compatible with local folder or HF cache)."""
        if self._labse_model is None and HAS_LABSE:
            local_model_dir = os.path.join(get_base_path(), "LaBSE")
            model_id = local_model_dir if os.path.isdir(local_model_dir) else "sentence-transformers/LaBSE"
            self._log(f"Loading LaBSE semantic model ({model_id})... (may take a few seconds the first time)")
            self._labse_model = SentenceTransformer(model_id)
            self._labse_model_name = model_id
        return self._labse_model

    def _evaluate_single_text_lang(self, detector, clean_alpha: str, expected_lang, min_conf: float, min_margin: float) -> tuple[bool, dict]:
        """
        Evaluates a single text against expected_lang.
        Passes if:
          1) expected_lang confidence >= min_conf, OR
          2) expected_lang is the #1 top prediction AND (top_conf - second_conf) >= min_margin.
        """
        info = {
            "top_lang": "N/A",
            "top_conf": 0.0,
            "second_lang": "N/A",
            "second_conf": 0.0,
            "exp_conf": 1.0,
            "margin": 0.0,
            "reason": "unmapped",
        }
        if expected_lang is None:
            return True, info

        conf_values = detector.compute_language_confidence_values(clean_alpha)
        if not conf_values:
            return False, info

        top_item = conf_values[0]
        info["top_lang"] = top_item.language.name
        info["top_conf"] = top_item.value

        if len(conf_values) > 1:
            info["second_lang"] = conf_values[1].language.name
            info["second_conf"] = conf_values[1].value

        exp_conf = 0.0
        for item in conf_values:
            if item.language == expected_lang:
                exp_conf = item.value
                break
        info["exp_conf"] = exp_conf

        is_top1 = (top_item.language == expected_lang)
        margin = (top_item.value - info["second_conf"]) if is_top1 else 0.0
        info["margin"] = margin

        if exp_conf >= min_conf:
            info["reason"] = "conf"
            return True, info

        if is_top1 and margin >= min_margin:
            info["reason"] = "margin"
            return True, info

        info["reason"] = "fail"
        return False, info

    def _evaluate_language_pair(
        self, sl_text: str, tl_text: str, expected_sl, expected_tl, min_conf: float, min_margin: float
    ) -> tuple[bool, dict]:
        """Evaluates both SL and TL texts using the confidence OR top-1 margin rule."""
        detector = self._lang_detector
        details = {"short_skip": False, "sl": None, "tl": None}
        if detector is None:
            return True, details

        sl_alpha = re.sub(r'\s+', ' ', PLACEABLE_RE.sub(" ", sl_text)).strip()
        tl_alpha = re.sub(r'\s+', ' ', PLACEABLE_RE.sub(" ", tl_text)).strip()

        if len(sl_alpha) < 10 or len(tl_alpha) < 10:
            details["short_skip"] = True
            return True, details

        sl_ok, sl_info = self._evaluate_single_text_lang(detector, sl_alpha, expected_sl, min_conf, min_margin)
        tl_ok, tl_info = self._evaluate_single_text_lang(detector, tl_alpha, expected_tl, min_conf, min_margin)

        details["sl"] = sl_info
        details["tl"] = tl_info
        return (sl_ok and tl_ok), details

    def _evaluate_labse_equivalence(self, sl_text: str, tl_text: str, min_cosine: float) -> tuple[bool, float]:
        """Computes LaBSE cosine similarity (0.0 to 1.0) between SL and TL segments."""
        model = self._labse_model
        if model is None:
            return True, 1.0
        embeddings = model.encode([sl_text, tl_text], convert_to_tensor=True, show_progress_bar=False)
        score = float(st_util.cos_sim(embeddings[0], embeddings[1]).item())
        return (score >= min_cosine), score

    def _run_extraction(self, p: dict):
        try:
            xliff_path = p["xliff_path"]
            tmx_in_path = p["tmx_in_path"]
            tmx_out_path = p["tmx_out_path"]
            sl_in = p["sl_in"]
            tl_in = p["tl_in"]
            sl_out = p["sl_out"]
            tl_out = p["tl_out"]
            min_sim = p["min_sim"]
            check_length_ratio = p["check_length_ratio"]
            verify_lang = p["verify_lang"]
            lang_conf = p["lang_conf"]
            lang_margin = p["lang_margin"]
            verify_labse = p["verify_labse"]
            labse_sim = p["labse_sim"]
            verbose_ui = p["verbose_ui"]

            base_out, _ = os.path.splitext(tmx_out_path)
            log_file_path = base_out + "_verification.log"

            expected_sl_lang = None
            expected_tl_lang = None

            if verify_lang:
                expected_sl_lang = resolve_detector_language(sl_in, sl_out)
                expected_tl_lang = resolve_detector_language(tl_in, tl_out)
                self._log(
                    f"Language verification mapping: SL '{sl_in}' -> {expected_sl_lang.name if expected_sl_lang else 'NONE'} | "
                    f"TL '{tl_in}' -> {expected_tl_lang.name if expected_tl_lang else 'NONE'}"
                )
                if expected_sl_lang is None or expected_tl_lang is None:
                    self._log(
                        "WARNING: One or both language codes could not be mapped to Lingua; "
                        "unmapped languages will not be filtered."
                    )
                self._ensure_language_detector(expected_sl_lang, expected_tl_lang)

            if verify_labse:
                self._ensure_labse_model()

            self._log("Reading, cleaning tags, and normalizing segments from XLIFF file...")
            xliff_entries = parse_xliff_segments(xliff_path)
            if not xliff_entries:
                self._log("WARNING: No valid multi-word source segments were found in the XLIFF file.")
                self._finish_ui()
                return

            self._log(f"Loaded {len(xliff_entries):,} unique normalized source segments from XLIFF.")

            xliff_index = []
            word_to_xliff_ids = defaultdict(set)
            for idx, entry in enumerate(xliff_entries):
                tokens = entry["tokens"]
                xliff_index.append((
                    tokens,
                    len(tokens),
                    Counter(tokens),
                    entry["clean_text"],
                    entry["placeables"],
                ))
                for tok in set(tokens):
                    if tok != "__pl__":
                        word_to_xliff_ids[tok].add(idx)

            sl_in_lower = sl_in.lower()
            tl_in_lower = tl_in.lower()
            min_ratio_fraction = min_sim / 100.0
            probe_threshold = min(min_sim, 25.0)
            probe_ratio_fraction = probe_threshold / 100.0

            total_file_bytes = os.path.getsize(tmx_in_path)
            compressed = is_gzip_file(tmx_in_path)
            total_tus = 0
            matched_tus = 0
            rejected_ratio = 0
            rejected_lang = 0
            rejected_labse = 0
            corrupt_tus = 0
            ui_detail_lines = 0
            seen_pairs = set()

            best_overall_sim = 0.0
            best_sample = ("", "")

            fmt_label = "compressed TMX (.gz)" if compressed else "TMX"
            self._log(f"Scanning {fmt_label} ({sl_in} -> {tl_in}) with word similarity >= {min_sim}%...")
            self._log(f"Detailed verification log file: {log_file_path}")

            def on_progress(pct, count):
                self._update_progress(pct)
                if count % 100000 == 0:
                    self._log(f"Scanned {count:,} units ({pct:.1f}%) — {matched_tus:,} accepted matches")

            with (
                open(tmx_in_path, "rb") as raw_in_f,
                open(tmx_out_path, "w", encoding="utf-8") as out_f,
                open(log_file_path, "w", encoding="utf-8") as vlog_f,
            ):
                decompressed_stream = gzip.GzipFile(fileobj=raw_in_f, mode="rb") if compressed else raw_in_f

                vlog_f.write("=== MTUOC-TMX-selector Verification Log ===\n")
                vlog_f.write(f"Input TMX: {tmx_in_path}\n")
                vlog_f.write(f"Input XLIFF: {xliff_path}\n")
                vlog_f.write(f"SL: {sl_in} (Expected: {expected_sl_lang.name if expected_sl_lang else 'NONE'})\n")
                vlog_f.write(f"TL: {tl_in} (Expected: {expected_tl_lang.name if expected_tl_lang else 'NONE'})\n")
                vlog_f.write(f"Lang Rule: Confidence >= {lang_conf*100:.1f}% OR (Top-1 == Expected AND Margin >= {lang_margin*100:.1f}%)\n")
                vlog_f.write(f"Min Word Similarity: {min_sim:.1f}% | Min LaBSE Similarity: {labse_sim*100:.1f}%\n")
                vlog_f.write("=" * 80 + "\n\n")

                try:
                    out_f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
                    out_f.write('<!DOCTYPE tmx SYSTEM "tmx14.dtd">\n')
                    out_f.write('<tmx version="1.4">\n')
                    out_f.write(
                        f'  <header creationtool="MTUOC-TMX-selector" creationtoolversion="1.4" '
                        f'segtype="sentence" o-tmf="UTF-8" adminlang="en" srclang="{escape(sl_out)}" datatype="PlainText"/>\n'
                    )
                    out_f.write('  <body>\n')

                    for elem, is_bad in iter_tu_elements(
                        decompressed_stream,
                        raw_file=raw_in_f,
                        total_bytes=total_file_bytes,
                        progress_cb=on_progress,
                        stop_event=self.stop_event
                    ):
                        if self.stop_event.is_set():
                            self._log("Process cancelled by user.")
                            break

                        total_tus += 1
                        if is_bad or elem is None:
                            corrupt_tus += 1
                            continue

                        src_clean = None
                        tgt_clean = None

                        for tuv in elem:
                            tuv_tag = tuv.tag.split('}')[-1] if '}' in tuv.tag else tuv.tag
                            if tuv_tag == "tuv":
                                lang_attr = (tuv.attrib.get(XML_LANG) or tuv.attrib.get("lang") or "").lower()
                                if lang_attr == sl_in_lower:
                                    for seg_el in tuv:
                                        if (seg_el.tag.split('}')[-1]) == "seg":
                                            src_clean = extract_clean_text(seg_el)
                                elif lang_attr == tl_in_lower:
                                    for seg_el in tuv:
                                        if (seg_el.tag.split('}')[-1]) == "seg":
                                            tgt_clean = extract_clean_text(seg_el)

                        if src_clean and tgt_clean:
                            if check_length_ratio and len(src_clean) > 0 and len(tgt_clean) > 0:
                                len_ratio = max(len(src_clean), len(tgt_clean)) / min(len(src_clean), len(tgt_clean))
                                if len_ratio > 3.0 and max(len(src_clean), len(tgt_clean)) > 15:
                                    rejected_ratio += 1
                                    continue

                            src_tokens, tmx_sl_placeables = normalize_and_tokenize(src_clean)
                            src_tok_len = len(src_tokens)

                            if src_tok_len >= 2:
                                candidate_ids = set()
                                for tok in set(src_tokens):
                                    if tok != "__pl__" and tok in word_to_xliff_ids:
                                        candidate_ids.update(word_to_xliff_ids[tok])

                                if candidate_ids:
                                    src_counter = Counter(src_tokens)
                                    active_fraction = min_ratio_fraction if matched_tus > 0 else probe_ratio_fraction
                                    active_threshold = min_sim if matched_tus > 0 else probe_threshold

                                    matching_xliff_candidates = []
                                    best_cand_sim = 0.0

                                    for cid in candidate_ids:
                                        x_tokens, x_tok_len, x_counter, x_clean_text, x_placeables = xliff_index[cid]
                                        max_len = max(src_tok_len, x_tok_len)
                                        min_len = min(src_tok_len, x_tok_len)

                                        if (min_len / max_len) < active_fraction:
                                            continue

                                        common_count = sum((src_counter & x_counter).values())
                                        if (common_count / max_len) < active_fraction:
                                            continue

                                        sim = compute_word_similarity(src_tokens, x_tokens, active_threshold)
                                        if sim > best_overall_sim:
                                            best_overall_sim = sim
                                            best_sample = (src_clean, x_clean_text)

                                        if sim >= min_sim:
                                            matching_xliff_candidates.append((x_clean_text, x_placeables))
                                            if sim > best_cand_sim:
                                                best_cand_sim = sim

                                    if matching_xliff_candidates:
                                        status = "ACCEPTED"
                                        lang_info_str = "LangCheck: OFF"
                                        labse_info_str = "LaBSE: OFF"

                                        # 5. Language Identification Filter (Confidence OR Top-1 Margin)
                                        if verify_lang:
                                            lang_ok, l_det = self._evaluate_language_pair(
                                                src_clean, tgt_clean, expected_sl_lang, expected_tl_lang, lang_conf, lang_margin
                                            )
                                            if l_det["short_skip"]:
                                                lang_info_str = "LangCheck: SKIPPED (<10 chars)"
                                            else:
                                                sl_i = l_det["sl"]
                                                tl_i = l_det["tl"]
                                                lang_info_str = (
                                                    f"SL_det={sl_i['top_lang']}({sl_i['top_conf']*100:.1f}%, 2nd:{sl_i['second_lang']} {sl_i['second_conf']*100:.1f}%, margin:+{sl_i['margin']*100:.1f}%) | "
                                                    f"TL_det={tl_i['top_lang']}({tl_i['top_conf']*100:.1f}%, 2nd:{tl_i['second_lang']} {tl_i['second_conf']*100:.1f}%, margin:+{tl_i['margin']*100:.1f}%)"
                                                )
                                            if not lang_ok:
                                                status = "REJECTED_LANG"
                                                rejected_lang += 1

                                        # 6. LaBSE Bilingual Semantic Equivalence Filter
                                        if status == "ACCEPTED" and verify_labse:
                                            labse_ok, labse_score = self._evaluate_labse_equivalence(
                                                src_clean, tgt_clean, labse_sim
                                            )
                                            labse_info_str = f"LaBSE={labse_score*100:.1f}% ({labse_score:.3f})"
                                            if not labse_ok:
                                                status = "REJECTED_LABSE"
                                                rejected_labse += 1

                                        log_entry = (
                                            f"[{status}] TU #{total_tus:,} | WordSim={best_cand_sim:.1f}% | {lang_info_str} | {labse_info_str}\n"
                                            f"  SL: {src_clean}\n"
                                            f"  TL: {tgt_clean}\n\n"
                                        )
                                        vlog_f.write(log_entry)

                                        if verbose_ui and ui_detail_lines < 150:
                                            ui_detail_lines += 1
                                            self._log(
                                                f"[{status}] WordSim={best_cand_sim:.1f}% | {lang_info_str} | {labse_info_str}\n"
                                                f"   SL: {src_clean[:85]}\n"
                                                f"   TL: {tgt_clean[:85]}"
                                            )
                                            if ui_detail_lines == 150:
                                                self._log("... (UI detail limit reached; see _verification.log for all entries) ...")

                                        if status != "ACCEPTED":
                                            continue

                                        for x_clean_text, x_placeables in matching_xliff_candidates:
                                            out_sl_text = x_clean_text
                                            out_tl_text = transfer_placeables_to_target(
                                                x_placeables,
                                                tmx_sl_placeables,
                                                tgt_clean
                                            )

                                            pair_key = (out_sl_text, out_tl_text)
                                            if pair_key not in seen_pairs:
                                                seen_pairs.add(pair_key)
                                                matched_tus += 1
                                                out_f.write('    <tu>\n')
                                                out_f.write(f'      <tuv xml:lang="{escape(sl_out)}"><seg>{escape(out_sl_text)}</seg></tuv>\n')
                                                out_f.write(f'      <tuv xml:lang="{escape(tl_out)}"><seg>{escape(out_tl_text)}</seg></tuv>\n')
                                                out_f.write('    </tu>\n')

                    out_f.write('  </body>\n')
                    out_f.write('</tmx>\n')
                finally:
                    if compressed:
                        decompressed_stream.close()

            if not self.stop_event.is_set():
                self._update_progress(100.0)
                self._log("-" * 60)
                self._log("EXTRACTION COMPLETED SUCCESSFULLY!")
                self._log(f"Total TUs scanned in TMX: {total_tus:,}")
                if corrupt_tus > 0:
                    self._log(f"Corrupted/malformed TUs skipped safely: {corrupt_tus:,}")
                if check_length_ratio:
                    self._log(f"Rejected by SL/TL length ratio (> 3:1): {rejected_ratio:,}")
                if verify_lang:
                    self._log(f"Rejected by language detection: {rejected_lang:,}")
                if verify_labse:
                    self._log(f"Rejected by LaBSE translation check (< {labse_sim*100:.0f}%): {rejected_labse:,}")
                self._log(f"Unique verified matching TUs saved: {matched_tus:,}")

                if matched_tus == 0:
                    self._log("-" * 60)
                    if best_overall_sim > 0:
                        self._log(f"Highest fuzzy similarity found in TMX: {best_overall_sim:.1f}%")
                        self._log(f"  TMX  : {best_sample[0][:90]}")
                        self._log(f"  XLIFF: {best_sample[1][:90]}")
                    else:
                        self._log("Highest fuzzy similarity found in TMX: < 25.0% (no close candidates found)")

                self._log(f"Output TMX saved to: {tmx_out_path}")
                self._log(f"Verification log saved to: {log_file_path}")
                saved_count = matched_tus
                self.root.after(
                    0,
                    lambda: messagebox.showinfo("Completed", f"Extraction finished!\n{saved_count:,} verified segments saved.")
                )

        except Exception as e:
            err_msg = str(e)
            self._log(f"ERROR: {err_msg}")
            self.root.after(0, lambda msg=err_msg: messagebox.showerror("Processing Error", msg))
        finally:
            self._finish_ui()


if __name__ == "__main__":
    multiprocessing.freeze_support()
    root = tk.Tk()
    app = MTUOCTMXSelectorApp(root)
    root.mainloop()
