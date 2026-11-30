"""Build-time generation: directives, Jinja ai(), the cache, lint, and a real build."""

from __future__ import annotations

import json

import pytest
from click.testing import CliRunner

from md_doc.cli import main
from md_doc.linter import lint_file
from md_doc.llm.generate import CACHE_DIR, GenerationError, parse_directives
from md_doc.renderer import render

from .llm_helpers import ScriptedProvider

DOC = """---
title: Q3 Review
---
# Q3 Review

Revenue rose 12% to $4.1m.

<!-- ai: Summarise in one sentence -->

Tag: {{ ai("tagline") }}

<!-- ai context=none: Rewrite plainly -->
The cohort exhibited attrition.
<!-- /ai -->

```markdown
<!-- ai: leave me alone -->
```
"""


@pytest.fixture()
def provider(monkeypatch):
    p = ScriptedProvider([])

    def answer(system, messages, tools=None):
        p.calls.append({"system": system, "messages": messages})
        prompt = messages[-1]["content"].split("\n")[0]
        from md_doc.llm.providers import Reply

        return Reply(f"[{prompt}]")

    p.complete = answer  # type: ignore[method-assign]
    monkeypatch.setattr("md_doc.llm.providers.get_provider", lambda settings: p)
    return p


@pytest.fixture()
def doc(llm_repo):
    path = llm_repo / "report.md"
    path.write_text(DOC)
    (llm_repo / "_brief.md").write_text("Board audience. UK English.\n")
    return path


def _on(llm_repo):
    (llm_repo / "_meta.yml").write_text("llm: true\n")


class TestParse:
    def test_forms(self):
        found, problems = parse_directives(DOC)
        assert problems == []
        assert [(d.prompt, d.options, d.body) for d in found] == [
            ("Summarise in one sentence", {}, None),
            ("Rewrite plainly", {"context": "none"}, "The cohort exhibited attrition."),
        ]

    def test_multiline_prompt(self):
        (d,), _ = parse_directives("<!-- ai: one\n  two\n-->\n")
        assert d.prompt == "one two"

    @pytest.mark.parametrize(
        "text, message",
        [
            ("<!-- /ai -->", "without an opening"),
            ("<!-- ai: x", "unclosed"),
            ("<!-- ai: -->", "empty prompt"),
            ("<!-- ai colour=red: x -->", "unknown ai option"),
            ("<!-- ai context=all: x -->", "context must be"),
        ],
    )
    def test_problems(self, text, message):
        _found, problems = parse_directives(text)
        assert message in problems[0][1]


class TestGenerate:
    def test_generate_and_cache(self, llm_repo, doc, provider):
        _on(llm_repo)
        out = render(doc, repo_root=llm_repo, ai="generate")
        assert "[Summarise in one sentence]" in out
        assert "Tag: [tagline]" in out
        assert "[Rewrite plainly]" in out and "exhibited attrition" not in out
        assert "<!-- ai: leave me alone -->" in out  # code fence untouched
        assert len(provider.calls) == 3
        # the brief and document context reach the model
        summary = next(
            c for c in provider.calls if c["messages"][0]["content"].startswith("Summarise")
        )
        assert "Board audience" in summary["system"] and "Q3 Review" in summary["system"]
        assert "Revenue rose 12%" in summary["messages"][0]["content"]
        rewrite = next(
            c for c in provider.calls if c["messages"][0]["content"].startswith("Rewrite")
        )
        assert "Revenue" not in rewrite["messages"][0]["content"]
        assert "exhibited attrition" in rewrite["messages"][0]["content"]

        entries = list((llm_repo / CACHE_DIR).glob("*.json"))
        assert len(entries) == 3
        assert json.loads(entries[0].read_text())["doc"] == "report.md"

        # second build: all from cache
        assert render(doc, repo_root=llm_repo, ai="generate") == out
        assert len(provider.calls) == 3

        # with the switch off, cached results are still used
        (llm_repo / "_meta.yml").write_text("llm: false\n")
        assert render(doc, repo_root=llm_repo, ai="generate") == out
        assert len(provider.calls) == 3

    def test_refresh_regenerates(self, llm_repo, doc, provider):
        _on(llm_repo)
        render(doc, repo_root=llm_repo, ai="generate")
        render(doc, repo_root=llm_repo, ai="generate", ai_refresh=True)
        assert len(provider.calls) == 6

    def test_cache_key_follows_brief_and_source(self, llm_repo, doc, provider):
        _on(llm_repo)
        render(doc, repo_root=llm_repo, ai="generate")
        (llm_repo / "_brief.md").write_text("Engineers. Terse.\n")
        render(doc, repo_root=llm_repo, ai="generate")
        assert len(provider.calls) == 6
        doc.write_text(DOC.replace("attrition", "churn"))
        render(doc, repo_root=llm_repo, ai="generate")
        # the block's text and the document context changed; the tagline did not
        assert len(provider.calls) == 8

    def test_off_without_cache(self, llm_repo, doc, provider):
        out = render(doc, repo_root=llm_repo, ai="generate")
        assert provider.calls == []
        assert "Tag: \n" in out
        assert "<!-- ai" not in out.split("```")[0]
        assert "The cohort exhibited attrition." in out  # block keeps its text

    def test_cache_mode_never_calls(self, llm_repo, doc, provider):
        _on(llm_repo)
        render(doc, repo_root=llm_repo)  # default ai="cache": lint, previews, editor
        assert provider.calls == []

    def test_llm_cache_false(self, llm_repo, doc, provider):
        (llm_repo / "_meta.yml").write_text("llm: true\nllm_cache: false\n")
        render(doc, repo_root=llm_repo, ai="generate")
        assert not (llm_repo / CACHE_DIR).exists()

    def test_failure_raises(self, llm_repo, doc, monkeypatch):
        from md_doc.llm.providers import LLMRequestError

        class Boom:
            def complete(self, *a, **k):
                raise LLMRequestError("endpoint down")

        monkeypatch.setattr("md_doc.llm.providers.get_provider", lambda s: Boom())
        _on(llm_repo)
        with pytest.raises(GenerationError, match="endpoint down"):
            render(doc, repo_root=llm_repo, ai="generate")

    def test_config_key_named_ai_wins(self, llm_repo, provider):
        (llm_repo / "d.md").write_text("---\nai: Artificial\n---\n{{ ai }}\n")
        assert render(llm_repo / "d.md", repo_root=llm_repo).endswith("Artificial\n")

    def test_outer_fence_stripped(self, llm_repo, monkeypatch):
        from md_doc.llm.providers import Reply

        monkeypatch.setattr(
            "md_doc.llm.providers.get_provider",
            lambda s: ScriptedProvider([Reply("```markdown\n- a\n- b\n```")]),
        )
        _on(llm_repo)
        (llm_repo / "d.md").write_text("<!-- ai context=none: list -->\n")
        assert render(llm_repo / "d.md", repo_root=llm_repo, ai="generate").strip() == "- a\n- b"


class TestLintAndBuild:
    def test_lint_warns_when_off_and_uncached(self, llm_repo, doc):
        messages = [i.message for i in lint_file(doc, repo_root=llm_repo)]
        assert any("LLM is off and nothing is cached" in m for m in messages)
        assert not any("Undefined variable" in m and "ai" in m for m in messages)

    def test_lint_quiet_when_cached(self, llm_repo, doc, provider):
        _on(llm_repo)
        render(doc, repo_root=llm_repo, ai="generate")
        (llm_repo / "_meta.yml").write_text("llm: false\n")
        assert lint_file(doc, repo_root=llm_repo) == []

    def test_lint_error_for_stray_close(self, llm_repo):
        (llm_repo / "d.md").write_text("# T\n\nText\n<!-- /ai -->\n")
        (issue,) = lint_file(llm_repo / "d.md", repo_root=llm_repo)
        assert issue.severity == "error" and "line 4" in issue.message

    def test_build_docx_contains_generated_text(self, llm_repo, doc, provider):
        from docx import Document

        _on(llm_repo)
        result = CliRunner().invoke(main, ["build", str(doc), "--format", "docx"])
        assert result.exit_code == 0, result.output
        text = "\n".join(p.text for p in Document(str(llm_repo / "report.docx")).paragraphs)
        assert "[Summarise in one sentence]" in text and "Tag: [tagline]" in text

        # --ai-refresh forces a rebuild and new generations
        calls = len(provider.calls)
        result = CliRunner().invoke(main, ["build", str(doc), "-f", "docx", "--ai-refresh"])
        assert result.exit_code == 0, result.output
        assert len(provider.calls) == calls + 3

    def test_cache_commands(self, llm_repo, doc, provider):
        _on(llm_repo)
        render(doc, repo_root=llm_repo, ai="generate")
        listed = CliRunner().invoke(main, ["ai", "cache", "list", str(llm_repo)])
        assert listed.exit_code == 0 and listed.output.count("report.md") == 3
        cleared = CliRunner().invoke(main, ["ai", "cache", "clear", str(llm_repo), "--yes"])
        assert "removed 3" in cleared.output
        assert not list((llm_repo / CACHE_DIR).glob("*.json"))


def test_ai_events_report_status(llm_repo, doc, provider):
    events: list[dict] = []
    render(doc, repo_root=llm_repo, ai_events=events)
    assert [e["status"] for e in events] == ["missing"] * 3
    _on(llm_repo)
    events = []
    render(doc, repo_root=llm_repo, ai="generate", ai_events=events)
    assert [e["status"] for e in events] == ["generated"] * 3
    events = []
    render(doc, repo_root=llm_repo, ai_events=events)
    assert {e["kind"] for e in events} == {"call", "directive", "block"}
    assert all(e["status"] == "cached" and len(e["key"]) == 64 for e in events)
