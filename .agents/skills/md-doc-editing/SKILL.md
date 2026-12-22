---
name: md-doc-editing
description: Edit and revise existing md-doc documents — make changes as tracked CriticMarkup review marks, build clean/markup/hybrid review copies, accept or reject changes, bring Word tracked changes and comments back into Markdown with `md-doc extract`, import Word/PowerPoint/Excel/PDF/HTML into Markdown, move repeated wording into shared templates with `md-doc refactor`, and fix lint or build errors. Use when a document already exists and the user wants it changed, reviewed, imported or cleaned up.
compatibility: Needs a checkout or install of md-doc-pipeline (the md-doc command) to lint and build; without one, return the Markdown source unbuilt.
---

# Editing md-doc documents

## Recipe: make an edit

1. Read the document *and* its config chain (frontmatter + ancestor `_meta.yml`) before
   changing anything; a value may come from a variable or an `{% include %}` fragment —
   edit the fragment only if every document using it should change.
2. Make the smallest change that does the job; keep the author's wording elsewhere.
3. `md-doc lint --render <file>`, then `md-doc build <file> --force`, and look at the output.

## Recipe: suggest changes for review (tracked changes)

Use when the user wants to see or approve edits rather than have them applied.

1. Write the edits as CriticMarkup in the source: `{++added++}`, `{--deleted--}`,
   `{~~old~>new~~}`, `{==highlight==}{>>comment<<}`.
2. Build a review copy: `md-doc build <file> --review show` (Word gets real tracked changes
   and comments, attributed to `review_author`), `--review hybrid` (PDF review column) or
   `--review simple` (change bars). For several copies at once set
   `review_exports: [clean, simple, hybrid, markup]`.
3. To finalise, accept or reject each mark in the source (a plain build accepts all).
   `md-doc lint` warns while a `status: final` document still has marks.

Full behaviour: [review-markup.md](references/review-markup.md).

## Recipe: round-trip through Word

1. Build the `.docx` (optionally with `--review show`) and send it out.
2. When it returns: `md-doc extract reviewed.docx --dest <folder>` — tracked changes and
   comments come back as CriticMarkup, Word fields as `[[fields]]`.
3. Diff against the source, merge the accepted text into the `.md` (do not overwrite the
   source with the extract blindly: frontmatter, variables and includes are not recovered).

## Recipe: import an existing document

`md-doc extract file.(docx|pptx|xlsx|pdf|html) --dest <folder>` writes Markdown (default
`templates/`). Then add frontmatter, check headings, tables and images, and lint. See
[extracting.md](references/extracting.md).

## Recipe: de-duplicate shared wording

1. `md-doc refactor <dir>` — report only. Each match has an id, a score and where each copy is;
   near-duplicates (a client name, an amount) become one template with `{{ variables }}`.
2. `md-doc refactor <dir> --preview --match <id>` — the template and a diff of every file.
3. `md-doc refactor <dir> --apply --match <id> --name <id>=<name>` — writes `templates/*.md`
   (or moves a frontmatter key to `_meta.yml`) and replaces each copy with `{% include %}`; it
   restores everything if any rendered output would change. Matches reported as "not applied"
   would change the output: leave them or edit the copies by hand.
4. `md-doc refactor --undo <id>` (or `last`) reverses it; `--inline <file>` turns one include
   back into text in one document.

`md-doc lint` also warns when a paragraph repeats, or is at least 90% similar to, a template
the document can include: replace it with that `{% include %}` if the wording should match.

## Recipe: fix a failing build

`md-doc lint <path>` names the file and line. Common causes: undefined variable (define it,
or `--render` to surface), missing include, unknown config key, unclosed CriticMarkup,
duplicate form field names, an unquoted comma in a `:::` component option. For environment
errors see [troubleshooting.md](references/troubleshooting.md); `md-doc --debug build`
shows config and theme warnings.

## References

| File | Read when |
|------|-----------|
| [review-markup.md](references/review-markup.md) | CriticMarkup marks, review modes, review column, `review_exports` |
| [extracting.md](references/extracting.md) | `md-doc extract`, formats, merge fields, importing in the web editor |
| [editing-commands.md](references/editing-commands.md) | `build`, `lint`, `fields`, `extract`, `refactor` options |
| [troubleshooting.md](references/troubleshooting.md) | Environment and build problems |
