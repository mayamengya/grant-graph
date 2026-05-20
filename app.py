# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
GrantGraph — Streamlit frontend.

Run:
    streamlit run app.py
"""

import os
os.environ['OTEL_SDK_DISABLED'] = 'true'

import streamlit as st
from dotenv import load_dotenv
from strands import Agent
from strands.models import BedrockModel
from grant_tools import ALL_TOOLS, find_matching_grants, get_decision_traces, explain_match, list_projects, query_grant_graph

load_dotenv()

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="GrantGraph",
    page_icon="🔗",
    layout="wide",
)

st.title("🔗 GrantGraph")
st.caption("Context-powered grant matching for nonprofits — built with Neo4j + AWS Bedrock")

# ---------------------------------------------------------------------------
# Projects reference
# ---------------------------------------------------------------------------

PROJECTS = {
    "proj-001": "Climate Migration & Emergency Preparedness",
    "proj-002": "Indigenous Engagement & Reconciliation Initiative",
    "proj-003": "Talk of the Town",
    "proj-004": "Bridging Dialogues",
}

# ---------------------------------------------------------------------------
# Model + agents (cached so they don't reload on every interaction)
# ---------------------------------------------------------------------------

@st.cache_resource
def load_agents():
    _region = os.environ.get("AWS_REGION", "us-east-1")
    model = BedrockModel(
        model_id="us.anthropic.claude-sonnet-4-20250514-v1:0",
        region_name=_region,
    )

    matcher = Agent(
        model=model,
        tools=[list_projects, find_matching_grants, query_grant_graph],
        system_prompt=(
            "You are a grant research specialist. Find the best-fit grant opportunities "
            "for nonprofit projects using a knowledge graph. Use find_matching_grants to "
            "retrieve scored candidates. Return the top 3 matches with scores and eligibility flags. Be concise."
        ),
    )
    validator = Agent(
        model=model,
        tools=[get_decision_traces, explain_match, query_grant_graph],
        system_prompt=(
            "You are a grant eligibility auditor. For each candidate grant: "
            "1. Call get_decision_traces to check past history. "
            "2. Call explain_match to verify shared themes, regions, KPIs, and eligibility. "
            "3. Flag any blockers: org type mismatch, budget below minimum, past rejections and why. "
            "Output a structured risk assessment. Be specific."
        ),
    )
    advisor = Agent(
        model=model,
        tools=[],
        system_prompt=(
            "You are a nonprofit grant strategy advisor. Given match scores and risk assessments, produce: "
            "1. TOP RECOMMENDATION — the single best grant and why. "
            "2. RUNNER-UP — second best option. "
            "3. AVOID — grants to skip and the specific reason. "
            "4. ACTION ITEMS — 2-3 concrete next steps. "
            "Ground every recommendation in the data. No fabrication."
        ),
    )
    chat = Agent(
        model=model,
        tools=ALL_TOOLS,
        system_prompt=(
            "You are a grant strategy advisor for a Vancouver-based nonprofit. "
            "You have access to a knowledge graph with projects, grants, funders, and decision traces — "
            "institutional memory of why past applications succeeded or failed.\n\n"
            "Projects: proj-001 (Climate Migration & Emergency Preparedness), "
            "proj-002 (Indigenous Engagement & Reconciliation Initiative), "
            "proj-003 (Talk of the Town), proj-004 (Bridging Dialogues).\n\n"
            "Always query the graph — never guess. Surface decision traces when relevant. "
            "Be specific: name the grant, funder, score, and reason."
        ),
    )
    return matcher, validator, advisor, chat


matcher, validator, advisor, chat_agent = load_agents()

# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------

tab1, tab2 = st.tabs(["🔍 Grant Pipeline", "💬 Ask the Advisor"])

# ---------------------------------------------------------------------------
# Tab 1: Full 3-agent pipeline
# ---------------------------------------------------------------------------

with tab1:
    st.subheader("Run the full grant matching pipeline for a project")
    st.write("Runs 3 agents in sequence: **Matcher → Validator → Advisor**")

    selected = st.selectbox(
        "Select a project",
        options=list(PROJECTS.keys()),
        format_func=lambda x: f"{x} — {PROJECTS[x]}",
    )

    if st.button("Run Pipeline", type="primary"):

        st.divider()

        # Stage 1
        with st.spinner("Matcher — searching grant candidates..."):
            col_label, _ = st.columns([1, 3])
            match_result = matcher(f"Find the best matching grants for project {selected}.")
            match_output = match_result.message['content'][0]['text']

        st.markdown("### 1 — Matcher")
        st.markdown("*Scores all grants against the project by traversing theme, region, and KPI relationships in Neo4j.*")
        st.info(match_output)

        # Stage 2
        with st.spinner("Validator — checking eligibility and decision history..."):
            validation_result = validator(
                f"Review grant candidates for project {selected} and check eligibility "
                f"and past decision traces:\n\n{match_output}"
            )
            validation_output = validation_result.message['content'][0]['text']

        st.markdown("### 2 — Validator")
        st.markdown("*Pulls DecisionTrace nodes from Neo4j — institutional memory of past outcomes.*")
        st.warning(validation_output)

        # Stage 3
        with st.spinner("Advisor — generating strategic recommendation..."):
            advice_result = advisor(
                f"Provide strategic recommendation for project {selected}.\n\n"
                f"MATCH RESEARCH:\n{match_output}\n\nRISK ASSESSMENT:\n{validation_output}"
            )
            advice_output = advice_result.message['content'][0]['text']

        st.markdown("### 3 — Advisor")
        st.markdown("*Synthesizes match scores and risk assessment into a ranked recommendation.*")
        st.success(advice_output)

# ---------------------------------------------------------------------------
# Tab 2: Chat
# ---------------------------------------------------------------------------

with tab2:
    st.subheader("Ask anything about your projects and grants")
    st.caption("Try: *Which grants should we apply to first?* or *Why did we get rejected from Public Safety Canada?*")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Render chat history
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Input
    if prompt := st.chat_input("Ask the grant advisor..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("Querying the graph..."):
                result = chat_agent(prompt)
                response = result.message['content'][0]['text']
            st.markdown(response)

        st.session_state.messages.append({"role": "assistant", "content": response})
