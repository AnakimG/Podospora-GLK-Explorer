import html

import streamlit as st
from neo4j_viz.neo4j import from_neo4j
from neo4j_viz.streamlit import display_widget

from utils import (
    categories_name,
    category_colors,
    check_neo4j_connection,
    generate_cached_summary,
    get_category_description,
    get_category_graph,
    get_document_authors,
    get_document_details,
    get_document_entities,
    get_document_statements,
    get_entity_cooccurrences,
    get_entity_graph,
    get_full_graph,
    get_author_full_network_ids,
    get_author_paper_count,
    get_graph_stats,
    get_normalized_entities,
    get_shared_articles,
    get_statements,
    get_top_normalized_entities,
    node_colors,
    on_node_click,
    on_category_node_click,
    on_node_expand,
    style_full_graph,
    style_graph,
)

clickable_summary = st.components.v2.component(
    "clickable_summary",

    html="""
    <div id="summary"></div>
    """,

    css="""
    #summary {
        white-space: pre-wrap;
        line-height: 1.6;
    }

    .ne-link {
        border: none;
        background: none;
        padding: 0;
        margin: 0;
        color: #B85C73;
        cursor: pointer;
        font: inherit;
        text-decoration: underline;
    }

    .ne-link:hover {
        font-weight: 600;
    }
    """,

    js="""
    export default function(component) {

        const {
            parentElement,
            data,
            setTriggerValue
        } = component;

        const container = parentElement.querySelector("#summary");

        // Toujours actualiser la référence vers la fonction Streamlit
        container._latestSetTriggerValue = setTriggerValue;

        // Installer l'écouteur une seule fois
        if (!container._clickHandler) {

            container._clickHandler = (event) => {

                const button = event.target.closest("button.ne-link");

                if (!button || !container.contains(button)) {
                    return;
                }

                event.preventDefault();
                event.stopPropagation();

                const clickEvent = {
                    entity: button.dataset.entity,
                    event_id: `${Date.now()}-${Math.random()}`
                };

                console.log("CLICK DETECTED");
                console.log("Entity:", clickEvent.entity);
                console.log("Using latest setTriggerValue");

                container._latestSetTriggerValue(
                    "entity_click",
                    clickEvent
                );
            };

            container.addEventListener(
                "click",
                container._clickHandler
            );
        }

        const summary = data?.summary ?? "";
        const entities = data?.entities ?? [];

        console.log("COMPONENT RENDER");
        console.log("Summary:", summary.substring(0, 50));

        // Réinitialiser le contenu du résumé
        container.innerHTML = "";

        if (!entities.length) {
            container.textContent = summary;

            return () => {
                container.removeEventListener(
                    "click",
                    container._clickHandler
                );

                delete container._clickHandler;
                delete container._latestSetTriggerValue;
            };
        }

        // Les entités les plus longues passent en premier
        const sortedEntities = [...entities]
            .sort((a, b) => b.length - a.length);

        function escapeRegex(text) {
            return text.replace(/[.*+?^${}()|[\\]\\\\]/g, "\\\\$&");
        }

        const pattern = new RegExp(
            "(?<![a-zA-Z0-9])(" +
            sortedEntities
                .map(e =>
                    escapeRegex(e) +
                    (e.toLowerCase().endsWith("s") ? "" : "s?")
                )
                .join("|") +
            ")(?![a-zA-Z0-9])",
            "gi"
        );

        let lastIndex = 0;
        let match;

        while ((match = pattern.exec(summary)) !== null) {

            // Texte avant l'entité
            if (match.index > lastIndex) {
                container.appendChild(
                    document.createTextNode(
                        summary.slice(lastIndex, match.index)
                    )
                );
            }

            const text = match[0];

            // Retrouver le nom canonique de l'entité
            const canonicalEntity = sortedEntities.find(entity => {
                const e = entity.toLowerCase();
                const t = text.toLowerCase();

                return (
                    e === t ||
                    (!e.endsWith("s") && e + "s" === t)
                );
            });

            // Créer le bouton cliquable
            const button = document.createElement("button");

            button.type = "button";
            button.className = "ne-link";
            button.textContent = text;
            button.dataset.entity = canonicalEntity;

            container.appendChild(button);

            lastIndex = pattern.lastIndex;
        }

        // Ajouter le texte restant
        if (lastIndex < summary.length) {
            container.appendChild(
                document.createTextNode(
                    summary.slice(lastIndex)
                )
            );
        }

        // Nettoyage lorsque le composant est démonté
        return () => {
            container.removeEventListener(
                "click",
                container._clickHandler
            );

            delete container._clickHandler;
            delete container._latestSetTriggerValue;
        };
    }
    """
)


st.set_page_config(
    page_title="Podospora GLK Explorer",
    layout="wide",
)

st.title("Podospora GLK Explorer")
st.write("Graph of literature knowledge exploration")

try:
    check_neo4j_connection()

except Exception as e:
    st.error(f"Neo4j connection failed: {e}")


# --------------------------------------------------------------------------------------------------
# GESTION DES VARIABLES DE SESSION
# --------------------------------------------------------------------------------------------------

if "explore_entities" not in st.session_state:
    st.session_state.explore_entities = False
if "show_category_graph" not in st.session_state:
    st.session_state.show_category_graph = False
if "selected_category" not in st.session_state:
    st.session_state.selected_category = None
if "show_narrative" not in st.session_state:
    st.session_state.show_narrative = False
if "opened_node_ids" not in st.session_state:
    st.session_state.opened_node_ids = []

if "graph_widget_version" not in st.session_state:
    st.session_state.graph_widget_version = 0

# API Configuration in Sidebar
with st.sidebar:
    st.header("⚙️ API Configuration")
    st.info("Configure your LLM provider below. All OpenAI-compatible APIs are supported.")
    
    api_key = st.text_input(
        "API Key", 
        value=st.session_state.get("api_key", ""), 
        type="password",
        help="Your API key for the LLM provider"
    )
    if api_key:
        st.session_state.api_key = api_key

    api_base = st.text_input(
        "API Base URL", 
        value=st.session_state.get("api_base", "https://openrouter.ai/api/v1"),
        help="The base URL of the API (e.g., https://openrouter.ai/api/v1 or your provider's URL)"
    )
    if api_base:
        st.session_state.api_base = api_base

    api_model = st.text_input(
        "Model Name", 
        value=st.session_state.get("api_model", "openrouter/qwen/qwen3.5-9b"),
        help="The exact model identifier. Use a provider prefix like 'openrouter/' or 'openai/' (e.g., 'openai/gpt-oss-120b')."
    )
    if api_model:
        st.session_state.api_model = api_model
    
    st.divider()
    if not api_key:
        st.warning("⚠️ Please enter an API key to enable narrative generation.")
    else:
        st.success("✅ API configured")

# --------------------------------------------------------------------------------------------------
# AFFICHAGE GRAPHE COMPLET
# --------------------------------------------------------------------------------------------------

# Affichage statistiques
if not st.session_state.explore_entities:

    # Visualisation du graphe
    col_graph, col_category = st.columns([6,2])

    with col_graph: 
        
        if st.session_state.selected_category is None:
            result = get_full_graph()
            graph_title = "Global knowledge graph"
            graph_key = "global_graph"

        else:
            category = st.session_state.selected_category
            result = get_category_graph(
                category,
                expanded_node_ids=st.session_state.get("opened_node_ids", []),

            )
            graph_title = categories_name[category]
            graph_key = f"category_graph_{category}"
        

        st.subheader(graph_title)
        stats = get_graph_stats(selected_category=st.session_state.selected_category)

        col1, col2, col3, col4, col5 = st.columns(5)

        col1.metric("Documents", stats["documents"])
        col2.metric("Statements", stats["statements"])
        col3.metric("Entities", stats["entities"])
        col4.metric("Normalized entities", stats["normalized_entities"])
        col5.metric("Authors", stats["authors"])
        
        VG = from_neo4j(result)
        style_full_graph(VG)

        legend = {}
        legend["Statement"] = node_colors["Statement"]
        legend["Entity"] = node_colors["Entity"]
        legend["NormalizedEntity"] = node_colors["NormalizedEntity"]

        VG.set_legend(nodes=legend)
        VG.show_legend(True)

        # Check whether a Statement selection was requested
        selecting_statement = "pending_statement_id" in st.session_state

        widget = VG.render_widget(
            width="100%",
            height="700px",
        )

        if selecting_statement:
            st.session_state.graph_widget_version += 1
            statement_id = st.session_state.pending_statement_id
            widget.selected = type(widget.selected)(
                nodeIds=[str(statement_id)],
                relationshipIds=[]
            )
            del st.session_state.pending_statement_id

        widget.on_node_event("click", on_category_node_click)

        display_widget(
            widget,
            key=f"{graph_key}_{st.session_state.graph_widget_version}",
        )

        # Handle node click and double-click events for the main graph to trigger UI updates
        event = widget.last_event
        if event is not None:
            event_key = (event.type, str(event.id))
            if event_key != st.session_state.get("last_processed_main_graph_event"):
                st.session_state.last_processed_main_graph_event = event_key
                
                if event.type == "node_click":
                    node = next((n for n in VG.nodes if str(n.id) == str(event.id)), None)
                    if node:
                        on_node_click(node)
                        if "pending_narrative_entity" in st.session_state:
                            # Clear selected document to show the entity narrative
                            if "selected_document_id" in st.session_state:
                                del st.session_state.selected_document_id
                            st.rerun()
                
                elif event.type == "node_double_click":
                    node = next((n for n in VG.nodes if str(n.id) == str(event.id)), None)
                    if node:
                        labels = node.properties.get("labels", [])
                        if "NormalizedEntity" in labels:
                            entity_name = node.properties.get("value", "")
                            st.session_state.explore_entities = True
                            st.session_state.pending_entity_selector = entity_name
                            st.session_state.opened_node_ids = []
                            if "selected_document_id" in st.session_state:
                                del st.session_state.selected_document_id
                            if "opened_normalized_entities" not in st.session_state:
                                st.session_state.opened_normalized_entities = []
                            if entity_name not in st.session_state.opened_normalized_entities:
                                st.session_state.opened_normalized_entities.append(entity_name)
                            st.rerun()
                        else:
                            on_node_expand(node)
                            st.rerun()

    
    with col_category:
        if st.session_state.selected_category is None:
            st.subheader("Explore knowledge graph by category")
            for i, category in enumerate(categories_name.keys()):
                category_name = categories_name[category]
                color = category_colors[category]
                st.markdown(
                    f"""
                    <style>
                    .st-key-category_{i} button {{
                        background-color: {color} !important;
                        color: black !important;
                        border: none !important;
                    }}
                    .st-key-category_{i} button:hover {{
                        filter: brightness(0.9);
                    }}
                    </style>
                    """,
                    unsafe_allow_html=True,
                )
                if st.button(
                    category_name,
                    key=f"category_{i}",
                    use_container_width=True,
                ):
                    st.session_state.selected_category = category
                    st.session_state.opened_node_ids = []
                    if "clicked_document_id" in st.session_state:
                        del st.session_state.clicked_document_id
                    st.rerun()
        else:
            st.subheader("")
            st.write("")
            st.subheader("Most frequent normalized entities")
            category = st.session_state.selected_category
            top_entities = get_top_normalized_entities(category)
            
            with st.container(height=700):
                if top_entities:
                    # Sort by document count, from highest to lowest
                    top_entities = sorted(
                        top_entities,
                        key=lambda item: item.get("document_count", 0),
                        reverse=True,
                    )
                    for entity_data in top_entities:
                        entity_name = entity_data.get("normalized_entity", "Unknown")
                        document_count = entity_data.get("document_count", 0)
                        with st.container(border=True):
                            col_name, col_count = st.columns([4, 1])
                            with col_name:
                                if st.button(
                                    entity_name,
                                    key=f"top_entity_{entity_name}",
                                    use_container_width=True,
                                ):
                                    st.session_state.explore_entities = True
                                    st.session_state.entity_selector = entity_name
                                    st.session_state.opened_node_ids = []
                                    if "selected_document_id" in st.session_state:
                                        del st.session_state.selected_document_id
                                    if "opened_normalized_entities" not in st.session_state:
                                        st.session_state.opened_normalized_entities = []
                                    if entity_name not in st.session_state.opened_normalized_entities:
                                        st.session_state.opened_normalized_entities.append(entity_name)
                                    st.rerun()
                            with col_count:
                                st.markdown(f"**{document_count}** papers")
                else:
                    st.info("No normalized entities found for this category.")
    

    

# Affichage description des categories, cette section n'est pas dans le col_graph donc pas à l'intérieur du else st.session_state.selected_category de la section col_category 
    if st.session_state.selected_category is not None:
        category = st.session_state.selected_category

        if "clicked_document_id" in st.session_state:
            clicked_doc_id = st.session_state.clicked_document_id
            doc_details = get_document_details(clicked_doc_id)
            
            if doc_details:
                st.markdown(f"### Document Interaction: {doc_details['title']}")
                
                col_stmts, col_auths = st.columns(2)
                
                with col_stmts:
                    st.markdown("#### Associated Statements")
                    statements = get_document_statements(clicked_doc_id)
                    if statements:
                        for stmt_data in statements:
                            stmt_text = stmt_data["statement"]
                            stmt_id = stmt_data["id"]
                            with st.container(border=True):
                                st.markdown(stmt_text)
                                if st.button("Show statement in graph", key=f"show_stmt_{stmt_id}_{clicked_doc_id}"):
                                    if "opened_node_ids" not in st.session_state:
                                        st.session_state.opened_node_ids = []
                                    st.session_state.opened_node_ids.append(stmt_id)
                                    st.session_state.pending_statement_id = stmt_id
                                    st.rerun()
                    else:
                        st.info("No statements associated with this document.")
                
                with col_auths:
                    st.markdown("#### Associated Authors")
                    authors = get_document_authors(clicked_doc_id)
                    if authors:
                        for author in authors:
                            paper_count = get_author_paper_count(author)
                            with st.container(border=True):
                                col_a, col_b = st.columns([3, 1])
                                with col_a:
                                    st.markdown(f"**{author}** ({paper_count} papers in graph)")
                                with col_b:
                                    if st.button("Show all papers", key=f"show_papers_{author}_{clicked_doc_id}"):
                                        all_ids = get_author_full_network_ids(author)
                                        if "opened_node_ids" not in st.session_state:
                                            st.session_state.opened_node_ids = []
                                        st.session_state.opened_node_ids.extend(all_ids)
                                        # Remove duplicates
                                        st.session_state.opened_node_ids = list(set(st.session_state.opened_node_ids))
                                        st.rerun()
                    else:
                        st.info("No authors associated with this document.")
                
                if st.button("Close document interaction", key="close_doc_interaction"):
                    del st.session_state.clicked_document_id
                    st.rerun()
            else:
                st.error("Document details not found.")

        # Retrieve category description

        category_descriptions = get_category_description()

        description = category_descriptions.get(
            category,
            "No description available."
        )

        color = category_colors[category]
        
        st.markdown(
            """
            <div style="
                font-size: 0.8rem;
                font-weight: 600;
                text-transform: uppercase;
                letter-spacing: 0.08em;
                color: #888;
                margin-bottom: 0.7rem;
            ">
                Category overview
            </div>
            """,
            unsafe_allow_html=True,
        )

        safe_description = html.escape(str(description))

        st.markdown(
            f"""
            <div style="
                background-color: rgba(128, 128, 128, 0.08);
                border-left: 4px solid {color};
                border-radius: 10px;
                padding: 1.2rem 1.4rem;
                line-height: 1.7;
                min-height: 150px;
                margin-bottom: 2rem;
            ">
                {safe_description}
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.divider()
        st.subheader("Explore other categories")
        
        # Grid of category buttons
        cols = st.columns(3)
        for i, category_id in enumerate(categories_name.keys()):
            col_idx = i % 3
            category_name = categories_name[category_id]
            cat_color = category_colors[category_id]
            
            with cols[col_idx]:
                st.markdown(
                    f"""
                    <style>
                    .st-key-category_bottom_{i} button {{
                        background-color: {cat_color} !important;
                        color: black !important;
                        border: none !important;
                    }}
                    .st-key-category_bottom_{i} button:hover {{
                        filter: brightness(0.9);
                    }}
                    </style>
                    """,
                    unsafe_allow_html=True,
                )
                if st.button(
                    category_name,
                    key=f"category_bottom_{i}",
                    use_container_width=True,
                ):
                    st.session_state.selected_category = category_id
                    st.session_state.opened_node_ids = []
                    if "clicked_document_id" in st.session_state:
                        del st.session_state.clicked_document_id
                    st.rerun()
        
        if st.button(
            "Back to global graph",
            key="back_to_global_bottom",
            use_container_width=True,
        ):
            st.session_state.selected_category = None
            st.session_state.opened_normalized_entities = []
            if "clicked_document_id" in st.session_state:
                del st.session_state.clicked_document_id
                st.rerun()


# --------------------------------------------------------------------------------------------------
# MISE EN PLACE ET AFFICHAGE GRAPHE POUR EXPLORATION
# --------------------------------------------------------------------------------------------------
    if st.button("Explore normalized entities"):
        st.session_state.opened_node_ids = []
        st.session_state.explore_entities = True
        st.session_state.opened_normalized_entities = []
        if "prev_entity" in st.session_state:
            del st.session_state.prev_entity
        st.rerun()

if st.session_state.explore_entities:
    if st.button("Back to global graph"):
        st.session_state.explore_entities = False
        st.session_state.opened_normalized_entities = []
        st.session_state.opened_node_ids = []
        st.rerun()

    # Handle a pending entity selector update from a graph double-click
    if "pending_entity_selector" in st.session_state:
        st.session_state.entity_selector = st.session_state.pending_entity_selector
        del st.session_state.pending_entity_selector

    entities = get_normalized_entities()

    # Initialize entity selector state
    if "entity_selector" not in st.session_state:
        st.session_state.entity_selector = entities[0] if entities else None
    
    # Initial entity selector: controls the graph root
    st.selectbox(
        "Select a normalized entity to explore",
        entities,
        key="entity_selector"
    )

    graph_root_entity = st.session_state.entity_selector
    
    if "prev_entity" not in st.session_state:
        st.session_state.prev_entity = graph_root_entity
    
    if "narrative_entity" not in st.session_state:
        st.session_state.narrative_entity = graph_root_entity

    print("Current graph root entity:", graph_root_entity)
    # Reset the graph only when the graph root changes 
    if st.session_state.prev_entity != graph_root_entity:
        st.session_state.opened_node_ids = []
        st.session_state.opened_normalized_entities = []
        st.session_state.prev_entity = graph_root_entity
        st.session_state.narrative_entity = graph_root_entity
        st.session_state.show_narrative = False

    # Handle a Normalized Entity selected from the narrative summary or co-occurrence section
    if "pending_narrative_entity" in st.session_state:
        st.session_state.narrative_entity = (
            st.session_state.pending_narrative_entity
        )
        del st.session_state.pending_narrative_entity


    col_graph, col_summary = st.columns([5, 2])

    with col_graph:
        st.subheader("Knowledge graph")

        if st.button("Clear exploration graph", key="clear_exploration_graph"):
            st.session_state.opened_node_ids = []
            st.session_state.opened_normalized_entities = []
            st.session_state.show_narrative = False
            st.session_state.narrative_entity = graph_root_entity
            st.rerun()

        entity_values = list(
            dict.fromkeys(
                [graph_root_entity]
                + [st.session_state.get("narrative_entity")]
                + st.session_state.get("opened_normalized_entities", [])
            )
        )
        # Remove None if narrative_entity is not yet set
        entity_values = [e for e in entity_values if e]

        result = get_entity_graph(
        entity_values,
        expanded_node_ids=st.session_state.get("opened_node_ids", [])
        )

        # ─────────────────────────────────────
        # GRAPHE DOCUMENT
        # ─────────────────────────────────────

        VG = from_neo4j(result)

        style_graph(VG)

        legend = {}
        legend["Statement"] = node_colors["Statement"]
        legend["Entity"] = node_colors["Entity"]
        legend["NormalizedEntity"] = node_colors["NormalizedEntity"]

        VG.set_legend(nodes=legend)
        VG.show_legend(True)


        # Initialize graph widget version
        if "graph_widget_version" not in st.session_state:
            st.session_state.graph_widget_version = 0

        # Check whether a Statement selection was requested
        selecting_statement = "pending_statement_id" in st.session_state

        widget = VG.render_widget(width="100%", height="700px")

        print("=== BEFORE WIDGET RENDER ===")
        print("Pending statement:", st.session_state.get("pending_statement_id"))
        print("Last processed event:", st.session_state.get("last_processed_graph_event"))
        print("Opened nodes:", st.session_state.get("opened_node_ids"))
        print("Current selection:", widget.selected)

        # Select a node requested from a card (Statement, NormalizedEntity, or Document)
        selecting_statement = "pending_statement_id" in st.session_state
        selecting_entity = "pending_normalized_entity_value" in st.session_state
        selecting_document = "pending_document_id" in st.session_state
        
        if selecting_statement or selecting_entity or selecting_document:
            # Create a fresh widget instance to discard stale browser selection
            st.session_state.graph_widget_version += 1
            
            if selecting_statement:
                statement_id = st.session_state.pending_statement_id
                widget.selected = type(widget.selected)(
                    nodeIds=[str(statement_id)],
                    relationshipIds=[]
                )
                del st.session_state.pending_statement_id
            
            elif selecting_entity:
                entity_val = st.session_state.pending_normalized_entity_value
                node_to_select = next(
                    (n for n in VG.nodes if n.properties.get("value") == entity_val and "NormalizedEntity" in n.properties.get("labels", [])), 
                    None
                )
                if node_to_select:
                    widget.selected = type(widget.selected)(
                        nodeIds=[str(node_to_select.id)],
                        relationshipIds=[]
                    )
                del st.session_state.pending_normalized_entity_value

            elif selecting_document:
                document_id = st.session_state.pending_document_id
                widget.selected = type(widget.selected)(
                    nodeIds=[str(document_id)],
                    relationshipIds=[]
                )
                del st.session_state.pending_document_id
            
            # Reset previous event tracking
            st.session_state.last_processed_graph_event = None


        # Display graph with a versioned key
        widget_key = (
            f"document_neighborhood_{graph_root_entity}_"
            f"{st.session_state.graph_widget_version}"
        )

        display_widget(widget, key=widget_key)

        print("=== AFTER WIDGET RENDER ===")
        print("Last event:", widget.last_event)
        print("Current selection:", widget.selected)


        # Read the last interaction event
        event = widget.last_event

        if event is not None:

            event_key = (event.type, str(event.id))

            # Ignore previous events when selecting a Statement programmatically
            if not selecting_statement and event_key != st.session_state.get(
                "last_processed_graph_event"
            ):

                st.session_state.last_processed_graph_event = event_key

                print("Widget event:", event.type, event.id)

                # Retrieve the corresponding node
                node = next(
                    (n for n in VG.nodes if str(n.id) == str(event.id)),
                    None
                )

                if node is not None:

                    # Simple click: update the narrative entity
                    if event.type == "node_click":
                        on_node_click(node)

                        if "pending_narrative_entity" in st.session_state:
                            # Clear selected document to show the entity narrative
                            if "selected_document_id" in st.session_state:
                                del st.session_state.selected_document_id
                            st.rerun()
                    
                    # Double click: expand the neighborhood or switch to entity exploration
                    elif event.type == "node_double_click":
                        labels = node.properties.get("labels", [])
                        if "NormalizedEntity" in labels:
                            entity_name = node.properties.get("value", "")
                            st.session_state.explore_entities = True
                            st.session_state.pending_entity_selector = entity_name
                            # Clear selected document to show the entity narrative/details
                            if "selected_document_id" in st.session_state:
                                del st.session_state.selected_document_id
                            st.session_state.opened_node_ids = []
                            if "opened_normalized_entities" not in st.session_state:
                                st.session_state.opened_normalized_entities = []
                            if entity_name not in st.session_state.opened_normalized_entities:
                                st.session_state.opened_normalized_entities.append(entity_name)
                        else:
                            on_node_expand(node)
                        st.rerun()


    # Handle sidebar content based on whether a document or a normalized entity is selected
    with col_summary:
        if "selected_document_id" in st.session_state:
            doc_id = st.session_state.selected_document_id
            doc_details = get_document_details(doc_id)
            associated_entities = get_document_entities(doc_id)
            
            doc_title = doc_details['title'] if doc_details else "Unknown Document"
            st.subheader(f"Associated Normalized Entities: {doc_title}")
            if associated_entities:
                for entity in associated_entities:
                    if st.button(
                        entity,
                        key=f"doc_entity_{doc_id}_{entity}",
                        use_container_width=True,
                    ):
                        st.session_state.narrative_entity = entity
                        st.session_state.pending_normalized_entity_value = entity
                        # Clear selected document to return to entity view
                        del st.session_state.selected_document_id
                        st.rerun()
            else:
                st.info("No normalized entities associated with this document.")
        else:
            narrative_entity = st.session_state.narrative_entity
            statements = get_statements(narrative_entity)
            st.subheader(f"Graph-based narrative: {narrative_entity}")
            
            if st.button("Generate Graph-based Narrative"):
                st.session_state.show_narrative = True
            
            if st.session_state.show_narrative:
                if narrative_entity == "het-s":
                    summary = (
                        "In the fungus Podospora anserina, the het-s allele encodes the HET-S "
                        "protein, which controls heterokaryon incompatibility and mediates "
                        "non-self recognition leading to programmed cytotoxicity. Structurally, "
                        "HET-S comprises an N-terminal alpha-helical HeLo domain and a C-terminal "
                        "prion-forming domain (PFD). Activation occurs when HET-S undergoes a "
                        "trans-conformation, often templated by the [Het-s] prion or the adjacent "
                        "gene product NWD2, causing the PFD to adopt a beta-solenoid amyloid fold. "
                        "This conformational change triggers HET-S to relocate to the cell "
                        "membrane, where it oligomerizes and forms pores that disrupt membrane "
                        "integrity and induce toxicity. The process shares propagation mechanisms "
                        "with mammalian prions and is linked to meiotic drive, with high-resolution "
                        "structural data confirming the amyloid nature of the protein."
                    )
                else:
                    summary_texts = [item["statement"] for item in statements]
                    with st.spinner("Generating narrative..."):
                        summary = generate_cached_summary(
                            narrative_entity,
                            summary_texts
                        )
                
                result_summary = clickable_summary(
                    data={
                        "summary": summary,
                        "entities": entities,
                    },
                    key="clickable_summary",
                    on_entity_click_change=lambda: None,
                )
                
                click_event = result_summary.entity_click
                if click_event:
                    clicked_entity = click_event.get("entity")
                    event_id = click_event.get("event_id")
                    
                    if event_id != st.session_state.get("last_click_event_id"):
                        st.session_state.last_click_event_id = event_id
                        
                        if "opened_normalized_entities" not in st.session_state:
                            st.session_state.opened_normalized_entities = []
                        
                        if clicked_entity not in st.session_state.opened_normalized_entities:
                            st.session_state.opened_normalized_entities.append(clicked_entity)
                        
                        st.rerun()

    if "selected_document_id" in st.session_state:
        doc_id = st.session_state.selected_document_id
        doc_details = get_document_details(doc_id)
        
        if doc_details:
            st.subheader("Document Details")
            st.markdown(f"**Title:** {doc_details['title']}")
            if doc_details['doi']:
                doi_val = doc_details['doi'].strip()
                doi_url = doi_val if doi_val.startswith(("http://", "https://")) else f"https://doi.org/{doi_val}"
                st.markdown(f"[Open article via DOI ↗]({doi_url})")
            
            st.divider()
            col_stmts, col_auths = st.columns(2)
            
            with col_stmts:
                st.markdown("#### Associated Statements")
                statements = get_document_statements(doc_id)
                if statements:
                    for stmt_data in statements:
                        stmt_text = stmt_data["statement"]
                        stmt_id = stmt_data["id"]
                        with st.container(border=True):
                            st.markdown(stmt_text)
                            if st.button("Show statement in graph", key=f"show_stmt_det_{stmt_id}_{doc_id}"):
                                if "opened_node_ids" not in st.session_state:
                                    st.session_state.opened_node_ids = []
                                if stmt_id not in st.session_state.opened_node_ids:
                                    st.session_state.opened_node_ids.append(stmt_id)
                                st.session_state.pending_statement_id = stmt_id
                                st.rerun()
                else:
                    st.info("No statements associated with this document.")
            
            with col_auths:
                st.markdown("#### Associated Authors")
                authors = get_document_authors(doc_id)
                if authors:
                    for author in authors:
                        with st.container(border=True):
                            col_name, col_btn = st.columns([3, 1])
                            with col_name:
                                paper_count = get_author_paper_count(author)
                                st.markdown(f"**{author}** ({paper_count} papers)")
                            with col_btn:
                                if st.button("Show all papers", key=f"show_papers_det_{author}_{doc_id}"):
                                    all_ids = get_author_full_network_ids(author)
                                    if "opened_node_ids" not in st.session_state:
                                        st.session_state.opened_node_ids = []
                                    st.session_state.opened_node_ids.extend(all_ids)
                                    st.session_state.opened_node_ids = list(set(st.session_state.opened_node_ids))
                                    st.rerun()
                else:
                    st.info("No authors associated with this document.")
            st.divider()
            st.markdown("#### Related Documents")
            if doc_details['related']:
                for rel in doc_details['related']:
                    with st.container(border=True):
                        if st.button(
                            rel['title'],
                            key=f"rel_doc_{rel['id']}",
                            use_container_width=True,
                        ):
                            st.session_state.selected_document_id = rel['id']
                            st.session_state.pending_document_id = rel['id']
                            if "opened_node_ids" not in st.session_state:
                                st.session_state.opened_node_ids = []
                            if rel['id'] not in st.session_state.opened_node_ids:
                                st.session_state.opened_node_ids.append(rel['id'])
                                st.rerun()
                        
                        st.caption(f"Linked via: {rel['reason']}")
                        if rel['doi']:
                            rel_doi_val = rel['doi'].strip()
                            rel_doi_url = rel_doi_val if rel_doi_val.startswith(("http://", "https://")) else f"https://doi.org/{rel_doi_val}"
                            st.markdown(f"[DOI ↗]({rel_doi_url})")
            else:
                st.info("No related documents found.")
        else:
            st.error("Document details not found.")
    else:
        # Ensure narrative_entity and statements are defined for the sections below
        narrative_entity = st.session_state.narrative_entity
        statements = get_statements(narrative_entity)

    # --------------------------------------------------------------------------------------------------
    # KNOWLEDGE STATEMENTS
    # --------------------------------------------------------------------------------------------------

        st.subheader("Knowledge statements")

        st.caption(
            f"{len(statements)} statements associated with "
            f"**{narrative_entity}**"
        )

        # Number of statements displayed initially
        BATCH_SIZE = 5

        # Reset the visible count when the selected entity changes
        if st.session_state.get("statements_entity") != narrative_entity:
            st.session_state.statements_entity = narrative_entity
            st.session_state.visible_statements = BATCH_SIZE

        visible_count = st.session_state.get(
            "visible_statements", BATCH_SIZE
        )

        visible_statements = statements[:visible_count]

        for i, item in enumerate(visible_statements):

            with st.container(border=True):

                # Main scientific statement
                st.markdown(item["statement"] or "*Statement unavailable*")

                col_source, col_button = st.columns([4, 1])

                with col_source:
                    # Source article
                    title = item["title"] or "Untitled article"
                    st.caption(f"Source: {title}")
                with col_button:
                    if st.button(
                        "Show statement in graph",
                        key=f"show_statement_{item['statement_id']}",
                        help="Highlight this statement in the graph",
                        use_container_width=True,
                    ):
                        st.session_state.pending_statement_id = item["statement_id"]
                        st.rerun()
                    
                    if st.button(
                        "Show source in graph",
                        key=f"show_source_{item['statement_id']}",
                        help="Highlight the source document in the graph",
                        use_container_width=True,
                    ):
                        doc_id = item.get("document_id")
                        if doc_id:
                            st.session_state.pending_document_id = doc_id
                            st.rerun()
                        else:
                            st.error("Source document ID not found. Please clear the app cache and try again.")
                    
                # DOI link
                doi = item["doi"]

                if doi:
                    doi = doi.strip()
                    doi_url = (
                        doi
                        if doi.startswith(("http://", "https://"))
                        else f"https://doi.org/{doi}"
                    )

                    st.markdown(f"[Open article via DOI ↗]({doi_url})")

        if visible_count < len(statements):

            remaining = len(statements) - visible_count

            if st.button(
                f"Show 10 more statements ({remaining} remaining)",
                key="show_more_statements",
                use_container_width=True,
            ):
                st.session_state.visible_statements = min(
                    visible_count + BATCH_SIZE,
                    len(statements),
                )
                st.rerun()

        elif statements:
            st.caption("All statements are displayed.")


    
    # --------------------------------------------------------------------------------------------------
    # ENTITY COOCCURRENCE
    # --------------------------------------------------------------------------------------------------

        st.subheader("Entity Co-occurrence")

        st.caption(
            f"Explore normalized entities that co-occur with "
            f"**{narrative_entity}** in the same scientific articles."
        )

        cooccurrences = get_entity_cooccurrences(narrative_entity)

        if not cooccurrences:
            st.info("No co-occurrences found for this entity.")

        else:
            max_count = max(
                item["shared_articles"] for item in cooccurrences
            )

            # Filter
            if max_count > 1:
                min_articles = st.slider(
                    "Minimum number of shared articles",
                    min_value=1,
                    max_value=max_count,
                    value=1,
                    key="cooccurrence_threshold",
                )
            else:
                min_articles = 1

            filtered_cooccurrences = [
                item for item in cooccurrences
                if item["shared_articles"] >= min_articles
            ]

            # Reset selection if the selected association is no longer available
            association_key = f"cooccurrence_selected_{narrative_entity}"

            available_entities = {
                item["entity"] for item in filtered_cooccurrences
            }

            if st.session_state.get(association_key) not in available_entities:
                st.session_state[association_key] = (
                    filtered_cooccurrences[0]["entity"]
                    if filtered_cooccurrences else None
                )

            selected_association = st.session_state[association_key]

            # Summary metrics
            col1, col2, col3 = st.columns(3)

            col1.metric(
                "Associated entities",
                len(filtered_cooccurrences),
            )

            col2.metric(
                "Articles with selected entity",
                len({
                    article["doi"] or article["title"]
                    for article in get_statements(narrative_entity)
                }),
            )

            col3.metric(
                "Most frequent co-occurrence",
                max_count,
                help="Maximum number of shared articles before filtering.",
            )

            st.divider()

            # Two-column exploration layout
            col_rank, col_articles = st.columns([1, 1.3], gap="large")

            with col_rank:
                st.markdown("#### Associated entities")
                st.caption("Select an entity to inspect its shared articles.")

                if not filtered_cooccurrences:
                    st.info("No associations match this filter.")

                else:
                    for item in filtered_cooccurrences:
                        entity = item["entity"]
                        count = item["shared_articles"]
                        is_selected = entity == selected_association

                        with st.container(border=True):
                            col_select, col_add, col_count = st.columns([3, 1, 1])

                            with col_select:
                                if st.button(
                                    entity,
                                    key=f"cooccurrence_{narrative_entity}_{entity}",
                                    type="primary" if is_selected else "secondary",
                                    use_container_width=True,
                                ):
                                    st.session_state[association_key] = entity
                                    st.rerun()

                            with col_add:
                                if st.button(
                                    "➕",
                                    key=f"add_to_graph_{narrative_entity}_{entity}",
                                    help="Add this entity and its neighborhood to the graph",
                                    use_container_width=True,
                                ):
                                    if "opened_normalized_entities" not in st.session_state:
                                        st.session_state.opened_normalized_entities = []
                                    if entity not in st.session_state.opened_normalized_entities:
                                        st.session_state.opened_normalized_entities.append(entity)
                                    st.rerun()

                            with col_count:
                                st.markdown(
                                    f"**{count}**",
                                    help="Number of shared articles",
                                )

                            st.progress(
                                count / max_count,
                                text=f"{count} shared article(s)",
                            )

            with col_articles:
                if selected_association:
                    shared_articles = get_shared_articles(
                        narrative_entity,
                        selected_association,
                    )

                    st.markdown("#### Shared articles")
                    st.markdown(
                        f"**{narrative_entity}** ↔ "
                        f"**{selected_association}**"
                    )

                    st.caption(
                        f"{len(shared_articles)} shared article(s)"
                    )

                    if not shared_articles:
                        st.info("No shared articles found.")

                    else:
                        for article in shared_articles:
                            title = article["title"] or "Untitled article"
                            doi = article["doi"]

                            with st.container(border=True):
                                st.markdown(f"**{title}**")

                                if doi:
                                    doi = doi.strip()
                                    doi_url = (
                                        doi
                                        if doi.startswith(("http://", "https://"))
                                        else f"https://doi.org/{doi}"
                                    )

                                    st.markdown(
                                        f"[Open article via DOI ↗]({doi_url})"
                                    )
                                else:
                                    st.caption("DOI unavailable")
                else:
                    st.info("Select an associated entity to view shared articles.")
            