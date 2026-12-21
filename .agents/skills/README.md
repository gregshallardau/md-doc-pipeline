# md-doc agent skills

The [handbook](../../docs/handbook.md) split into task-sized [Agent Skills](https://agentskills.io):
each skill is a short recipe (`SKILL.md`) plus the handbook sections it needs (`references/`), so an
agent loads only what its task calls for instead of the whole 7,000-line handbook.

| Skill | Use it to |
|-------|-----------|
| [md-doc-workspace](md-doc-workspace/SKILL.md) | Install, set up a company workspace, configure the cascade, build, export, sync, troubleshoot, plugins |
| [md-doc-authoring](md-doc-authoring/SKILL.md) | Write a new document from a draft: frontmatter, Markdown, variables, includes, Jinja logic, PDF features |
| [md-doc-editing](md-doc-editing/SKILL.md) | Revise existing documents: review markup, Word round-trips, importing, refactoring shared text, fixing lint errors |
| [md-doc-charts-diagrams](md-doc-charts-diagrams/SKILL.md) | Data charts (Vega-Lite), Mermaid flowcharts and diagrams, `:::` figure components |
| [md-doc-forms-templates](md-doc-forms-templates/SKILL.md) | Fillable PDF forms, `.dotx` Word templates, `[[merge fields]]` |
| [md-doc-slides](md-doc-slides/SKILL.md) | PowerPoint decks with layout directives and speaker notes |
| [md-doc-theming](md-doc-theming/SKILL.md) | Themes, brand properties, covers, headers and footers, Word/PDF parity, theme upgrades |

## Using the pack

The skills follow the open [Agent Skills](https://agentskills.io) format: each is a folder with a
`SKILL.md` (YAML frontmatter with `name` and `description`, then Markdown instructions) and
optional `references/` files the agent opens only when needed. Nothing in them is specific to one
agent or vendor.

- **Agents that read `.agents/skills/`** (the shared project location used by many coding agents)
  find them automatically when working in this repository.
- **Any other agent or location** (a notes vault, a separate company library, a user-level skills
  folder): link the skills into the folder that agent reads skills from. Each skill is linked
  separately, so links between them keep working:

  ```bash
  uv run python tools/build_skills.py --install <agent-skills-folder>
  uv run python tools/build_skills.py --install <folder> --copy   # copy instead of symlink
  ```

  Rerun after pulling changes when you used `--copy`; symlinks follow the checkout.
- **Agents without skills support**: give the agent the relevant `SKILL.md` (and, when it asks,
  the reference files it links to) as context, or paste the whole
  [handbook](../../docs/handbook.md).

Each skill's `description` says when to use it, so an agent that lists skills chooses the right
one without loading the rest.

## Maintaining it

`SKILL.md` files are written by hand. Everything under `references/` is generated from
`docs/handbook.md` (and `docs/theme_upgrade.md`) — edit the handbook, then run:

```bash
uv run python tools/build_skills.py
```

`tests/test_skills_pack.py` fails when the references are stale, when a handbook section is in no
skill (add new sections to `PACK` in `tools/build_skills.py`), or when a `SKILL.md` is malformed or
links to a missing file.
