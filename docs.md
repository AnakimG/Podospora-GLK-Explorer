# Podospora GLK Explorer - User Guide
Welcome to the **Podospora GLK Explorer**, an interactive knowledge graph designed to explore literature and biological statements related to *Podospora anserina*. This tool transforms structured data from Neo4j into a navigable map of knowledge, augmented by AI-powered narratives.
The graph was constructed using the Graph of Literature Knowledge (GLK) workflow available at https://src.koda.cnrs.fr/AnakimGualdoni/GLK-workflow. You can also view the graph directly in the Neo4j browser and run Cypher queries using the official Neo4j Docker image by following the instructions described here: https://src.koda.cnrs.fr/AnakimGualdoni/podospora-anserina-graph-of-litterature-knowledge/. 

---

## Getting Started

### 1. LLM Configuration
To unlock the **Graph-based Narrative** feature, you need to configure an LLM API in the sidebar:
- **API Key**: Enter your key (e.g., from OpenRouter, OpenAI or OpenAI-compatible APIs).
- **Base URL**: The endpoint of your provider (defaults to OpenRouter).
- **Model Name**: The specific model you wish to use (e.g., `openrouter/qwen/qwen3.5-9b`).

Once configured, you can generate graph-based narratives, which are like summaries based on the knowledge contained in the graph, that synthesize all knowledge statements associated with a specific entity.

---

## Exploration Modes

The application offers three primary ways to explore the knowledge:

### A. Category Exploration
On the main page, you can select a biological category (e.g., *Life Cycle - Reproduction and Morphogenesis*, *Mitochondria - Energy Metabolism and Aging*).
- **What happens**: The graph filters to show normalized entities and their relationships within that category.
- **Interaction**: When you click on an entity in the “Most Frequent Normalized Entities” list, or double-click on a “Normalized Entity” node, the application will switch to **Entity Exploration** mode for that entity 

### B. Document Exploration (in Category Exploration or Entity Exploration modes)
When you interact with a `Document` node in the graph:
- **Double Click**: Opens the **Document Details** view, showing the full paper info and all associated `NormalizedEntities`.
- **Navigation**: From the “Document Details” page, you can click on any associated entity to go directly to its description and neighborhood. From the *Associated Statements* section, you can highlight a statement (circled in blue in the graph) by clicking the “Show in graph” button. Similarly, from the *Associated Authors* section, you can view all articles written by the authors associated with the document in question by clicking “Show all papers.” 

### C. Entity Exploration 
This is the deep-dive mode for a specific `NormalizedEntity`.
- **Neighborhood**: You see a sub-graph of how this entity relates to other entities and statements.
- **AI Narrative**: Use the "Generate Graph-based Narrative" button to create a cohesive text summary of all known statements about the entity.
- **Co-occurrences**: View other entities that frequently appear in the same context.

---

## Interaction Cheat Sheet (in Category Exploration or Entity Exploration modes) 

| Action | Target Node | Result |
| :--- | :--- | :--- |
| **Single Click** | `NormalizedEntity` | Updates the sidebar narrative and statements. |
| **Double Click** | `Document` | Opens full Document Details and associated entities. |
| **Double Click** | `Statement` / `Author` | Expands the neighborhood (shows connected nodes). |
| **Double Click** | `NormalizedEntity` | *No action* (when in Entity Exploration mode). |

---

## Key Features

### AI-Powered Narratives
Instead of reading individual statements, the AI analyzes all connected `Statement` nodes for an entity and writes a professional scientific summary. 

**Pro Tip**: The summaries are **clickable**. If the AI mentions another entity in the text, clicking that name will automatically update the graph and narrative to focus on that new entity.

### Programmatic Selection
Throughout the app, you will find buttons like **"Show statement in graph"** or **"Show source in graph"**. Clicking these will:
1. Automatically find the node in the current graph.
2. Highlight it in **blue**.
3. Expand its neighborhood if necessary.

---

## Technical Architecture
- **Backend**: Neo4j Graph Database.
- **Orchestration**: `dspy` for LLM pipeline management.
- **Frontend**: Streamlit for the interactive interface.
- **Visualization**: Custom Neo4j-Streamlit widget for graph rendering.
