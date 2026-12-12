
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

    required_files = [
        "Bahrabise_Road_Network.csv",
        "Bahrabise_Crossings.csv",
        "Bahrabise_Destinations.csv",
    ]

    missing = [f for f in required_files if not __import__("os").path.exists(f)]

    if missing:
        st.error("Missing GIS files: " + ", ".join(missing))
        return

    roads = pd.read_csv("Bahrabise_Road_Network.csv")
    crossings = pd.read_csv("Bahrabise_Crossings.csv")
    destinations = pd.read_csv("Bahrabise_Destinations.csv")

    st.markdown("#### Map layers")

    show_roads = st.checkbox("Show road network", True)
    show_crossings = st.checkbox("Show crossing candidates", True)
    show_destinations = st.checkbox("Show listed destinations", True)

    fig = go.Figure()

    # --------------------------------------------------
    # ROAD NETWORK
    # --------------------------------------------------

    if show_roads:

        # One geometry per physical Road_ID.
        # The workbook contains directed/reverse records.
        physical_roads = roads.drop_duplicates(
            subset=["Road_ID"], keep="first"
        )

        road_count = 0

        for _, road in physical_roads.iterrows():

            try:
                geom = wkt.loads(str(road["geometry"]))

                if geom.geom_type != "LineString":
                    continue

                coordinates = list(geom.coords)

                fig.add_trace(
                    go.Scattermap(
                        lon=[p[0] for p in coordinates],
                        lat=[p[1] for p in coordinates],
                        mode="lines",
                        name="Road network",
                        legendgroup="roads",
                        showlegend=(road_count == 0),
                        line=dict(width=2, color="#2878B5"),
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
                physical_roads = roads["Road_ID"].nunique()
                st.caption(
            f"Physical road segments displayed: {physical_roads} "
            f"({len(roads)} directed geometry records in the source dataset)."
        )




    # --------------------------------------------------
    # CROSSING CANDIDATES
    # --------------------------------------------------

    if show_crossings:

        fig.add_trace(
            go.Scattermap(
                lon=crossings["Longitude"],
                lat=crossings["Latitude"],
                mode="markers",
                name="Crossing candidates",
                marker=dict(size=12, color="#E69F00"),
                text=crossings["Crossing_ID"],
                customdata=crossings[
                    ["Nearest_Waterway", "Road_ID", "Structure_Status"]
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
    # DESTINATIONS
    # --------------------------------------------------

    if show_destinations:

        destinations["lat"] = pd.to_numeric(
            destinations["lat"], errors="coerce"
        )

        destinations["lon"] = pd.to_numeric(
            destinations["lon"], errors="coerce"
        )

        mapped = destinations.dropna(subset=["lat", "lon"]).copy()

        mapped["verified"] = mapped["verified"].astype(str)

        for status, color in [
            ("Yes", "#159D72"),
            ("No", "#C65D45"),
        ]:

            subset = mapped[
                mapped["verified"].str.lower() == status.lower()
            ]

            if subset.empty:
                continue

            fig.add_trace(
                go.Scattermap(
                    lon=subset["lon"],
                    lat=subset["lat"],
                    mode="markers",
                    name=f"Destinations — verified: {status}",
                    marker=dict(size=13, color=color),
                    text=subset["name"],
                    customdata=subset[
                        ["dest_id", "category", "coordinate_status"]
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
            f"{len(destinations)}. Coordinates and facility operation "
            "require verification."
        )

    # --------------------------------------------------
    # MAP LAYOUT
    # --------------------------------------------------

    center_lat = 27.793
    center_lon = 85.895

    fig.update_layout(
        map=dict(
            style="open-street-map",
            center=dict(
                lat=center_lat,
                lon=center_lon
            ),
            zoom=13,
        ),
        height=680,
        margin=dict(l=0, r=0, t=20, b=0),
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
        use_container_width=True,
        config={"scrollZoom": True},
    )

    st.info(
        "Data limitation: mapped roads and locations are based on "
        "project GIS datasets. Crossing and facility verification is "
        "pending. The map does not show live flood extent, water depth "
        "or confirmed road accessibility."
    )
