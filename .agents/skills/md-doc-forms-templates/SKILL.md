---
name: md-doc-forms-templates
description: Build fillable forms and reusable Word templates with md-doc — interactive PDF forms with the `?[...]` field shorthand (text, date, checkbox, Yes/No, dropdown, radio, signature, bordered `?[box]` grids), fillable Word `.dotx` templates with `[[merge fields]]` or form fields, `_merge_fields.yml` schemas, and form styling. Use when the user asks for an application, intake, onboarding or survey form, a fillable PDF, a mail-merge or Word template, or placeholders to fill in later.
compatibility: Needs a checkout or install of md-doc-pipeline (the md-doc command) to lint and build; without one, return the Markdown source unbuilt.
---

# Forms and Word templates

## Recipe: fillable PDF form

1. Frontmatter: `outputs: [pdf]`, `pdf_forms: true`, usually `cover_page: false`.
   The output is `<name>-form.pdf`.
2. Write fields with the shorthand ([forms.md](references/forms.md)):
   `?[text: full_name, required]`, `?[date: start_date]`, `?[textarea: notes, rows=4]`,
   `?[checkbox: agree, label=I agree]`, `?[yesno: has_cover]`,
   `?[select: region | North | South]`, `?[radio-inline: priority | Low | High]`,
   `?[signature: signed_by]`.
3. Layout: `?[box] … ?[/box]` for bordered insurance-style grids (`|` splits cells,
   `**Label**` and `*hint*` inside cells, `?[box: widths=72,28]`); `?[row] … ?[/row]` for
   borderless side-by-side fields; fields inside a Markdown table fill the cell.
4. Names: unique `snake_case` — same-named fields are linked in AcroForm. Quote or escape
   commas in attribute values.
5. `md-doc lint` (catches bad types, duplicate names, missing `pdf_forms`), build, and test the
   fields in a PDF viewer.

The same source with `outputs: [pdf, dotx]` also gives a fillable Word template
(FORMTEXT/FORMCHECKBOX/FORMDROPDOWN); plain `.docx` prints bordered boxes to write in.

## Recipe: Word template with merge fields

1. Only when the user asked for a template. Write `[[field_name]]` where values go
   (`{{ }}` is for build-time values — both can coexist).
2. Declare every field with a description in `_merge_fields.yml` at the right folder level
   (deeper files add fields); check with `md-doc fields <dir>`.
3. `outputs: [dotx]`. Default `dotx_field_type: form` gives fillable Text Form Fields;
   `merge` gives classic MERGEFIELDs that need a mail-merge data source.
4. `md-doc build <dir> --format dotx`. `md-doc extract` of a filled-in Word file turns fields
   back into `[[fields]]`. Details: [word-templates.md](references/word-templates.md).

## Styling

Form appearance lives in the theme CSS; the built-in form CSS loads after the theme, so
override with a more specific selector — see [form-styling.md](references/form-styling.md).

## References

| File | Read when |
|------|-----------|
| [forms.md](references/forms.md) | Every field type, layout pattern, raw HTML forms, common issues, field reference |
| [word-templates.md](references/word-templates.md) | `[[fields]]`, `_merge_fields.yml`, `md-doc fields`, extracting fields |
| [form-styling.md](references/form-styling.md) | Theming form fields |
