"""
Lab Orchestrator - the single agent described in docs/architecture.md
Section 3 (one orchestrator + typed tools, not five separate LLM agents).

Uses the OpenAI Chat Completions API with tool calling. If no OPENAI_API_KEY
is configured, falls back to a small deterministic rule-based responder so
the rest of the application (data, analytics, ML, XAI) remains fully demoable
without requiring an API key - this is called out explicitly in the chat
response via `used_llm: false`.
"""
from __future__ import annotations

import json
import os
from typing import Optional

from app.agent import guardrails
from app.agent.tools import TOOL_FUNCTIONS, TOOL_SCHEMAS
from app.schemas.lab import AgentAction, ChatMessage, ChatResponse, ToolTrace

# Default model - override via OPENAI_MODEL env var.
# Must support function/tool calling.
_DEFAULT_MODEL = "gpt-4o-mini"
MODEL_NAME = os.environ.get("OPENAI_MODEL", _DEFAULT_MODEL)
MAX_TOOL_TURNS = 5

SYSTEM_PROMPT = """You are the LabInsight AI orchestrator, embedded in a laboratory-results \
analysis platform. You have tools that read the user's actual lab data, run \
statistics, train/explain ML models, and search a small curated educational \
knowledge base.

Rules you must always follow:
- Never invent a lab value, reference range, or historical data point. Only use \
values returned by your tools.
- Never state or imply a medical diagnosis (e.g. "you have anemia"). Describe \
observations and statistical patterns instead, and say that laboratory data \
alone is not sufficient for a diagnosis.
- Never recommend a medication, dosage, or treatment. Suggest the user discuss \
concerning or persistent results with a qualified healthcare professional.
- When explaining an ML prediction, describe it as the model's statistical \
estimate with named influential features - never as a fact about the patient's \
biology, and never as "clinical-grade."
- If a tool returns an error or insufficient data, say so plainly rather than \
filling the gap with your own knowledge.
- Prefer calling a tool over calculating anything yourself, even something \
that looks simple.
- When you use information from search_medical_knowledge, mention that it's \
general educational reference material, not personalized advice.
- If the user's dataset is synthetic demo data, mention that clearly when \
discussing results or predictions derived from it.

When you're done gathering information, give a concise, plain-language answer. \
If a chart or prediction panel would help, you may end your turn by describing \
what to show; the application will render it."""


def _client():
    try:
        import openai
    except ImportError:
        return None

    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    return openai.OpenAI(api_key=api_key)


def _to_openai_messages(history: list[ChatMessage], user_message: str) -> list[dict]:
    """Convert stored history into OpenAI chat-completions message format.
    Only user/assistant turns are kept; tool traces are not replayed."""
    messages: list[dict] = []
    for m in history:
        if m.role in ("user", "assistant"):
            messages.append({"role": m.role, "content": m.content})
    messages.append({"role": "user", "content": user_message})
    return messages


def _to_openai_tools() -> list[dict]:
    """Convert the Anthropic-style TOOL_SCHEMAS entries into OpenAI tool
    definitions. Keeping the source of truth in tools.py means only this
    translation layer needs to change if the provider changes again."""
    openai_tools = []
    for schema in TOOL_SCHEMAS:
        openai_tools.append(
            {
                "type": "function",
                "function": {
                    "name": schema["name"],
                    "description": schema["description"],
                    "parameters": schema["input_schema"],
                },
            }
        )
    return openai_tools


def _infer_actions_from_trace(trace: list[ToolTrace]) -> list[AgentAction]:
    """Deterministically derive UI actions from which tools were called,
    rather than asking the LLM to also emit a separate structured action -
    this keeps the action vocabulary consistent and testable.

    Deduplicates by (type, payload) so repeated tool calls don't emit
    duplicate UI actions.
    """
    seen: set[tuple] = set()
    actions: list[AgentAction] = []

    def _add(action_type: str, payload: dict) -> None:
        try:
            key = (action_type, tuple(sorted(payload.items())))
        except TypeError:
            # payload contains an unhashable value; fall back to no dedup
            actions.append(AgentAction(type=action_type, payload=payload))
            return
        if key in seen:
            return
        seen.add(key)
        actions.append(AgentAction(type=action_type, payload=payload))

    for t in trace:
        if t.tool_name == "generate_chart":
            _add("SHOW_TREND", t.arguments)
        elif t.tool_name == "run_ml_prediction":
            _add("SHOW_PREDICTION", t.arguments)
        elif t.tool_name == "explain_prediction":
            _add("SHOW_FEATURE_IMPORTANCE", t.arguments)

    return actions


def run_chat(
    message: str, selected_test: Optional[str], history: list[ChatMessage]
) -> ChatResponse:
    client = _client()
    if client is None:
        return _fallback_response(message, selected_test)

    contextual_message = message
    if selected_test:
        contextual_message = f"[Context: the user currently has '{selected_test}' selected]\n{message}"

    messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}]
    messages.extend(_to_openai_messages(history, contextual_message))

    tools = _to_openai_tools()
    tool_trace: list[ToolTrace] = []

    for _ in range(MAX_TOOL_TURNS):
        response = client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            tools=tools,
            tool_choice="auto",
            max_tokens=1024,
        )

        choice = response.choices[0]
        assistant_msg = choice.message

        # No tool calls → this is the final answer.
        if not assistant_msg.tool_calls:
            final_text = (assistant_msg.content or "").strip() or "I wasn't able to generate a response."
            guarded = guardrails.check_and_soften(final_text)
            return ChatResponse(
                message=guarded.text,
                actions=_infer_actions_from_trace(tool_trace),
                tool_trace=tool_trace,
                used_llm=True,
            )

        # Record the assistant's tool-call turn, then append tool results.
        messages.append(
            {
                "role": "assistant",
                "content": assistant_msg.content or "",
                "tool_calls": [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in assistant_msg.tool_calls
                ],
            }
        )

        for tc in assistant_msg.tool_calls:
            fn = TOOL_FUNCTIONS.get(tc.function.name)
            try:
                parsed_args = json.loads(tc.function.arguments) if tc.function.arguments else {}
            except json.JSONDecodeError:
                parsed_args = {}

            if fn is None:
                result: dict = {"error": f"Unknown tool '{tc.function.name}'"}
            else:
                try:
                    result = fn(**parsed_args)
                except Exception as exc:  # keep the loop alive on tool bug
                    result = {"error": f"Tool '{tc.function.name}' failed: {exc}"}

            tool_trace.append(
                ToolTrace(
                    tool_name=tc.function.name,
                    arguments=parsed_args,
                    result_summary=json.dumps(result, default=str)[:300],
                )
            )

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(result, default=str),
                }
            )

    return ChatResponse(
        message="I gathered some information but ran out of steps before finishing. Try asking a more specific question.",
        actions=_infer_actions_from_trace(tool_trace),
        tool_trace=tool_trace,
        used_llm=True,
    )


def _fallback_response(message: str, selected_test: Optional[str]) -> ChatResponse:
    """Rule-based responder used when no LLM API key is configured. Covers
    the most common intents deterministically so the app is demoable without
    any external dependency."""
    lowered = message.lower()
    tool_trace: list[ToolTrace] = []

    if guardrails.is_diagnosis_request(message):
        return ChatResponse(
            message=(
                "I can't diagnose conditions from lab results. I can show you "
                "how a value compares to its reference range and how it has "
                "changed over time - for anything concerning, please talk to "
                "a healthcare professional."
            ),
            used_llm=False,
        )

    if guardrails.is_medication_request(message):
        return ChatResponse(
            message="I can't recommend medications or dosages. Please consult a pharmacist or your healthcare provider.",
            used_llm=False,
        )

    test_name = selected_test
    for candidate in ["hemoglobin", "creatinine", "glucose", "sodium", "potassium", "bun", "chloride", "co2"]:
        if candidate in lowered:
            test_name = candidate.capitalize()
            break

    if test_name and ("trend" in lowered or "change" in lowered or "history" in lowered):
        from app.agent.tools import calculate_change, generate_chart

        change = calculate_change(test_name)
        tool_trace.append(ToolTrace(
            tool_name="calculate_change",
            arguments={"test_name": test_name},
            result_summary=json.dumps(change, default=str)[:300],
        ))
        generate_chart([test_name])
        tool_trace.append(ToolTrace(
            tool_name="generate_chart",
            arguments={"test_names": [test_name]},
            result_summary="chart data generated",
        ))

        if "error" in change:
            return ChatResponse(message=change["error"], used_llm=False, tool_trace=tool_trace)

        msg = (
            f"{test_name} {change['direction']} from {change['first_value']} to "
            f"{change['last_value']} ({change['percent_change']}%). "
            f"Data sufficiency: {change['data_sufficiency']}. "
            "This describes the trend in your data - it isn't a diagnosis."
        )
        return ChatResponse(
            message=msg,
            actions=[AgentAction(type="SHOW_TREND", payload={"test_names": [test_name]})],
            tool_trace=tool_trace,
            used_llm=False,
        )

    if test_name:
        from app.agent.tools import calculate_statistics, get_reference_range

        stats = calculate_statistics(test_name)
        ref = get_reference_range(test_name)
        tool_trace.append(ToolTrace(
            tool_name="calculate_statistics",
            arguments={"test_name": test_name},
            result_summary=json.dumps(stats, default=str)[:300],
        ))

        if "error" in stats:
            return ChatResponse(message=stats["error"], used_llm=False, tool_trace=tool_trace)

        range_text = (
            f"reference range {ref['low']}-{ref['high']} {ref.get('unit', '')}"
            if ref.get("reference_range_available")
            else "no reference range available for this result"
        )
        msg = (
            f"Latest {test_name}: {stats['latest_value']} "
            f"(status: {stats['latest_status']}, {range_text}). "
            f"Across {stats['n']} recorded value(s), mean is {stats['mean']}."
        )
        return ChatResponse(message=msg, used_llm=False, tool_trace=tool_trace)

    return ChatResponse(
        message=(
            "I can help you explore your lab results - try asking about a "
            "specific test, e.g. \"What's my glucose trend?\" or \"Explain my "
            "creatinine result.\" (Note: no LLM API key is configured, so I'm "
            "using simplified rule-based responses for this demo.)"
        ),
        used_llm=False,
    )