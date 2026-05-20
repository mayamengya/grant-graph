# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Grant matching tools — Strands @tool functions that query the Neo4j context graph.
"""

import os
from neo4j import GraphDatabase
from strands import tool
from dotenv import load_dotenv

load_dotenv()

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")


def _run(cypher: str, **params) -> list[dict]:
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
    with driver.session() as s:
        result = [dict(r) for r in s.run(cypher, **params)]
    driver.close()
    return result


@tool
def list_projects() -> str:
    """List all projects in the system with their themes, regions, and org details."""
    rows = _run("""
        MATCH (p:Project)
        OPTIONAL MATCH (p)-[:HAS_THEME]->(t:Theme)
        OPTIONAL MATCH (p)-[:TARGETS_REGION]->(r:Region)
        RETURN p.id AS id, p.name AS name, p.org AS org, p.org_type AS org_type,
               p.annual_budget AS budget,
               collect(DISTINCT t.name) AS themes,
               collect(DISTINCT r.name) AS regions
    """)
    if not rows:
        return "No projects found."
    lines = []
    for r in rows:
        lines.append(
            f"[{r['id']}] {r['name']} | {r['org']} ({r['org_type']}) | "
            f"Budget: ${r['budget']:,} | Themes: {r['themes']} | Regions: {r['regions']}"
        )
    return "\n".join(lines)


@tool
def find_matching_grants(project_id: str) -> str:
    """
    Score all grants against a project by counting overlapping themes, regions, and KPIs.
    Returns ranked matches with a compatibility score and eligibility flags.
    """
    rows = _run("""
        MATCH (p:Project {id: $pid})
        MATCH (g:Grant)
        OPTIONAL MATCH (p)-[:HAS_THEME]->(pt:Theme)<-[:REQUIRES_THEME]-(g)
        OPTIONAL MATCH (p)-[:TARGETS_REGION]->(pr:Region)<-[:TARGETS_REGION]-(g)
        OPTIONAL MATCH (p)-[:TRACKS_KPI]->(pk:KPI)<-[:REQUIRES_KPI]-(g)
        MATCH (g)-[:OFFERED_BY]->(f:Funder)
        WITH p, g, f,
             count(DISTINCT pt) AS theme_overlap,
             count(DISTINCT pr) AS region_overlap,
             count(DISTINCT pk) AS kpi_overlap
        WHERE theme_overlap > 0
        WITH p, g, f, theme_overlap, region_overlap, kpi_overlap,
             (theme_overlap * 3 + region_overlap * 2 + kpi_overlap * 1) AS raw_score,
             CASE WHEN g.requires_registered_charity = true AND p.org_type <> 'registered_charity' THEN false ELSE true END AS eligible_structure,
             CASE WHEN p.annual_budget >= g.min_budget THEN true ELSE false END AS eligible_budget
        RETURN g.id AS grant_id, g.name AS grant_name, f.name AS funder,
               g.amount AS amount, g.deadline AS deadline,
               theme_overlap, region_overlap, kpi_overlap, raw_score,
               eligible_structure, eligible_budget,
               (eligible_structure AND eligible_budget) AS fully_eligible
        ORDER BY raw_score DESC
    """, pid=project_id)

    if not rows:
        return f"No matching grants found for project '{project_id}'."

    lines = [f"Grant matches for {project_id} (ranked by fit score):\n"]
    for r in rows:
        eligibility = "✅ Eligible" if r["fully_eligible"] else "⚠️  Ineligible"
        flags = []
        if not r["eligible_structure"]:
            flags.append("org type mismatch")
        if not r["eligible_budget"]:
            flags.append(f"budget below minimum")
        flag_str = f" [{', '.join(flags)}]" if flags else ""

        lines.append(
            f"  {eligibility}{flag_str}\n"
            f"  [{r['grant_id']}] {r['grant_name']} — {r['funder']}\n"
            f"  Amount: ${r['amount']:,} | Deadline: {r['deadline']}\n"
            f"  Score: {r['raw_score']} (themes: {r['theme_overlap']}, regions: {r['region_overlap']}, KPIs: {r['kpi_overlap']})\n"
        )
    return "\n".join(lines)


@tool
def get_decision_traces(project_id: str) -> str:
    """
    Retrieve past funding outcomes and decision reasoning for a project or similar projects.
    This is the institutional memory — why grants were won or lost.
    """
    rows = _run("""
        MATCH (d:DecisionTrace)-[:FOR_PROJECT]->(p:Project {id: $pid})
        MATCH (d)-[:FROM_GRANT]->(g:Grant)-[:OFFERED_BY]->(f:Funder)
        RETURN d.outcome AS outcome, d.score AS score,
               d.matched_themes AS matched_themes,
               d.missed_requirements AS missed_requirements,
               d.reasoning AS reasoning,
               g.name AS grant_name, f.name AS funder
        ORDER BY d.score DESC
    """, pid=project_id)

    if not rows:
        return f"No past decision traces found for project '{project_id}'."

    lines = [f"Decision history for {project_id}:\n"]
    for r in rows:
        icon = "🏆" if r["outcome"] == "AWARDED" else "❌"
        lines.append(
            f"  {icon} {r['outcome']} — {r['grant_name']} ({r['funder']})\n"
            f"  Match score: {r['score']}\n"
            f"  Matched themes: {r['matched_themes']}\n"
            f"  Issues: {r['missed_requirements'] or 'None'}\n"
            f"  Reasoning: {r['reasoning']}\n"
        )
    return "\n".join(lines)


@tool
def explain_match(project_id: str, grant_id: str) -> str:
    """
    Explain why a specific project-grant pair is a strong or weak match.
    Shows the full relationship path: shared themes, regions, KPIs, eligibility, and any past traces.
    """
    rows = _run("""
        MATCH (p:Project {id: $pid}), (g:Grant {id: $gid})
        OPTIONAL MATCH (p)-[:HAS_THEME]->(pt:Theme)<-[:REQUIRES_THEME]-(g)
        OPTIONAL MATCH (p)-[:TARGETS_REGION]->(pr:Region)<-[:TARGETS_REGION]-(g)
        OPTIONAL MATCH (p)-[:TRACKS_KPI]->(pk:KPI)<-[:REQUIRES_KPI]-(g)
        MATCH (g)-[:OFFERED_BY]->(f:Funder)
        RETURN p.name AS project, p.org_type AS org_type, p.annual_budget AS budget,
               g.name AS grant, f.name AS funder, g.amount AS amount,
               g.requires_registered_charity AS requires_registered_charity, g.min_budget AS min_budget,
               collect(DISTINCT pt.name) AS shared_themes,
               collect(DISTINCT pr.name) AS shared_regions,
               collect(DISTINCT pk.name) AS shared_kpis
    """, pid=project_id, gid=grant_id)

    if not rows:
        return f"Could not find project '{project_id}' or grant '{grant_id}'."

    r = rows[0]
    structure_ok = not r["requires_registered_charity"] or r["org_type"] == "registered_charity"
    budget_ok = r["budget"] >= r["min_budget"]

    lines = [
        f"Match Explanation: {r['project']} → {r['grant']} ({r['funder']})",
        f"\nShared themes:  {r['shared_themes'] or 'None'}",
        f"Shared regions: {r['shared_regions'] or 'None'}",
        f"Shared KPIs:    {r['shared_kpis'] or 'None'}",
        f"\nEligibility:",
        f"  Org structure: {'✅' if structure_ok else '❌'} (project={r['org_type']}, requires_registered_charity={r['requires_registered_charity']})",
        f"  Budget:        {'✅' if budget_ok else '❌'} (project=${r['budget']:,}, minimum=${r['min_budget']:,})",
    ]

    # Check for past traces between this exact pair
    traces = _run("""
        MATCH (d:DecisionTrace)-[:FOR_PROJECT]->(:Project {id: $pid})
        MATCH (d)-[:FROM_GRANT]->(:Grant {id: $gid})
        RETURN d.outcome AS outcome, d.reasoning AS reasoning
    """, pid=project_id, gid=grant_id)

    if traces:
        lines.append("\nPast history with this grant:")
        for t in traces:
            icon = "🏆" if t["outcome"] == "AWARDED" else "❌"
            lines.append(f"  {icon} {t['outcome']}: {t['reasoning']}")

    return "\n".join(lines)


@tool
def query_grant_graph(cypher_query: str) -> str:
    """
    Execute a raw Cypher query against the grant context graph for custom exploration.

    Node labels: Project, Grant, Funder, Theme, Region, KPI, DecisionTrace
    Key relationships:
      (Project)-[:HAS_THEME]->(Theme)
      (Project)-[:TARGETS_REGION]->(Region)
      (Project)-[:TRACKS_KPI]->(KPI)
      (Grant)-[:OFFERED_BY]->(Funder)
      (Grant)-[:REQUIRES_THEME]->(Theme)
      (Grant)-[:TARGETS_REGION]->(Region)
      (Grant)-[:REQUIRES_KPI]->(KPI)
      (DecisionTrace)-[:FOR_PROJECT]->(Project)
      (DecisionTrace)-[:FROM_GRANT]->(Grant)
    """
    # Only allow read queries
    normalized = cypher_query.strip().upper()
    if not normalized.startswith("MATCH"):
        return "Only MATCH (read) queries are permitted."
    try:
        rows = _run(cypher_query)
        if not rows:
            return "No results."
        return f"Found {len(rows)} results:\n" + "\n".join(f"  {r}" for r in rows[:20])
    except Exception as e:
        return f"Query error: {e}"


ALL_TOOLS = [list_projects, find_matching_grants, get_decision_traces, explain_match, query_grant_graph]
