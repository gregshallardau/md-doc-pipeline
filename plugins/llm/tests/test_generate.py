"""Build-time generation: the directive, Jinja ai(), the cache, lint, and a real build."""

from __future__ import annotations

import json
import logging
import subprocess
import sys

import pytest
from click.testing import CliRunner

from md_doc import api
from md_doc_llm.cli import ai
from md_doc_llm.generate import CACHE_DIR, directive_problems
from md_doc_llm.providers import Reply

from llm_helpers import ScriptedProvider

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


def render(doc, repo_root, mode="preview", refresh=False, state=None):
    return api.render_document(
        doc,
        repo_root=repo_root,
        mode=mode,
        options={"ai_refresh": refresh} if refresh else None,
        plugin_state=state,
    )


@pytest.fixture()
def provider(monkeypatch):
    p = ScriptedProvider([])

    def answer(system, messages, tools=None):
        p.calls.append({"system": system, "messages": messages})
        prompt = messages[-1]["content"].split("\n")[0]
        return Reply(f"[{prompt}]")

    p.complete = answer  # type: ignore[method-assign]
    monkeypatch.setattr("md_doc_llm.providers.get_provider", lambda settings: p)
    return p


@pytest.fixture()
def doc(llm_repo):
    path = llm_repo / "report.md"
    path.write_text(DOC)
    (llm_repo / "_meta.yml").write_text("lang: en\nbrief: Board audience. UK English.\n")
    return path


def _on(llm_repo, extra=""):
    (llm_repo / "_meta.yml").write_text(
        f"lang: en\nbrief: Board audience. UK English.\nllm: true\n{extra}"
    )


class TestParse:
    def test_forms(self):
        calls, problems = api.find_directives(DOC, "ai", block=True)
        assert problems == []
        assert [(c.argument, dict(c.options), c.body) for c in calls] == [
            ("Summarise in one sentence", {}, None),
            ("Rewrite plainly", {"context": "none"}, "The cohort exhibited attrition."),
        ]
        assert [directive_problems(c) for c in calls] == [[], []]

    def test_multiline_prompt(self):
        (call,), _ = api.find_directives("<!-- ai: one\n  two\n-->\n", "ai", block=True)
        assert call.argument == "one two"

    @pytest.mark.parametrize(
        "text, message",
        [
            ("<!-- ai: -->", "empty prompt"),
            ("<!-- ai colour=red: x -->", "unknown ai option"),
            ("<!-- ai context=all: x -->", "context must be"),
        ],
    )
    def test_problems(self, text, message):
        (call,), _ = api.find_directives(text, "ai", block=True)
        assert message in directive_problems(call)[0]


class TestGenerate:
    def test_generate_and_cache(self, llm_repo, doc, provider):
        _on(llm_repo)
        out = render(doc, llm_repo, mode="build")
        assert "[Summarise in one sentence]" in out
        assert "Tag: [tagline]" in out
        assert "[Rewrite plainly]" in out and "exhibited attrition" not in out
        assert "<!-- ai: leave me alone -->" in out  # code fence untouched
        assert len(provider.calls) == 3
        # the brief and document context reach the model
        summary = next(
            c for c in provider.calls if c["messages"][0]["content"].startswith("Summarise")
        )
        assert "## Brief\n\nBoard audience" in summary["system"]
        assert "Q3 Review" in summary["system"]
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
        assert render(doc, llm_repo, mode="build") == out
        assert len(provider.calls) == 3

        # with the switch off, cached results are still used
        (llm_repo / "_meta.yml").write_text("lang: en\nbrief: Board audience. UK English.\n")
        assert render(doc, llm_repo, mode="build") == out
        assert len(provider.calls) == 3

    def test_section_context(self, llm_repo, provider):
        _on(llm_repo)
        doc = llm_repo / "s.md"
        doc.write_text(
            "# A\n\nAlpha text.\n\n## B\n\nBeta text.\n\n<!-- ai context=section: Sum -->\n"
        )
        render(doc, llm_repo, mode="build")
        sent = provider.calls[0]["messages"][0]["content"]
        assert "Beta text." in sent and "Alpha text." not in sent

    def test_refresh_regenerates(self, llm_repo, doc, provider):
        _on(llm_repo)
        render(doc, llm_repo, mode="build")
        render(doc, llm_repo, mode="build", refresh=True)
        assert len(provider.calls) == 6
        render(doc, llm_repo, mode="preview", refresh=True)  # never in a preview
        assert len(provider.calls) == 6

    def test_cache_key_follows_brief_and_source(self, llm_repo, doc, provider):
        _on(llm_repo)
        render(doc, llm_repo, mode="build")
        (llm_repo / "_meta.yml").write_text("lang: en\nbrief: Engineers. Terse.\nllm: true\n")
        render(doc, llm_repo, mode="build")
        assert len(provider.calls) == 6
        doc.write_text(DOC.replace("attrition", "churn"))
        render(doc, llm_repo, mode="build")
        # the block's text and the document context changed; the tagline did not
        assert len(provider.calls) == 8

    def test_frontmatter_brief_wins(self, llm_repo, doc, provider):
        _on(llm_repo)
        doc.write_text(DOC.replace("title: Q3 Review", "title: Q3 Review\nbrief: Only mine."))
        render(doc, llm_repo, mode="build")
        system = provider.calls[0]["system"]
        assert "Only mine." in system and "Board audience" not in system

    def test_off_without_cache(self, llm_repo, doc, provider, caplog, monkeypatch):
        monkeypatch.setattr(logging.getLogger("md_doc_llm"), "propagate", True)
        with caplog.at_level(logging.WARNING):
            out = render(doc, llm_repo, mode="build")
        assert provider.calls == []
        assert "Tag: \n" in out
        assert "<!-- ai" not in out.split("```")[0]
        assert "The cohort exhibited attrition." in out  # block keeps its text
        assert "no cached result" in caplog.text

    def test_preview_never_calls(self, llm_repo, doc, provider):
        _on(llm_repo)
        render(doc, llm_repo)  # preview: the editor and render_document's default
        render(doc, llm_repo, mode="lint")
        assert provider.calls == []

    def test_llm_cache_false(self, llm_repo, doc, provider):
        _on(llm_repo, "llm_cache: false\n")
        render(doc, llm_repo, mode="build")
        assert not (llm_repo / CACHE_DIR).exists()

    def test_failure_fails_the_render(self, llm_repo, doc, monkeypatch):
        from md_doc_llm.providers import LLMRequestError

        class Boom:
            def complete(self, *a, **k):
                raise LLMRequestError("endpoint down")

        monkeypatch.setattr("md_doc_llm.providers.get_provider", lambda s: Boom())
        _on(llm_repo)
        doc.write_text("# T\n\n<!-- ai: x -->\n")
        with pytest.raises(api.DirectiveError, match="endpoint down"):
            render(doc, llm_repo, mode="build")

    def test_bad_option_fails_the_render(self, llm_repo, provider):
        (llm_repo / "d.md").write_text("<!-- ai colour=red: x -->\n")
        with pytest.raises(api.DirectiveError, match="unknown ai option"):
            render(llm_repo / "d.md", llm_repo)

    def test_config_key_named_ai_wins(self, llm_repo, provider):
        (llm_repo / "d.md").write_text("---\nai: Artificial\n---\n{{ ai }}\n")
        assert render(llm_repo / "d.md", llm_repo).endswith("Artificial\n")

    def test_outer_fence_stripped(self, llm_repo, monkeypatch):
        monkeypatch.setattr(
            "md_doc_llm.providers.get_provider",
            lambda s: ScriptedProvider([Reply("```markdown\n- a\n- b\n```")]),
        )
        _on(llm_repo)
        (llm_repo / "d.md").write_text("<!-- ai context=none: list -->\n")
        assert render(llm_repo / "d.md", llm_repo, mode="build").strip() == "- a\n- b"

    def test_corrupt_cache_entry_is_ignored(self, llm_repo, doc, provider):
        _on(llm_repo)
        render(doc, llm_repo, mode="build")
        for entry in (llm_repo / CACHE_DIR).glob("*.json"):
            entry.write_text("not json")
        render(doc, llm_repo, mode="build")
        assert len(provider.calls) == 6


class TestLintAndBuild:
    def _messages(self, doc, llm_repo):
        return [
            i.message
            for i in api.lint_file(doc, repo_root=llm_repo)
            if i.category != "accessibility"
        ]

    def test_lint_warns_when_off_and_uncached(self, llm_repo, doc):
        messages = self._messages(doc, llm_repo)
        assert any("LLM is off and nothing is cached" in m for m in messages)
        assert not any("Undefined variable" in m and "ai" in m for m in messages)

    def test_lint_warns_for_ai_call_alone(self, llm_repo):
        doc = llm_repo / "d.md"
        doc.write_text("# T\n\n{{ ai('tagline') }}\n")
        assert any("nothing is cached" in m for m in self._messages(doc, llm_repo))

    def test_lint_quiet_when_cached(self, llm_repo, doc, provider):
        _on(llm_repo)
        render(doc, llm_repo, mode="build")
        (llm_repo / "_meta.yml").write_text("lang: en\nbrief: Board audience. UK English.\n")
        assert self._messages(doc, llm_repo) == []

    def test_lint_quiet_when_on(self, llm_repo, doc):
        _on(llm_repo)
        assert self._messages(doc, llm_repo) == []

    def test_lint_reports_bad_settings(self, llm_repo, doc, isolated_llm_env):
        isolated_llm_env.write_text("llm_provider: bogus\n")
        assert any("LLM settings: Unknown" in m for m in self._messages(doc, llm_repo))

    def test_lint_errors(self, llm_repo):
        doc = llm_repo / "d.md"
        doc.write_text("# T\n\nText\n<!-- /ai -->\n\n<!-- ai context=all: x -->\n")
        issues = [
            i for i in api.lint_file(doc, repo_root=llm_repo) if i.category != "accessibility"
        ]
        errors = sorted(i.message for i in issues if i.severity == "error")
        assert any(m.startswith("line 4:") and "without an opening" in m for m in errors)
        assert any(m.startswith("line 6:") and "context must be" in m for m in errors)

    def test_lint_ignores_raw_and_other_calls(self, llm_repo):
        doc = llm_repo / "d.md"
        doc.write_text(
            "# T\n\n{% raw %}`{{ ai('x') }}`{% endraw %} {{ say('hi') }} {{ x.ai('y') }}\n"
        )
        assert not any("nothing is cached" in m for m in self._messages(doc, llm_repo))
        from md_doc_llm.lint import _calls_ai

        assert _calls_ai("{% if %}{{ ai('x') }}")  # broken Jinja (the core reports it)

    def test_lint_skips_jinja_prompts(self, llm_repo):
        doc = llm_repo / "d.md"
        doc.write_text("---\nllm: true\n---\n# T\n\n<!-- ai colour={{ c }}: {{ p }} -->\n")
        assert not any("unknown ai option" in m for m in self._messages(doc, llm_repo))

    def test_build_docx_contains_generated_text(self, llm_repo, doc, provider):
        from docx import Document

        _on(llm_repo)
        result = api.build_document(doc, repo_root=llm_repo, fmt="docx")
        assert not result["errored"], result["events"]
        text = "\n".join(p.text for p in Document(str(llm_repo / "report.docx")).paragraphs)
        assert "[Summarise in one sentence]" in text and "Tag: [tagline]" in text

        # the --ai-refresh build option makes new generations
        calls = len(provider.calls)
        result = api.build_document(
            doc, repo_root=llm_repo, fmt="docx", options={"ai_refresh": True}
        )
        assert not result["errored"], result["events"]
        assert len(provider.calls) == calls + 3

    def test_cli_build_with_ai_refresh(self, llm_repo, doc):
        """`md-doc build --ai-refresh` from the CLI (off, so nothing is generated)."""
        cmd = [sys.executable, "-m", "md_doc", "build", str(doc), "-f", "docx", "--ai-refresh"]
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        assert result.returncode == 0, result.stdout + result.stderr
        assert (llm_repo / "report.docx").is_file()
        assert "no cached result" in result.stdout + result.stderr

    def test_cache_commands(self, llm_repo, doc, provider):
        _on(llm_repo)
        render(doc, llm_repo, mode="build")
        listed = CliRunner().invoke(ai, ["cache", "list", str(llm_repo)])
        assert listed.exit_code == 0 and listed.output.count("report.md") == 3
        scoped = CliRunner().invoke(ai, ["cache", "list", str(llm_repo / "_meta.yml")])
        assert "No cached generations" in scoped.output
        cleared = CliRunner().invoke(ai, ["cache", "clear", str(llm_repo), "--yes"])
        assert "removed 3" in cleared.output
        assert not list((llm_repo / CACHE_DIR).glob("*.json"))
        again = CliRunner().invoke(ai, ["cache", "clear", str(llm_repo), "--yes"])
        assert "No cached generations" in again.output


def test_events_report_status(llm_repo, doc, provider):
    state: dict = {}
    render(doc, llm_repo, state=state)
    assert [e["status"] for e in state["llm"]["events"]] == ["missing"] * 3
    _on(llm_repo)
    state = {}
    render(doc, llm_repo, mode="build", state=state)
    assert [e["status"] for e in state["llm"]["events"]] == ["generated"] * 3
    state = {}
    render(doc, llm_repo, state=state)
    events = state["llm"]["events"]
    assert {e["kind"] for e in events} == {"call", "directive", "block"}
    assert all(e["status"] == "cached" and len(e["key"]) == 64 for e in events)
