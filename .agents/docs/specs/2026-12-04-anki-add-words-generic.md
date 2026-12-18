---
created: 2026-12-04
updated: 2026-12-04
status: implemented
format: 2
---

# anki-add-words for every Anki user

The `/mk:anki-add-words` skill stops assuming one person's deck, note type and fields, so it works for anyone who installs mk.

## Context

The `anki-add-words` skill moved into the public mk plugin, but it works only with one person's Anki collection: a fixed deck, a private note type, fixed field names, a workaround for one word and messages about the Mac. It is to work for anyone who installs mk.

## Facts

- Fixed in the code: the deck `English` (`DECK`), the note type `michalkowol` (`NOTETYPE`) and the fields `Word`, `IPA`, `Audio`, `Example EN`, `Polish Translation`, `Example PL`. Source: `plugins/mk/skills/anki-add-words/scripts/anki_add.py`, constants and `cmd_write`
- Only the Anki2 folder (`ANKI2_DIR`), the profile (`ANKI_PROFILE`, default `User 1`) and the collection (`ANKI_COLLECTION`) can be set. Source: `anki_add.py`, `find_anki2`
- Without the deck `existing_words` ends with an `IndexError`; without the note type `col.models.by_name` returns `None` and `col.new_note` fails with an unclear error. Source: `anki_add.py`, `existing_words`, `cmd_write`
- The script never changes existing notes or note types; the rules of the skill say "Only the English deck and the michalkowol note type. Never change existing notes". Source: `SKILL.md`, Rules
- `strict()` has `.replace("snowballs", "snowball's")`, a fix for one phrase. Source: `anki_add.py`, line 104
- `find_anki2` knows the default paths of macOS, Linux and Windows, but the venv and `edge-tts` are called through `bin/`, and SKILL.md and the `anki_open` message talk about the Mac. Source: `anki_add.py`, `ensure_venv`, `get_audio`, `cmd_write`; `SKILL.md`
- The translation and the examples are in Polish, and the second and third audio sources are diki.pl, a Polish dictionary. Source: `SKILL.md`, Workflow 3-4
- Other tools of this repo keep user data in `~/.ai/` (daily-workflow in `~/.ai/worklog`). Source: `plugins/daily-workflow/README.md`
- The spec that moved the skill into mk excluded changes to what the skill does. mk is at version 3.1.0, and the mk README does not mention the skill. Source: `.agents/docs/specs/2026-12-04-anki-add-words-skill-in-mk.md`; `plugins/mk/.claude-plugin/plugin.json`

## Out of scope

- The content rules of the notes, the order of the audio sources and the backups.
- Changes to the user's own Anki collection.

## Decision log

<a name="d1"></a>
### D1: Where does the script take the deck, the note type and the field names from?

Round 1 · from Q1 · topic: Config

**Chosen: B, A config file.** A TOML file with the deck, the note type and the field map. Readable and lasting, but one more file to find and describe.

> Note: the first time it asks, but then it saves it in the settings

Why: The settings are in a config file. The note adds the first run: when the file is missing, the skill asks for the settings and saves them, so the question does not come back. What exactly is asked and who writes the file: [D12](#d12), [D13](#d13).

<details>
<summary>Not chosen (2)</summary>

- **A, Environment variables** (recommended). Like `ANKI2_DIR` and `ANKI_PROFILE` today: e.g. `ANKI_DECK`, `ANKI_NOTETYPE`, `ANKI_FIELDS`. No new file, but field names in one variable are less readable.
- **C, A question on first use.** The agent asks for the deck and the note type when the defaults are missing and passes them to the script as arguments. No config, but the question comes back in every session.

</details>

<a name="d2"></a>
### D2: Where is the config file?

Round 1 · from Q2 · topic: Config

**Chosen: Other.**

> Note: in \~/.ai/anki2/...

Why: The file is in `~/.ai/anki2/`, next to the data of the user's other tools in `~/.ai/`; the file name is [D11](#d11).

<details>
<summary>Not chosen (2)</summary>

- **A, In the Anki2 folder** (recommended). `<Anki2>/anki-add-words.toml`: travels with the collection and the backup, and the script already looks for the Anki2 folder.
- **B, In \~/.config.** `~/.config/anki-add-words/config.toml`: the usual place for config, independent of the Anki2 folder.

</details>

<a name="d3"></a>
### D3: What if the user has no note type with these fields?

Round 1 · from Q3 · topic: Note type

**Chosen: A, The script creates a default type** (recommended). When the configured type is missing, `write` creates it with six fields and two templates (EN → PL, PL → EN). Whoever has their own type maps its fields. Works at once, but the script changes note types in the collection for the first time.

Why: Recommended option accepted: when the configured type is missing, `write` creates it with six fields and two templates; an own type works through the field map.

<details>
<summary>Not chosen (2)</summary>

- **B, Only a field map.** The script uses the user's existing type and its fields through the map. When the type or a field is missing, it stops with a clear error. Creates nothing, but a new user has to build the type by hand first.
- **C, Fixed fields, described in SKILL.md.** The field names stay in the code; SKILL.md describes how to set up such a type. The least code, but someone else's type cannot be used.

</details>

<a name="d4"></a>
### D4: Which default values?

Round 1 · from Q4 · topic: Defaults

**Chosen: A, Neutral** (recommended). The deck `English`, the note type `anki-add-words` and the fields as today. The author has to set the type `michalkowol` once, but the public plugin carries no private name.

Why: Recommended option accepted: by default the deck `English` and the type `anki-add-words`; the author's type `michalkowol` goes into the config file.

<details>
<summary>Not chosen (1)</summary>

- **B, The author's current ones.** The deck `English`, the type `michalkowol`. Nothing changes for the author, everyone else always has to set something.

</details>

<a name="d5"></a>
### D5: What if the deck is missing?

Round 1 · from Q5 · topic: Errors

**Chosen: A, Create the deck** (recommended). `write` creates an empty deck with that name; `dupes` and `prepare` treat a missing deck as an empty one. A new deck breaks nothing.

Why: Recommended option accepted: `write` creates the missing deck, `dupes` and `prepare` treat it as empty.

<details>
<summary>Not chosen (1)</summary>

- **B, A clear error.** The script ends with a message naming the deck and the setting to change. A typo in the name does not create a second deck.

</details>

<a name="d6"></a>
### D6: The language pair

Round 1 · from Q6 · topic: Language

**Chosen: A, EN → PL, said plainly** (recommended). The skill description and SKILL.md say it is English with a Polish translation. No new code; another pair is a separate change.

Why: Recommended option accepted: the skill stays English → Polish and says so plainly in the description and SKILL.md.

<details>
<summary>Not chosen (1)</summary>

- **B, Translation language from the config.** The language of the translation and the examples can be set; diki.pl only for Polish, Cambridge and TTS for the others. More people can use the skill, but diki recordings work only for Polish.

</details>

<a name="d7"></a>
### D7: What about the "snowballs" workaround?

Round 1 · from Q7 · topic: Code

**Chosen: B, Remove it.** The line goes without a replacement. The simplest, but this phrase may get a recording from a worse source.

Why: The workaround goes without a replacement; that one phrase may get a recording from a worse source.

<details>
<summary>Not chosen (1)</summary>

- **A, A general rule** (recommended). The comparison ignores apostrophes on both sides, so "snowballs" and "snowball's" match for every word. The behaviour for the author's word stays.

</details>

<a name="d8"></a>
### D8: Which systems are supported?

Round 1 · from Q8 · topic: OS

**Chosen: A, macOS, Linux and Windows** (recommended). Venv paths per system (`Scripts\python.exe` on Windows) and messages without "Mac". A small change, but Windows cannot be checked here.

Why: Recommended option accepted: venv paths per system and messages without "Mac".

<details>
<summary>Not chosen (1)</summary>

- **B, macOS and Linux.** Windows leaves `find_anki2` and is described as not supported; messages without "Mac".

</details>

<a name="d9"></a>
### D9: How is the mk version bumped (3.1.0 today) when the default note type changes?

Round 1 · from Q9 · topic: Version

**Chosen: B, 3.2.0.** Minor: the author is the only such user and sets it once.

Why: Minor despite the change of the default type: the only user with the type `michalkowol` is the author, who sets it once.

<details>
<summary>Not chosen (1)</summary>

- **A, 4.0.0** (recommended). Major: an install with the type `michalkowol` and no setting stops working.

</details>

<a name="d10"></a>
### D10: How is the mk version bumped (3.1.0 today)?

Round 1 · from Q10 · topic: Version · outcome: dropped

Why: The question was about keeping the author's current defaults, and the neutral ones were chosen ([D4](#d4)).

<details>
<summary>Options (2)</summary>

- **A, 3.2.0** (recommended). Minor: new settings, nothing that exists breaks.
- **B, 3.1.1.** Patch: the smallest step, but it is a new feature.

</details>

<a name="d11"></a>
### D11: What is the file in \~/.ai/anki2/ called?

Round 2 · from Q11 · topic: Config

**Chosen: A, config.toml** (recommended). `~/.ai/anki2/config.toml`. The folder belongs only to this skill, so a short name is enough.

Why: Recommended option accepted: `~/.ai/anki2/config.toml`.

<details>
<summary>Not chosen (1)</summary>

- **B, anki-add-words.toml.** `~/.ai/anki2/anki-add-words.toml`. The name says whose file it is when something else appears in the folder.

</details>

<a name="d12"></a>
### D12: What does the skill ask the first time?

Round 2 · from Q12 · topic: Config

**Chosen: A, What cannot be detected** (recommended). The Anki2 folder only when it was not found; the profile only when there are several; the deck and the note type with the defaults to confirm. The field map only for an existing type whose fields do not match the defaults.

Why: Recommended option accepted: the first run asks only for what cannot be detected and confirms the defaults.

<details>
<summary>Not chosen (1)</summary>

- **B, Everything.** The folder, the profile, the deck, the note type and every field, even when the defaults fit. A full picture in the file, but a longer first run.

</details>

<a name="d13"></a>
### D13: Who writes the file?

Round 2 · from Q13 · topic: Config

**Chosen: A, The script** (recommended). A new script command (e.g. `config`) takes the answers and writes the file; the same code reads it, so the format matches.

Why: Recommended option accepted: a `config` command of the script writes the file it reads.

<details>
<summary>Not chosen (1)</summary>

- **B, The agent.** The agent writes the TOML from a description in SKILL.md. Less code, but the format depends on the agent.

</details>

<a name="d14"></a>
### D14: Do the environment variables keep working?

Round 2 · from Q14 · topic: Config

**Chosen: B, No, only the file.** One source of settings. Simpler, but a test on a copy of the collection needs a change in the file.

Why: One source of settings: `ANKI2_DIR`, `ANKI_PROFILE` and `ANKI_COLLECTION` go, and the folder, the profile and the collection come from the config file (or detection on the first run, [D12](#d12)).

<details>
<summary>Not chosen (1)</summary>

- **A, Yes, they override the file** (recommended). `ANKI2_DIR`, `ANKI_PROFILE` and `ANKI_COLLECTION` work as today and take precedence over the file; useful for tests on a copy of the collection.

</details>

<a name="d15"></a>
### D15: What does the config file hold and how is it read and written?

After implementation · 2026-12-04 · topic: Config

**Choice:** `anki2_dir`, `profile`, `deck`, `notetype` and a `[fields]` table keyed by role (`word`, `ipa`, `audio`, `example_en`, `translation`, `example_pl`). `config` prints the settings (defaults filled in) and what it detected: the Anki2 folder and, per profile, the decks and the note types with their fields. `config set KEY=VALUE…` changes only the given keys, checks that `anki2_dir` holds `prefs21.db` and rejects unknown keys. Every other command exits with code 5 (`not_configured`) while the file is missing. An empty `anki2_dir` still falls back to the working directory and the OS default; SKILL.md tells the agent to store the detected folder. The script reads only the TOML subset it writes, without `tomllib`.

Why: [D12](#d12) and [D13](#d13) named the steps, not the keys and the commands. Reading its own subset keeps the script working on Pythons older than 3.11, such as the system Python of macOS.

<a name="d16"></a>
### D16: What does the default note type look like, and what if a configured type lacks a field?

After implementation · 2026-12-04 · topic: Note type

**Choice:** The default type has the six configured fields in role order and two cards: "EN → PL" (word, IPA, audio, English example on the front; translation and Polish example on the back) and "PL → EN" (the other way round), with a small CSS. An existing type that lacks a configured field stops `write` with exit code 6 (`fields_missing`), its field list and the missing ones; nothing is added. The duplicate check reads the configured word field for notes of the configured type and the first field for any other note in the deck. `prepared.json` stores the values by role, and `write` maps them to the field names.

Why: [D3](#d3) said the type is created with six fields and two templates, not what they show. A mapped type may not have the word as its first field, so the old first-field check would miss duplicates.

<a name="d17"></a>
### D17: How does the script re-run itself in the venv on Windows?

After implementation · 2026-12-04 · topic: OS

**Choice:** With `subprocess.call` and its exit code; `os.execv` stays on macOS and Linux.

Why: `os.execv` does not replace the process on Windows, so the caller would see the outer process end before the work does.
