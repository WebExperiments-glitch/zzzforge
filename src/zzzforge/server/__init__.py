"""HTTP-facing building blocks.

These modules sit *above* the engine: they turn a build specification into a
panel, score candidates, and shape the results for a web client. They are
deliberately thin — every number still comes from :mod:`zzzforge.damage`,
:mod:`zzzforge.panel` and :mod:`zzzforge.discs`. Nothing here re-derives the
damage model; see ``docs/CONTRACT.md`` for why that boundary matters.

This marker file also makes the directory a regular package, so setuptools
ships it in the wheel. Without it the subpackage is silently dropped.
"""
