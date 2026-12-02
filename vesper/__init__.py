"""Vesper: an agent that works through a repository's backlog while its maintainer is away.

This package is the runner: plain code that keeps the time, picks and claims the issues,
starts the workers and writes down what happened. The design is docs/design.md.
"""

# Python's packaging has no word for "pre-alpha"; ".devN" is its spelling of a version that
# is not yet released. docs/process.md, section 2, says what the stages mean.
__version__ = "0.1.0.dev0"
STAGE = "pre-alpha"


class VesperError(Exception):
    """Something Vesper cannot go on with, said in words the maintainer can act on."""
