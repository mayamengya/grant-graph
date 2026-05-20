# GrantGraph: Context-Powered Funding Intelligence for Nonprofits

> Built at the Neo4j + AWS Strands Hack Day — AWS Builder Loft, May 2026

Nonprofits lose institutional knowledge about grants when staff turn over. Past rejections, what worked, what didn't — it disappears into emails and people's heads. GrantGraph stores that reasoning as first-class nodes in a Neo4j context graph so an AI agent can reason over it, not just search through documents.

**The one line:** *We don't just find grants that match. We remember why the last ones didn't.*

## Demo

![Grant Pipeline — 3-agent output](images/pipeline-output.png)

---

## The Problem with Standard Grant Tools

Most grant tools do vector similarity search over documents. They return *something* even when nothing fits — and they have no memory of what your organization has tried before. When you ask "why did we get rejected?", they can't answer.

GrantGraph takes a different approach:

| Standard RAG | GrantGraph |
|---|---|
| Returns similar documents even when wrong | Only returns explicitly connected nodes |
| No memory of past outcomes | DecisionTrace nodes store reasoning across time |
| Can't score across a full dataset | Cypher traversal scores all grants simultaneously |
| Hallucinated recommendations | Every answer traced to a graph relationship |

---

## How It Works

### The Graph Schema

7 node types, 89 relationships:

```
(Project)-[:HAS_THEME]->(Theme)
(Project)-[:TARGETS_REGION]->(Region)
(Project)-[:TRACKS_KPI]->(KPI)
(Grant)-[:OFFERED_BY]->(Funder)
(Grant)-[:REQUIRES_THEME]->(Theme)
(Grant)-[:TARGETS_REGION]->(Region)
(Grant)-[:REQUIRES_KPI]->(KPI)
(DecisionTrace)-[:FOR_PROJECT]->(Project)
(DecisionTrace)-[:FROM_GRANT]->(Grant)
```

The `DecisionTrace` node is what makes this a **context graph** rather than just a knowledge graph. Each trace stores the outcome, matched themes, missed requirements, and the human reasoning behind a past decision — all as queryable graph properties connected to both the project and the grant.

### The 3-Agent Pipeline

```
User question
     │
     ▼
┌─────────────┐     Cypher query      ┌─────────┐
│   MATCHER   │ ──────────────────▶  │  Neo4j  │
│  (Bedrock)  │ ◀──── ranked scores ──│  Graph  │
└─────────────┘                       └─────────┘
     │ top candidates
     ▼
┌─────────────┐     decision traces   ┌─────────┐
│  VALIDATOR  │ ──────────────────▶  │  Neo4j  │
│  (Bedrock)  │ ◀── eligibility data ─│  Graph  │
└─────────────┘                       └─────────┘
     │ risk assessment
     ▼
┌─────────────┐
│   ADVISOR   │ ──▶ ranked recommendation + action items
│  (Bedrock)  │     (no tools — synthesis only)
└─────────────┘
```

- **Neo4j** is the brain — stores all data and relationships, executes Cypher traversals
- **AWS Bedrock (Claude Sonnet 4)** is the reasoning layer — interprets graph results, decides which tools to call, writes recommendations
- **AWS Strands Agents** is the orchestration — scopes tools per agent, manages the handoff chain

---

## Sample Output

**Question:** `Why did we get rejected from Public Safety Canada?`

![Ask the Advisor — decision trace response](images/advisor-rejection-response.png)

```
Based on the decision traces, your project was rejected by Public Safety
Canada's Emergency Community Preparedness Fund (ECPF) because:

Main Issue: The application didn't sufficiently emphasize newcomer-specific
outcomes. Reviewers felt it read as a general preparedness program rather
than one specifically designed for newcomer and racialized communities.

Key Feedback: Reframe the proposal around community-specific barriers to
emergency access.

What worked: The project had a decent match score (0.74) and aligned well
on themes like emergency preparedness and climate resilience.

Recommendation: For future Public Safety Canada applications, focus more
heavily on how your approach specifically addresses the unique emergency
preparedness challenges faced by newcomer and racialized communities.

Interestingly, the same project was successfully awarded funding from
IRCC's Settlement and Integration Program, where the newcomer focus was
better aligned with the funder's priorities.
```

That answer comes from a `DecisionTrace` node in Neo4j — not a document, not a guess.

---

## The Data

### 4 Real Projects (Vancouver-based nonprofit programs)

| Project | Budget | Focus |
|---|---|---|
| Climate Migration & Emergency Preparedness | $95k | Multilingual emergency workshops for newcomer communities |
| Indigenous Engagement & Reconciliation Initiative | $70k | Listening circles and ethical engagement frameworks |
| Talk of the Town | $45k | Youth civic participation ahead of 2026 Vancouver municipal election |
| Bridging Dialogues | $55k | Cross-difference community dialogue during PNW Climate Week 2026 |

### 6 Canadian Grants

| Grant | Funder | Amount | Deadline |
|---|---|---|---|
| Emergency Community Preparedness Fund | Public Safety Canada | $150k | Aug 15 2026 |
| Settlement and Integration Program | IRCC | $200k | Sep 30 2026 |
| Reconciliation & Indigenous Engagement Fund | CIRNAC | $120k | Oct 1 2026 |
| Youth Democratic Participation Grant | Elections Canada/BC | $75k | Jul 31 2026 |
| ClimateReady BC — Vulnerable Populations | BC Ministry of Emergency Management | $180k | Aug 1 2026 |
| Civic Voice Initiative | Vancouver Foundation | $60k | Nov 15 2026 |

### 6 Decision Traces (institutional memory)

| Project | Grant | Outcome | What the graph remembers |
|---|---|---|---|
| Climate Migration | IRCC SIP | 🏆 Awarded | Multilingual KPI reporting was the differentiator |
| Climate Migration | Public Safety Canada | ❌ Rejected | Proposal read as generic — didn't emphasize newcomer-specific barriers |
| Indigenous Engagement | CIRNAC | 🏆 Awarded | Listening circles + compensation framework called out as best practice |
| Talk of the Town | Vancouver Foundation | ❌ Rejected | No measurable voter registration targets |
| Talk of the Town | Elections Canada | ⚠️ Not Applied | Strong fit, never submitted — most urgent gap |
| Bridging Dialogues | ClimateReady BC | ❌ Rejected | Dialogue model not recognized as emergency preparedness |

---

## Setup

### Prerequisites
- Python 3.9+
- Neo4j AuraDB instance (free tier works) — [console.neo4j.io](https://console.neo4j.io)
- AWS account with Bedrock access (Claude Sonnet 4 enabled)

### Install

```bash
git clone <your-repo>
cd hackathon-grant-matching
pip install -r requirements.txt
```

Create a `.env` file:
```
NEO4J_URI=neo4j+s://<your-instance>.databases.neo4j.io
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=<your-password>
AWS_REGION=us-east-1
```

### Run

```bash
# Step 1: Build the graph (run once)
python3 build_grant_graph.py

# Step 2: Launch the web app
streamlit run app.py

# Or use the CLI instead
python3 grant_agent.py
```

### Web App

Two tabs:
- **Grant Pipeline** — select a project, run the full Matcher → Validator → Advisor pipeline, see each stage's output
- **Ask the Advisor** — chat interface, ask anything about your projects and grants

---

## Files

| File | Purpose |
|---|---|
| `build_grant_graph.py` | Populates Neo4j with projects, grants, funders, and decision traces |
| `grant_tools.py` | Strands `@tool` functions for graph traversal and match scoring |
| `grant_agent.py` | 3-agent pipeline (Matcher, Validator, Advisor) + interactive chat loop |
| `requirements.txt` | Python dependencies |

---

## What I Learned

**Graph traversal vs. vector search for structured domains** — Vector search always returns *something* similar, even when the answer doesn't exist. For a domain with explicit relationships (projects have themes, grants require themes, funders have priorities), Cypher traversal is more accurate and more honest — it returns nothing when nothing matches, rather than hallucinating a close answer.

**Decision traces as first-class data** — The most valuable insight from this project is that institutional memory shouldn't live in documents or emails. Storing the *reasoning* behind past decisions as graph nodes — connected to both the project and the grant — makes that knowledge queryable, not just searchable. An agent can traverse it the same way it traverses any other relationship.

**Scoping tools per agent reduces hallucination** — Giving each agent only the tools it needs (Matcher gets scoring tools, Validator gets trace tools, Advisor gets none) keeps each agent focused and prevents it from reaching for tools outside its role. The Advisor producing recommendations without any tools forces it to synthesize from prior agent outputs rather than going back to the graph independently.

**The gap between a working demo and a production system** — This project uses hand-curated data. A real version would need a pipeline to ingest grant databases (like Grants.gov or Canadian federal portals), extract structured entities, and continuously update decision traces from application outcomes. The graph schema is designed to support that — the architecture scales, the data doesn't yet.

---

## Stack

- [Neo4j AuraDB](https://neo4j.com/cloud/platform/aura-graph-database/) — hosted graph database
- [AWS Bedrock](https://aws.amazon.com/bedrock/) — Claude Sonnet 4 (`us.anthropic.claude-sonnet-4-20250514-v1:0`)
- [AWS Strands Agents](https://strandsagents.com) — multi-agent orchestration framework
- Python 3.13

---

## License

MIT-0
