## Specs

Plans and design decisions are kept as HTML specs in `.agents/docs/specs/`, listed in `.agents/docs/INDEX.md`. Before working on a feature, check the index for a related spec and follow its decisions. Create new specs with `/html-spec`, extract repeated markup with `/html-spec-extract`.

After implementing a spec, set its status to `implemented` in the file and in the index. For every deviation from a decision and every choice you had to make that no decision covers, add a decision marked `after-implementation="YYYY-MM-DD"` to its Decision log and list these decisions in your answer. After that, when a change in the session no longer matches the spec, do not edit the spec until asked (`/html-spec Update <file>`): end your answer with one sentence saying the spec needs an update.
