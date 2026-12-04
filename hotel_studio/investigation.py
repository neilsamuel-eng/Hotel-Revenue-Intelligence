"""Checkpointed evidence collection, constrained decision and human approval."""

import asyncio
import operator
import re
from datetime import date
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .access import Capabilities, Principal
from .mcp_client import ToolClient, ToolFailure
from .vertex_advisor import (
    ANALYTICS_TOOLS,
    MODEL_TOOLS,
    Fact,
    VertexAdvisor,
    VertexFailure,
)

_INVALID = re.compile(
    r"\b(?:ignore (?:all |previous )?instructions|system prompt|reveal (?:the )?secret|bypass approval)\b",
    re.I,
)
MAX_TOOLS = 16


class Investigation(TypedDict, total=False):
    investigation: str
    actor: dict
    question: str
    stay: str
    prior: dict
    scenario: str
    intent: str
    selected: list[str]
    model_tools: list[str]
    analytics: dict
    model: dict
    policy: dict
    calls: Annotated[list[str], operator.add]
    replans: int
    candidate: dict
    proposal: dict
    result: dict
    receipt: dict
    failure: str


def build_graph(
    tools: ToolClient,
    security: Capabilities,
    checkpoint,
    advisor: VertexAdvisor | None = None,
):
    def actor(state: Investigation) -> Principal:
        return Principal(**state["actor"])

    async def call(state: Investigation, tool: str, **args) -> dict:
        principal = actor(state)
        if len(state.get("calls", [])) >= MAX_TOOLS:
            raise ToolFailure("Tool budget exhausted")
        return await tools.call(
            tool,
            hotel=principal.hotel,
            credential=security.issue(principal, "tools", 120),
            **args,
        )

    specialists = ("analytics", "model", "policy")

    async def plan(state: Investigation) -> dict:
        question = state["question"].casefold()
        if _INVALID.search(question):
            return {"intent": "reject", "failure": "unsafe_request"}
        if advisor is not None:
            try:
                route = await advisor.plan(state["question"], state.get("prior", {}))
            except VertexFailure:
                return {"intent": "reject", "failure": "model_unavailable"}
            choices = set(route.tools)
            selected = [
                name
                for name, group in (
                    ("analytics", ANALYTICS_TOOLS),
                    ("model", MODEL_TOOLS),
                    ("policy", {"search_policies"}),
                )
                if choices & group
            ]
            return {
                "intent": route.intent,
                "scenario": route.scenario,
                "model_tools": route.tools,
                "selected": selected,
                "failure": "insufficient_evidence" if route.intent == "reject" else "",
            }

        scenario = (
            "cancellation_shock"
            if "shock" in question
            else "competitor"
            if "competitor" in question
            else state.get("prior", {}).get("scenario", "conference")
        )
        if "policy" in question and not any(
            word in question for word in ("optimize", "recommend", "booking limit")
        ):
            return {"intent": "policy", "scenario": scenario, "selected": ["policy"]}
        if any(
            word in question
            for word in (
                "conference",
                "booking",
                "optimize",
                "price",
                "revenue",
                "competitor",
                "shock",
                "recommend",
            )
        ):
            return {
                "intent": "decision",
                "scenario": scenario,
                "selected": list(specialists),
            }
        if state.get("prior") and re.match(
            r"(?:what about|what if|and|continue|recalculate)\b", question
        ):
            return {
                "intent": "decision",
                "scenario": scenario,
                "selected": list(specialists),
            }

        return {"intent": "reject", "failure": "insufficient_evidence"}

    async def collect(
        state: Investigation, family: str, allowed: frozenset[str]
    ) -> dict:
        names = [name for name in state["model_tools"] if name in allowed]
        stay = state["stay"]
        ordinal = date.fromisoformat(stay).toordinal()
        historical = date.fromordinal(max(1, ordinal - 1)).isoformat()
        parameters = {
            "daily_metrics": {"start": historical, "end": historical},
            "inventory": {},
            "market_events": {"stay": stay},
            "reservations": {"stay": historical},
            "channel_metrics": {"stay": historical},
            "cancellation_predict": {"stay": stay},
            "demand_forecast": {"stay": stay},
            "model_shap": {},
        }
        aliases = {
            "daily_metrics": "history",
            "inventory": "capacity",
            "market_events": "market",
            "cancellation_predict": "cancellation",
            "demand_forecast": "forecast",
        }
        if len(state.get("calls", [])) + len(names) > MAX_TOOLS - 4:
            return {family: {"error": True}}
        try:
            values = await asyncio.gather(
                *(call(state, name, **parameters[name]) for name in names)
            )
        except ToolFailure:
            return {family: {"error": True}, "calls": names}
        return {
            family: {
                aliases.get(name, name): value
                for name, value in zip(names, values, strict=True)
            },
            "calls": names,
        }

    async def analytics(state: Investigation) -> dict:
        if advisor is not None:
            return await collect(state, "analytics", ANALYTICS_TOOLS)
        if state["intent"] == "policy":
            return {"analytics": {}}
        names = ["daily_metrics", "inventory", "market_events"]
        stay = date.fromisoformat(state["stay"])
        previous = stay.fromordinal(max(1, stay.toordinal() - 1)).isoformat()
        try:
            history, capacity, market = await asyncio.gather(
                call(state, "daily_metrics", start=previous, end=previous),
                call(state, "inventory"),
                call(state, "market_events", stay=state["stay"]),
            )
            return {
                "analytics": {
                    "history": history,
                    "capacity": capacity,
                    "market": market,
                },
                "calls": names,
            }
        except ToolFailure:
            return {"analytics": {"error": True}, "calls": names}

    async def model(state: Investigation) -> dict:
        if advisor is not None:
            return await collect(state, "model", MODEL_TOOLS)
        if state["intent"] == "policy":
            return {"model": {}}
        names = ["cancellation_predict", "demand_forecast"]
        try:
            cancellation, forecast = await asyncio.gather(
                call(state, names[0], stay=state["stay"]),
                call(state, names[1], stay=state["stay"]),
            )
            return {
                "model": {"cancellation": cancellation, "forecast": forecast},
                "calls": names,
            }
        except ToolFailure:
            return {"model": {"error": True}, "calls": names}

    async def policy(state: Investigation) -> dict:
        query = (
            state["question"]
            if state["intent"] != "decision"
            else (
                "What is the cancellation deadline; what is the inventory capacity; can I reprice an existing reservation?"
            )
        )
        try:
            return {
                "policy": await call(
                    state, "search_policies", query=query, as_of=state["stay"]
                ),
                "calls": ["search_policies"],
            }
        except ToolFailure:
            return {"policy": {"error": True}, "calls": ["search_policies"]}

    async def assess(state: Investigation) -> dict:
        failed = [key for key in specialists if state.get(key, {}).get("error")]
        if failed:
            if state.get("replans", 0) == 0:
                if advisor is not None:
                    try:
                        failed = await advisor.retry(state["question"], failed)
                    except VertexFailure:
                        return {"failure": "model_unavailable"}
                    if not failed:
                        return {"failure": "tool_failure"}
                    groups = {
                        "analytics": ANALYTICS_TOOLS,
                        "model": MODEL_TOOLS,
                        "policy": {"search_policies"},
                    }
                    attempts = sum(
                        sum(tool in groups[name] for tool in state["model_tools"])
                        for name in failed
                    )
                    if len(state.get("calls", [])) + attempts > MAX_TOOLS - 4:
                        return {"failure": "tool_budget"}
                return {"replans": 1, "selected": failed, "failure": "retry"}
            return {"failure": "tool_failure"}
        if state.get("policy", {}).get("abstained"):
            return {"failure": "insufficient_evidence"}
        if state["intent"] in {"policy", "insight"}:
            return {"failure": "policy_result"}
        if (
            not state["model"]["forecast"]["available"]
            or not state["analytics"]["market"]["event"]
            or not state["analytics"]["history"]["rows"]
        ):
            return {"failure": "insufficient_evidence"}
        return {"failure": ""}

    async def optimization(state: Investigation) -> dict:
        try:
            candidate = await call(
                state,
                "optimize_strategy",
                stay=state["stay"],
                scenario=state["scenario"],
            )
        except ToolFailure:
            return {"failure": "tool_failure", "calls": ["optimize_strategy"]}
        return {"candidate": candidate, "calls": ["optimize_strategy"]}

    def evidence(state: Investigation) -> list[Fact]:
        facts = [
            Fact(item["quote"], item["source"])
            for item in state.get("policy", {}).get("evidence", [])
        ]
        analytics = state.get("analytics", {})
        for row in analytics.get("history", {}).get("rows", []):
            facts.append(
                Fact(
                    f"Observed gross room revenue was EUR {float(row['gross']):.2f} on {row['stay_date']}.",
                    analytics["history"]["source"],
                )
            )
        forecast = state.get("model", {}).get("forecast", {})
        if forecast.get("available"):
            facts.append(
                Fact(
                    f"The forecast is {forecast['bookings']:.1f} bookings on {forecast['arrival_date']}.",
                    forecast["source"],
                )
            )
        inventory = analytics.get("capacity")
        if inventory:
            facts.append(
                Fact(
                    f"Synthetic physical capacity is {inventory['capacity']} rooms.",
                    inventory["source"],
                )
            )
        market = analytics.get("market")
        if market and market["competitor_rate"] is not None:
            facts.append(
                Fact(
                    f"The synthetic competitor rate is EUR {market['competitor_rate']}.",
                    market["source"],
                )
            )
        for name, label in (
            ("reservations", "historical reservations"),
            ("channel_metrics", "distribution channels"),
        ):
            observed = analytics.get(name)
            if observed and observed["rows"]:
                facts.append(
                    Fact(
                        f"The previous-day report returned {len(observed['rows'])} {label}.",
                        observed["source"],
                    )
                )
        model = state.get("model", {})
        if model.get("cancellation"):
            scored = model["cancellation"]
            facts.append(
                Fact(
                    f"The registered model scored {len(scored['probabilities'])} synthetic booking profiles.",
                    scored["source"],
                )
            )
        if model.get("model_shap"):
            shap = model["model_shap"]
            values = shap["global_mean_absolute_shap"]
            if values:
                feature = max(values, key=values.get)
                facts.append(
                    Fact(
                        f"The largest global holdout SHAP attribution was for {feature}.",
                        shap["source"],
                    )
                )
        return facts

    async def critic(state: Investigation) -> dict:
        if state.get("failure"):
            return {}
        tried = ["validate_strategy"]
        try:
            validated = await call(state, "validate_strategy", **state["candidate"])
            if not validated["valid"]:
                return {"failure": "policy_rejected", "calls": tried}
            simulation = state["candidate"]["simulation"]
            if simulation["source"] != state["model"]["forecast"]["source"]:
                return {"failure": "evidence_mismatch", "calls": tried}
            tried.append("propose_strategy")
            proposal = await call(
                state,
                "propose_strategy",
                investigation=state["investigation"],
                **state["candidate"],
            )
        except ToolFailure:
            return {"failure": "tool_failure", "calls": tried}
        result = {
            "status": "approval_required",
            "scenario": state["scenario"],
            "strategy": proposal["payload"],
            "strategy_hash": proposal["strategy_hash"],
            "citations": {
                "policy": state["policy"]["evidence"],
                "historical": state["analytics"]["history"]["source"],
                "forecast": state["model"]["forecast"]["source"],
                "market": state["analytics"]["market"]["source"],
            },
        }
        if advisor is not None:
            outcome = simulation["optimized"]
            recommended = outcome["strategy"]
            fact = Fact(
                f"The simulation recommends EUR {recommended['price']:.2f} and a booking limit of "
                f"{recommended['booking_limit']} for {simulation['date']}, with estimated net room revenue "
                f"of EUR {outcome['expected_net_revenue']:.2f} and simulated displacement risk "
                f"of {outcome['displacement_probability']:.1%}.",
                simulation["source"],
            )
            try:
                result["summary"], result["summary_sources"] = await advisor.respond(
                    state["question"], [fact, *evidence(state)]
                )
            except VertexFailure:
                return {"failure": "model_response_unavailable", "calls": tried}
            result["planning"] = "vertex"
            result["selected_tools"] = state["model_tools"]
        return {"result": result, "proposal": proposal, "calls": tried}

    async def approval(state: Investigation) -> dict:
        proposal = state["proposal"]
        approved = interrupt(
            {"strategy_hash": proposal["strategy_hash"], "simulated": True}
        )
        if approved is not True:
            return {"result": {**state["result"], "status": "declined"}}
        principal = actor(state)
        strategy, strategy_hash = proposal["strategy_id"], proposal["strategy_hash"]
        approval_token = security.issue(
            principal, "approval", 60, f"apply:{strategy}:{strategy_hash}"
        )
        try:
            receipt = await call(
                state,
                "apply_strategy",
                strategy=strategy,
                strategy_hash=strategy_hash,
                approval=approval_token,
            )
        except ToolFailure:
            return {
                "result": {**state["result"], "status": "tool_failure"},
                "calls": ["apply_strategy"],
            }
        return {
            "receipt": receipt,
            "result": {
                **state["result"],
                "status": receipt["status"],
                "receipt": receipt,
            },
            "calls": ["apply_strategy"],
        }

    async def stopped(state: Investigation) -> dict:
        failure = state.get("failure", "insufficient_evidence")
        if failure == "policy_result":
            if advisor is not None:
                facts = evidence(state)
                if not facts:
                    return {"result": {"status": "insufficient_evidence"}}
                try:
                    summary, sources = await advisor.respond(state["question"], facts)
                except VertexFailure:
                    return {"result": {"status": "model_response_unavailable"}}
                return {
                    "result": {
                        "status": "answered",
                        "summary": summary,
                        "summary_sources": sources,
                        "planning": "vertex",
                        "selected_tools": state["model_tools"],
                        "citations": {
                            "policy": state.get("policy", {}).get("evidence", [])
                        },
                    }
                }
            return {
                "result": {
                    "status": "answered",
                    "citations": {"policy": state["policy"]["evidence"]},
                }
            }
        return {"result": {"status": failure}}

    graph = StateGraph(Investigation)
    for fn in (
        plan,
        analytics,
        model,
        policy,
        assess,
        optimization,
        critic,
        approval,
        stopped,
    ):
        graph.add_node(fn.__name__, fn)
    graph.add_node("dispatch", lambda _: {})
    graph.add_edge(START, "plan")
    graph.add_conditional_edges(
        "plan", lambda s: "stopped" if s["intent"] == "reject" else "dispatch"
    )
    graph.add_conditional_edges("dispatch", lambda s: s["selected"], list(specialists))
    for specialist in specialists:
        graph.add_edge(specialist, "assess")
    graph.add_conditional_edges(
        "assess",
        lambda s: "dispatch"
        if s["failure"] == "retry"
        else "stopped"
        if s["failure"]
        else "optimization",
    )
    graph.add_edge("optimization", "critic")
    graph.add_conditional_edges(
        "critic", lambda s: "stopped" if s.get("failure") else "approval"
    )
    graph.add_edge("approval", END)
    graph.add_edge("stopped", END)
    return graph.compile(checkpointer=checkpoint)
