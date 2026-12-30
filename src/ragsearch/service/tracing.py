"""Records every step of an answer in Langfuse: prompts, replies, times and cost.

Off unless LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are set. The agent is not changed: LangChain
hands the recorder down to every step that runs inside `RunnableLambda`.
"""

import logging
from collections.abc import Callable, Mapping

from langchain_core.runnables import RunnableLambda
from langfuse import Langfuse, propagate_attributes
from langfuse.langchain import CallbackHandler

log = logging.getLogger("ragsearch.service")


def client_from_environment(env: Mapping[str, str]) -> Langfuse | None:
    if not (env.get("LANGFUSE_PUBLIC_KEY") and env.get("LANGFUSE_SECRET_KEY")):
        return None
    return Langfuse()  # reads the two keys and LANGFUSE_BASE_URL itself


class Tracer:
    def __init__(self, client: Langfuse | None, version: str):
        self.client, self.version = client, version

    def run(self, answer: Callable[[str], dict], question: str, caller: str, request_id: str):
        """Returns (what `answer` returned, the trace id or None)."""
        if self.client is None:
            return answer(question), None
        with (
            propagate_attributes(
                user_id=caller, trace_name="answer", tags=[self.version],
                metadata={"request_id": request_id},
            ),
            self.client.start_as_current_observation(
                as_type="agent", name="answer", input=question
            ) as span,
        ):  # fmt: skip
            config = {"callbacks": [CallbackHandler()], "run_name": "self-checking agent"}
            out = RunnableLambda(answer).invoke(question, config=config)
            handed_over = out["handed_over_because"]
            span.update(
                output={"answer": out["answer"], "handed_over_because": handed_over},
                metadata={"cost_usd": out["usd"], "searches": out["searches"]},
            )
            span.score_trace(name="answered", value=0 if handed_over else 1, data_type="BOOLEAN")
            span.score_trace(name="cost_usd", value=out["usd"], data_type="NUMERIC")
            return out, span.trace_id

    def close(self) -> None:
        if self.client is not None:
            self.client.shutdown()  # sends what is still waiting
