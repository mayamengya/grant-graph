# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0
"""
Build the Grant Matching Context Graph in Neo4j.

Creates synthetic nonprofit data: projects, funders, grants, outcomes,
and DecisionTrace nodes that capture WHY past grants were won or lost.

Run once before grant_agent.py:
    uv run build_grant_graph.py
"""

import os
from dotenv import load_dotenv
from neo4j import GraphDatabase

load_dotenv()

NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.getenv("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "password")


# ---------------------------------------------------------------------------
# Real project data — Vancouver-based nonprofit programs
# ---------------------------------------------------------------------------

THEMES = [
    "climate resilience", "emergency preparedness", "newcomer settlement",
    "Indigenous reconciliation", "civic engagement", "youth leadership",
    "multilingual access", "community safety",
]

REGIONS = ["British Columbia", "Metro Vancouver", "Canada", "National"]

KPIS = [
    "participants trained",
    "multilingual resources produced",
    "listening circles held",
    "Indigenous community members engaged",
    "youth voters registered",
    "public consultations facilitated",
    "partnerships established",
    "vulnerable residents reached",
]

FUNDERS = [
    {
        "id": "funder-001",
        "name": "Public Safety Canada",
        "focus": "emergency management, community resilience, and disaster preparedness",
    },
    {
        "id": "funder-002",
        "name": "Immigration, Refugees and Citizenship Canada (IRCC)",
        "focus": "newcomer settlement, integration, and multilingual services",
    },
    {
        "id": "funder-003",
        "name": "Crown-Indigenous Relations and Northern Affairs Canada (CIRNAC)",
        "focus": "Indigenous reconciliation, self-determination, and relationship-building",
    },
    {
        "id": "funder-004",
        "name": "Elections Canada / Elections BC",
        "focus": "civic participation, voter education, and democratic engagement",
    },
    {
        "id": "funder-005",
        "name": "BC Ministry of Emergency Management and Climate Readiness",
        "focus": "climate adaptation, emergency preparedness, and vulnerable population support",
    },
    {
        "id": "funder-006",
        "name": "Vancouver Foundation",
        "focus": "community wellbeing, equity, and civic participation in Metro Vancouver",
    },
]

GRANTS = [
    {
        "id": "grant-001",
        "name": "Emergency Community Preparedness Fund (ECPF)",
        "funder_id": "funder-001",
        "amount": 150000,
        "deadline": "2026-08-15",
        "themes": ["emergency preparedness", "community safety", "climate resilience"],
        "regions": ["British Columbia", "Canada"],
        "kpis": ["participants trained", "vulnerable residents reached"],
        "requires_registered_charity": True,
        "min_budget": 50000,
        "notes": "Priority given to projects serving newcomer and racialized communities.",
    },
    {
        "id": "grant-002",
        "name": "Settlement and Integration Program (SIP)",
        "funder_id": "funder-002",
        "amount": 200000,
        "deadline": "2026-09-30",
        "themes": ["newcomer settlement", "multilingual access", "community safety"],
        "regions": ["British Columbia", "Metro Vancouver"],
        "kpis": ["multilingual resources produced", "vulnerable residents reached", "participants trained"],
        "requires_registered_charity": True,
        "min_budget": 75000,
        "notes": "Multilingual delivery is a scored criterion. Climate-related content is eligible.",
    },
    {
        "id": "grant-003",
        "name": "Reconciliation and Indigenous Engagement Fund",
        "funder_id": "funder-003",
        "amount": 120000,
        "deadline": "2026-10-01",
        "themes": ["Indigenous reconciliation"],
        "regions": ["British Columbia", "Canada"],
        "kpis": ["listening circles held", "Indigenous community members engaged", "partnerships established"],
        "requires_registered_charity": False,
        "min_budget": 25000,
        "notes": "Applications must demonstrate Indigenous co-design and equitable compensation frameworks.",
    },
    {
        "id": "grant-004",
        "name": "Youth Democratic Participation Grant",
        "funder_id": "funder-004",
        "amount": 75000,
        "deadline": "2026-07-31",
        "themes": ["civic engagement", "youth leadership"],
        "regions": ["British Columbia", "Metro Vancouver"],
        "kpis": ["youth voters registered", "public consultations facilitated"],
        "requires_registered_charity": True,
        "min_budget": 20000,
        "notes": "Must be tied to a specific upcoming election cycle. 2026 municipal election qualifies.",
    },
    {
        "id": "grant-005",
        "name": "ClimateReady BC — Vulnerable Populations Stream",
        "funder_id": "funder-005",
        "amount": 180000,
        "deadline": "2026-08-01",
        "themes": ["climate resilience", "emergency preparedness", "newcomer settlement"],
        "regions": ["British Columbia"],
        "kpis": ["participants trained", "multilingual resources produced", "vulnerable residents reached"],
        "requires_registered_charity": True,
        "min_budget": 40000,
        "notes": "Explicitly targets newcomers, refugees, and low-income residents. Multilingual delivery scored highly.",
    },
    {
        "id": "grant-006",
        "name": "Vancouver Foundation — Civic Voice Initiative",
        "funder_id": "funder-006",
        "amount": 60000,
        "deadline": "2026-11-15",
        "themes": ["civic engagement", "youth leadership", "Indigenous reconciliation"],
        "regions": ["Metro Vancouver"],
        "kpis": ["public consultations facilitated", "partnerships established", "youth voters registered"],
        "requires_registered_charity": True,
        "min_budget": 15000,
        "notes": "Open to projects bridging civic participation with equity and reconciliation goals.",
    },
]

PROJECTS = [
    {
        "id": "proj-001",
        "name": "Climate Migration & Emergency Preparedness",
        "org": "Your Organization",
        "org_type": "registered_charity",
        "annual_budget": 95000,
        "themes": ["climate resilience", "emergency preparedness", "newcomer settlement", "multilingual access"],
        "regions": ["Metro Vancouver", "British Columbia"],
        "kpis": ["participants trained", "multilingual resources produced", "vulnerable residents reached"],
        "description": (
            "A climate resilience initiative supporting vulnerable and newcomer communities "
            "through multilingual emergency preparedness workshops and climate response resources."
        ),
    },
    {
        "id": "proj-002",
        "name": "Indigenous Engagement Fund & Reconciliation Initiative",
        "org": "Your Organization",
        "org_type": "registered_charity",
        "annual_budget": 70000,
        "themes": ["Indigenous reconciliation", "civic engagement"],
        "regions": ["Metro Vancouver", "British Columbia"],
        "kpis": ["listening circles held", "Indigenous community members engaged", "partnerships established"],
        "description": (
            "A reconciliation-focused project developing listening circles, relationship-building "
            "opportunities, and long-term frameworks for ethical Indigenous engagement and equitable compensation."
        ),
    },
    {
        "id": "proj-003",
        "name": "Talk of the Town",
        "org": "Your Organization",
        "org_type": "registered_charity",
        "annual_budget": 45000,
        "themes": ["civic engagement", "youth leadership"],
        "regions": ["Metro Vancouver"],
        "kpis": ["youth voters registered", "public consultations facilitated", "partnerships established"],
        "description": (
            "A civic engagement initiative aimed at increasing youth participation in Vancouver's "
            "local democracy through public consultations, policy discussions, and candidate engagement "
            "ahead of the 2026 municipal election."
        ),
    },
    {
        "id": "proj-004",
        "name": "Bridging Dialogues",
        "org": "Your Organization",
        "org_type": "registered_charity",
        "annual_budget": 55000,
        "themes": ["civic engagement", "climate resilience", "community safety"],
        "regions": ["Metro Vancouver", "British Columbia"],
        "kpis": ["public consultations facilitated", "partnerships established", "vulnerable residents reached"],
        "description": (
            "A community dialogue initiative creating spaces for thoughtful conversations across "
            "differences, with a 2026 focus on climate, polarization, and shared civic action "
            "during PNW Climate Week."
        ),
    },
]

# Decision traces: institutional memory of past grant applications
DECISION_TRACES = [
    {
        "id": "dt-001",
        "project_id": "proj-001",
        "grant_id": "grant-002",
        "outcome": "AWARDED",
        "score": 0.91,
        "matched_themes": ["newcomer settlement", "multilingual access"],
        "missed_requirements": [],
        "reasoning": (
            "IRCC SIP strongly aligned with multilingual delivery and newcomer focus. "
            "Climate framing was accepted as relevant to settlement needs. "
            "Detailed KPI reporting on multilingual resources was a key differentiator in the application."
        ),
    },
    {
        "id": "dt-002",
        "project_id": "proj-001",
        "grant_id": "grant-001",
        "outcome": "REJECTED",
        "score": 0.74,
        "matched_themes": ["emergency preparedness", "climate resilience"],
        "missed_requirements": ["application did not sufficiently emphasize newcomer-specific outcomes"],
        "reasoning": (
            "Public Safety Canada reviewers noted the proposal read as a general preparedness program "
            "rather than one specifically designed for newcomer and racialized communities. "
            "Reframe around community-specific barriers to emergency access."
        ),
    },
    {
        "id": "dt-003",
        "project_id": "proj-002",
        "grant_id": "grant-003",
        "outcome": "AWARDED",
        "score": 0.96,
        "matched_themes": ["Indigenous reconciliation"],
        "missed_requirements": [],
        "reasoning": (
            "CIRNAC reviewers highlighted the listening circle methodology and the equitable compensation "
            "framework as best-practice examples. Indigenous co-design was clearly evidenced. "
            "This is a strong repeat-funding candidate."
        ),
    },
    {
        "id": "dt-004",
        "project_id": "proj-003",
        "grant_id": "grant-006",
        "outcome": "REJECTED",
        "score": 0.68,
        "matched_themes": ["civic engagement", "youth leadership"],
        "missed_requirements": ["application lacked measurable youth voter registration targets"],
        "reasoning": (
            "Vancouver Foundation scored the civic engagement angle well but flagged the absence of "
            "concrete, measurable outcomes tied to youth voter registration. "
            "For reapplication, include specific registration targets and post-event follow-up methodology."
        ),
    },
    {
        "id": "dt-005",
        "project_id": "proj-003",
        "grant_id": "grant-004",
        "outcome": "NOT_APPLIED",
        "score": 0.85,
        "matched_themes": ["civic engagement", "youth leadership"],
        "missed_requirements": [],
        "reasoning": (
            "Strong thematic fit identified but application was not submitted due to capacity constraints. "
            "The 2026 municipal election cycle makes this grant highly time-relevant. "
            "Prioritize this application in the current cycle."
        ),
    },
    {
        "id": "dt-006",
        "project_id": "proj-004",
        "grant_id": "grant-005",
        "outcome": "REJECTED",
        "score": 0.71,
        "matched_themes": ["climate resilience"],
        "missed_requirements": ["dialogue/convening model not recognized as climate preparedness by reviewers"],
        "reasoning": (
            "BC Ministry reviewers did not classify community dialogue as emergency preparedness. "
            "Reframe around measurable climate readiness outcomes — e.g. number of residents with "
            "a household emergency plan after attending a dialogue session."
        ),
    },
]


# ---------------------------------------------------------------------------
# Graph builder
# ---------------------------------------------------------------------------

def build():
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))

    with driver.session() as s:
        print("Clearing existing graph...")
        s.run("MATCH (n) DETACH DELETE n")

        print("Creating constraints...")
        for label in ["Theme", "Region", "KPI", "Funder", "Grant", "Project", "DecisionTrace"]:
            s.run(f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) REQUIRE n.id IS UNIQUE")

        print("Creating Theme, Region, KPI nodes...")
        for t in THEMES:
            s.run("MERGE (:Theme {id: $id, name: $id})", id=t)
        for r in REGIONS:
            s.run("MERGE (:Region {id: $id, name: $id})", id=r)
        for k in KPIS:
            s.run("MERGE (:KPI {id: $id, name: $id})", id=k)

        print("Creating Funder nodes...")
        for f in FUNDERS:
            s.run("MERGE (:Funder {id: $id, name: $name, focus: $focus})", **f)

        print("Creating Grant nodes and relationships...")
        for g in GRANTS:
            funder_id = g["funder_id"]
            props = {k: v for k, v in g.items() if k not in ("themes", "regions", "kpis", "funder_id")}
            s.run("""
                MERGE (gr:Grant {id: $id})
                SET gr.name = $name, gr.amount = $amount,
                    gr.deadline = $deadline,
                    gr.requires_registered_charity = $requires_registered_charity,
                    gr.min_budget = $min_budget,
                    gr.notes = $notes
                WITH gr
                MATCH (f:Funder {id: $funder_id})
                MERGE (gr)-[:OFFERED_BY]->(f)
            """, funder_id=funder_id, **props)

            for t in g["themes"]:
                s.run("MATCH (gr:Grant {id:$gid}), (t:Theme {id:$tid}) MERGE (gr)-[:REQUIRES_THEME]->(t)",
                      gid=g["id"], tid=t)
            for r in g["regions"]:
                s.run("MATCH (gr:Grant {id:$gid}), (r:Region {id:$rid}) MERGE (gr)-[:TARGETS_REGION]->(r)",
                      gid=g["id"], rid=r)
            for k in g["kpis"]:
                s.run("MATCH (gr:Grant {id:$gid}), (k:KPI {id:$kid}) MERGE (gr)-[:REQUIRES_KPI]->(k)",
                      gid=g["id"], kid=k)

        print("Creating Project nodes and relationships...")
        for p in PROJECTS:
            s.run("""
                MERGE (pr:Project {id: $id})
                SET pr.name = $name, pr.org = $org, pr.org_type = $org_type,
                    pr.annual_budget = $annual_budget, pr.description = $description
            """, **{k: v for k, v in p.items() if k not in ("themes", "regions", "kpis")})

            for t in p["themes"]:
                s.run("MATCH (pr:Project {id:$pid}), (t:Theme {id:$tid}) MERGE (pr)-[:HAS_THEME]->(t)",
                      pid=p["id"], tid=t)
            for r in p["regions"]:
                s.run("MATCH (pr:Project {id:$pid}), (r:Region {id:$rid}) MERGE (pr)-[:TARGETS_REGION]->(r)",
                      pid=p["id"], rid=r)
            for k in p["kpis"]:
                s.run("MATCH (pr:Project {id:$pid}), (k:KPI {id:$kid}) MERGE (pr)-[:TRACKS_KPI]->(k)",
                      pid=p["id"], kid=k)

        print("Creating DecisionTrace nodes...")
        for dt in DECISION_TRACES:
            project_id = dt["project_id"]
            grant_id = dt["grant_id"]
            props = {k: v for k, v in dt.items() if k not in ("project_id", "grant_id")}
            s.run("""
                MERGE (d:DecisionTrace {id: $id})
                SET d.outcome = $outcome, d.score = $score,
                    d.matched_themes = $matched_themes,
                    d.missed_requirements = $missed_requirements,
                    d.reasoning = $reasoning
                WITH d
                MATCH (pr:Project {id: $project_id}), (gr:Grant {id: $grant_id})
                MERGE (d)-[:FOR_PROJECT]->(pr)
                MERGE (d)-[:FROM_GRANT]->(gr)
            """, project_id=project_id, grant_id=grant_id, **props)

        # Summary
        print("\n--- Graph Summary ---")
        for label in ["Theme", "Region", "KPI", "Funder", "Grant", "Project", "DecisionTrace"]:
            count = s.run(f"MATCH (n:{label}) RETURN count(n) as c").single()["c"]
            print(f"  :{label}: {count}")

        rel_count = s.run("MATCH ()-[r]->() RETURN count(r) as c").single()["c"]
        print(f"  Relationships: {rel_count}")

    driver.close()
    print("\n✅ Grant context graph ready!")


if __name__ == "__main__":
    build()
