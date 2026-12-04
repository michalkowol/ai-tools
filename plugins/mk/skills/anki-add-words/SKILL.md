---
name: anki-add-words
description: Add English words to an Anki deck as two-way cards (EN → PL and PL → EN) with a Polish translation, IPA, examples and pronunciation (Cambridge US, diki US, diki UK, then US TTS). For English learners whose language is Polish. Use when the user gives a list of English words or phrases to add to Anki, types /anki-add-words, or asks to put new vocabulary into their English deck.
---

# Add words to the English deck

Turns a list of English words into notes with a Polish translation in the user's English deck. The note type has two templates, so every note gets an EN → PL and a PL → EN card. The pair is fixed: English words, Polish translations and examples, Polish dictionary (diki.pl) as a fallback for audio.

The script is `scripts/anki_add.py` in this skill directory. Run it with `python3`. It creates its own venv in `~/.cache/anki-add-words/` with the `anki` library matching the installed Anki version (read from `prefs21.db`) and `edge-tts`. It works on macOS, Linux and Windows.

```bash
S="${CLAUDE_SKILL_DIR}/scripts/anki_add.py"
```

## Settings

The settings are in `anki-add-words.toml` in the Anki2 folder, next to `prefs21.db` (on macOS `~/Library/Application Support/Anki2/anki-add-words.toml`), written only by `python3 $S config set KEY=VALUE...`. The Anki2 folder is the working directory when it holds `prefs21.db`, else the default folder of the OS (`~/Library/Application Support/Anki2` on macOS, `~/.local/share/Anki2` on Linux, `%APPDATA%\Anki2` on Windows). Every command stops with exit code 7 (`anki2_not_found`) when there is none: ask the user where the Anki2 folder is and run the commands from it.

| Key | Default | What |
|---|---|---|
| `profile` | `User 1` | the Anki profile |
| `deck` | `English` | the deck; created when missing |
| `notetype` | `anki-add-words` | the note type; created with the six fields and the two cards when missing |
| `fields.word`, `fields.ipa`, `fields.audio`, `fields.example_en`, `fields.translation`, `fields.example_pl` | `Word`, `IPA`, `Audio`, `Example EN`, `Polish Translation`, `Example PL` | the field names of an existing note type |

Every command but `config` stops with exit code 5 (`not_configured`) while the file is missing. Then set it up once, before the workflow:

1. `python3 $S config` shows the defaults and what it detected: the Anki2 folder and, per profile, the decks and the note types with their fields.
2. Ask the user only what cannot be detected, in one message: the profile when there are several; the deck and the note type, proposing the defaults or an existing note type that looks like it (Word, translation, IPA, audio and examples fields). For an existing note type whose fields differ from the defaults, ask which field holds each role.
3. `python3 $S config set profile=<profile> deck=<deck> notetype=<type> fields.<role>=<field>...` with the answers. The question does not come back.

To change a setting later, run `config set` with that key only.

## Workflow

Do not show the notes for review before writing. Write them and give a summary afterwards.

1. **Words.** Take the words from the arguments or the message (separated by commas or new lines). Keep each word or phrase as the user wrote it, lowercase unless it is a proper noun.

2. **Duplicates.** Run `python3 $S dupes WORD...`. Words in `duplicates` already exist in the deck (the word field, case-insensitive): skip them and list them in the summary.

3. **Content.** For every new word write one note in a JSON file in a new temp dir (`mktemp -d`), `notes.json`:

   ```json
   [{"word": "garner", "ipa": "/ˈɡɑːr.nɚ/", "pl": "zdobywać, gromadzić (uwagę, poparcie, fundusze)",
     "ex_en": "The campaign <b>garnered</b> widespread support across the country.",
     "ex_pl": "Kampania <b>zdobyła</b> szerokie poparcie w całym kraju."}]
   ```

   - `pl`: Polish translation with the 1-3 most common meanings, separated by commas; short context in brackets when it helps, e.g. "(uwagę, poparcie)".
   - `ex_en`: one natural sentence (8-18 words) with the first meaning, everyday or work/IT flavour, American English. The word in the form used, wrapped in `<b>…</b>`.
   - `ex_pl`: a faithful Polish translation of `ex_en`, the Polish equivalent of the word in `<b>…</b>`. Correct diacritics.
   - `ipa`: General American IPA in Cambridge style (slashes, `.` between syllables, ˈ ˌ, ɚ, t̬). It is only a fallback: the script replaces it with the Cambridge US IPA when Cambridge has the entry.
   - No HTML other than `<b>`.

4. **Prepare.** Run `python3 $S prepare <dir>/notes.json <dir>`. For each note it looks up the Cambridge entry (IPA) and gets the audio in this order, checking that each file is a real mp3:
   1. Cambridge US recording, no tag
   2. diki.pl US recording (`en-ame`), tag `diki-audio`
   3. diki.pl UK recording (`en`), tags `diki-audio` and `uk-audio`
   4. US TTS (`en-US-AriaNeural`), tag `tts-audio`

   A diki recording counts only when it covers the whole phrase, never one word of it.

5. **Write.** Run `python3 $S write <dir>/prepared.json`.
   - Exit code 3 (`anki_open`): `collection.anki2-wal` exists, so Anki is open. Ask the user to close Anki, wait for their confirmation and run `write` again. Never delete the `-wal` file.
   - Exit code 6 (`fields_missing`): the note type lacks some of the configured fields. Show the user its `fields`, ask which field holds each `missing` role, run `config set fields.<role>=<field>...` and `write` again.
   - Otherwise it copies `collection.anki2` to `agent-backups/<date-time>/`, creates the deck and the default note type if they are missing, adds the notes to the deck and adds the audio through the Anki media API. The new cards take the position Anki gives new cards, the end of the new card queue; the EN → PL card of a word comes before its PL → EN card.

6. **Summary.** A table: word, translation, IPA, audio source (Cambridge US / diki US / diki UK / TTS). Then the skipped duplicates, the backup path, and the reminder: open Anki and sync as usual.

## Rules

- Only the configured deck and note type. Never change existing notes, existing cards (including their position in the new card queue) or existing note types; the only new things in the collection are the notes, their media and, when missing, the deck and the default note type.
- Never write to the collection by other means than `write`, and never while `collection.anki2-wal` exists.
- Never write the settings file by other means than `config set`.
- To read the collection, use the script or an SQLite connection with `?mode=ro&immutable=1`, so no `-wal`/`-shm` files are left behind.
