"""Exception types shared by every contract in this package.

One error type is deliberate. A caller catching a contract violation should not
have to know which module noticed the problem: a rejected aspect ratio, an
unsupported effort value and a schema keyword xAI does not implement are the
same class of event, and all of them are discovered before the request leaves
the process.
"""

from __future__ import annotations


class GrokContractError(ValueError):
    """A request xAI would reject, caught locally before it is sent.

    Subclasses ``ValueError`` because every case is a bad value in the request,
    not a transport or environment failure.
    """


class GrokAPIError(RuntimeError):
    """An error response xAI actually returned, carrying status and body.

    This is the one failure the local contract cannot prevent, so it is kept
    separate from ``GrokContractError``: by the time this is raised, the request
    was well-formed and the provider rejected it for its own reasons.
    """

    def __init__(self, status: int, body: str, url: str):
        super().__init__(f"xAI returned HTTP {status} for {url}: {body[:500]}")
        self.status = status
        self.body = body
        self.url = url
