
import pandas as pd
import networkx as nx
import streamlit as st


def run_network_simulator():

    st.header("3. Road-Network Resilience Simulator")

    st.write(
        "Explore hypothetical crossing closures and their effects "
        "on physical road-network connectivity."
    )

    roads_file = "Bahrabise_Road_Network.csv"
    crossings_file = "Bahrabise_Crossings.csv"

    try:
        roads = pd.read_csv(roads_file)
        crossings = pd.read_csv(crossings_file)
    except FileNotFoundError as error:
        st.error(f"Required dataset not found: {error}")
        return

    # One record per physical road segment.
    physical_roads = roads.drop_duplicates(
        subset=["Road_ID"], keep="first"
    ).copy()

    # Construct the baseline undirected graph.
    baseline = nx.Graph()

    for _, road in physical_roads.iterrows():
        baseline.add_edge(
            str(road["u"]),
            str(road["v"]),
            road_id=str(road["Road_ID"]),
            length=float(road["length"])
        )

    # Parse crossing-to-road associations.
    crossing_roads = {}

    for _, crossing in crossings.iterrows():
        road_ids = [
            item.strip()
            for item in str(crossing["Road_ID"]).split(",")
            if item.strip()
        ]

        crossing_roads[str(crossing["Crossing_ID"])] = road_ids

    st.markdown("#### Hypothetical closure scenario")

    selected = st.multiselect(
        "Select unavailable crossing candidates",
        options=list(crossing_roads.keys()),
        key="selected_crossings"
    )

    baseline_components = list(
        nx.connected_components(baseline)
    )

    scenario = baseline.copy()

    removed_road_ids = set()

    for crossing_id in selected:
        removed_road_ids.update(
            crossing_roads[crossing_id]
        )

    # Remove edges associated with selected crossings.
    for u, v, data in list(scenario.edges(data=True)):
        if data["road_id"] in removed_road_ids:
            scenario.remove_edge(u, v)

    scenario_components = list(
        nx.connected_components(scenario)
    )

    # Sort components from largest to smallest.
    scenario_components = sorted(
        scenario_components,
        key=len,
        reverse=True
    )

    # Identify nodes outside the largest surviving component.
    if scenario_components:
        largest_component = scenario_components[0]
        separated_nodes = (
            set(baseline.nodes()) - largest_component
        )
    else:
        separated_nodes = set(baseline.nodes())

    # Publish current scenario information for the GIS map.
    st.session_state["scenario_selected_crossings"] = selected
    st.session_state["scenario_components"] = [
        sorted(component) for component in scenario_components
    ]
    st.session_state["scenario_separated_nodes"] = sorted(
        separated_nodes
    )

    st.markdown("#### Connectivity results")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Baseline connected components",
        len(baseline_components)
    )

    col2.metric(
        "Scenario connected components",
        len(scenario_components)
    )

    col3.metric(
        "Physical road segments removed",
        len(removed_road_ids)
    )

    st.write(
        f"Baseline nodes: {baseline.number_of_nodes()} | "
        f"Scenario nodes: {scenario.number_of_nodes()}"
    )

    st.metric(
        "Nodes outside largest surviving component",
        len(separated_nodes)
    )

    if len(scenario_components) > 1:
        st.warning(
            f"The network has fragmented into "
            f"{len(scenario_components)} connected components."
        )
    else:
        st.success(
            "The network remains in one connected component."
        )

    with st.expander("View component sizes"):
        st.write([len(c) for c in scenario_components])

    with st.expander("View separated node IDs"):
        st.write(sorted(separated_nodes))

    with st.expander("View all component node IDs"):
        for index, component in enumerate(
            scenario_components,
            start=1
        ):
            st.write(f"Component {index}: {len(component)} nodes")
            st.write(sorted(component))

    st.caption(
        "Model assumptions: each selected crossing removes its "
        "associated Road_ID edges. Crossing associations and "
        "physical closure conditions require field verification. "
        "This is a preliminary undirected topological simulation, "
        "not a validated flood-accessibility assessment."
    )
