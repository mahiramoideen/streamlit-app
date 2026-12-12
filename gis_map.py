
import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from shapely import wkt


def render_gis_map():

    st.header("2. Geographic Information System")

    st.write(
        "Geographic view of the mapped Bahrabise road network, "
        "crossing candidates and listed emergency destinations."
    )

    # --------------------------------------------------
    # REQUIRED DATA FILES
    # --------------------------------------------------

    required_files = [
        "Bahrabise_Road_Network.csv",
        "Bahrabise_Crossings.csv",
        "Bahrabise_Destinations.csv",
        "Bahrabise_Node_Elevations.csv",
    ]

    missing = [
        file for file in required_files
        if not os.path.exists(file)
    ]

    if missing:
        st.error("Missing GIS files: " + ", ".join(missing))
        return

    # --------------------------------------------------
    # LOAD DATA
    # --------------------------------------------------

    try:
        roads = pd.read_csv("Bahrabise_Road_Network.csv")
        crossings = pd.read_csv("Bahrabise_Crossings.csv")
        destinations = pd.read_csv("Bahrabise_Destinations.csv")
        nodes = pd.read_csv("Bahrabise_Node_Elevations.csv")

    except Exception as error:
        st.error(f"Unable to load GIS datasets: {error}")
        return

    # Prepare node data.
    nodes["Node_ID"] = nodes["Node_ID"].astype(str)

    for column in ["Latitude", "Longitude", "Elevation_m"]:
        nodes[column] = pd.to_numeric(
            nodes[column], errors="coerce"
        )

    # Prepare crossing coordinates.
    for column in ["Latitude", "Longitude"]:
        crossings[column] = pd.to_numeric(
            crossings[column], errors="coerce"
        )

    # --------------------------------------------------
    # MAP LAYER CONTROLS
    # --------------------------------------------------

    st.markdown("#### Map layers")

    show_roads = st.checkbox(
        "Show road network", value=True
    )

    show_crossings = st.checkbox(
        "Show crossing candidates", value=True
    )

    show_destinations = st.checkbox(
        "Show listed destinations", value=True
    )

    show_components = st.checkbox(
        "Show scenario connectivity components",
        value=True
    )

    fig = go.Figure()

    # --------------------------------------------------
    # ROAD NETWORK
    # --------------------------------------------------

    physical_roads = roads.drop_duplicates(
        subset=["Road_ID"], keep="first"
    ).copy()

    if show_roads:

        road_count = 0

        for _, road in physical_roads.iterrows():

            try:
                geom = wkt.loads(str(road["geometry"]))

                if geom.geom_type != "LineString":
                    continue

                coordinates = list(geom.coords)

                if len(coordinates) < 2:
                    continue

                fig.add_trace(
                    go.Scattermap(
                        lon=[point[0] for point in coordinates],
                        lat=[point[1] for point in coordinates],
                        mode="lines",
                        name="Road network",
                        legendgroup="roads",
                        showlegend=(road_count == 0),
                        line=dict(
                            width=2,
                            color="#2878B5"
                        ),
                        customdata=[
                            [
                                road["Road_ID"],
                                road["highway"],
                                road["length"],
                                road["bridge"]
                            ]
                        ] * len(coordinates),
                        hovertemplate=(
                            "<b>Road:</b> %{customdata[0]}<br>"
                            "<b>Type:</b> %{customdata[1]}<br>"
                            "<b>Length:</b> %{customdata[2]:.1f} m<br>"
                            "<b>Bridge tag:</b> %{customdata[3]}"
                            "<extra></extra>"
                        ),
                    )
                )

                road_count += 1

            except Exception:
                continue

        st.caption(
            f"Physical road segments: "
            f"{roads['Road_ID'].nunique()} | "
            f"Directed road geometry records: {len(roads)}."
        )

    # --------------------------------------------------
    # CROSSING CANDIDATES
    # --------------------------------------------------

    if show_crossings:

        mapped_crossings = crossings.dropna(
            subset=["Latitude", "Longitude"]
        )

        if not mapped_crossings.empty:

            fig.add_trace(
                go.Scattermap(
                    lon=mapped_crossings["Longitude"],
                    lat=mapped_crossings["Latitude"],
                    mode="markers",
                    name="Crossing candidates",
                    marker=dict(
                        size=12,
                        color="#E69F00"
                    ),
                    text=mapped_crossings["Crossing_ID"],
                    customdata=mapped_crossings[
                        [
                            "Nearest_Waterway",
                            "Road_ID",
                            "Structure_Status"
                        ]
                    ],
                    hovertemplate=(
                        "<b>%{text}</b><br>"
                        "Waterway: %{customdata[0]}<br>"
                        "Associated road: %{customdata[1]}<br>"
                        "Status: %{customdata[2]}"
                        "<extra></extra>"
                    ),
                )
            )

    # --------------------------------------------------
    # SCENARIO CONNECTIVITY COMPONENTS
    # --------------------------------------------------

    if show_components:

        components = st.session_state.get(
            "scenario_components", []
        )

        selected_crossings = st.session_state.get(
            "scenario_selected_crossings", []
        )

        if components:

            component_lookup = {}

            for index, component in enumerate(
                components, start=1
            ):

                for node_id in component:
                    component_lookup[str(node_id)] = index

            nodes["Component"] = nodes["Node_ID"].map(
                component_lookup
            )

            mapped_nodes = nodes.dropna(
                subset=[
                    "Component",
                    "Latitude",
                    "Longitude"
                ]
            ).copy()

            st.markdown("#### Component map validation")

            for component_number in sorted(
                mapped_nodes["Component"].unique()
            ):

                subset = mapped_nodes[
                    mapped_nodes["Component"] == component_number
                ]

                st.write(
                    f"Component {int(component_number)}: "
                    f"{len(subset)} mapped nodes"
                )

            st.write(
                "Total mapped component nodes:",
                len(mapped_nodes)
            )

            st.write(
                "Nodes without mapped coordinates:",
                len(nodes) - len(mapped_nodes)
            )

            colors = {
                1: "#00A6D6",
                2: "#8E44AD",
                3: "#E69F00",
                4: "#159D72",
                5: "#F39C12",
            }

            for component_number in sorted(
                mapped_nodes["Component"].unique()
            ):

                subset = mapped_nodes[
                    mapped_nodes["Component"] == component_number
                ]

                color = colors.get(
                    int(component_number), "#777777"
                )

                fig.add_trace(
                    go.Scattermap(
                        lon=subset["Longitude"],
                        lat=subset["Latitude"],
                        mode="markers",
                        name=f"Component {int(component_number)}",
                        marker=dict(
                            size=11,
                            color=color
                        ),
                        text=subset["Node_ID"],
                        customdata=subset[
                            ["Elevation_m"]
                        ],
                        hovertemplate=(
                            "<b>Node:</b> %{text}<br>"
                            "<b>Component:</b> "
                            f"{int(component_number)}<br>"
                            "<b>Elevation:</b> "
                            "%{customdata[0]:.1f} m"
                            "<extra></extra>"
                        ),
                    )
                )

            if selected_crossings:

                st.caption(
                    "Active hypothetical closure scenario: "
                    + ", ".join(selected_crossings)
                )

            st.caption(
                "Component colours represent modelled network "
                "connectivity, not measured flood exposure."
            )

        else:

            st.info(
                "Select a hypothetical crossing closure in the "
                "Road-Network Resilience Simulator to display "
                "the resulting connectivity components."
            )

    # --------------------------------------------------
    # EMERGENCY DESTINATIONS
    # --------------------------------------------------

    if show_destinations:

        destinations["lat"] = pd.to_numeric(
            destinations["lat"], errors="coerce"
        )

        destinations["lon"] = pd.to_numeric(
            destinations["lon"], errors="coerce"
        )

        mapped = destinations.dropna(
            subset=["lat", "lon"]
        ).copy()

        mapped["verified"] = (
            mapped["verified"].astype(str)
        )

        for status, color in [
            ("Yes", "#159D72"),
            ("No", "#C65D45"),
        ]:

            subset = mapped[
                mapped["verified"].str.lower()
                == status.lower()
            ]

            if subset.empty:
                continue

            fig.add_trace(
                go.Scattermap(
                    lon=subset["lon"],
                    lat=subset["lat"],
                    mode="markers",
                    name=f"Destinations — verified: {status}",
                    marker=dict(
                        size=13,
                        color=color
                    ),
                    text=subset["name"],
                    customdata=subset[
                        [
                            "dest_id",
                            "category",
                            "coordinate_status"
                        ]
                    ],
                    hovertemplate=(
                        "<b>%{text}</b><br>"
                        "ID: %{customdata[0]}<br>"
                        "Category: %{customdata[1]}<br>"
                        "Coordinates: %{customdata[2]}"
                        "<extra></extra>"
                    ),
                )
            )

        st.caption(
            f"Mapped destination records: {len(mapped)} of "
            f"{len(destinations)}. Coordinates and facility "
            "operation require verification."
        )

    # --------------------------------------------------
    # MAP LAYOUT
    # --------------------------------------------------

    fig.update_layout(
        map=dict(
            style="open-street-map",
            center=dict(
                lat=27.793,
                lon=85.895
            ),
            zoom=13,
        ),
        height=680,
        margin=dict(
            l=0,
            r=0,
            t=20,
            b=0
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
        ),
    )

    st.plotly_chart(
        fig,
        width="stretch",
        config={"scrollZoom": True},
    )

    # --------------------------------------------------
    # DATA LIMITATIONS
    # --------------------------------------------------

    st.info(
        "Data limitation: mapped roads and locations are based on "
        "project GIS datasets. Crossing and facility verification "
        "is pending. The map does not show live flood extent, "
        "water depth or confirmed road accessibility."
    )
