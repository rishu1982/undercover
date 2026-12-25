"""The UnderCover Agent."""

import json
import os
from typing import Any, Literal

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langchain_core.tools import BaseTool, tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

BACKEND_URL = "http://localhost:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
MODEL_TIMEOUT_SECONDS = 120
DEFAULT_MODEL = "openrouter/free"


class Refused(Exception):
    """The backend refused to start work on a claim."""


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=30)


def get(path: str) -> Any:
    """Read from the backend, raising on an error."""
    with backend() as client:
        response = client.get(path)
    response.raise_for_status()
    return response.json()


def post(path: str, body: dict[str, Any]) -> str:
    """Write to the backend and give the model its answer, including a refusal."""
    with backend() as client:
        response = client.post(path, json=body)
    if response.is_success:
        return response.text
    return f"Refused ({response.status_code}): {response.json()['detail']}"


def tools(claim_id: str) -> list[BaseTool]:
    """Return the agent's tools, each bound to the one claim it is working."""

    @tool
    def get_claim() -> str:
        """Get the claim in full: story, items, documents, policy, plan and history."""
        return json.dumps(get(f"/api/claims/{claim_id}"), ensure_ascii=False)

    @tool
    def get_policy_wording() -> str:
        """Get the policy wording, which every decision follows."""
        return get("/api/policy-wording")["text"]

    @tool(parse_docstring=True)
    def record_decision(
        decision: Literal["approve", "decline", "refer"],
        payout: float,
        reason: str,
        policy_section: str,
    ) -> str:
        """Record the decision on the claim.

        Args:
            decision: approve, decline or refer.
            payout: The amount to pay in US dollars, 0 unless you approve.
            reason: Why, in two or three plain sentences.
            policy_section: The section of the policy wording relied on.
        """
        return post(
            f"/api/claims/{claim_id}/decision",
            {
                "decision": decision,
                "payout": payout,
                "reason": reason,
                "policy_section": policy_section,
            },
        )

    @tool(parse_docstring=True)
    def pay_claim(amount: float) -> str:
        """Pay the approved payout on the claim.

        Args:
            amount: The approved payout in US dollars.
        """
        return post(f"/api/claims/{claim_id}/pay", {"amount": amount})

    return [get_claim, get_policy_wording, record_decision, pay_claim]


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or OpenRouter's free router by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
        timeout=MODEL_TIMEOUT_SECONDS,
    )


def steps(message: BaseMessage) -> list[tuple[str, str]]:
    """Turn one of the agent's messages into steps for the dashboard."""
    if isinstance(message, ToolMessage):
        return [("tool_result", str(message.text))]
    found = [("reply", str(message.text))] if message.text else []
    if isinstance(message, AIMessage):
        for call in message.tool_calls:
            args = (
                f" {json.dumps(call['args'], ensure_ascii=False)}"
                if call["args"]
                else ""
            )
            found.append(("tool_call", call["name"] + args))
    return found


def waiting_claims() -> list[str]:
    """Return the ids of the waiting claims, in queue order."""
    return [c["claim_id"] for c in get("/api/claims") if c["status"] == "waiting"]


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Work one claim, recording each step with the backend, and return the reply."""
    with backend() as client:
        started = client.post(f"/api/claims/{claim_id}/start")
    if not started.is_success:
        raise Refused(started.json()["detail"])
    instructions = get("/api/instructions")["text"]
    agent = create_agent(
        llm or model(), tools=tools(claim_id), system_prompt=instructions
    )
    reply = ""
    for update in agent.stream(
        {"messages": [{"role": "user", "content": f"Decide claim {claim_id}."}]},
        config={"configurable": {"thread_id": thread_id}},
        stream_mode="updates",
    ):
        for node in update.values():
            for message in node["messages"]:
                for kind, content in steps(message):
                    post(
                        f"/api/claims/{claim_id}/steps",
                        {"kind": kind, "content": content},
                    )
                    if kind == "reply":
                        reply = content
    return reply
