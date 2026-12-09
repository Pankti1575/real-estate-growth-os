"""Per-request values available anywhere in the code without passing them around.

Set by RequestContextMiddleware at the start of every HTTP request. Values set here are
visible to dependencies, endpoints and services (they run in copies of this context), but a
value SET inside a sync dependency does not flow back out - so only middleware sets these.
"""

from contextvars import ContextVar

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
client_ip_var: ContextVar[str | None] = ContextVar("client_ip", default=None)
user_agent_var: ContextVar[str | None] = ContextVar("user_agent", default=None)
