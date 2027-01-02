"""Named build stages and the one event stream that reports them.

A document build is a sequence of named stages::

    config → lint → render → review → directives → diagrams → html → layout → finish → write

Each stage that runs emits a ``start`` and an ``end`` :class:`StageEvent`. The
``end`` event carries the duration, a status (``ok``, ``warning``, ``failed`` or
``skipped``), the warnings md-doc logged while the stage ran and the plugin that
ran it (``core`` for md-doc itself; the ``diagrams`` stage has one entry per
fence plugin, e.g. ``mermaid`` or ``charts``).

Everything that wants to watch a build reads the same stream: ``md-doc build
--stages`` and ``--debug`` timing print it, :func:`subscribe` hands every event
to a callback (the editor, logs, CI), and :func:`run` collects one document's
events so a worker process can send them back.

Not every format has every stage (see :data:`FORMAT_STAGES`). ``lint`` runs once
per build, before any document, so its event has no document.

Stages are turned off with ``md-doc build --skip STAGE`` or the cascading
``build_stages:`` config key. Only :data:`SKIPPABLE` stages can be turned off;
the rest are needed to produce the output, and asking to skip one is refused
with :class:`StageError`.

The cost per stage is two ``perf_counter`` calls and a list append, so the
stream is always on.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

#: Every stage, in pipeline order.
STAGES: tuple[str, ...] = (
    "config",
    "lint",
    "render",
    "review",
    "directives",
    "diagrams",
    "html",
    "layout",
    "finish",
    "write",
)

#: Stages a build can do without; every other stage is needed for the output.
SKIPPABLE: frozenset[str] = frozenset({"lint", "diagrams"})

#: The per-format stages (``config``, ``lint`` and ``render`` run once per document).
FORMAT_STAGES: dict[str, tuple[str, ...]] = {
    "pdf": ("review", "directives", "diagrams", "html", "layout", "finish", "write"),
    "docx": ("review", "directives", "diagrams", "html", "layout", "finish", "write"),
    "dotx": ("review", "directives", "diagrams", "html", "layout", "finish", "write"),
    "pptx": ("review", "directives", "diagrams", "html", "layout", "write"),
}

#: The plugin name recorded for stages md-doc runs itself.
CORE = "core"

Status = Literal["ok", "warning", "failed", "skipped"]
Kind = Literal["start", "end"]

_ORDER = {name: index for index, name in enumerate(STAGES)}


class StageError(ValueError):
    """An unknown stage name, or a request to skip a stage the output needs."""


@dataclass(frozen=True)
class StageEvent:
    """One event in the build stream.

    ``at`` is seconds since the run started (or since the event's stage began,
    outside a run); ``duration`` and ``status`` are set on ``end`` events only.
    """

    kind: Kind
    stage: str
    plugin: str = CORE
    doc: str | None = None
    fmt: str | None = None
    at: float = 0.0
    duration: float = 0.0
    status: Status | None = None
    warnings: tuple[str, ...] = ()
    error: str | None = None
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        """A JSON-ready dict (also how events cross a process boundary)."""
        data = asdict(self)
        data["warnings"] = list(self.warnings)
        return data

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> StageEvent:
        return cls(**{**data, "warnings": tuple(data.get("warnings") or ())})


Listener = Callable[[StageEvent], None]

_listeners: list[Listener] = []


def subscribe(listener: Listener) -> Callable[[], None]:
    """Call *listener* with every event in this process; returns an unsubscribe function.

    A listener that raises is dropped from that event with a log message; it never
    stops a build.
    """
    _listeners.append(listener)

    def unsubscribe() -> None:
        if listener in _listeners:
            _listeners.remove(listener)

    return unsubscribe


# ---------------------------------------------------------------------------
# Skips
# ---------------------------------------------------------------------------


def check_skips(names: Iterable[str], *, source: str = "--skip") -> frozenset[str]:
    """Validate stage names to skip; raise :class:`StageError` for a bad one."""
    out: set[str] = set()
    for raw in names:
        name = str(raw).strip().lower()
        if name not in _ORDER:
            raise StageError(f"{source}: unknown stage '{raw}'; stages are {', '.join(STAGES)}")
        if name not in SKIPPABLE:
            raise StageError(
                f"{source}: the '{name}' stage is needed to produce the output and cannot "
                f"be skipped; stages you can skip: {', '.join(sorted(SKIPPABLE))}"
            )
        out.add(name)
    return frozenset(out)


def config_problems(value: Any) -> list[str]:
    """What is wrong with a ``build_stages`` value (empty when it is valid)."""
    from .config import is_boolish

    if value is None:
        return []
    if not isinstance(value, Mapping):
        return ["'build_stages' must be a mapping of stage name to true/false"]
    problems: list[str] = []
    for name, enabled in value.items():
        key = str(name).strip().lower()
        if key not in _ORDER:
            problems.append(
                f"'build_stages' has unknown stage '{name}'; stages are {', '.join(STAGES)}"
            )
        elif not is_boolish(enabled):
            problems.append(f"'build_stages.{name}' must be true or false")
        elif key not in SKIPPABLE and not _truthy(enabled):
            problems.append(
                f"'build_stages.{name}' cannot be false: the stage is needed to produce "
                f"the output (stages you can turn off: {', '.join(sorted(SKIPPABLE))})"
            )
    return problems


def _truthy(value: Any) -> bool:
    from .config import coerce_bool

    return coerce_bool(value, True)


def config_skips(config: Mapping[str, Any]) -> frozenset[str]:
    """The stages a resolved config turns off with ``build_stages``.

    Raises :class:`StageError` if ``build_stages`` is invalid (an unknown stage,
    or a required stage set to false).
    """
    value = config.get("build_stages")
    if not value:
        return frozenset()
    problems = config_problems(value)
    if problems:
        raise StageError(problems[0])
    assert isinstance(value, Mapping)
    return frozenset(
        str(name).strip().lower() for name, enabled in value.items() if not _truthy(enabled)
    )


# ---------------------------------------------------------------------------
# Runs and stages
# ---------------------------------------------------------------------------


@dataclass
class Run:
    """The events of one build (normally one document), plus what it skips."""

    doc: str | None = None
    skip: frozenset[str] = frozenset()
    fmt: str | None = None
    events: list[StageEvent] = field(default_factory=list)
    started: float = field(default_factory=time.perf_counter)
    open: list[StageHandle] = field(default_factory=list)
    #: The document's build hooks (:class:`md_doc.hooks.HookRunner`), told when a
    #: format stage begins or is skipped so ``before_``/``after_`` hooks can run.
    hooks: Any = None

    @property
    def elapsed(self) -> float:
        return time.perf_counter() - self.started

    def skips(self, name: str) -> bool:
        return name in self.skip


_current: ContextVar[Run | None] = ContextVar("md_doc_stage_run", default=None)


def current() -> Run | None:
    """The active :class:`Run`, if any."""
    return _current.get()


def _emit(event: StageEvent) -> None:
    run_ = _current.get()
    if run_ is not None:
        run_.events.append(event)
    for listener in tuple(_listeners):
        try:
            listener(event)
        except Exception:  # a watcher must never break a build
            logging.getLogger(__name__).debug("stage listener failed", exc_info=True)


class StageHandle:
    """An open stage. End it with :meth:`end` (or use :func:`stage`)."""

    __slots__ = ("name", "plugin", "detail", "warnings", "_t0", "_run", "_fmt", "_done")

    def __init__(self, name: str, plugin: str, detail: str) -> None:
        run_ = _current.get()
        if run_ is not None and run_.hooks is not None and run_.fmt is not None:
            # ``before_<name>`` (and the ``after_`` hooks of the stages it follows)
            # run before the stage opens; a failing one raises from here.
            run_.hooks.stage_begins(name)
        self.name = name
        self.plugin = plugin
        self.detail = detail
        self.warnings: list[str] = []
        self._run = _current.get()
        self._fmt = self._run.fmt if self._run is not None else None
        self._done = False
        self._t0 = time.perf_counter()
        if self._run is not None:
            self._run.open.append(self)
        _emit(
            StageEvent(
                "start",
                name,
                plugin,
                doc=self._run.doc if self._run else None,
                fmt=self._fmt,
                at=self._at(self._t0),
                detail=detail,
            )
        )
        _capture_warnings()

    def _at(self, t: float) -> float:
        return t - self._run.started if self._run is not None else 0.0

    def end(self, status: Status | None = None, error: str | None = None) -> None:
        """Close the stage (a second call does nothing)."""
        if self._done:
            return
        self._done = True
        now = time.perf_counter()
        if self._run is not None and self in self._run.open:
            self._run.open.remove(self)
        if status is None:
            status = "warning" if self.warnings else "ok"
        _emit(
            StageEvent(
                "end",
                self.name,
                self.plugin,
                doc=self._run.doc if self._run else None,
                fmt=self._fmt,
                at=self._at(self._t0),
                duration=now - self._t0,
                status=status,
                warnings=tuple(self.warnings),
                error=error,
                detail=self.detail,
            )
        )

    def fail(self, exc: BaseException) -> None:
        self.end("failed", f"{type(exc).__name__}: {exc}")


def begin(name: str, *, plugin: str = CORE, detail: str = "") -> StageHandle:
    """Open stage *name*; call :meth:`StageHandle.end` when it is done.

    A stage may open more than once in one format build (``html`` is timed on
    both sides of ``diagrams``); :func:`summarize` adds the spans together.
    """
    return StageHandle(name, plugin, detail)


@contextmanager
def stage(name: str, *, plugin: str = CORE, detail: str = "") -> Iterator[StageHandle]:
    """Time the ``with`` block as stage *name*; an exception marks it ``failed``."""
    handle = StageHandle(name, plugin, detail)
    try:
        yield handle
    except BaseException as exc:
        handle.fail(exc)
        raise
    handle.end()


def skipped(name: str, *, plugin: str = CORE, detail: str = "") -> None:
    """Report that stage *name* was turned off."""
    run_ = _current.get()
    if run_ is not None and run_.hooks is not None and run_.fmt is not None:
        run_.hooks.stage_skipped(name)
    _emit(
        StageEvent(
            "end",
            name,
            plugin,
            doc=run_.doc if run_ else None,
            fmt=run_.fmt if run_ else None,
            at=run_.elapsed if run_ else 0.0,
            status="skipped",
            detail=detail,
        )
    )


def is_skipped(name: str, config: Mapping[str, Any] | None = None) -> bool:
    """Is stage *name* turned off for the current build?

    Inside a :func:`run` the run's skip set decides; outside one (a builder
    called directly) the config's ``build_stages`` does.
    """
    run_ = _current.get()
    if run_ is not None:
        return name in run_.skip
    if config is None:
        return False
    try:
        return name in config_skips(config)
    except StageError:
        return False


def fail_open(exc: BaseException) -> None:
    """Mark every stage still open in the current run as failed (innermost first)."""
    run_ = _current.get()
    if run_ is None:
        return
    for handle in reversed(list(run_.open)):
        handle.fail(exc)


@contextmanager
def run(*, doc: str | None = None, skip: Iterable[str] = ()) -> Iterator[Run]:
    """Collect the events of one build into a :class:`Run` (``run.events``)."""
    run_ = Run(doc=doc, skip=frozenset(skip))
    token = _current.set(run_)
    try:
        yield run_
    finally:
        _current.reset(token)


@contextmanager
def output_format(fmt: str | None) -> Iterator[None]:
    """Tag the stages opened in the block with format *fmt*."""
    run_ = _current.get()
    if run_ is None:
        yield
        return
    previous, run_.fmt = run_.fmt, fmt
    try:
        yield
    finally:
        run_.fmt = previous


# ---------------------------------------------------------------------------
# Warnings logged during a stage
# ---------------------------------------------------------------------------


class _WarningCapture(logging.Handler):
    """Adds md-doc's warnings to the innermost open stage of the current run."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)

    def emit(self, record: logging.LogRecord) -> None:
        run_ = _current.get()
        if run_ is not None and run_.open:
            try:
                run_.open[-1].warnings.append(record.getMessage())
            except Exception:  # pragma: no cover - a bad log call
                pass
        if not _other_handlers(self):
            # Being installed must not silence logging's last-resort stderr output.
            last = logging.lastResort
            if last is not None and record.levelno >= last.level:
                last.handle(record)


_CAPTURE = _WarningCapture()
_PACKAGE_LOGGER = logging.getLogger("md_doc")


def _other_handlers(handler: logging.Handler) -> bool:
    logger: logging.Logger | None = _PACKAGE_LOGGER
    while logger is not None:
        if any(h is not handler for h in logger.handlers):
            return True
        if not logger.propagate:
            return False
        logger = logger.parent
    return False


def _capture_warnings() -> None:
    if _CAPTURE not in _PACKAGE_LOGGER.handlers:
        _PACKAGE_LOGGER.addHandler(_CAPTURE)


# ---------------------------------------------------------------------------
# Summaries
# ---------------------------------------------------------------------------

_RANK: dict[str, int] = {"ok": 0, "skipped": 1, "warning": 2, "failed": 3}


@dataclass(frozen=True)
class StageSummary:
    """One row of a build's stage view: a stage (per format and plugin) and its totals."""

    stage: str
    plugin: str
    fmt: str | None
    status: Status
    duration: float
    warnings: tuple[str, ...] = ()
    error: str | None = None
    count: int = 1


def _position(name: str) -> float:
    """Where a stage sorts in the pipeline; a ``hook:<event>`` stage sits beside its stage."""
    if name.startswith("hook:"):
        event = name[5:]
        if event == "pre_build":
            return _ORDER["config"] + 0.5
        when, _, stage_name = event.partition("_")
        if stage_name in _ORDER:
            return _ORDER[stage_name] + (-0.5 if when == "before" else 0.5)
    return float(_ORDER.get(name, 99))


def summarize(events: Iterable[StageEvent | Mapping[str, Any]]) -> list[StageSummary]:
    """One row per (format, stage, plugin) from ``end`` events, in pipeline order.

    Spans of the same stage add up; the worst status wins.
    """
    rows: dict[tuple[str | None, str, str], dict[str, Any]] = {}
    order: list[tuple[str | None, str, str]] = []
    for item in events:
        event = item if isinstance(item, StageEvent) else StageEvent.from_dict(item)
        if event.kind != "end":
            continue
        key = (event.fmt, event.stage, event.plugin)
        row = rows.get(key)
        if row is None:
            rows[key] = {
                "status": event.status or "ok",
                "duration": event.duration,
                "warnings": list(event.warnings),
                "error": event.error,
                "count": 1,
            }
            order.append(key)
            continue
        row["duration"] += event.duration
        row["warnings"].extend(event.warnings)
        row["error"] = row["error"] or event.error
        row["count"] += 1
        status = event.status or "ok"
        if _RANK[status] > _RANK[row["status"]]:
            row["status"] = status

    fmt_order: dict[str | None, int] = {}
    for fmt, _stage, _plugin in order:
        fmt_order.setdefault(fmt, len(fmt_order))
    first_seen = {key: index for index, key in enumerate(order)}

    def sort_key(key: tuple[str | None, str, str]) -> tuple[int, int, float, int]:
        fmt, name, _plugin = key
        # Document-level stages (no format) first, then each format in build order;
        # post_build hooks last of all.
        group = 2 if name == "hook:post_build" else 0 if fmt is None else 1
        return (group, fmt_order[fmt], _position(name), first_seen[key])

    return [
        StageSummary(
            stage=name,
            plugin=plugin,
            fmt=fmt,
            status=rows[(fmt, name, plugin)]["status"],
            duration=rows[(fmt, name, plugin)]["duration"],
            warnings=tuple(rows[(fmt, name, plugin)]["warnings"]),
            error=rows[(fmt, name, plugin)]["error"],
            count=rows[(fmt, name, plugin)]["count"],
        )
        for fmt, name, plugin in sorted(order, key=sort_key)
    ]


__all__ = [
    "CORE",
    "FORMAT_STAGES",
    "SKIPPABLE",
    "STAGES",
    "Run",
    "StageError",
    "StageEvent",
    "StageHandle",
    "StageSummary",
    "begin",
    "check_skips",
    "config_problems",
    "config_skips",
    "current",
    "fail_open",
    "is_skipped",
    "output_format",
    "run",
    "skipped",
    "stage",
    "subscribe",
    "summarize",
]
