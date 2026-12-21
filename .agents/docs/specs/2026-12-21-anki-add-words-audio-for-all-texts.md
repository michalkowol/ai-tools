---
created: 2026-12-21
updated: 2026-12-21
status: implemented
format: 2
---

# anki-add-words: audio for every text, studying without looking at the screen

Every note gets a recording not only of the word, but also of the translation and both examples, so the cards can be studied by ear alone. Plus a TTS voice proposal for Spanish.

## Context

Goal: study the cards without looking at the phone, by ear alone. Today a note has only a recording of the English word, so the translation and the examples have to be read from the screen, and the PL → EN card has no sound on its front at all.

Second need: learning Spanish. A request for a proposal of TTS voices for Spanish.

## Facts

### The skill today

- A note has six field roles: `word`, `ipa`, `audio`, `example_en`, `translation`, `example_pl`; only `audio` holds a recording, and only of the word. Source: `plugins/mk/skills/anki-add-words/scripts/anki_add.py`, `FIELD_ROLES`
- Word recording: Cambridge US, diki US (`en-ame`), diki UK (`en`, tags `diki-audio`, `uk-audio`), TTS `en-US-AriaNeural` (tag `tts-audio`). Source: `anki_add.py`, `get_audio`
- TTS is `edge-tts` in the skill's venv in `~/.cache/anki-add-words/`. Source: `anki_add.py`, `ensure_venv`
- Default note type: EN → PL has the word, IPA, audio and the English example on the front, the translation and the Polish example on the back; PL → EN the other way round, so the PL → EN front has no audio. Source: `anki_add.py`, `create_notetype`
- When the configured type lacks a field, `write` exits with code 6 (`fields_missing`) and adds nothing. Source: `anki_add.py`, `cmd_write`
- Skill rules: never change existing notes, cards or note types. Source: `plugins/mk/skills/anki-add-words/SKILL.md`, Rules
- The language pair is fixed (EN → PL); another pair is a separate change. Source: `.agents/docs/specs/2026-12-04-anki-add-words-generic.md`, D6
- Settings: `anki-add-words.toml` in the Anki2 folder, keys `profile`, `deck`, `notetype` and a `[fields]` table, written only by `config set`. Source: `anki_add.py`, `write_config`
- mk version: 4.2.1. Source: `plugins/mk/.claude-plugin/plugin.json`

### edge-tts voices

- Polish: `pl-PL-ZofiaNeural` (F), `pl-PL-MarekNeural` (M). Source: `edge-tts --list-voices`
- US English, among others: `en-US-AriaNeural`, `en-US-JennyNeural`, `en-US-EmmaNeural` (F), `en-US-AndrewNeural`, `en-US-GuyNeural` (M). Source: `edge-tts --list-voices`
- Spanish: Spain `es-ES-ElviraNeural`, `es-ES-XimenaNeural` (F), `es-ES-AlvaroNeural` (M); Mexico `es-MX-DaliaNeural` (F), `es-MX-JorgeNeural` (M); USA `es-US-PalomaNeural` (F), `es-US-AlonsoNeural` (M). Source: `edge-tts --list-voices`

### Spanish recordings

- diki.pl has a Spanish dictionary with recordings in two variants: `/images-common/es/mp3/` and `/images-common/es-latin-america/mp3/`, file names with the article (e.g. `la_casa.mp3`). Source: `https://www.diki.pl/slownik-hiszpanskiego?q=…`

### Studying without the screen in Anki

- Anki plays the `[sound:]` recordings of a field automatically when a side of the card is shown, unless autoplay is turned off in the deck options. Source: Anki manual, Deck Options › Audio
- Revealing the answer and moving to the next card on their own are Anki options (Auto Advance in the deck options, automatic answer display in AnkiDroid), not the skill's. Source: Anki manual, Deck Options › Auto Advance

## Out of scope

- Auto Advance and audio playback settings in Anki, AnkiDroid and AnkiMobile: the user sets them.
- Changing the content of existing notes beyond empty audio fields.
- A permanent skill command that fills recordings into existing notes: only a one-time migration ([D7](#d7)).
- Languages other than English and Spanish.

## Decision log

<a name="d1"></a>
### D1: Which texts get a TTS recording?

Round 1 · from Q1 · topic: Audio

**Chosen: A, Polish translation** (recommended). Without it the PL → EN card is silent on its front.

**Chosen: B, English example** (recommended). The word in context, the pronunciation of a whole sentence.

**Chosen: C, Polish example** (recommended). Completes the card: by ear you know whether the English example was understood.

Why: All three texts: only then can both cards be studied from start to end by ear.

<a name="d2"></a>
### D2: Where do the new recordings go?

Round 1 · from Q2 · topic: Audio

**Chosen: Other.**

> Note: I am also learning Spanish, so maybe something more general

Why: The recordings must work the same for English and Spanish. The note does not say how exactly, so the form was a question in round 2 ([D15](#d15)).

<details>
<summary>Not chosen (3)</summary>

- **A, New audio fields in the note type** (recommended). Fields such as `Audio PL`, `Audio Example EN`, `Audio Example PL`, new roles in `[fields]`. Clean data and full control in the template, but the script changes an existing note type for the first time (Anki forces a full sync).
- **B, [sound:] appended to the text fields.** No note type change. Text and audio mix in one field, and the user's own templates play the recordings wherever they show the text.
- **C, Anki {{tts}} tag in the template.** No files, Anki reads the field with the device's voice. The quality and the availability of a Polish voice depend on the phone and the system.

</details>

<a name="d3"></a>
### D3: How does the script add the new fields to an existing note type?

Round 1 · from Q3 · topic: Audio · outcome: dropped

Why: The question depended on answer A to Q2, which was not picked. How the note type changes came back in round 2 together with the more general type.

<details>
<summary>Options (3)</summary>

- **A, Adds the fields and updates the templates of the default type** (recommended). Only the `anki-add-words` type created by the script: missing fields and new templates at `write`, after the backup. The user's own type: `fields_missing` as today, the user adds the fields or maps the roles.
- **B, A new type anki-add-words-v2.** The old type stays untouched, new notes go to the new type. Two types in one deck, and `backfill` has nowhere to write the recordings.
- **C, Never changes the type, only instructions.** The script stops with `fields_missing`, the agent says which fields to add in Anki. The rule "do not change note types" stays, but there is one manual step.

</details>

<a name="d4"></a>
### D4: Which recordings does each side of the card play in the default type?

Round 1 · from Q4 · topic: Audio · outcome: dropped

Why: Hidden because Q2 got "Other". The same question came back in round 2 for the more general note type ([D18](#d18)).

<details>
<summary>Options (2)</summary>

- **A, Each side reads its own texts** (recommended). EN → PL: front the word and the English example, back the translation and the Polish example. PL → EN the other way round. Listening, you go through the whole card.
- **B, Front only the word / translation.** The examples play only on the back. A shorter question, fewer hints before the answer.

</details>

<a name="d5"></a>
### D5: Which TTS voices?

Round 1 · from Q5 · topic: Audio

**Chosen: A, Settings with Zofia and Aria as defaults** (recommended). Keys in the TOML (e.g. `voices.pl`, `voices.en`), defaults `pl-PL-ZofiaNeural` and `en-US-AriaNeural` (the same as today for the word). The voice is changed with `config set`; also needed for Spanish.

> Note: and for Spanish: es-MX-DaliaNeural

Why: Voices in the settings, because every language needs its own. Defaults: Zofia for Polish, Aria for English, Dalia for Spanish.

<details>
<summary>Not chosen (2)</summary>

- **B, Hard-coded Zofia and Aria.** Less code, changing the voice needs a script change.
- **C, Hard-coded Marek and Andrew.** Male voices: `pl-PL-MarekNeural`, `en-US-AndrewNeural`. The TTS word stays on Aria or moves to Andrew too.

</details>

<a name="d6"></a>
### D6: Where does the English word recording come from?

Round 1 · from Q6 · topic: Word

**Chosen: A, Cambridge US, diki US, TTS US** (recommended). No diki UK: always American pronunciation, consistent with the General American IPA. A word without a US recording gets TTS instead of a real UK voice.

Why: Always American pronunciation, consistent with the General American IPA. diki UK leaves the order together with the `uk-audio` tag.

<details>
<summary>Not chosen (1)</summary>

- **B, Unchanged, with diki UK.** A real speaker comes before TTS, even a British one.

</details>

<a name="d7"></a>
### D7: What about the notes already in the deck?

Round 1 · from Q7 · topic: Existing notes

**Chosen: Other.**

> Note: A one-time migration that is not built into this skill

Why: Existing notes get their recordings once, at the rollout. The skill gets no permanent command and its rule "never change existing notes" stays without an exception.

<details>
<summary>Not chosen (2)</summary>

- **A, A new backfill command** (recommended). For notes of the configured type in the configured deck it creates the missing recordings and fills only empty audio fields, after a backup. The whole deck can be studied by ear, but the rule "never change existing notes" gets an exception.
- **B, Only new notes.** The rule stays without an exception. Old cards stay silent apart from the word.

</details>

<a name="d8"></a>
### D8: What does TTS read in a translation with brackets, e.g. "zdobywać, gromadzić (uwagę, poparcie)"?

Round 1 · from Q8 · topic: Audio

**Chosen: A, The whole text with the brackets** (recommended). The context in brackets helps to understand the meaning by ear.

Why: The context in brackets helps to understand the meaning by ear.

<details>
<summary>Not chosen (1)</summary>

- **B, Without the brackets.** Shorter, but "zdobywać" without context can be ambiguous.

</details>

<a name="d9"></a>
### D9: Is Spanish part of this spec?

Round 1 · from Q9 · topic: Spanish · amended by [D15](#d15)

**Chosen: A, Yes, a second language in this skill** (recommended). Spanish words with a Polish translation, a separate deck and note type, the same recordings of every text.

Why: Spanish with a Polish translation in the same skill, with recordings of every text. Changes D6 of the spec [anki-add-words for every Anki user](2026-12-04-anki-add-words-generic.md).

<details>
<summary>Not chosen (1)</summary>

- **B, A separate spec later.** This spec only does audio for English. The Spanish voices in Facts stay a proposal.

</details>

<a name="d10"></a>
### D10: Which voice for Spanish?

Round 1 · from Q10 · topic: Spanish

**Chosen: C, es-MX-DaliaNeural (Mexico).** Latin American Spanish. Matches the diki `es-latin-america` recordings.

Why: Latin American Spanish, consistent with the note to Q5.

<details>
<summary>Not chosen (2)</summary>

- **A, es-ES-ElviraNeural (Spain)** (recommended). European Spanish, female voice. Matches the diki `es` recordings.
- **B, es-ES-AlvaroNeural (Spain).** European Spanish, male voice.

</details>

<a name="d11"></a>
### D11: Where does the Spanish word recording come from?

Round 1 · from Q11 · topic: Spanish

**Chosen: B, TTS only.** Simpler and one voice, but no real speaker.

Why: One voice for all Spanish, no diki lookup.

<details>
<summary>Not chosen (1)</summary>

- **A, diki (voice variant), then TTS** (recommended). A diki speaker recording in the variant that matches the voice from the previous question, when it covers the whole phrase; TTS otherwise.

</details>

<a name="d12"></a>
### D12: How does the skill know which language it is?

Round 1 · from Q12 · topic: Spanish · amended by [D19](#d19)

**Chosen: A, One skill, the language in the argument** (recommended). E.g. `/mk:anki-add-words es: casa, perro`; without a prefix English. In the TOML a section per language (deck, note type, fields, voices), default deck `Spanish`. The settings format changes, so the current file needs a migration.

> Note: English by default

Why: A language prefix in the argument is unambiguous; without a prefix the words go to English.

<details>
<summary>Not chosen (2)</summary>

- **B, The agent detects the language from the words.** No prefix. More convenient, but words shared by both languages (e.g. "final") end up in the wrong deck.
- **C, A separate skill anki-add-spanish-words.** Settings and code apart. Two skills to maintain, the shared code copied or in a module.

</details>

<a name="d13"></a>
### D13: IPA for Spanish words?

Round 1 · from Q13 · topic: Spanish

**Chosen: B, No IPA.** The IPA field is empty in Spanish notes.

Why: The IPA field stays empty in Spanish notes.

<details>
<summary>Not chosen (1)</summary>

- **A, The agent writes the IPA** (recommended). Like today's fallback for English. Spanish spelling is almost phonetic, so the risk of a mistake is small.

</details>

<a name="d14"></a>
### D14: How is the mk version bumped (4.2.1 today)?

Round 1 · from Q14 · topic: Version

**Chosen: B, 5.0.0.** Major: the note type and the settings format change.

Why: Major: the note type and the settings format change.

<details>
<summary>Not chosen (1)</summary>

- **A, 4.3.0** (recommended). Minor: a new feature, existing settings keep working (with a migration if the format changes).

</details>

<a name="d15"></a>
### D15: What does "more general" mean for the recordings and the note type?

Round 2 · from Q15 · topic: Note type · amends [D9](#d9)

**Chosen: A, One general type for all languages** (recommended). A new type with language-independent fields, e.g. `Word`, `Word Audio`, `IPA`, `Translation`, `Translation Audio`, `Example`, `Example Audio`, `Example Translation`, `Example Translation Audio`. The same type in the English and the Spanish deck; a new language is only settings.

Why: Follows up the note to Q2 ([D2](#d2)). One note type serves both languages, so Spanish does not get its own type as [D9](#d9) assumed; only its deck is separate.

<details>
<summary>Not chosen (2)</summary>

- **B, A type per language with audio fields.** The current type gets audio fields, Spanish gets a second type `anki-add-words-es` with the same roles. Fewer changes for English, two types to maintain.
- **C, [sound:] in the text fields.** The recording appended to the field with the text. Works with any type without a schema change, but text and audio mix in one field.

</details>

<a name="d16"></a>
### D16: What about the existing English notes in the old type?

Round 2 · from Q16 · topic: Note type

**Chosen: A, The migration changes their type to the general one** (recommended). The one-time migration ([D7](#d7)) moves the notes to the new type by changing the note type with a field mapping (the review history stays), then adds the recordings. The whole deck in one type; Anki forces a full sync.

Why: One type for the whole deck; the review history is kept by the note type change.

<details>
<summary>Not chosen (1)</summary>

- **B, They stay in the old type.** The migration appends the recordings as in option C of the question above, the old type stays next to the new one. No type change, but two types in the deck.

</details>

<a name="d17"></a>
### D17: Is the user's own note type still supported through the field mapping?

Round 2 · from Q17 · topic: Note type

**Chosen: A, Yes, [fields] with the new roles** (recommended). The roles get audio variants (`word_audio`, `translation_audio`, `example_audio`, `example_translation_audio`). Consistent with the field mapping decision of the spec [anki-add-words for every Anki user](2026-12-04-anki-add-words-generic.md).

Why: The public plugin keeps working for users with their own note type.

<details>
<summary>Not chosen (1)</summary>

- **B, No, only the skill's type.** Less code and fewer settings. Someone with their own type has to move to the skill's type.

</details>

<a name="d18"></a>
### D18: Which recordings does each side of the card play?

Round 2 · from Q18 · topic: Note type

**Chosen: A, Each side reads its own texts** (recommended). Word → PL: front the word and the example, back the translation and the Polish example. PL → word the other way round. Listening, you go through the whole card.

Why: Every text is heard on the side where it is shown, so a whole card can be studied by ear.

<details>
<summary>Not chosen (1)</summary>

- **B, Front only the word / translation.** The examples play only on the back. A shorter question, fewer hints before the answer.

</details>

<a name="d19"></a>
### D19: What do the settings look like with two languages?

Round 2 · from Q19 · topic: Settings · amends [D12](#d12)

**Chosen: A, Shared on top, a section per language** (recommended). Shared: `profile`, `notetype`, `[fields]`, the Polish voice. Sections `[en]` (deck `English`, voice `en-US-AriaNeural`) and `[es]` (deck `Spanish`, voice `es-MX-DaliaNeural`). `config set en.deck=…`.

Why: One note type ([D15](#d15)) means the note type and the fields are shared; a language section holds only the deck and the voice, not the note type and fields that [D12](#d12) listed.

<details>
<summary>Not chosen (1)</summary>

- **B, Everything separate per language.** Each section has its own profile, type, fields and voices. More flexible, but more repetition.

</details>

<a name="d20"></a>
### D20: What does the one-time migration ([D7](#d7)) look like?

Round 2 · from Q20 · topic: Migration

**Chosen: A, A temporary script in the implementation session** (recommended). The agent writes and runs a one-time script outside the repo (scratchpad), after a backup and with Anki closed. It moves the notes, adds the recordings and rewrites the settings file in the new format. None of it goes into the repo.

Why: The migration is needed once, on one collection; the repo and the skill stay free of it.

<details>
<summary>Not chosen (1)</summary>

- **B, A script in the repo, outside the skill.** A one-time script in the repo, e.g. next to the skill in a separate folder, not called by SKILL.md. Other plugin users could also run it when moving to 5.0.0.

</details>

<a name="d21"></a>
### D21: What are the settings keys for the voices and the languages?

After implementation · 2026-12-21

**Choice:** `translation_voice` on top (default `pl-PL-ZofiaNeural`) next to `profile` and `notetype`; tables `[en]` and `[es]` with `deck` and `voice` (`English`, `en-US-AriaNeural`; `Spanish`, `es-MX-DaliaNeural`), set with `config set en.deck=…`, `es.voice=…`. The voice of a language reads the word (when it has no recording) and the example. Only `en` and `es` are accepted.

Why: [D5](#d5) gave `voices.pl` / `voices.en` only as an example and [D19](#d19) puts the voice into the language section; the Polish voice is shared, so it sits on top.

<a name="d22"></a>
### D22: What happens to a settings file of the format before mk 5.0.0?

After implementation · 2026-12-21

**Choice:** Every command but `config` stops with exit code 8 (`settings_outdated`). `config` marks it `outdated` and shows the settings it would use: the old `deck` becomes `en.deck`, the old field names are dropped for the defaults of the new type. `config set` writes the new format.

Why: No decision covered it; old field names belong to the old note type, so carrying them over would map roles to wrong fields.

<a name="d23"></a>
### D23: What are the names of the general note type and its cards?

After implementation · 2026-12-21

**Choice:** The note type keeps the name `anki-add-words`; its cards are "Word → Translation" and "Translation → Word". Its fields are `Word`, `Word Audio`, `IPA`, `Translation`, `Translation Audio`, `Example`, `Example Audio`, `Example Translation`, `Example Translation Audio`, in this order. The back relies on `{{FrontSide}}` not replaying the front audio, so it plays only its own texts ([D18](#d18)).

Why: No decision covered the names; card names without a language fit both languages.

<a name="d24"></a>
### D24: How do the commands get the language?

After implementation · 2026-12-21

**Choice:** `dupes` and `prepare` take `--lang en|es` (default `en`); `prepare` stores the language in `prepared.json` and `write` reads it from there. The keys of `notes.json` are the role names: `word`, `ipa`, `translation`, `example`, `example_translation`; Spanish notes get an empty IPA whatever the agent writes ([D13](#d13)).

Why: [D12](#d12) puts the language into the skill argument; the script needed its own way to receive it.

<a name="d25"></a>
### D25: What if a TTS recording cannot be made?

After implementation · 2026-12-21

**Choice:** `prepare` does not stop: the note keeps that audio field empty and is listed in `missing_audio`, which the summary shows. TTS file names hold the language, the kind of text, a slug and a hash of voice and text.

Why: No decision covered it; one failed recording should not block the other notes.

<a name="d26"></a>
### D26: What exactly does the one-time migration do?

After implementation · 2026-12-21

**Choice:** It moves the notes of the configured old note type that have cards in the configured deck, mapping the fields by their old roles and the templates by position (the first old card to "Word → Translation"). When the old type has the new name, it is renamed first and removed once no note uses it. Existing word recordings are kept, including diki UK ones with their tags; a word recording is added only where it is missing, plus the three TTS recordings. Card ids, intervals and the review log stay. `--dry-run` prints the plan.

Why: [D16](#d16) and [D20](#d20) left these details open; [D6](#d6) changes where new word recordings come from, not the existing ones.
