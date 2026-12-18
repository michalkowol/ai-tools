# Spec format migrations

The spec format is the contract between the spec files, the `html-spec` skill and the draft page (`style.css` / `global-components.js`). The current format is the number in the header of both assets and in `<meta name="html-spec">` in `templates/html-spec/template.html`.

Every spec declares its format: a draft with `<meta name="html-spec" content="N">`, copied from the template, and a Markdown spec with `format: N` in its front matter, the number of the template when the Markdown was written.

`/html-spec:init` migrates every spec whose format is lower than the current one, applying the steps below in order (1 → 2, then 2 → 3, ...). Migrations change structure only: never change the content, the language, the decisions or the status of a spec.

The current format is 2.

## 1 → 2

Format 1 kept a spec in HTML for its whole life. In format 2 the draft and the decided spec are HTML; at its implementation the spec becomes a Markdown file written by the pattern in the `html-spec` skill.

- Draft (`<spec-header status="draft">`) and decided spec of format 2: set `<meta name="html-spec" content="2">`. Remove the line `<script defer src="assets/local-components.js"></script>`, unless the project keeps that file (see "Removed parts" in the init).
- Finalized HTML spec of format 1 (`status="decided"` or `status="implemented"`): do not migrate it. It stays format 1 until the `html-spec` skill converts it to Markdown (step 6, "Converting an HTML spec"): a decided one at its implementation, an implemented one when it next changes or when the user asks. Its Markdown gets `format: 2`.

## Adding a migration (plugin maintainers)

Bump the format when existing specs have to change: a change to `style.css` or `global-components.js` that drafts must follow (renamed element or attribute, changed required structure, new required tag), or a change to the Markdown pattern that existing Markdown specs must follow. Changes that keep old specs valid do not bump the format.

1. Increase the number in the header of `assets/style.css` and `assets/global-components.js` and in `templates/html-spec/template.html`.
2. Add a `## N → N+1` section here with exact, mechanical steps, for drafts and for Markdown specs.
3. Update the `html-spec` skill if the markup or the Markdown it writes changed.
