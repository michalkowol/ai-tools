#!/usr/bin/env python3
"""Add English words to the Anki "English" deck as michalkowol notes (EN -> PL and PL -> EN cards).

Subcommands:
  dupes   WORD...                      list words that already exist in the English deck
  prepare NOTES_JSON WORK_DIR          fetch IPA and audio (Cambridge US, diki US, diki UK, US TTS)
  write   WORK_DIR/prepared.json       back up the collection and add the notes (Anki must be closed)

Anki2 folder: ANKI2_DIR, else the working directory when it holds prefs21.db, else the OS default.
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


def find_anki2():
    """ANKI2_DIR, else the working directory when it is the Anki2 folder, else the default Anki2 folder of the OS."""
    if os.environ.get("ANKI2_DIR"):
        return os.environ["ANKI2_DIR"]
    candidates = [os.getcwd()]
    if sys.platform == "darwin":
        candidates.append(os.path.expanduser("~/Library/Application Support/Anki2"))
    elif sys.platform.startswith("win"):
        candidates.append(os.path.join(os.environ.get("APPDATA", ""), "Anki2"))
    else:
        candidates.append(os.path.expanduser("~/.local/share/Anki2"))
    for c in candidates:
        if os.path.exists(os.path.join(c, "prefs21.db")):
            return os.path.abspath(c)
    raise SystemExit(f"[anki-add-words] Anki2 folder not found in {candidates}: run from the Anki2 folder or set ANKI2_DIR")


ANKI2 = find_anki2()
PROFILE = os.environ.get("ANKI_PROFILE", "User 1")
COLLECTION = os.environ.get("ANKI_COLLECTION", os.path.join(ANKI2, PROFILE, "collection.anki2"))
DECK = "English"
NOTETYPE = "michalkowol"
UA = "Mozilla/5.0"
CAMBRIDGE = "https://dictionary.cambridge.org"
DIKI = "https://www.diki.pl"
TTS_VOICE = "en-US-AriaNeural"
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


def ensure_venv():
    """Re-exec inside a venv with the anki library matching the desktop Anki version."""
    version = anki_version()
    venv = os.path.join(CACHE, f"venv-anki-{version}")
    py = os.path.join(venv, "bin", "python")
    if os.path.realpath(sys.prefix) == os.path.realpath(venv):
        return
    if not os.path.exists(py):
        log(f"Creating venv for anki=={version} in {venv}")
        subprocess.run([sys.executable, "-m", "venv", venv], check=True)
        subprocess.run([py, "-m", "pip", "-q", "install", f"anki=={version}", "edge-tts"], check=True)
    os.execv(py, [py, os.path.abspath(__file__)] + sys.argv[1:])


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
    s = plain(s).lower().replace("’", "'").replace("snowballs", "snowball's").replace("-", " ").replace("_", " ")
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
    """Recordings of the diki entry whose headword matches the whole phrase: {'us': url, 'uk': url}."""
    q = lookup_text(word)
    _, page, _ = fetch(f"{DIKI}/slownik-angielskiego?q={urllib.parse.quote_plus(q)}")
    found = {}
    for m in re.finditer(r'<div class="hws">(.*?)</h1>', page or "", re.S):
        blk = m.group(1)
        for hw in re.findall(r'<span class="hw">\s*<a[^>]*>(.*?)</a>', blk, re.S):
            if norm(hw) != norm(q):
                continue
            for region, prefix in (("us", "/images-common/en-ame/"), ("uk", "/images-common/en/mp3/")):
                a = re.search(rf'data-audio-url="({re.escape(prefix)}[^"]+\.mp3)"', blk)
                if a and region not in found:
                    if covers_phrase(a.group(1), q):  # whole phrase only, never a single word of it
                        found[region] = DIKI + a.group(1)
    return found


def get_audio(word, work):
    """Cambridge US, then diki US, diki UK, then US TTS. Returns (file, tag, cambridge_entry)."""
    entry = cambridge(word)
    if entry and entry["mp3"]:
        fn = "cambridge_us_" + os.path.basename(entry["mp3"])
        if download_mp3(entry["mp3"], os.path.join(work, fn)):
            return fn, None, entry
    direct = {}
    for s in diki_candidates(word):
        for region, path in (("us", "en-ame"), ("uk", "en")):
            if region not in direct:
                url = f"{DIKI}/images-common/{path}/mp3/{s}.mp3"
                fn = f"diki_{region}_{s}.mp3"
                if download_mp3(url, os.path.join(work, fn)):
                    direct[region] = fn
        if "us" in direct:
            break
    if "us" not in direct:
        for region, url in diki_entry(word).items():
            fn = f"diki_{region}_{os.path.basename(url)}"
            if region not in direct and download_mp3(url, os.path.join(work, fn)):
                direct[region] = fn
    if "us" in direct:
        return direct["us"], ["diki-audio"], entry
    if "uk" in direct:
        return direct["uk"], ["diki-audio", "uk-audio"], entry
    text = lookup_text(word)
    fn = f"tts_us_{slug(text)}.mp3"
    path = os.path.join(work, fn)
    tts = os.path.join(os.path.dirname(sys.executable), "edge-tts")
    subprocess.run([tts, "--voice", TTS_VOICE, "--text", text, "--write-media", path], capture_output=True)
    if os.path.exists(path) and is_mp3(open(path, "rb").read()):
        return fn, ["tts-audio"], entry
    log(f"No audio for {word!r}")
    return None, None, entry


# ---------- collection access ----------

def read_only_collection():
    """Read-only, immutable connection: creates no -wal/-shm files next to the collection."""
    con = sqlite3.connect(f"file:{urllib.parse.quote(COLLECTION)}?mode=ro&immutable=1", uri=True)
    con.create_collation("unicase", lambda a, b: (a.lower() > b.lower()) - (a.lower() < b.lower()))
    return con


def existing_words():
    con = read_only_collection()
    did = [i for i, n in con.execute("select id, name from decks") if n == DECK][0]
    rows = con.execute("select flds from notes where id in (select nid from cards where did=?)", (did,))
    return {plain(f.split("\x1f")[0]).lower() for (f,) in rows}


def anki_is_open():
    return os.path.exists(COLLECTION + "-wal")


# ---------- commands ----------

def cmd_dupes(words):
    have = existing_words()
    print(json.dumps({"duplicates": [w for w in words if plain(w).lower() in have],
                      "new": [w for w in words if plain(w).lower() not in have]}, ensure_ascii=False, indent=1))


def cmd_prepare(notes_json, work):
    os.makedirs(work, exist_ok=True)
    notes = json.load(open(notes_json))
    have = existing_words()
    out, skipped = [], []
    for n in notes:
        if plain(n["word"]).lower() in have:
            skipped.append(n["word"])
            continue
        fn, tags, entry = get_audio(n["word"], work)
        ipa = (entry or {}).get("ipa") or n.get("ipa", "")
        out.append({
            "Word": n["word"], "IPA": ipa, "Audio": fn or "", "Example EN": n["ex_en"],
            "Polish Translation": n["pl"], "Example PL": n["ex_pl"], "tags": tags or [],
            "ipa_source": "cambridge" if (entry or {}).get("ipa") else "agent",
        })
        log(f"{n['word']}: audio={fn} tags={tags} ipa={ipa}")
    json.dump({"notes": out, "skipped": skipped}, open(os.path.join(work, "prepared.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps({"prepared": len(out), "skipped_duplicates": skipped,
                      "file": os.path.join(work, "prepared.json")}, ensure_ascii=False))


def cmd_write(prepared_json):
    if anki_is_open():
        print(json.dumps({"error": "anki_open", "message": f"{COLLECTION}-wal exists: close Anki on the Mac and run write again"}))
        sys.exit(3)
    ensure_venv()
    from anki.collection import Collection
    work = os.path.dirname(os.path.abspath(prepared_json))
    data = json.load(open(prepared_json))
    backup = os.path.join(ANKI2, "agent-backups", datetime.now().strftime("%Y-%m-%d-%H%M%S"))
    os.makedirs(backup, exist_ok=True)
    shutil.copy2(COLLECTION, backup)
    log(f"Backup {backup}/collection.anki2")
    col = Collection(COLLECTION)
    try:
        did = col.decks.id_for_name(DECK)
        mk = col.models.by_name(NOTETYPE)
        have = {plain(f.split("\x1f")[0]).lower() for f in col.db.list(
            "select flds from notes where id in (select nid from cards where did=?)", did)}
        added, skipped, new_cards = [], list(data.get("skipped", [])), []
        for n in data["notes"]:
            if plain(n["Word"]).lower() in have:
                skipped.append(n["Word"])
                continue
            note = col.new_note(mk)
            for field in ["Word", "IPA", "Example EN", "Polish Translation", "Example PL"]:
                note[field] = n[field]
            if n["Audio"]:
                note["Audio"] = f"[sound:{col.media.add_file(os.path.join(work, n['Audio']))}]"
            for t in n["tags"]:
                note.add_tag(t)
            col.add_note(note, did)
            have.add(plain(n["Word"]).lower())
            new_cards += sorted(note.card_ids(), key=lambda cid: col.get_card(cid).ord)
            added.append({"word": n["Word"], "audio": n["Audio"], "tags": n["tags"]})
        if new_cards:
            col.sched.reposition_new_cards(card_ids=new_cards, starting_from=0, step_size=1,
                                           randomize=False, shift_existing=True)
    finally:
        col.close()
    print(json.dumps({"added": added, "skipped_duplicates": skipped, "backup": backup}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "dupes":
        cmd_dupes(args)
    elif cmd == "prepare":
        ensure_venv()  # edge-tts lives in the venv
        cmd_prepare(*args)
    elif cmd == "write":
        cmd_write(*args)
    else:
        sys.exit(__doc__)
