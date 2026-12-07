import json

import streamlit as st
from dotenv import load_dotenv
from neo4j import GraphDatabase, Result, RoutingControl
from pathlib import Path

from summarizer import generate_summary

load_dotenv()

# uri = st.secrets["NEO4J_URI"]
# username = st.secrets["NEO4J_USERNAME"]
# password = st.secrets["NEO4J_PASSWORD"]
# database = st.secrets["NEO4J_DATABASE"]

uri = st.secrets["NEO4J_URI_AURA"]
username = st.secrets["NEO4J_USERNAME_AURA"]
password = st.secrets["NEO4J_PASSWORD_AURA"]
database = st.secrets["NEO4J_DATABASE_AURA"]



category_colors = {
    "1/7/8 - Life Cycle - Reproduction and Morphogenesis ": "#A78BFA",  # violet
    "2 - Genomics and Genome Architecture ": "#FBD45D",  # jaune
    "3/4 - Mitochondria - Energy Metabolism and Aging ": "#4F86F7",  # bleu
    "5/6 - Signal Transduction - Regulation and Stress Response ": "#5FDCC4",  # turquoise
    "9 - Vegetative Incompatibility and Cell Death ": "#F5A65B",  # orange
    "10 - Comparative and Evolutionary Biology ": "#EE6F6F",  # corail
    "11 - Host–Pathogen and Symbiotic Interactions ": "#7BD389",  # vert
    "12 - Biotechnology and Applied Research ": "#F291CE",  # rose
}

category_key = {
    "category_1": "1/7/8 - Life Cycle - Reproduction and Morphogenesis ",
    "category_2": "2 - Genomics and Genome Architecture ",
    "category_3": "3/4 - Mitochondria - Energy Metabolism and Aging ",
    "category_4": "5/6 - Signal Transduction - Regulation and Stress Response ",
    "category_5": "9 - Vegetative Incompatibility and Cell Death ",
    "category_6": "10 - Comparative and Evolutionary Biology ",
    "category_7": "11 - Host–Pathogen and Symbiotic Interactions ",
    "category_8": "12 - Biotechnology and Applied Research ",
}

categories_name = {
    "1/7/8 - Life Cycle - Reproduction and Morphogenesis ": "Life Cycle - Reproduction and Morphogenesis",
    "2 - Genomics and Genome Architecture ": "Genomics and Genome Architecture",
    "3/4 - Mitochondria - Energy Metabolism and Aging ": "Mitochondria - Energy Metabolism and Aging",
    "5/6 - Signal Transduction - Regulation and Stress Response ": "Signal Transduction - Regulation and Stress Response",
    "9 - Vegetative Incompatibility and Cell Death ": "Vegetative Incompatibility and Cell Death",
    "10 - Comparative and Evolutionary Biology ": "Comparative and Evolutionary Biology",
    "11 - Host–Pathogen and Symbiotic Interactions ": "Host–Pathogen and Symbiotic Interactions",
    "12 - Biotechnology and Applied Research ": "Biotechnology and Applied Research",
}



@st.cache_resource
def get_driver():
    return GraphDatabase.driver(
        uri,
        auth=(username, password),
    )


driver = get_driver()


@st.cache_resource
def check_neo4j_connection():
    driver.verify_connectivity()
    return True
# ------------------------------------------------------------------------------------------------------------------------------------------------
#  Functions to interact with the Neo4j database
# ------------------------------------------------------------------------------------------------------------------------------------------------


@st.cache_data(ttl=3600)
def get_normalized_entities():
    """Fetch all normalized entities from the Neo4j database and return them as a list of strings."""

    query = """
    MATCH (n:NormalizedEntity)
    RETURN n.value AS value
    ORDER BY value"""

    with driver.session(database=database) as session:
        result = session.run(query)
        return [record["value"] for record in result]


@st.cache_data
def get_statements(entity_value):
    """Fetch statements associated with a given normalized entity value from the Neo4j database and return them as a list of dictionaries."""

    query = """
    MATCH (d:Document)
          -[:CONTAINS]->
          (s:Statement)
          -[:MENTIONS]->
          (e:Entity)
          -[:NORMALIZED_TO]->
          (n:NormalizedEntity {value: $value})

    RETURN DISTINCT
        elementId(s) AS statement_id,
        elementId(d) AS document_id,
        s.value AS statement,
        d.title AS title,
        d.doi AS doi

    ORDER BY statement
    """

    with driver.session(database=database) as session:
        result = session.run(query, value=entity_value)

        return [
            {   
                "statement_id": record["statement_id"],
                "document_id": record["document_id"],
                "statement": record["statement"],
                "title": record["title"],
                "doi": record["doi"],
            }
            for record in result
        ]


@st.cache_resource(ttl=3600)
def get_entity_graph(entity_values, expanded_node_ids=None, expanded_authors=None):

    expanded_node_ids = expanded_node_ids or []
    expanded_authors = expanded_authors or []

    query = """
    // Initial graph around selected normalized entities
    MATCH (d:Document)-[c:CONTAINS]->(s:Statement)
          -[m:MENTIONS]->(e:Entity)
          -[n:NORMALIZED_TO]->(ne:NormalizedEntity)

    WHERE ne.value IN $entity_values

    OPTIONAL MATCH (a:Author)-[w:WROTE]->(d)

    RETURN
        d, c, s, m, e, n, ne,
        a, w,
        null AS expanded,
        null AS r,
        null AS neighbor

    UNION

    // Direct neighborhood of expanded nodes
    MATCH (expanded)-[r]-(neighbor)

    WHERE elementId(expanded) IN $expanded_node_ids

    RETURN
        null AS d,
        null AS c,
        null AS s,
        null AS m,
        null AS e,
        null AS n,
        null AS ne,
        null AS a,
        null AS w,
        expanded,
        r,
        neighbor

    UNION

    // Expanded path for Document nodes to NormalizedEntities
    MATCH (expanded:Document)-[c:CONTAINS]->(s:Statement)-[m:MENTIONS]->(e:Entity)-[n:NORMALIZED_TO]->(ne:NormalizedEntity)

    WHERE elementId(expanded) IN $expanded_node_ids

    RETURN
        expanded AS d,
        c,
        s,
        m,
        e,
        n,
        ne,
        null AS a,
        null AS w,
        null AS expanded,
        null AS r,
        null AS neighbor

    UNION

    // Expanded paths for specific authors
    MATCH (a:Author)-[w:WROTE]->(d:Document)-[c:CONTAINS]->(s:Statement)-[m:MENTIONS]->(e:Entity)-[n:NORMALIZED_TO]->(ne:NormalizedEntity)

    WHERE a.name IN $expanded_authors

    RETURN
        d, c, s, m, e, n, ne, a, w,
        null AS expanded,
        null AS r,
        null AS neighbor
    """

    return driver.execute_query(
        query,
        entity_values=entity_values,
        expanded_node_ids=expanded_node_ids,
        expanded_authors=expanded_authors,
        database_=database,
        routing_=RoutingControl.READ,
    )


@st.cache_resource(ttl=3600)
def get_full_graph():
    """Fetch the entire graph data from the Neo4j database, including authors, documents, statements, entities, and normalized entities."""
    query = """
    MATCH p=()-[]->()
    RETURN p
    """
    
    return driver.execute_query(
        query,
        database_=database,
        routing_=RoutingControl.READ,
    )

@st.cache_data
def generate_cached_summary(normalized_entity, statements):
    """Generate a summary for the given normalized entity and its associated statements using the `generate_summary` function."""

    return generate_summary(normalized_entity, statements)


node_colors = {
    "Author": "#57c7e3",
    "Document": "#57c7e3",
    "Statement": "#aea18b",
    "Entity": "#e4afa4",
    "NormalizedEntity": "#B85C73",
}


@st.cache_data
def get_graph_stats(selected_category):
    """Fetch the counts of various node types in the Neo4j database, including documents, statements, entities, normalized entities, and authors."""

    if selected_category:
        query = """
        MATCH (d:Document {category: $selected_category})-[:CONTAINS]->(s:Statement)-[:MENTIONS]->(e:Entity)-[:NORMALIZED_TO]->(ne:NormalizedEntity)
        OPTIONAL MATCH (a:Author)-[:WROTE]->(d)
        RETURN count(DISTINCT d) AS documents_count,
               count(DISTINCT s) AS statements_count,
               count(DISTINCT e) AS entities_count,
               count(DISTINCT ne) AS normalized_entities_count,
               count(DISTINCT a) AS authors_count
        """
        with driver.session(database=database) as session:
            result = session.run(query, selected_category=selected_category).single()
            return {
                "documents": result["documents_count"],
                "statements": result["statements_count"],
                "entities": result["entities_count"],
                "normalized_entities": result["normalized_entities_count"],
                "authors": result["authors_count"],
            }

    else:
        queries = {
            "documents": "MATCH (n:Document) RETURN count(n) AS count",
            "statements": "MATCH (n:Statement) RETURN count(n) AS count",
            "entities": "MATCH (n:Entity) RETURN count(n) AS count",
            "normalized_entities": "MATCH (n:NormalizedEntity) RETURN count(n) AS count",
            "authors": "MATCH (n:Author) RETURN count(n) AS count",
        }

        stats = {}

        with driver.session(database=database) as session:
            for name, query in queries.items():
                stats[name] = session.run(query).single()["count"]

        return stats

@st.cache_resource(ttl=3600)
def get_document_neighbors(document_id):
    """Fetch the neighboring nodes and relationships for a given document ID from the Neo4j database."""

    query = """
    MATCH (d:Document)-[c:CONTAINS]->(s:Statement)
          -[m:MENTIONS]->(e:Entity)
          -[n:NORMALIZED_TO]->(ne:NormalizedEntity)

    WHERE elementId(d) = $document_id

    RETURN d, c, s, m, e, n, ne
    """

    with driver.session(database=database) as session:
        result = session.run(
            query,
            document_id=document_id,
        )

        return result.to_eager_result()


@st.cache_data(ttl=3600)
def get_document_entities(document_id):
    """Fetch all NormalizedEntities associated with a given document ID."""
    query = """
    MATCH (d:Document)-[:CONTAINS]->(:Statement)-[:MENTIONS]->(:Entity)-[:NORMALIZED_TO]->(ne:NormalizedEntity)
    WHERE elementId(d) = $document_id
    RETURN DISTINCT ne.value AS value
    """
    with driver.session(database=database) as session:
        result = session.run(query, document_id=document_id)
        return [record["value"] for record in result]


@st.cache_data(ttl=3600)
def get_document_details(document_id):
    """Fetch details of a document and its related documents via authors or normalized entities."""
    
    query_main = "MATCH (d:Document) WHERE elementId(d) = $document_id RETURN d.title AS title, d.doi AS doi"
    
    query_authors = """
    MATCH (d1:Document) WHERE elementId(d1) = $document_id
    MATCH (d1)<-[:WROTE]-(a:Author)-[:WROTE]->(d2:Document)
    WHERE d1 <> d2
    RETURN elementId(d2) AS id, d2.title AS title, d2.doi AS doi, 'Author: ' + a.name AS reason
    """
    
    query_entities = """
    MATCH (d1:Document) WHERE elementId(d1) = $document_id
    MATCH (d1)-[:CONTAINS]->(:Statement)-[:MENTIONS]->(:Entity)-[:NORMALIZED_TO]->(ne:NormalizedEntity)<-[:NORMALIZED_TO]-(:Entity)<-[:MENTIONS]-(:Statement)<-[:CONTAINS]-(d2:Document)
    WHERE d1 <> d2 AND ne.value <> 'Podospora anserina'
    RETURN elementId(d2) AS id, d2.title AS title, d2.doi AS doi, 'NormalizedEntity: ' + ne.value AS reason
    """
    
    with driver.session(database=database) as session:
        main = session.run(query_main, document_id=document_id).single()
        if not main:
            return None
        
        authors_res = session.run(query_authors, document_id=document_id)
        entities_res = session.run(query_entities, document_id=document_id)
        
        related_dict = {}
        for r in authors_res:
            doc_id = r["id"]
            if doc_id not in related_dict:
                related_dict[doc_id] = {"id": doc_id, "title": r["title"], "doi": r["doi"], "reasons": []}
            related_dict[doc_id]["reasons"].append(r["reason"])
            
        for r in entities_res:
            doc_id = r["id"]
            if doc_id not in related_dict:
                related_dict[doc_id] = {"id": doc_id, "title": r["title"], "doi": r["doi"], "reasons": []}
            related_dict[doc_id]["reasons"].append(r["reason"])
            
        related = []
        for doc in related_dict.values():
            doc["reason"] = ", ".join(doc["reasons"])
            related.append(doc)
            
        return {
            "title": main["title"],
            "doi": main["doi"],
            "related": related
        }

@st.cache_resource(ttl=3600)
def get_category_graph(category, expanded_node_ids=None, author_name=None):
    """Fetch the graph data for a specific category from the Neo4j database, including authors, documents, statements, entities, and normalized entities associated with that category.
    If author_name is provided, also include all documents written by that author.
    Also include any documents specified in expanded_node_ids.
    """

    expanded_node_ids = expanded_node_ids or []

    query = """
    MATCH (d:Document)
    WHERE d.category = $category
       OR elementId(d) IN $expanded_node_ids
        OR EXISTS {
            MATCH (a:Author)-[:WROTE]->(d)
            WHERE a.name = $author_name
        }

    OPTIONAL MATCH (a:Author)-[w:WROTE]->(d)
    OPTIONAL MATCH (d)-[c:CONTAINS]->(s:Statement)
    OPTIONAL MATCH (s)-[m:MENTIONS]->(e:Entity)
    OPTIONAL MATCH (e)-[n:NORMALIZED_TO]->(ne:NormalizedEntity)

    RETURN d, c, s, m, e, n, ne, a, w
    """

    with driver.session(database=database) as session:
        result = session.run(
            query,
            category=category,
            expanded_node_ids=expanded_node_ids,
            author_name=author_name
        )

        return result.to_eager_result()


# ------------------------------------------------------------------------------------------------------------------------------------------------
# Functions to get category description and 10 most frequent normalized entities
# ------------------------------------------------------------------------------------------------------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent

@st.cache_data
def get_category_description():
    """Load the category descriptions from a JSON file and return them as a dictionary."""

    category_file = PROJECT_DIR / "category_narrative" / "summarized_category.json"
    
    with open(
        category_file, "r", encoding="utf-8"
    ) as f:
        return json.load(f)

@st.cache_data
def get_top_normalized_entities(category, limit=10):
    """Fetch the top normalized entities for a given category from the Neo4j database, ranked by the number of associated documents."""

    query = """
    MATCH (d:Document {category: $category})
          -[:CONTAINS]->
          (:Statement)
          -[:MENTIONS]->
          (:Entity)
          -[:NORMALIZED_TO]->
          (n:NormalizedEntity)

    RETURN n.value AS normalized_entity, count(DISTINCT d) AS document_count
    ORDER BY document_count DESC
    LIMIT $limit
    """

    with driver.session(database=database) as session:
        result = session.run(query, category=category, limit=limit)

        return [
            {
                "normalized_entity": record["normalized_entity"],
                "document_count": record["document_count"],
            }
            for record in result
        ]

# ------------------------------------------------------------------------------------------------------------------------------------------------
# Functions to get co-occurring entities
# ------------------------------------------------------------------------------------------------------------------------------------------------


@st.cache_data
def get_entity_cooccurrences(entity_value):
    """Return normalized entities co-occurring with a given entity,
    ranked by the number of shared documents.
    """

    query = """
    MATCH (d:Document)
          -[:CONTAINS]->
          (:Statement)
          -[:MENTIONS]->
          (:Entity)
          -[:NORMALIZED_TO]->
          (n1:NormalizedEntity {value: $value})

    MATCH (d)
          -[:CONTAINS]->
          (:Statement)
          -[:MENTIONS]->
          (:Entity)
          -[:NORMALIZED_TO]->
          (n2:NormalizedEntity)

    WHERE n1.value <> n2.value

    RETURN
        n2.value AS entity,
        count(DISTINCT d) AS shared_articles

    ORDER BY shared_articles DESC, entity
    """

    with driver.session(database=database) as session:
        result = session.run(query, value=entity_value)

        return [
            {
                "entity": record["entity"],
                "shared_articles": record["shared_articles"],
            }
            for record in result
        ]


@st.cache_data(ttl=3600)
def get_shared_articles(entity1, entity2):
    """Return articles containing both normalized entities."""

    query = """
    MATCH (d:Document)
          -[:CONTAINS]->
          (:Statement)
          -[:MENTIONS]->
          (:Entity)
          -[:NORMALIZED_TO]->
          (n1:NormalizedEntity {value: $entity1})

    MATCH (d)
          -[:CONTAINS]->
          (:Statement)
          -[:MENTIONS]->
          (:Entity)
          -[:NORMALIZED_TO]->
          (n2:NormalizedEntity {value: $entity2})

    RETURN DISTINCT
        d.title AS title,
        d.doi AS doi

    ORDER BY title
    """

    with driver.session(database=database) as session:
        result = session.run(
            query,
            entity1=entity1,
            entity2=entity2,
        )

        return [
            {
                "title": record["title"],
                "doi": record["doi"],
            }
            for record in result
        ]


# ------------------------------------------------------------------------------------------------------------------------------------------------
# Functions to handle node click events in the graph visualization
# ------------------------------------------------------------------------------------------------------------------------------------------------



def on_node_click(node):
    """
    Handle click events on graph nodes.
    """

    # Ignore events referring to nodes no longer present
    if node is None or node.properties is None:
        return

    labels = node.properties.get("labels", [])

    if "NormalizedEntity" in labels:
        normalized_entity = node.properties.get("value")
        if normalized_entity:
            st.session_state.pending_narrative_entity = normalized_entity


def on_category_node_click(node):
    """
    Handle click events on graph nodes in the category exploration view.
    """
    if node is None or node.properties is None:
        return

    labels = node.properties.get("labels", [])

    if "Document" in labels:
        st.session_state.clicked_document_id = node.id
    else:
        if "clicked_document_id" in st.session_state:
            del st.session_state.clicked_document_id
            
    


def on_node_expand(node):
    """
    Handle double-click events on graph nodes.
    """

    # Ignore stale events
    if node is None or node.properties is None:
        return

    node_id = node.id

    if not node_id:
        return

    if "opened_node_ids" not in st.session_state:
        st.session_state.opened_node_ids = []

    if node_id not in st.session_state.opened_node_ids:
        st.session_state.opened_node_ids.append(node_id)
    
    labels = node.properties.get("labels", [])
    if "Document" in labels:
        st.session_state.selected_document_id = node_id
    else:
        # Clear selected document if we expand something else
        if "selected_document_id" in st.session_state:
            del st.session_state.selected_document_id
    
    

@st.cache_data(ttl=3600)
def get_document_statements(document_id):
    """Fetch all statements associated with a given document ID."""
    query = """
    MATCH (d:Document)-[:CONTAINS]->(s:Statement)
    WHERE elementId(d) = $document_id
    RETURN elementId(s) AS id, s.value AS statement
    """
    with driver.session(database=database) as session:
        result = session.run(query, document_id=document_id)
        return [record.data() for record in result]


@st.cache_data(ttl=3600)
def get_document_authors(document_id):
    """Fetch all authors who wrote a given document."""
    query = """
    MATCH (a:Author)-[:WROTE]->(d:Document)
    WHERE elementId(d) = $document_id
    RETURN a.name AS author_name
    """
    with driver.session(database=database) as session:
        result = session.run(query, document_id=document_id)
        return [record["author_name"] for record in result]


@st.cache_data(ttl=3600)
def get_author_paper_count(author_name):
    """Count the number of documents written by a specific author."""
    query = """
    MATCH (a:Author {name: $author_name})-[:WROTE]->(d:Document)
    RETURN count(DISTINCT d) AS paper_count
    """
    with driver.session(database=database) as session:
        result = session.run(query, author_name=author_name).single()
        return result["paper_count"] if result else 0


@st.cache_data(ttl=3600)
def get_author_full_network_ids(author_name):
    """Fetch all node IDs in the path from an author to their normalized entities."""
    query = """
    MATCH (a:Author {name: $author_name})-[:WROTE]->(d:Document)-[:CONTAINS]->(s:Statement)-[:MENTIONS]->(e:Entity)-[:NORMALIZED_TO]->(ne:NormalizedEntity)
    RETURN elementId(d) AS doc_id, elementId(s) AS stmt_id, elementId(e) AS ent_id, elementId(ne) AS ne_id
    """
    with driver.session(database=database) as session:
        result = session.run(query, author_name=author_name)
        ids = set()
        for record in result:
            ids.add(record["doc_id"])
            ids.add(record["stmt_id"])
            ids.add(record["ent_id"])
            ids.add(record["ne_id"])
        return list(ids)


# ------------------------------------------------------------------------------------------------------------------------------------------------
# Graph Styling
# ------------------------------------------------------------------------------------------------------------------------------------------------


def style_graph(VG):
    """
    Apply styling to the nodes in the graph visualization based on their labels and properties.
    This function sets the color, size, and caption for each node according to its type (Author, Document, Statement, Entity, NormalizedEntity) and specific properties like category or value.
    """

    for node in VG.nodes:
        labels = node.properties.get("labels", [])

        if "Author" in labels:
            node.color = node_colors["Author"]
            node.size = 35
            node.caption = node.properties.get("name", "")

        if "Document" in labels:
            category = node.properties.get("category")
            node.color = category_colors.get(category, "#E5E5E5")
            node.size = 50
            node.caption = node.properties.get("title", "")

        elif "Statement" in labels:
            node.color = node_colors["Statement"]
            node.size = 40
            node.caption = node.properties.get("value", "")

        elif "Entity" in labels:
            node.color = node_colors["Entity"]
            node.size = 30
            node.caption = node.properties.get("value", "")

        elif "NormalizedEntity" in labels:
            node.color = node_colors["NormalizedEntity"]
            node.size = 70
            node.caption = node.properties.get("value", "")


def style_full_graph(VG):
    """
    Apply styling to the nodes in the full graph visualization based on their labels and properties.
    """

    for node in VG.nodes:
        labels = node.properties.get("labels", [])

        if "Document" in labels:
            # coloration des catégories
            category = node.properties.get("category")
            node.color = category_colors.get(category, "#E5E5E5")
            node.size = 70
            node.caption = node.properties.get("title", "")

        elif "Statement" in labels:
            node.color = node_colors["Statement"]
            node.size = 40
            node.caption = node.properties.get("value", "")

        elif "Entity" in labels:
            node.color = node_colors["Entity"]
            node.size = 30
            node.caption = node.properties.get("value", "")

        elif "Author" in labels:
            node.color = node_colors["Author"]
            node.size = 30
            node.caption = node.properties.get("name", "")

        elif "NormalizedEntity" in labels:
            node.color = node_colors["NormalizedEntity"]
            node.size = 40
            node.caption = node.properties.get("value", "")
