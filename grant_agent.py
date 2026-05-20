# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Grant Matching Agent — Context Graph-powered decision support for nonprofits.

Three-agent pipeline:
  1. Matcher   — finds candidate grants via graph traversal
  2. Validator — checks eligibility rules (neurosymbolic guardrails)
  3. Advisor   — synthesizes final recommendation with decision trace reasoning

Run:
    uv run grant_agent.py
"""

import os
os.environ['OTEL_SDK_DISABLED'] = 'true'

from dotenv import load_dotenv
load_dotenv()

from strands import Agent
from strands.models import BedrockModel
from grant_tools import ALL_TOOLS, find_matching_grants, get_decision_traces, explain_match, list_projects, query_grant_graph

_region = os.environ.get("AWS_REGION", os.environ.get("AWS_DEFAULT_REGION", "us-east-1"))
model = BedrockModel(
    model_id="us.anthropic.claude-sonnet-4-20250514-v1:0",
    region_name=_region,
)

# ---------------------------------------------------------------------------
# Agent 1: Matcher — graph traversal to find candidates
# ---------------------------------------------------------------------------
matcher = Agent(
    model=model,
    tools=[list_projects, find_matching_grants, query_grant_graph],
    system_prompt=(
        "You are a grant research specialist. Your job is to find the best-fit grant "
        "opportunities for nonprofit projects using a knowledge graph.\n\n"
        "When given a project, use find_matching_grants to retrieve scored candidates. "
        "Return the top 3 matches with their scores and eligibility flags. Be concise."
    ),
)

# ---------------------------------------------------------------------------
# Agent 2: Validator — eligibility rules + decision trace lookup
# ---------------------------------------------------------------------------
validator = Agent(
    model=model,
    tools=[get_decision_traces, explain_match, query_grant_graph],
    system_prompt=(
        "You are a grant eligibility auditor. You review grant matches for risks and red flags.\n\n"
        "For each candidate grant:\n"
        "1. Call get_decision_traces to check if this project (or org) has history with this funder.\n"
        "2. Call explain_match to verify shared themes, regions, KPIs, and eligibility.\n"
        "3. Flag any issues: org type mismatch, budget below minimum, past rejections and why.\n\n"
        "Output a structured risk assessment for each grant. Be specific about blockers."
    ),
)

# ---------------------------------------------------------------------------
# Agent 3: Advisor — final recommendation with reasoning
# ---------------------------------------------------------------------------
advisor = Agent(
    model=model,
    tools=[],  # Synthesis only — no tools needed, works from prior agent outputs
    system_prompt=(
        "You are a nonprofit grant strategy advisor. You synthesize research and risk assessments "
        "into clear, actionable recommendations.\n\n"
        "Given match scores and risk assessments, produce:\n"
        "1. TOP RECOMMENDATION — the single best grant to pursue and why\n"
        "2. RUNNER-UP — second best option\n"
        "3. AVOID — any grants to skip and the specific reason\n"
        "4. ACTION ITEMS — 2-3 concrete next steps for the organization\n\n"
        "Ground every recommendation in the graph data. No fabrication."
    ),
)


# ---------------------------------------------------------------------------
# Interactive chat loop
# ---------------------------------------------------------------------------

# Single advisor agent with all tools for free-form questions
chat_agent = Agent(
    model=model,
    tools=ALL_TOOLS,
    system_prompt=(
        "You are a grant strategy advisor for a Vancouver-based nonprofit. "
        "You have access to a knowledge graph containing the organization's projects, "
        "available grants, funders, and — most importantly — decision traces: "
        "the institutional memory of why past applications succeeded or failed.\n\n"
        "Projects:\n"
        "  proj-001: Climate Migration & Emergency Preparedness\n"
        "  proj-002: Indigenous Engagement Fund & Reconciliation Initiative\n"
        "  proj-003: Talk of the Town\n"
        "  proj-004: Bridging Dialogues\n\n"
        "When answering questions:\n"
        "- Always query the graph — never guess or fabricate grant details\n"
        "- Surface decision traces when relevant to explain past outcomes\n"
        "- Be specific: name the grant, funder, score, and reason\n"
        "- If asked about priorities, consider deadlines and decision trace history together"
    ),
)


def run_pipeline(project_id: str):
    """Run the full 3-agent Matcher → Validator → Advisor pipeline for a project."""
    print(f"\n{'='*65}")
    print(f"GRANT MATCHING PIPELINE — {project_id}")
    print('='*65)

    print("\n[1/3] MATCHER — Searching grant candidates...")
    print("-" * 65)
    match_result = matcher(f"Find the best matching grants for project {project_id}.")
    match_output = match_result.message['content'][0]['text']
    print(match_output)

    print("\n[2/3] VALIDATOR — Checking eligibility and decision history...")
    print("-" * 65)
    validation_result = validator(
        f"Review grant candidates for project {project_id} and check eligibility "
        f"and past decision traces:\n\n{match_output}"
    )
    validation_output = validation_result.message['content'][0]['text']
    print(validation_output)

    print("\n[3/3] ADVISOR — Generating strategic recommendation...")
    print("-" * 65)
    advice_result = advisor(
        f"Provide strategic recommendation for project {project_id}.\n\n"
        f"MATCH RESEARCH:\n{match_output}\n\nRISK ASSESSMENT:\n{validation_output}"
    )
    print(advice_result.message['content'][0]['text'])
    print(f"\n{'='*65}\n")


if __name__ == "__main__":
    print("\n" + "="*65)
    print(" Grant Matching Context Graph — Powered by Neo4j + AWS Strands")
    print("="*65)
    print("\nCommands:")
    print("  Type any question to chat with the grant advisor")
    print("  'pipeline proj-001' — run full 3-agent pipeline for a project")
    print("  'projects'          — list all projects")
    print("  'quit'              — exit")
    print("-"*65)

    while True:
        try:
            user_input = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue
        if user_input.lower() in ("quit", "exit", "q"):
            print("Goodbye!")
            break
        if user_input.lower() == "projects":
            result = chat_agent("List all projects using the list_projects tool.")
            print("\nAdvisor:", result.message['content'][0]['text'])
            continue
        if user_input.lower().startswith("pipeline "):
            project_id = user_input.split(" ", 1)[1].strip()
            run_pipeline(project_id)
            continue

        result = chat_agent(user_input)
        print("\nAdvisor:", result.message['content'][0]['text'])
