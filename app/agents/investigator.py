"""Agent enquêteur : choisit des outils, observe, puis rédige une synthèse.

Boucle LangGraph : choisir -> agir -> choisir ... -> rédiger. Il ne décide jamais.

Garde-fous : outils en liste fermée, appelés une fois chacun ; vérifications imposées ;
constats produits par le code ; synthèse rejetée si elle contient un nombre absent des
constats ; au moindre échec du modèle de langage, repli sur les règles.
"""
from __future__ import annotations

import logging
import re
from collections.abc import Callable
from datetime import UTC, datetime
from typing import TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from app.agents.findings import Finding, Investigation, Step
from app.agents.llm import LLM_ERRORS, ask
from app.agents.tools import MANDATORY, TOOLS, CaseFile
from app.config import Settings

logger = logging.getLogger(__name__)

_CHOOSE = (
    "Tu enquêtes sur une demande de crédit ambiguë. Choisis le prochain outil à consulter, "
    "ou 'finish' si les constats suffisent. Tu ne décides jamais du crédit. Réponds en français."
)
_WRITE = (
    "Tu es l'assistant d'un analyste crédit. À partir des constats reçus, réponds en français : "
    "'summary' résume en phrases simples ce qui reste à vérifier, 'questions' pose au demandeur "
    "des questions courtes. Aucun chiffre, aucun avis d'accord ou de refus."
)


class Choice(BaseModel):
    tool: str
    reason: str = Field(max_length=300)


class Synthesis(BaseModel):
    summary: str = Field(min_length=20, max_length=1200)
    questions: list[str] = Field(max_length=3)


class State(TypedDict):
    case: CaseFile
    use_llm: bool
    llm_failed: bool
    next_tool: str
    steps: list[Step]
    findings: list[Finding]


def _facts(findings: list[Finding]) -> str:
    return "\n".join(f"- {f.title} : {f.evidence}" for f in findings) or "Aucun constat."


def _numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:[.,]\d+)?", text))


def _template(findings: list[Finding]) -> tuple[str, list[str]]:
    flagged = [f for f in findings if f.attention]
    if flagged:
        summary = f"{len(flagged)} point(s) à vérifier : " + " ; ".join(
            f"{f.title} ({f.evidence})" for f in flagged
        ) + "."
    else:
        summary = "Les vérifications ne relèvent aucun point particulier."
    return summary, list(dict.fromkeys(f.question for f in flagged if f.question))[:5]


def investigate(case: CaseFile, ambiguous: bool, settings: Settings) -> Investigation:
    def choose(state: State) -> dict:
        done = {s.tool for s in state["steps"]}
        remaining = [name for name in TOOLS if name not in done]
        if not remaining:
            return {"next_tool": ""}
        if state["use_llm"] and not state["llm_failed"]:
            menu = "\n".join(f"{n} : {TOOLS[n][0]}" for n in remaining)
            try:
                choice = ask(
                    _CHOOSE,
                    f"Constats :\n{_facts(state['findings'])}\n\nOutils :\n{menu}\nfinish : terminer",
                    Choice, settings,
                )
            except LLM_ERRORS as exc:
                logger.warning("Modèle de langage indisponible : %s", type(exc).__name__)
                return {"llm_failed": True, "next_tool": remaining[0]}
            if choice.tool in remaining:
                step = Step(tool=choice.tool, reason=choice.reason, chosen_by="llm")
                return {"next_tool": choice.tool, "steps": [*state["steps"], step]}
            missing = [n for n in MANDATORY if n in remaining]
            return {"next_tool": missing[0] if missing else ""}
        return {"next_tool": remaining[0]}

    def act(state: State) -> dict:
        name = state["next_tool"]
        steps = state["steps"]
        if not steps or steps[-1].tool != name:  # choisi par les règles
            steps = [*steps, Step(tool=name, reason="Vérification prévue par la procédure",
                                  chosen_by="rules")]
        return {"steps": steps, "findings": [*state["findings"], *TOOLS[name][1](state["case"])]}

    graph = StateGraph(State)
    graph.add_node("choose", choose)
    graph.add_node("act", act)
    graph.add_edge(START, "choose")
    graph.add_conditional_edges("choose", lambda s: "act" if s["next_tool"] else END, ["act", END])
    graph.add_edge("act", "choose")
    use_llm = bool(settings.ollama_model) and ambiguous  # dossier net : inutile de payer le modèle
    final = graph.compile().invoke({
        "case": case, "use_llm": use_llm, "llm_failed": False, "next_tool": "",
        "steps": [], "findings": [],
    })

    findings = final["findings"]
    summary, questions = _template(findings)
    mode = "rules"
    if use_llm and not final["llm_failed"]:
        facts = _facts(findings)
        try:
            text = ask(_WRITE, f"Constats :\n{facts}", Synthesis, settings)
            written = " ".join([text.summary, *text.questions])
            if _numbers(written) <= _numbers(facts) and _WRITE[:40] not in written:
                summary, questions, mode = text.summary, text.questions, "llm"
            else:
                logger.warning("Synthèse rejetée : nombre inventé ou consigne recopiée")
        except LLM_ERRORS as exc:
            logger.warning("Synthèse indisponible : %s", type(exc).__name__)
    return Investigation(
        created_at=datetime.now(UTC).isoformat(timespec="seconds"), mode=mode, ambiguous=ambiguous,
        steps=final["steps"], findings=findings, summary=summary, questions=questions,
    )
