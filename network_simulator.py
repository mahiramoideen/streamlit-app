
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

    # Load project datasets.
    try:
        roads = pd.read_csv(roads_file)
        crossings = pd.read_csv(crossings_file)

    except FileNotFoundError as error:
        st.error(f"Required dataset not found: {error}")
        return

    # Keep one record per physical road segment.
    physical_roads = roads.drop_duplicates(
        subset=["Road_ID"],
        keep="first"
    ).copy()

    # Build the baseline undirected road network.
    baseline = nx.Graph()

    for _, road in physical_roads.iterrows():

        baseline.add_edge(
            str(road["u"]),
            str(road["v"]),
            road_id=str(road["Road_ID"]),
            length=float(road["length"])
        )

    # Create crossing-to-road associations.
    crossing_roads = {}

    for _, crossing in crossings.iterrows():

        road_ids = [
            item.strip()
            for item in str(crossing["Road_ID"]).split(",")
            if item.strip()
        ]

        crossing_roads[str(crossing["Crossing_ID"])] = road_ids

    # Reset callback.
    def reset_scenario():
        st.session_state["selected_crossings"] = []

    st.markdown("#### Hypothetical closure scenario")

    st.button(
        "Reset to baseline network",
        on_click=reset_scenario,
        key="reset_scenario_button"
    )

    # Select hypothetical crossing closures.
    selected = st.multiselect(
        "Select unavailable crossing candidates",
        options=list(crossing_roads.keys()),
        key="selected_crossings",
        help="Select one or more hypothetical crossing closures."
    )

    # Calculate baseline connectivity.
    baseline_components = list(
        nx.connected_components(baseline)
    )

    # Copy the baseline network.
    scenario = baseline.copy()

    # Identify road segments associated with selected crossings.
    removed_road_ids = set()

    for crossing_id in selected:

        removed_road_ids.update(
            crossing_roads[crossing_id]
        )

    # Remove associated road edges from the scenario.
    for u, v, data in list(scenario.edges(data=True)):

        if data["road_id"] in removed_road_ids:
            scenario.remove_edge(u, v)

    # Calculate scenario connectivity.
    scenario_components = sorted(
        nx.connected_components(scenario),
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

    # Publish scenario information for the GIS map.
    st.session_state["scenario_selected_crossings"] = selected

    st.session_state["scenario_components"] = [
        sorted(component)
        for component in scenario_components
    ]

    st.session_state["scenario_separated_nodes"] = sorted(
        separated_nodes
    )

    # Display connectivity results.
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
        "Associated road segments",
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

    # Automatically interpret the scenario.
    if not selected:

        st.success(
            "Baseline condition: no crossing closures selected. "
            "The mapped network is displayed without hypothetical "
            "crossing-related removals."
        )

    elif len(scenario_components) > 1:

        st.warning(
            f"Potential network fragmentation detected: "
            f"the selected scenario produces "
            f"{len(scenario_components)} connected components. "
            f"{len(separated_nodes)} nodes lie outside the "
            f"largest surviving component."
        )

    else:

        st.success(
            "The network remains in one connected component "
            "under the selected closure assumptions."
        )

    # Show component sizes.
    with st.expander("View component sizes"):

        component_sizes = [
            len(component)
            for component in scenario_components
        ]

        st.write(component_sizes)

    # Show separated nodes.
    with st.expander("View separated node IDs"):

        st.write(sorted(separated_nodes))

    # Show all component node IDs.
    with st.expander("View all component node IDs"):

        for index, component in enumerate(
            scenario_components,
            start=1
        ):

            st.write(
                f"Component {index}: {len(component)} nodes"
            )

            st.write(sorted(component))

    # Model limitations.
    st.caption(
        "Model assumptions: each selected crossing removes its "
        "associated Road_ID edges. Crossing associations and "
        "physical closure conditions require field verification. "
        "This is a preliminary undirected topological simulation, "
        "not a validated flood-accessibility assessment."
    )