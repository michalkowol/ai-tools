#!/usr/bin/env python3
"""Add English or Spanish words to an Anki deck as two-way notes (word -> PL and PL -> word cards), with a
recording of the word, the Polish translation and both examples.

Subcommands:
  config                                  show the settings, or what was detected when there are none yet
  config set KEY=VALUE...                 write the settings (keys: profile, notetype, translation_voice,
                                          fields.<role>, <lang>.deck, <lang>.voice)
  dupes   [--lang L] WORD...              list words that already exist in the deck of the language
  prepare [--lang L] NOTES_JSON WORK_DIR  fetch IPA and audio: the word (en: Cambridge US, diki US, TTS;
                                          es: TTS) and TTS of the translation and both examples
  write   WORK_DIR/prepared.json          back up the collection and add the notes (Anki must be closed)

L is en (default) or es. Settings: anki-add-words.toml in the Anki2 folder (the working directory when it holds
prefs21.db, else the default folder of the OS), written only by `config set`. Every other command stops with exit
code 5 (`not_configured`) while the file is missing and with exit code 8 (`settings_outdated`) while it has the
format of anki-add-words before mk 5.0.0.
"""
import hashlib
import html
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime

CONFIG_NAME = "anki-add-words.toml"
# Note fields by role; the default note type has exactly these fields, in this order.
FIELD_ROLES = ("word", "word_audio", "ipa", "translation", "translation_audio", "example", "example_audio",
               "example_translation", "example_translation_audio")
TEXT_ROLES = ("word", "ipa", "translation", "example", "example_translation")
AUDIO_ROLES = ("word_audio", "translation_audio", "example_audio", "example_translation_audio")
OLD_ROLES = ("audio", "example_en", "example_pl")  # roles of the settings before mk 5.0.0
TOP_KEYS = ("profile", "notetype", "translation_voice")
LANGS = ("en", "es")
LANG_KEYS = ("deck", "voice")
DEFAULTS = {
    "profile": "User 1",
    "notetype": "anki-add-words",
    "translation_voice": "pl-PL-ZofiaNeural",
    "fields": {"word": "Word", "word_audio": "Word Audio", "ipa": "IPA", "translation": "Translation",
               "translation_audio": "Translation Audio", "example": "Example", "example_audio": "Example Audio",
               "example_translation": "Example Translation",
               "example_translation_audio": "Example Translation Audio"},
    "en": {"deck": "English", "voice": "en-US-AriaNeural"},
    "es": {"deck": "Spanish", "voice": "es-MX-DaliaNeural"},
}
WINDOWS = sys.platform.startswith("win")

# Set from the config file by use_settings() before any command but `config`.
ANKI2 = PROFILE = COLLECTION = DECK = NOTETYPE = LANG = VOICE = TRANSLATION_VOICE = ""
FIELDS: dict = {}


def default_anki2_dirs():
    """The working directory, then the default Anki2 folder of the OS."""
    dirs = [os.getcwd()]
    if sys.platform == "darwin":
        dirs.append(os.path.expanduser("~/Library/Application Support/Anki2"))
    elif WINDOWS:
        dirs.append(os.path.join(os.environ.get("APPDATA", ""), "Anki2"))
    else:
        dirs.append(os.path.expanduser("~/.local/share/Anki2"))
    return dirs


def detect_anki2():
    for d in default_anki2_dirs():
        if os.path.exists(os.path.join(d, "prefs21.db")):
            return os.path.abspath(d)
    return ""


# ---------- settings ----------

def _toml_value(raw):
    raw = raw.strip()
    if raw.startswith("'") and raw.endswith("'"):
        return raw[1:-1]
    return json.loads(raw)  # basic strings: the format `config set` writes


def config_path(anki2):
    return os.path.join(anki2, CONFIG_NAME)


def read_config(anki2):
    """The settings file of the Anki2 folder as a dict, or None when it does not exist. Reads the subset of TOML
    that `config set` writes (string keys, a few tables), so it needs no tomllib on older Pythons."""
    cfg_file = config_path(anki2)
    if not os.path.exists(cfg_file):
        return None
    data: dict = {}
    table = data
    with open(cfg_file, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("[") and line.endswith("]"):
                table = data.setdefault(line[1:-1].strip(), {})
                continue
            key, sep, value = line.partition("=")
            if not sep:
                raise SystemExit(f"[anki-add-words] {cfg_file}:{n}: expected key = \"value\"")
            try:
                table[key.strip()] = _toml_value(value)
            except ValueError:
                raise SystemExit(f"[anki-add-words] {cfg_file}:{n}: the value must be a quoted string")
    return data


def outdated(cfg):
    """True for a settings file written before mk 5.0.0: one deck on top, the old field roles."""
    return bool(cfg) and ("deck" in cfg or any(r in (cfg.get("fields") or {}) for r in OLD_ROLES))


def merged(cfg):
    cfg = cfg or {}
    table = lambda name, keys: {k: v for k, v in (cfg.get(name) or {}).items() if k in keys and isinstance(v, str)}
    out = {k: cfg[k] if isinstance(cfg.get(k), str) else DEFAULTS[k] for k in TOP_KEYS}
    # the field names of an outdated file belong to the old note type, so they are dropped
    out["fields"] = {**DEFAULTS["fields"], **({} if outdated(cfg) else table("fields", FIELD_ROLES))}
    for lang in LANGS:
        out[lang] = {**DEFAULTS[lang], **table(lang, LANG_KEYS)}
    if isinstance(cfg.get("deck"), str) and "deck" not in (cfg.get("en") or {}):
        out["en"]["deck"] = cfg["deck"]  # the one deck of the old format is the English deck
    return out


def write_config(anki2, cfg):
    cfg_file = config_path(anki2)
    q = lambda v: json.dumps(v, ensure_ascii=False)
    lines = ["# anki-add-words settings, written by `anki_add.py config set`."]
    lines += [f"{k} = {q(cfg[k])}" for k in TOP_KEYS]
    lines += ["", "[fields]"] + [f"{r} = {q(cfg['fields'][r])}" for r in FIELD_ROLES]
    for lang in LANGS:
        lines += ["", f"[{lang}]"] + [f"{k} = {q(cfg[lang][k])}" for k in LANG_KEYS]
    tmp = cfg_file + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(tmp, cfg_file)


def use_settings(lang):
    global ANKI2, PROFILE, COLLECTION, DECK, NOTETYPE, FIELDS, LANG, VOICE, TRANSLATION_VOICE
    ANKI2 = detect_anki2()
    if not ANKI2:
        print(json.dumps({"error": "anki2_not_found", "searched": default_anki2_dirs(),
                          "message": "run the command from the Anki2 folder (the one with prefs21.db)"}))
        sys.exit(7)
    cfg = read_config(ANKI2)
    if cfg is None:
        print(json.dumps({"error": "not_configured",
                          "message": f"{config_path(ANKI2)} is missing: run config, then config set"}))
        sys.exit(5)
    if outdated(cfg):
        print(json.dumps({"error": "settings_outdated",
                          "message": f"{config_path(ANKI2)} has the format of anki-add-words before mk 5.0.0: "
                                     "run config, then config set"}))
        sys.exit(8)
    if lang not in LANGS:
        raise SystemExit(f"[anki-add-words] Unknown language {lang!r}: one of {', '.join(LANGS)}")
    cfg = merged(cfg)
    PROFILE, NOTETYPE, FIELDS = cfg["profile"], cfg["notetype"], cfg["fields"]
    LANG, DECK, VOICE, TRANSLATION_VOICE = lang, cfg[lang]["deck"], cfg[lang]["voice"], cfg["translation_voice"]
    COLLECTION = os.path.join(ANKI2, PROFILE, "collection.anki2")
    if not os.path.exists(COLLECTION):
        raise SystemExit(f"[anki-add-words] No collection for profile {PROFILE!r} in {ANKI2}: set profile with config set")


UA = "Mozilla/5.0"
CAMBRIDGE = "https://dictionary.cambridge.org"
DIKI = "https://www.diki.pl"
CACHE = os.path.expanduser("~/.cache/anki-add-words")

PLACEHOLDERS = r"\b(somebody|someone|something|sb|sth|one's|someone's|ones|your|its|it)\b"
PRONOUNS = r"\b(somebody|someone|something|sb|sth|one's|someone's|your|its|it|a|an|the|to|be|not|have|ones)\b"


def log(msg):
    print(f"[anki-add-words] {msg}", file=sys.stderr)


# ---------- environment ----------

def anki_version():
    con = sqlite3.connect(f"file:{os.path.join(ANKI2, 'prefs21.db')}?mode=ro&immutable=1", uri=True)
    import pickle
    data = con.execute("select cast(data as blob) from profiles where name='_global'").fetchone()[0]
    v = pickle.loads(data)["last_run_version"]
    if v < 230000:
        raise SystemExit(f"[anki-add-words] Unsupported Anki version code {v}")
    return f"{v // 10000}.{(v // 100) % 100}.{v % 100}"


def venv_bin(venv, name):
    """A program inside a venv: Scripts\\<name>.exe on Windows, bin/<name> elsewhere."""
    return os.path.join(venv, "Scripts", name + ".exe") if WINDOWS else os.path.join(venv, "bin", name)


def ensure_venv():
    """Re-run inside a venv with the anki library matching the desktop Anki version."""
    version = anki_version()
    venv = os.path.join(CACHE, f"venv-anki-{version}")
    py = venv_bin(venv, "python")
    if os.path.realpath(sys.prefix) == os.path.realpath(venv):
        return
    if not os.path.exists(py):
        log(f"Creating venv for anki=={version} in {venv}")
        subprocess.run([sys.executable, "-m", "venv", venv], check=True)
        subprocess.run([py, "-m", "pip", "-q", "install", f"anki=={version}", "edge-tts"], check=True)
    args = [py, os.path.abspath(__file__)] + sys.argv[1:]
    if WINDOWS:  # execv does not replace the process on Windows
        sys.exit(subprocess.call(args))
    os.execv(py, args)


# ---------- helpers ----------

def plain(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def norm(s):
    s = plain(s).lower().replace("’", "'")
    s = re.sub(r"\(.*?\)", "", s)
    s = re.sub(PRONOUNS, " ", s)
    s = re.sub(r"[^a-z' ]", " ", s.replace("-", " "))
    return " ".join(s.split())


def strict(s):
    """Words of a phrase without placeholders like somebody/something/it; used to match recording file names."""
    s = plain(s).lower().replace("’", "'").replace("-", " ").replace("_", " ")
    s = re.sub(r"\(.*?\)", "", s)
    s = re.sub(PLACEHOLDERS, " ", s)
    s = re.sub(r"[^a-z' ]", " ", s)
    return " ".join(s.split())


def covers_phrase(mp3_url, phrase):
    """A recording counts for a multi-word phrase only when its file name is the whole phrase."""
    if len(lookup_text(phrase).split()) < 2:
        return True
    name = re.sub(r"\d+$", "", os.path.basename(mp3_url)[:-4].rstrip("_"))
    return strict(name) == strict(lookup_text(phrase))


def cambridge_covers_phrase(mp3_path, ipa, phrase):
    """Cambridge shows the head word's pronunciation on phrase pages (e.g. pull.mp3 for "pull off").
    Accept it for a phrase only when the file is named after the whole phrase, or when it is a coded
    compound recording (digits in the name) whose IPA has more than one stressed part."""
    if not mp3_path:
        return False
    name = os.path.basename(mp3_path)[:-4]
    if not re.search(r"\d", name):
        return covers_phrase(mp3_path, phrase)
    return len(re.findall(r"[ˈˌ]", ipa)) >= 2 or " " in ipa.strip("/")


def lookup_text(word):
    """Word without notes in brackets, only the first variant."""
    t = re.sub(r"\(.*?\)", "", plain(word)).split(";")[0]
    t = t.split(" / ")[0] if " / " in t else re.sub(r"(?<=[A-Za-z])/[A-Za-z]\S*", "", t)
    return t.replace("…", "").strip(" ,")


def fetch(url, binary=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
            return r.geturl(), (body if binary else body.decode("utf-8", "ignore")), r.headers.get_content_type()
    except Exception as e:
        log(f"Fetch failed {url}: {e}")
        return url, None, None
    finally:
        time.sleep(0.3)


def is_mp3(data):
    return bool(data) and len(data) > 1500 and (data[:3] == b"ID3" or (data[0] == 0xFF and data[1] & 0xE0 == 0xE0))


def download_mp3(url, path):
    _, data, _ = fetch(url, binary=True)
    if is_mp3(data):
        with open(path, "wb") as f:
            f.write(data)
        return True
    return False


def slug(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")[:60]


# ---------- pronunciation sources ----------

def cambridge(word):
    w = lookup_text(word).lower()
    variants = [w, re.sub(r"\bsomebody\b|\bsomeone\b", "sb", re.sub(r"\bsomething\b", "sth", w))]
    for s in dict.fromkeys(v.replace(" ", "-") for v in variants):
        url, page, _ = fetch(f"{CAMBRIDGE}/dictionary/english/{urllib.parse.quote(s)}")
        if not page or url.split("?")[0].rstrip("/").endswith("/dictionary/english"):
            continue
        t = re.search(r"<title>([^<|]+?)(?:\s*\|[^<]*)?\s*-\s*Cambridge", page)
        hw = t.group(1).strip() if t else ""
        nw, nh = norm(w), norm(hw.replace("/", " "))
        same = nw == nh or (len(nw.split()) == 1 and len(nh.split()) == 1
                            and nw.startswith(nh[:max(3, len(nh) - 2)]) and abs(len(nw) - len(nh)) <= 3)
        if not same:
            return None
        out = {"url": url.split("?")[0], "ipa": "", "mp3": ""}
        i = page.find('class="us dpron-i')
        if i > 0:
            chunk = page[i:i + 2500]
            m = re.search(r'src="(/media/english/us_pron/[^"]+\.mp3)"', chunk)
            p = re.search(r'<span class="pron dpron">/(.*?)/</span>', chunk, re.S)
            ipa = "/" + re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]+>", "", p.group(1)))).strip() + "/" if p else ""
            if len(lookup_text(word).split()) < 2 or cambridge_covers_phrase(m.group(1) if m else "", ipa, word):
                out["ipa"] = ipa
                if m:
                    out["mp3"] = CAMBRIDGE + m.group(1)
        return out
    return None


def diki_candidates(word):
    w = lookup_text(word).lower().replace("’", "'")
    base = re.sub(r"\s+", "_", w)
    out = [base]
    for a, b in [("somebody", "someone"), ("sb", "somebody"), ("sth", "something"), ("one's", "your")]:
        if re.search(rf"\b{a}\b", w):
            out.append(re.sub(r"\s+", "_", re.sub(rf"\b{a}\b", b, w)))
    return list(dict.fromkeys(out))


def diki_entry(word):
    """US recording of the diki entry whose headword matches the whole phrase: {'us': url}."""
    q = lookup_text(word)
    _, page, _ = fetch(f"{DIKI}/slownik-angielskiego?q={urllib.parse.quote_plus(q)}")
    found = {}
    for m in re.finditer(r'<div class="hws">(.*?)</h1>', page or "", re.S):
        blk = m.group(1)
        for hw in re.findall(r'<span class="hw">\s*<a[^>]*>(.*?)</a>', blk, re.S):
            if norm(hw) != norm(q):
                continue
            for region, prefix in (("us", "/images-common/en-ame/"),):
                a = re.search(rf'data-audio-url="({re.escape(prefix)}[^"]+\.mp3)"', blk)
                if a and region not in found:
                    if covers_phrase(a.group(1), q):  # whole phrase only, never a single word of it
                        found[region] = DIKI + a.group(1)
    return found


def tts(text, voice, work, kind):
    """A TTS recording of the plain text, or None when edge-tts gives no mp3."""
    text = plain(text)
    if not text:
        return None
    digest = hashlib.sha1(f"{voice}\n{text}".encode()).hexdigest()[:8]
    fn = f"tts_{kind}_{slug(text)[:40] or 'text'}_{digest}.mp3"
    path = os.path.join(work, fn)
    tool = venv_bin(sys.prefix, "edge-tts")
    subprocess.run([tool, "--voice", voice, "--text", text, "--write-media", path], capture_output=True)
    if os.path.exists(path) and is_mp3(open(path, "rb").read()):
        return fn
    log(f"No TTS for {text!r} ({voice})")
    return None


def get_word_audio(word, work):
    """English: Cambridge US, then diki US, then TTS; Spanish: TTS. Returns (file, tags, cambridge_entry)."""
    if LANG != "en":
        fn = tts(lookup_text(word), VOICE, work, f"{LANG}_word")
        return fn, (["tts-audio"] if fn else None), None
    entry = cambridge(word)
    if entry and entry["mp3"]:
        fn = "cambridge_us_" + os.path.basename(entry["mp3"])
        if download_mp3(entry["mp3"], os.path.join(work, fn)):
            return fn, None, entry
    for s in diki_candidates(word):
        url = f"{DIKI}/images-common/en-ame/mp3/{s}.mp3"
        fn = f"diki_us_{s}.mp3"
        if download_mp3(url, os.path.join(work, fn)):
            return fn, ["diki-audio"], entry
    url = diki_entry(word).get("us")
    if url:
        fn = f"diki_us_{os.path.basename(url)}"
        if download_mp3(url, os.path.join(work, fn)):
            return fn, ["diki-audio"], entry
    fn = tts(lookup_text(word), VOICE, work, "en_word")
    if fn:
        return fn, ["tts-audio"], entry
    log(f"No audio for {word!r}")
    return None, None, entry


# ---------- collection access ----------

def read_only_collection(path=None):
    """Read-only, immutable connection: creates no -wal/-shm files next to the collection."""
    con = sqlite3.connect(f"file:{urllib.parse.quote(path or COLLECTION)}?mode=ro&immutable=1", uri=True)
    con.create_collation("unicase", lambda a, b: (a.lower() > b.lower()) - (a.lower() < b.lower()))
    return con


def deck_name(raw):
    return raw.replace("\x1f", "::")


def word_ords(db):
    """Note type id -> position of its word field: the configured field in the configured type, else the first."""
    ords = {}
    for ntid, ntname in db("select id, name from notetypes"):
        if ntname == NOTETYPE:
            for (o,) in db("select ord from fields where ntid=? and name=?", (ntid, FIELDS["word"])):
                ords[ntid] = o
    return ords


def deck_words(db, did):
    ords = word_ords(db)
    rows = db("select mid, flds from notes where id in (select nid from cards where did=?)", (did,))
    words = set()
    for mid, flds in rows:
        parts = flds.split("\x1f")
        o = ords.get(mid, 0)
        words.add(plain(parts[o] if o < len(parts) else "").lower())
    return words


def existing_words():
    """Words already in the deck; a deck that does not exist yet is empty."""
    con = read_only_collection()
    db = lambda sql, args=(): con.execute(sql, args).fetchall()
    dids = [i for i, n in db("select id, name from decks") if deck_name(n) == DECK]
    return deck_words(db, dids[0]) if dids else set()


def describe_collection(path):
    """Decks and note types (with their fields) of one collection, for `config`."""
    con = read_only_collection(path)
    decks = sorted(deck_name(n) for (n,) in con.execute("select name from decks"))
    types = {}
    for ntid, name in con.execute("select id, name from notetypes").fetchall():
        types[name] = [f for (f,) in con.execute("select name from fields where ntid=? order by ord", (ntid,))]
    return {"decks": decks, "notetypes": types}


def anki_is_open():
    return os.path.exists(COLLECTION + "-wal")


# ---------- commands ----------

def cmd_config(args):
    anki2 = detect_anki2()
    if args[:1] == ["set"] and not anki2:
        print(json.dumps({"error": "anki2_not_found", "searched": default_anki2_dirs(),
                          "message": "run the command from the Anki2 folder (the one with prefs21.db)"}))
        sys.exit(7)
    cfg = read_config(anki2) if anki2 else None
    if args[:1] == ["set"]:
        settings = merged(cfg)
        for pair in args[1:]:
            key, sep, value = pair.partition("=")
            if not sep:
                raise SystemExit(f"[anki-add-words] Expected KEY=VALUE, got {pair!r}")
            table, dot, sub = key.partition(".")
            if table == "fields" and dot:
                if sub not in FIELD_ROLES:
                    raise SystemExit(f"[anki-add-words] Unknown field role {sub!r}: one of {', '.join(FIELD_ROLES)}")
                settings["fields"][sub] = value
            elif table in LANGS and dot:
                if sub not in LANG_KEYS:
                    raise SystemExit(f"[anki-add-words] Unknown key {key!r}: {table}.deck or {table}.voice")
                settings[table][sub] = value
            elif key in TOP_KEYS:
                settings[key] = value
            else:
                raise SystemExit(f"[anki-add-words] Unknown key {key!r}")
        write_config(anki2, settings)
        cfg = read_config(anki2)
    settings = merged(cfg)
    profiles = {}
    if anki2:
        for name in sorted(os.listdir(anki2)):
            path = os.path.join(anki2, name, "collection.anki2")
            if os.path.isfile(path):
                try:
                    profiles[name] = describe_collection(path)
                except sqlite3.Error as e:
                    profiles[name] = {"error": str(e)}
    print(json.dumps({
        "file": config_path(anki2) if anki2 else "", "configured": cfg is not None,
        "outdated": outdated(cfg), "settings": settings,
        "detected": {"anki2_dir": anki2, "searched": [] if anki2 else default_anki2_dirs(), "profiles": profiles},
    }, ensure_ascii=False, indent=1))


def cmd_dupes(words):
    have = existing_words()
    print(json.dumps({"duplicates": [w for w in words if plain(w).lower() in have],
                      "new": [w for w in words if plain(w).lower() not in have]}, ensure_ascii=False, indent=1))


def cmd_prepare(notes_json, work):
    os.makedirs(work, exist_ok=True)
    notes = json.load(open(notes_json, encoding="utf-8"))
    have = existing_words()
    out, skipped, no_audio = [], [], []
    for n in notes:
        if plain(n["word"]).lower() in have:
            skipped.append(n["word"])
            continue
        fn, tags, entry = get_word_audio(n["word"], work)
        ipa = ((entry or {}).get("ipa") or n.get("ipa", "")) if LANG == "en" else ""  # no IPA for Spanish
        note = {"word": n["word"], "ipa": ipa, "translation": n["translation"], "example": n["example"],
                "example_translation": n["example_translation"], "word_audio": fn or "",
                "translation_audio": tts(n["translation"], TRANSLATION_VOICE, work, "pl_translation") or "",
                "example_audio": tts(n["example"], VOICE, work, f"{LANG}_example") or "",
                "example_translation_audio": tts(n["example_translation"], TRANSLATION_VOICE, work, "pl_example") or "",
                "tags": tags or [], "ipa_source": "cambridge" if (entry or {}).get("ipa") else ("agent" if ipa else "")}
        out.append(note)
        missing = [r for r in AUDIO_ROLES if not note[r]]
        if missing:
            no_audio.append({"word": n["word"], "missing": missing})
        log(f"{n['word']}: word_audio={fn} tags={tags} ipa={ipa}")
    with open(os.path.join(work, "prepared.json"), "w", encoding="utf-8") as f:
        json.dump({"lang": LANG, "notes": out, "skipped": skipped}, f, ensure_ascii=False, indent=1)
    print(json.dumps({"lang": LANG, "prepared": len(out), "skipped_duplicates": skipped, "missing_audio": no_audio,
                      "file": os.path.join(work, "prepared.json")}, ensure_ascii=False))


def create_notetype(col):
    """The default note type: the nine fields and two cards, word -> translation and translation -> word. Each side
    shows its texts with their recordings; {{FrontSide}} does not replay the front audio, so the back plays only
    its own texts."""
    mm = col.models
    m = mm.new(NOTETYPE)
    for role in FIELD_ROLES:
        mm.add_field(m, mm.new_field(FIELDS[role]))
    f = lambda role, cls: f'<div class="{cls}">{{{{{FIELDS[role]}}}}}</div>'
    a = lambda role: "{{" + FIELDS[role] + "}}"
    word = "\n".join([f("word", "word"), f("ipa", "ipa"), a("word_audio"), f("example", "example"), a("example_audio")])
    tr = "\n".join([f("translation", "translation"), a("translation_audio"), f("example_translation", "example"),
                    a("example_translation_audio")])
    for name, front, back in (("Word → Translation", word, tr), ("Translation → Word", tr, word)):
        t = mm.new_template(name)
        t["qfmt"] = front
        t["afmt"] = "{{FrontSide}}\n<hr id=\"answer\">\n" + back
        mm.add_template(m, t)
    m["css"] = (".card { font-family: sans-serif; font-size: 22px; text-align: center; }\n"
                ".word { font-size: 32px; } .ipa, .example { color: #666; } .example { margin-top: 12px; }")
    mm.add(m)
    log(f"Created note type {NOTETYPE!r}")
    return mm.by_name(NOTETYPE)


def cmd_write(prepared_json):
    work = os.path.dirname(os.path.abspath(prepared_json))
    data = json.load(open(prepared_json, encoding="utf-8"))
    from anki.collection import Collection
    backup = os.path.join(ANKI2, "agent-backups", datetime.now().strftime("%Y-%m-%d-%H%M%S"))
    os.makedirs(backup, exist_ok=True)
    shutil.copy2(COLLECTION, backup)
    log(f"Backup {os.path.join(backup, 'collection.anki2')}")
    col = Collection(COLLECTION)
    try:
        mk = col.models.by_name(NOTETYPE) or create_notetype(col)
        missing = [FIELDS[r] for r in FIELD_ROLES if FIELDS[r] not in [f["name"] for f in mk["flds"]]]
        if missing:
            print(json.dumps({"error": "fields_missing", "notetype": NOTETYPE, "missing": missing,
                              "fields": [f["name"] for f in mk["flds"]],
                              "message": "map the fields with config set fields.<role>=<field>"}, ensure_ascii=False))
            sys.exit(6)
        did = col.decks.id(DECK)  # creates the deck when it does not exist
        have = deck_words(lambda sql, args=(): col.db.all(sql, *args), did)
        added, skipped = [], list(data.get("skipped", []))
        for n in data["notes"]:
            if plain(n["word"]).lower() in have:
                skipped.append(n["word"])
                continue
            note = col.new_note(mk)
            for role in TEXT_ROLES:
                note[FIELDS[role]] = n[role]
            for role in AUDIO_ROLES:
                if n[role]:
                    note[FIELDS[role]] = f"[sound:{col.media.add_file(os.path.join(work, n[role]))}]"
            for t in n["tags"]:
                note.add_tag(t)
            col.add_note(note, did)
            have.add(plain(n["word"]).lower())
            added.append({"word": n["word"], "word_audio": n["word_audio"], "tags": n["tags"]})
    finally:
        col.close()
    print(json.dumps({"lang": LANG, "deck": DECK, "added": added, "skipped_duplicates": skipped, "backup": backup},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "config":
        cmd_config(args)
        sys.exit(0)
    if cmd not in ("dupes", "prepare", "write"):
        sys.exit(__doc__)
    lang = "en"
    if args[:1] == ["--lang"] and len(args) > 1:
        lang, args = args[1], args[2:]
    if cmd == "write":
        use_settings(json.load(open(args[0], encoding="utf-8")).get("lang", "en"))
        if anki_is_open():  # before the venv, so an open Anki is reported at once
            print(json.dumps({"error": "anki_open", "message": f"{COLLECTION}-wal exists: close Anki and run write again"}))
            sys.exit(3)
        ensure_venv()
        cmd_write(*args)
        sys.exit(0)
    use_settings(lang)
    if cmd == "dupes":
        cmd_dupes(args)
    else:
        ensure_venv()  # edge-tts lives in the venv
        cmd_prepare(*args)
