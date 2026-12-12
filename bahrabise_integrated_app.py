
import os
import json
import sqlite3
import tempfile
from datetime import datetime, timezone

import streamlit as st
import pandas as pd
import requests
import networkx as nx
import plotly.graph_objects as go
from shapely import wkt

# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="Bahrabise Flood Resilience",
    page_icon="🌊",
    layout="wide"
)

TITLE = "Bahrabise Flood-Resilient Transport System"
DB_FILE = "bahrabise_records.sqlite3"

DEFAULT_LAT = 27.793
DEFAULT_LON = 85.895

st.title("🌊 " + TITLE)
st.caption("Integrated environmental data and transport decision-support platform")

st.info(
    "Forecasts and model outputs are estimates, not local sensor measurements. "
    "Routing and flood screening are provisional and require field verification."
)

# ============================================================
# DATABASE
# ============================================================

def connect_db():
    return sqlite3.connect(DB_FILE, check_same_thread=False)

def initialise_database():
    with connect_db() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS observations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            location TEXT,
            rainfall_mm REAL,
            river_discharge REAL,
            water_level_m REAL,
            source TEXT,
            notes TEXT
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS incidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            incident_type TEXT,
            location TEXT,
            crossing_id TEXT,
            road_condition TEXT,
            vehicle_status TEXT,
            notes TEXT
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS recovery (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            crossing_id TEXT,
            inspection_status TEXT,
            priority TEXT,
            findings TEXT,
            action TEXT
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS scenarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT,
            closed_crossings TEXT,
            components INTEGER,
            separated_nodes INTEGER,
            route_status TEXT
        )
        """)

def save_record(table, values):
    permitted = {
        "observations", "incidents", "recovery", "scenarios"
    }

    if table not in permitted:
        raise ValueError("Invalid database table")

    columns = ["timestamp"] + list(values.keys())
    data = [
        datetime.now(timezone.utc).isoformat()
    ] + list(values.values())

    sql = (
        f"INSERT INTO {table} "
        f"({','.join(columns)}) "
        f"VALUES ({','.join(['?'] * len(columns))})"
    )

    with connect_db() as conn:
        conn.execute(sql, data)

def get_records(table):
    permitted = {
        "observations", "incidents", "recovery", "scenarios"
    }

    if table not in permitted:
        raise ValueError("Invalid database table")

    with connect_db() as conn:
        return pd.read_sql_query(
            f"SELECT * FROM {table} ORDER BY id DESC",
            conn
        )

initialise_database()

# ============================================================
# OPEN-METEO WEATHER API
# ============================================================

@st.cache_data(ttl=1800)
def fetch_weather(latitude, longitude):

    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,precipitation,rain",
        "hourly": (
            "precipitation,rain,precipitation_probability,"
            "temperature_2m"
        ),
        "daily": (
            "precipitation_sum,"
            "precipitation_probability_max"
        ),
        "forecast_days": 7,
        "timezone": "Asia/Kathmandu"
    }

    response = requests.get(
        url,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    return response.json()

# ============================================================
# GLOFAS / COPERNICUS CDS
# ============================================================

def fetch_glofas(
    dataset,
    request_payload,
    output_file
):
    """
    Retrieves a GloFAS product using the official CDS API client.

    You must configure your EWDS/CDS account, API credentials,
    dataset name and exact request fields from the current
    GloFAS dataset download form.

    The downloaded GRIB file is modelled river-discharge data.
    It is not a local river-level sensor measurement.
    """

    import cdsapi

    client = cdsapi.Client()

    client.retrieve(
        dataset,
        request_payload,
        output_file
    )

    return output_file

def load_glofas_grib(filepath):

    import xarray as xr

    dataset = xr.open_dataset(
        filepath,
        engine="cfgrib"
    )

    return dataset

# ============================================================
# LOAD BAHRABISE DATA
# ============================================================

def load_csv(filename):

    if not os.path.exists(filename):
        return None

    return pd.read_csv(filename)

roads = load_csv("Bahrabise_Road_Network.csv")
crossings = load_csv("Bahrabise_Crossings.csv")
destinations = load_csv("Bahrabise_Destinations.csv")
nodes = load_csv("Bahrabise_Node_Elevations.csv")

data_ready = (
    roads is not None
    and crossings is not None
)

if not data_ready:
    st.error(
        "Required files missing. Place the road-network and "
        "crossing CSV files in the application folder."
    )
    st.stop()

# ============================================================
# BUILD ROAD NETWORK
# ============================================================

physical_roads = roads.drop_duplicates(
    subset=["Road_ID"]
).copy()

G = nx.Graph()

for _, row in physical_roads.iterrows():

    G.add_edge(
        str(row["u"]),
        str(row["v"]),
        road_id=str(row["Road_ID"]),
        length=float(row["length"])
    )

# ============================================================
# CROSSING ASSOCIATIONS
# ============================================================

crossing_roads = {}

for _, row in crossings.iterrows():

    crossing_roads[str(row["Crossing_ID"])] = [
        item.strip()
        for item in str(row["Road_ID"]).split(",")
        if item.strip()
        and item.strip().lower() != "nan"
    ]

# ============================================================
# SIDEBAR
# ============================================================

st.sidebar.title("Navigation")

latitude = st.sidebar.number_input(
    "Study latitude",
    value=DEFAULT_LAT,
    format="%.5f"
)

longitude = st.sidebar.number_input(
    "Study longitude",
    value=DEFAULT_LON,
    format="%.5f"
)

page = st.sidebar.radio(
    "Select module",
    [
        "Overview",
        "Live Weather",
        "GloFAS River Forecast",
        "GIS Map",
        "Flood Scenario Simulator",
        "Emergency Routing",
        "Environmental Observations",
        "Emergency Incidents",
        "Infrastructure Recovery",
        "Database Records"
    ]
)

# ============================================================
# 1. OVERVIEW
# ============================================================

if page == "Overview":

    st.header("1. Project Overview")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Network nodes",
        G.number_of_nodes()
    )

    col2.metric(
        "Physical road segments",
        len(physical_roads)
    )

    total_length = (
        physical_roads["length"].astype(float).sum()
        / 1000
    )

    col3.metric(
        "Network length",
        f"{total_length:.2f} km"
    )

    st.subheader("Integrated platform modules")

    st.markdown("""
    - Environmental weather forecasting
    - GloFAS river-discharge data retrieval
    - Geographic information system
    - Flood-related network closure simulation
    - Provisional emergency route calculation
    - Environmental observation registration
    - Emergency incident management
    - Infrastructure inspection and recovery
    - Persistent SQLite record storage
    """)

    st.subheader("Current application status")

    st.success("SQLite database initialised.")

    st.success("NetworkX road graph constructed.")

    st.success("Open-Meteo connection available on the Live Weather page.")

    st.info(
        "GloFAS retrieval requires the user's configured Copernicus "
        "account and a valid dataset-specific request."
    )

# ============================================================
# 2. LIVE WEATHER
# ============================================================

elif page == "Live Weather":

    st.header("2. Live Weather and Rainfall Forecast")

    if st.button("Refresh external weather forecast"):
        fetch_weather.clear()

    try:

        weather = fetch_weather(
            latitude,
            longitude
        )

        current = weather.get("current", {})

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Current temperature",
            str(current.get("temperature_2m", "N/A")) + " °C"
        )

        c2.metric(
            "Current precipitation",
            str(current.get("precipitation", "N/A")) + " mm"
        )

        c3.metric(
            "Current rain",
            str(current.get("rain", "N/A")) + " mm"
        )

        hourly = pd.DataFrame(
            weather["hourly"]
        )

        daily = pd.DataFrame(
            weather["daily"]
        )

        st.subheader("Seven-day forecast")

        st.dataframe(
            daily,
            use_container_width=True,
            hide_index=True
        )

        st.subheader("Hourly rainfall forecast")

        fig = go.Figure()

        fig.add_trace(
            go.Bar(
                x=hourly["time"],
                y=hourly["precipitation"],
                name="Precipitation"
            )
        )

        fig.update_layout(
            xaxis_title="Forecast time",
            yaxis_title="Precipitation (mm)",
            height=400
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        st.caption(
            "Source: Open-Meteo. These are forecast/model estimates, "
            "not observations from a local rain gauge."
        )

    except Exception as error:

        st.error(
            f"Weather API connection failed: {error}"
        )

# ============================================================
# 3. GLOFAS RIVER FORECAST
# ============================================================

elif page == "GloFAS River Forecast":

    st.header("3. GloFAS River Discharge Forecast")

    st.write(
        "Retrieve modelled river-discharge data from the "
        "Copernicus Global Flood Awareness System."
    )

    st.markdown(
        "[Open Copernicus EWDS API setup](https://ewds.climate.copernicus.eu/how-to-api)"
    )

    st.markdown(
        "[Open GloFAS forecast dataset](https://ewds.climate.copernicus.eu/datasets/cems-glofas-forecast)"
    )

    st.warning(
        "The current GloFAS catalogue requires a dataset-specific "
        "request. Select the dataset and use the exact API request "
        "shown in its download form."
    )

    dataset = st.text_input(
        "GloFAS dataset identifier",
        value="cems-glofas-forecast"
    )

    payload_text = st.text_area(
        "Dataset-specific request JSON",
        value="{}",
        height=180
    )

    st.caption(
        "Paste the request fields from the official GloFAS dataset "
        "download form. Do not use an arbitrary request."
    )

    if st.button("Retrieve GloFAS data"):

        try:

            payload = json.loads(payload_text)

            if not payload:
                st.error(
                    "Enter the valid dataset request before retrieving."
                )
            else:

                with tempfile.TemporaryDirectory() as folder:

                    output = os.path.join(
                        folder,
                        "glofas_download.grib"
                    )

                    fetch_glofas(
                        dataset,
                        payload,
                        output
                    )

                    st.success(
                        "GloFAS dataset retrieved successfully."
                    )

                    ds = load_glofas_grib(output)

                    st.write(ds)

                    st.info(
                        "The retrieved data is modelled discharge. "
                        "It is not directly equivalent to river water depth."
                    )

        except Exception as error:

            st.error(
                f"GloFAS retrieval failed: {error}"
            )

            st.write(
                "Check your CDS API credentials, dataset permissions, "
                "dataset identifier and request fields."
            )

# ============================================================
# 4. GIS MAP
# ============================================================

elif page == "GIS Map":

    st.header("4. Geographic Information System")

    show_roads = st.checkbox(
        "Show road network",
        True
    )

    show_crossings = st.checkbox(
        "Show crossing candidates",
        True
    )

    fig = go.Figure()

    if show_roads:

        for _, row in physical_roads.iterrows():

            try:

                geometry = wkt.loads(
                    str(row["geometry"])
                )

                coordinates = list(
                    geometry.coords
                )

                fig.add_trace(
                    go.Scattermap(
                        lon=[
                            point[0]
                            for point in coordinates
                        ],
                        lat=[
                            point[1]
                            for point in coordinates
                        ],
                        mode="lines",
                        showlegend=False,
                        line=dict(
                            width=2,
                            color="#2878B5"
                        ),
                        hovertext=str(row["Road_ID"])
                    )
                )

            except Exception:
                continue

    if show_crossings:

        mapped = crossings.dropna(
            subset=["Latitude", "Longitude"]
        )

        fig.add_trace(
            go.Scattermap(
                lon=mapped["Longitude"],
                lat=mapped["Latitude"],
                mode="markers",
                name="Crossing candidates",
                marker=dict(
                    size=12,
                    color="orange"
                ),
                text=mapped["Crossing_ID"]
            )
        )

    if destinations is not None:

        lat_col = (
            "lat" if "lat" in destinations.columns
            else "Latitude"
        )

        lon_col = (
            "lon" if "lon" in destinations.columns
            else "Longitude"
        )

        if (
            lat_col in destinations.columns
            and lon_col in destinations.columns
        ):

            dest = destinations.copy()

            dest[lat_col] = pd.to_numeric(
                dest[lat_col],
                errors="coerce"
            )

            dest[lon_col] = pd.to_numeric(
                dest[lon_col],
                errors="coerce"
            )

            dest = dest.dropna(
                subset=[lat_col, lon_col]
            )

            if not dest.empty:

                name_col = (
                    "name" if "name" in dest.columns
                    else dest.columns[0]
                )

                fig.add_trace(
                    go.Scattermap(
                        lon=dest[lon_col],
                        lat=dest[lat_col],
                        mode="markers",
                        name="Destinations",
                        marker=dict(
                            size=13,
                            color="green"
                        ),
                        text=dest[name_col]
                    )
                )

    fig.update_layout(
        map=dict(
            style="open-street-map",
            center=dict(
                lat=latitude,
                lon=longitude
            ),
            zoom=12
        ),
        height=650
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

# ============================================================
# 5. FLOOD SCENARIO SIMULATOR
# ============================================================

elif page == "Flood Scenario Simulator":

    st.header("5. Flood-Related Road Closure Simulator")

    selected = st.multiselect(
        "Select hypothetical closed crossings",
        list(crossing_roads.keys())
    )

    scenario = G.copy()

    removed_roads = set()

    for crossing_id in selected:

        removed_roads.update(
            crossing_roads[crossing_id]
        )

    for u, v, data in list(
        scenario.edges(data=True)
    ):

        if data["road_id"] in removed_roads:

            scenario.remove_edge(u, v)

    components = sorted(
        nx.connected_components(scenario),
        key=len,
        reverse=True
    )

    baseline_components = list(
        nx.connected_components(G)
    )

    largest = (
        components[0]
        if components
        else set()
    )

    separated = (
        set(G.nodes()) - largest
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Baseline components",
        len(baseline_components)
    )

    c2.metric(
        "Scenario components",
        len(components)
    )

    c3.metric(
        "Associated roads removed",
        len(removed_roads)
    )

    st.metric(
        "Nodes outside largest component",
        len(separated)
    )

    st.write(
        "Component sizes:",
        [len(component) for component in components]
    )

    if selected:

        st.warning(
            "Hypothetical closure scenario. These closures are "
            "assumptions, not automatically detected flood closures."
        )

    else:

        st.success(
            "Baseline road network displayed."
        )

    if st.button("Save scenario result"):

        save_record(
            "scenarios",
            {
                "closed_crossings": ",".join(selected),
                "components": len(components),
                "separated_nodes": len(separated),
                "route_status": "not_calculated"
            }
        )

        st.success("Scenario saved to SQLite.")

# ============================================================
# 6. EMERGENCY ROUTING
# ============================================================

elif page == "Emergency Routing":

    st.header("6. Provisional Emergency Vehicle Routing")

    if nodes is None:

        st.error(
            "Node coordinate data is required."
        )

    else:

        ndf = nodes.copy()

        ndf["Node_ID"] = ndf["Node_ID"].astype(str)

        for column in ["Latitude", "Longitude"]:

            ndf[column] = pd.to_numeric(
                ndf[column],
                errors="coerce"
            )

        valid_nodes = ndf.dropna(
            subset=["Latitude", "Longitude"]
        )

        node_ids = valid_nodes["Node_ID"].tolist()

        selected = st.multiselect(
            "Hypothetically unavailable crossings",
            list(crossing_roads.keys())
        )

        route_graph = G.copy()

        blocked = set()

        for crossing_id in selected:

            blocked.update(
                crossing_roads[crossing_id]
            )

        for u, v, data in list(
            route_graph.edges(data=True)
        ):

            if data["road_id"] in blocked:

                route_graph.remove_edge(u, v)

        if len(node_ids) >= 2:

            origin = st.selectbox(
                "Emergency vehicle starting node",
                node_ids,
                key="route_origin"
            )

            destination = st.selectbox(
                "Destination node",
                node_ids,
                index=1,
                key="route_destination"
            )

            if st.button("Calculate emergency route"):

                try:

                    route = nx.shortest_path(
                        route_graph,
                        origin,
                        destination,
                        weight="length"
                    )

                    distance = sum(
                        route_graph[u][v]["length"]
                        for u, v in zip(
                            route[:-1],
                            route[1:]
                        )
                    )

                    st.success(
                        f"Provisional route found: "
                        f"{distance / 1000:.2f} km"
                    )

                    st.write(
                        "Route node sequence:",
                        route
                    )

                    save_record(
                        "scenarios",
                        {
                            "closed_crossings": ",".join(selected),
                            "components": nx.number_connected_components(
                                route_graph
                            ),
                            "separated_nodes": 0,
                            "route_status": "route_found"
                        }
                    )

                except (
                    nx.NetworkXNoPath,
                    nx.NodeNotFound
                ):

                    st.error(
                        "No connected route is available under "
                        "the selected closure assumptions."
                    )

                    save_record(
                        "scenarios",
                        {
                            "closed_crossings": ",".join(selected),
                            "components": nx.number_connected_components(
                                route_graph
                            ),
                            "separated_nodes": 0,
                            "route_status": "no_route"
                        }
                    )

    st.caption(
        "Routes are based on mapped network length and assumed closures. "
        "No live vehicle tracking, road inspection or bridge load validation "
        "is performed."
    )

# ============================================================
# 7. ENVIRONMENTAL OBSERVATIONS
# ============================================================

elif page == "Environmental Observations":

    st.header("7. Environmental Observation Records")

    with st.form("observation_form"):

        location = st.text_input(
            "Observation location"
        )

        rainfall = st.number_input(
            "Measured rainfall (mm)",
            min_value=0.0
        )

        discharge = st.number_input(
            "Measured river discharge (m³/s)",
            min_value=0.0
        )

        water_level = st.number_input(
            "Measured water level (m)",
            min_value=0.0
        )

        source = st.selectbox(
            "Data source",
            [
                "Manual field observation",
                "Installed sensor",
                "Official agency report"
            ]
        )

        notes = st.text_area(
            "Additional details"
        )

        submitted = st.form_submit_button(
            "Save observation"
        )

        if submitted:

            save_record(
                "observations",
                {
                    "location": location,
                    "rainfall_mm": rainfall,
                    "river_discharge": discharge,
                    "water_level_m": water_level,
                    "source": source,
                    "notes": notes
                }
            )

            st.success(
                "Observation stored successfully."
            )

    st.dataframe(
        get_records("observations"),
        use_container_width=True
    )

# ============================================================
# 8. EMERGENCY INCIDENTS
# ============================================================

elif page == "Emergency Incidents":

    st.header("8. Emergency Transportation Response")

    with st.form("incident_form"):

        incident_type = st.selectbox(
            "Incident type",
            [
                "Flooding",
                "Road blockage",
                "Bridge damage",
                "Medical emergency",
                "Evacuation",
                "Other"
            ]
        )

        location = st.text_input(
            "Incident location"
        )

        crossing_id = st.selectbox(
            "Crossing reference",
            ["Not specified"] + list(crossing_roads)
        )

        condition = st.selectbox(
            "Reported road condition",
            [
                "Unknown",
                "Passable",
                "Restricted",
                "Closed",
                "Damaged"
            ]
        )

        vehicle = st.selectbox(
            "Emergency vehicle status",
            [
                "Unknown",
                "Ready",
                "Not ready",
                "En route"
            ]
        )

        notes = st.text_area(
            "Incident details"
        )

        submitted = st.form_submit_button(
            "Register incident"
        )

        if submitted:

            save_record(
                "incidents",
                {
                    "incident_type": incident_type,
                    "location": location,
                    "crossing_id": crossing_id,
                    "road_condition": condition,
                    "vehicle_status": vehicle,
                    "notes": notes
                }
            )

            st.success(
                "Incident registered."
            )

# ============================================================
# 9. INFRASTRUCTURE RECOVERY
# ============================================================

elif page == "Infrastructure Recovery":

    st.header("9. Infrastructure Recovery and Restoration")

    with st.form("recovery_form"):

        crossing_id = st.selectbox(
            "Crossing",
            ["Not specified"] + list(crossing_roads)
        )

        status = st.selectbox(
            "Inspection status",
            [
                "Not inspected",
                "Inspection pending",
                "Inspected",
                "Repair in progress",
                "Restored"
            ]
        )

        priority = st.selectbox(
            "Restoration priority",
            [
                "Unassessed",
                "High",
                "Medium",
                "Low"
            ]
        )

        findings = st.text_area(
            "Inspection findings"
        )

        action = st.text_area(
            "Recommended restoration action"
        )

        submitted = st.form_submit_button(
            "Save recovery record"
        )

        if submitted:

            save_record(
                "recovery",
                {
                    "crossing_id": crossing_id,
                    "inspection_status": status,
                    "priority": priority,
                    "findings": findings,
                    "action": action
                }
            )

            st.success(
                "Recovery record saved."
            )

# ============================================================
# 10. DATABASE RECORDS
# ============================================================

elif page == "Database Records":

    st.header("10. Persistent Database Records")

    for table in [
        "observations",
        "incidents",
        "recovery",
        "scenarios"
    ]:

        st.subheader(
            table.replace("_", " ").title()
        )

        records = get_records(table)

        st.dataframe(
            records,
            use_container_width=True,
            hide_index=True
        )

    st.caption(
        "Records are stored in the local SQLite database file: "
        + os.path.abspath(DB_FILE)
    )

# ============================================================
# FOOTER
# ============================================================

st.divider()

st.caption(
    "Bahrabise research prototype. Forecasts are model outputs; "
    "field observations are separately recorded. Network connectivity "
    "and route calculations are preliminary and must not be treated "
    "as certified emergency routing."
)