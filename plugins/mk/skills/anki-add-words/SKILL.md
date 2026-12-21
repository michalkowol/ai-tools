---
name: anki-add-words
description: Add English or Spanish words to an Anki deck as two-way cards (word → PL and PL → word) with a Polish translation, IPA (English), examples and a recording of every text, so the cards can be studied by ear (English word - Cambridge US, diki US, then TTS; Spanish word, translation and examples - TTS). For learners whose language is Polish. Use when the user gives a list of English or Spanish words or phrases to add to Anki, types /anki-add-words, or asks to put new vocabulary into their English or Spanish deck.
---

# Add words to the English or Spanish deck

Turns a list of English or Spanish words into notes with a Polish translation in the deck of the language. One note type serves both languages. It has two templates, so every note gets a word → translation and a translation → word card. Every text has a recording: the word, the translation, the example and the translated example. Each side of a card plays the recordings of the texts it shows, so a card can be studied without looking at the screen.

The language is English unless the words start with `es:` (e.g. `/anki-add-words es: la casa, el perro`); then it is Spanish. The translations are always Polish.

The script is `scripts/anki_add.py` in this skill directory. Run it with `python3`. It creates its own venv in `~/.cache/anki-add-words/` with the `anki` library matching the installed Anki version (read from `prefs21.db`) and `edge-tts` for the TTS recordings. It works on macOS, Linux and Windows.

```bash
S="${CLAUDE_SKILL_DIR}/scripts/anki_add.py"
```

## Settings

The settings are in `anki-add-words.toml` in the Anki2 folder, next to `prefs21.db` (on macOS `~/Library/Application Support/Anki2/anki-add-words.toml`), written only by `python3 $S config set KEY=VALUE...`. The Anki2 folder is the working directory when it holds `prefs21.db`, else the default folder of the OS (`~/Library/Application Support/Anki2` on macOS, `~/.local/share/Anki2` on Linux, `%APPDATA%\Anki2` on Windows). Every command stops with exit code 7 (`anki2_not_found`) when there is none: ask the user where the Anki2 folder is and run the commands from it.

| Key | Default | What |
|---|---|---|
| `profile` | `User 1` | the Anki profile |
| `notetype` | `anki-add-words` | the note type of both languages; created with the nine fields and the two cards when missing |
| `translation_voice` | `pl-PL-ZofiaNeural` | the edge-tts voice of the Polish translation and the translated example |
| `fields.word`, `fields.word_audio`, `fields.ipa`, `fields.translation`, `fields.translation_audio`, `fields.example`, `fields.example_audio`, `fields.example_translation`, `fields.example_translation_audio` | `Word`, `Word Audio`, `IPA`, `Translation`, `Translation Audio`, `Example`, `Example Audio`, `Example Translation`, `Example Translation Audio` | the field names of an existing note type |
| `en.deck`, `es.deck` | `English`, `Spanish` | the deck of the language; created when missing |
| `en.voice`, `es.voice` | `en-US-AriaNeural`, `es-MX-DaliaNeural` | the edge-tts voice of the word (when it has no recording) and of the example |

Every command but `config` stops with exit code 5 (`not_configured`) while the file is missing, and with exit code 8 (`settings_outdated`) while it has the format of anki-add-words before mk 5.0.0 (one `deck` on top, the old field roles). For exit code 8, tell the user the settings and the note type are from an older version: `config` shows the settings it would use (the old deck becomes `en.deck`). Ask the user what step 2 below asks and run `config set`, which writes the new format. An existing note type without the audio fields then stops `write` with exit code 6. Set it up once, before the workflow:

1. `python3 $S config` shows the defaults and what it detected: the Anki2 folder and, per profile, the decks and the note types with their fields.
2. Ask the user only what cannot be detected, in one message: the profile when there are several; the decks of the languages and the note type, proposing the defaults or an existing note type that looks like it (word, translation, IPA, examples and their audio fields). For an existing note type whose fields differ from the defaults, ask which field holds each role.
3. `python3 $S config set profile=<profile> en.deck=<deck> es.deck=<deck> notetype=<type> fields.<role>=<field>...` with the answers. The question does not come back.

To change a setting later, run `config set` with that key only.

## Workflow

Do not show the notes for review before writing. Write them and give a summary afterwards.

1. **Words.** Take the words from the arguments or the message (separated by commas or new lines). A leading `es:` makes them Spanish (`L` = `es`); otherwise they are English (`L` = `en`). Keep each word or phrase as the user wrote it, lowercase unless it is a proper noun.

2. **Duplicates.** Run `python3 $S dupes --lang L WORD...`. Words in `duplicates` already exist in the deck of the language (the word field, case-insensitive): skip them and list them in the summary.

3. **Content.** For every new word write one note in a JSON file in a new temp dir (`mktemp -d`), `notes.json`:

   ```json
   [{"word": "garner", "ipa": "/ˈɡɑːr.nɚ/", "translation": "zdobywać, gromadzić (uwagę, poparcie, fundusze)",
     "example": "The campaign <b>garnered</b> widespread support across the country.",
     "example_translation": "Kampania <b>zdobyła</b> szerokie poparcie w całym kraju."}]
   ```

   - `translation`: Polish translation with the 1-3 most common meanings, separated by commas; short context in brackets when it helps, e.g. "(uwagę, poparcie)". TTS reads the whole text, brackets included.
   - `example`: one natural sentence (8-18 words) with the first meaning, everyday or work/IT flavour; American English, or Latin American Spanish. The word in the form used, wrapped in `<b>…</b>`.
   - `example_translation`: a faithful Polish translation of `example`, the Polish equivalent of the word in `<b>…</b>`. Correct diacritics.
   - `ipa`: English only, General American IPA in Cambridge style (slashes, `.` between syllables, ˈ ˌ, ɚ, t̬). It is only a fallback: the script replaces it with the Cambridge US IPA when Cambridge has the entry. Spanish notes have no IPA: leave the key out.
   - No HTML other than `<b>`.

4. **Prepare.** Run `python3 $S prepare --lang L <dir>/notes.json <dir>`. It checks that each file is a real mp3. For the word:
   - English: looks up the Cambridge entry (IPA) and takes the first recording in this order:
     1. Cambridge US recording, no tag
     2. diki.pl US recording (`en-ame`), tag `diki-audio`
     3. TTS with `en.voice`, tag `tts-audio`

     A diki recording counts only when it covers the whole phrase, never one word of it.
   - Spanish: TTS with `es.voice`, tag `tts-audio`.

   Then TTS of the translation and the translated example (`translation_voice`) and of the example (the voice of the language). `missing_audio` lists the notes where a recording could not be made; they are still written, with that audio field empty.

5. **Write.** Run `python3 $S write <dir>/prepared.json`.
   - Exit code 3 (`anki_open`): `collection.anki2-wal` exists, so Anki is open. Ask the user to close Anki, wait for their confirmation and run `write` again. Never delete the `-wal` file.
   - Exit code 6 (`fields_missing`): the note type lacks some of the configured fields. Show the user its `fields`, ask which field holds each `missing` role, run `config set fields.<role>=<field>...` and `write` again.
   - Otherwise it copies `collection.anki2` to `agent-backups/<date-time>/`, creates the deck of the language and the default note type if they are missing, adds the notes to the deck and adds the audio through the Anki media API. The new cards take the position Anki gives new cards, the end of the new card queue; the word → translation card of a word comes before its translation → word card.

6. **Summary.** A table: word, translation, IPA (English), word audio source (Cambridge US / diki US / TTS). Then the notes from `missing_audio`, the skipped duplicates, the backup path, and the reminder: open Anki and sync as usual. Studying without the screen needs the Anki options of the deck: audio autoplay on and Auto Advance (AnkiDroid: automatic answer display); the skill does not set them.

## Rules

- Only the configured decks and note type. Never change existing notes, existing cards (including their position in the new card queue) or existing note types; the only new things in the collection are the notes, their media and, when missing, the deck and the default note type.
- Never write to the collection by other means than `write`, and never while `collection.anki2-wal` exists.
- Never write the settings file by other means than `config set`.
- To read the collection, use the script or an SQLite connection with `?mode=ro&immutable=1`, so no `-wal`/`-shm` files are left behind.
