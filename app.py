import os
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import requests
import networkx as nx
import streamlit as st
from shapely import wkt

# ============================================================
# BAHRABISE FLOOD-RESILIENT TRANSPORT SYSTEM
# Save this file as app.py and run: streamlit run app.py
# ============================================================

st.set_page_config(
    page_title="Bahrabise Flood-Resilient Transport System",
    page_icon="🌊",
    layout="wide",
)

BASE_DIR = Path(__file__).resolve().parent
DB_FILE = BASE_DIR / "bahrabise_records.sqlite3"
DEFAULT_LAT = 27.793
DEFAULT_LON = 85.895
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

st.title("🌊 Bahrabise Flood-Resilient Transport System")
st.caption("Integrated environmental data, GIS and transport decision-support prototype")
st.info(
    "Open-Meteo provides forecast estimates; GloFAS provides modelled river discharge. "
    "Neither is a local sensor. Network closures and routes are model-based assessments "
    "and must be field-verified before operational use."
)

# ---------------------------- DATABASE ----------------------------

def db_connect():
    return sqlite3.connect(str(DB_FILE), timeout=30)


def init_db():
    with db_connect() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("""CREATE TABLE IF NOT EXISTS observations (
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL,
            location TEXT, rainfall_mm REAL, river_discharge REAL,
            water_level_m REAL, source TEXT, notes TEXT)""")
        con.execute("""CREATE TABLE IF NOT EXISTS incidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL,
            incident_type TEXT, location TEXT, crossing_id TEXT,
            road_condition TEXT, vehicle_status TEXT, notes TEXT)""")
        con.execute("""CREATE TABLE IF NOT EXISTS recovery (
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL,
            crossing_id TEXT, inspection_status TEXT, priority TEXT,
            findings TEXT, action TEXT)""")
        con.execute("""CREATE TABLE IF NOT EXISTS scenarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL,
            closed_crossings TEXT, components INTEGER,
            separated_nodes INTEGER, route_status TEXT, details TEXT)""")


def save_record(table, values):
    allowed = {"observations", "incidents", "recovery", "scenarios"}
    if table not in allowed:
        raise ValueError("Unsupported database table")
    row = {"timestamp": datetime.now(timezone.utc).isoformat(), **values}
    cols = list(row.keys())
    sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join(['?'] * len(cols))})"
    with db_connect() as con:
        con.execute(sql, list(row.values()))


def read_records(table):
    if table not in {"observations", "incidents", "recovery", "scenarios"}:
        raise ValueError("Unsupported database table")
    with db_connect() as con:
        return pd.read_sql_query(f"SELECT * FROM {table} ORDER BY id DESC", con)


init_db()

# ---------------------------- DATA LOADING ----------------------------

def read_csv_optional(filename):
    path = BASE_DIR / filename
    if not path.exists():
        return None
    try:
        return pd.read_csv(path)
    except Exception as exc:
        st.error(f"Could not read {filename}: {exc}")
        return None


roads = read_csv_optional("Bahrabise_Road_Network.csv")
crossings = read_csv_optional("Bahrabise_Crossings.csv")
destinations = read_csv_optional("Bahrabise_Destinations.csv")
nodes = read_csv_optional("Bahrabise_Node_Elevations.csv")

# Validate minimum road schema before building the graph.
required_road_cols = {"Road_ID", "u", "v", "length"}
if roads is None or not required_road_cols.issubset(roads.columns):
    st.error(
        "Bahrabise_Road_Network.csv is missing or does not contain: "
        + ", ".join(sorted(required_road_cols))
    )
    st.stop()
if crossings is None:
    st.error("Bahrabise_Crossings.csv is required for crossing-based scenarios.")
    st.stop()

physical_roads = roads.drop_duplicates(subset=["Road_ID"], keep="first").copy()
physical_roads["length"] = pd.to_numeric(physical_roads["length"], errors="coerce")
physical_roads = physical_roads.dropna(subset=["u", "v", "length"])

G = nx.Graph()
for _, r in physical_roads.iterrows():
    G.add_edge(str(r["u"]), str(r["v"]), road_id=str(r["Road_ID"]), length=float(r["length"]))

crossing_roads = {}
if "Crossing_ID" in crossings.columns and "Road_ID" in crossings.columns:
    for _, r in crossings.iterrows():
        raw = str(r["Road_ID"])
        crossing_roads[str(r["Crossing_ID"])] = [
            x.strip() for x in raw.split(",") if x.strip() and x.strip().lower() != "nan"
        ]

# ---------------------------- EXTERNAL WEATHER ----------------------------

@st.cache_data(ttl=1800, show_spinner=False)
def get_weather(lat, lon):
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,precipitation,rain,wind_speed_10m",
        "hourly": "precipitation,rain,precipitation_probability",
        "daily": "precipitation_sum,precipitation_probability_max",
        "forecast_days": 7,
        "timezone": "Asia/Kathmandu",
    }
    response = requests.get(WEATHER_URL, params=params, timeout=30)
    response.raise_for_status()
    return response.json()

# ---------------------------- NETWORK HELPERS ----------------------------

def graph_after_closures(closed_crossings):
    graph = G.copy()
    blocked_roads = set()
    for crossing_id in closed_crossings:
        blocked_roads.update(crossing_roads.get(str(crossing_id), []))
    for u, v, data in list(graph.edges(data=True)):
        if str(data.get("road_id")) in blocked_roads:
            graph.remove_edge(u, v)
    return graph, blocked_roads


def node_coordinate_table():
    if nodes is None or not {"Node_ID", "Latitude", "Longitude"}.issubset(nodes.columns):
        return pd.DataFrame(columns=["Node_ID", "Latitude", "Longitude"])
    df = nodes.copy()
    df["Node_ID"] = df["Node_ID"].astype(str)
    for c in ["Latitude", "Longitude"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df.dropna(subset=["Latitude", "Longitude"]).drop_duplicates("Node_ID")

# ---------------------------- SIDEBAR ----------------------------
st.sidebar.title("Navigation")
latitude = st.sidebar.number_input("Study latitude", value=DEFAULT_LAT, format="%.5f")
longitude = st.sidebar.number_input("Study longitude", value=DEFAULT_LON, format="%.5f")
page = st.sidebar.radio(
    "Select module",
    ["Overview", "Live Weather", "GloFAS River Forecast", "GIS Map",
     "Flood Scenario Simulator", "Emergency Routing", "Environmental Observations",
     "Emergency Incidents", "Infrastructure Recovery", "Database Records"],
)

# ---------------------------- OVERVIEW ----------------------------
if page == "Overview":
    st.header("Project Overview")
    c1, c2, c3 = st.columns(3)
    c1.metric("Network nodes", f"{G.number_of_nodes():,}")
    c2.metric("Physical road segments", f"{len(physical_roads):,}")
    c3.metric("Network length", f"{physical_roads['length'].sum()/1000:.2f} km")
    st.subheader("Integrated modules")
    st.markdown(
        "- Open-Meteo rainfall and weather forecast\n"
        "- Copernicus GloFAS modelled river-discharge data\n"
        "- Geographic road, crossing and destination layers\n"
        "- Hypothetical closure and network-connectivity simulation\n"
        "- Provisional shortest-path emergency route calculation\n"
        "- SQLite persistence for observations, incidents, scenarios and recovery records"
    )
    st.subheader("Data availability")
    st.write(f"Road network: {'Loaded' if roads is not None else 'Missing'}")
    st.write(f"Crossings: {'Loaded' if crossings is not None else 'Missing'}")
    st.write(f"Destinations: {'Loaded' if destinations is not None else 'Not supplied'}")
    st.write(f"Node coordinates: {'Loaded' if nodes is not None else 'Not supplied'}")
    st.write(f"Database: `{DB_FILE}`")

# ---------------------------- LIVE WEATHER ----------------------------
elif page == "Live Weather":
    st.header("Live Weather and Rainfall Forecast")
    if st.button("Refresh weather data"):
        get_weather.clear()
    try:
        with st.spinner("Contacting Open-Meteo…"):
            wx = get_weather(latitude, longitude)
        cur = wx.get("current", {})
        a, b, c, d = st.columns(4)
        a.metric("Temperature", f"{cur.get('temperature_2m', 'N/A')} °C")
        b.metric("Precipitation", f"{cur.get('precipitation', 'N/A')} mm")
        c.metric("Rain", f"{cur.get('rain', 'N/A')} mm")
        d.metric("Wind speed", f"{cur.get('wind_speed_10m', 'N/A')} km/h")
        daily = pd.DataFrame(wx.get("daily", {}))
        hourly = pd.DataFrame(wx.get("hourly", {}))
        st.subheader("Seven-day forecast")
        st.dataframe(daily, use_container_width=True, hide_index=True)
        if not hourly.empty and "precipitation" in hourly:
            st.subheader("Hourly precipitation forecast")
            chart = go.Figure(go.Bar(x=hourly["time"], y=hourly["precipitation"], name="Precipitation"))
            chart.update_layout(height=400, xaxis_title="Forecast time", yaxis_title="Precipitation (mm)")
            st.plotly_chart(chart, use_container_width=True)
        st.caption("Source: Open-Meteo forecast API. Forecast estimates are not local rain-gauge readings.")
    except Exception as exc:
        st.error(f"Weather service request failed: {exc}")

# ---------------------------- GLOFAS ----------------------------
elif page == "GloFAS River Forecast":
    st.header("Copernicus GloFAS River-Discharge Forecast")
    st.markdown("[GloFAS forecast dataset](https://ewds.climate.copernicus.eu/datasets/cems-glofas-forecast) · [EWDS API setup](https://ewds.climate.copernicus.eu/how-to-api)")
    st.write("Use the GloFAS GRIB file already downloaded, or retrieve a new request through your configured EWDS account.")
    st.subheader("Load an existing GloFAS file")
    uploaded = st.file_uploader("Upload downloaded GloFAS GRIB/GRIB2 file", type=["grib", "grb", "grib2"])
    local_path = st.text_input("Or enter the local GRIB file path", value="glofas_download.grib")
    grib_path = None
    if uploaded is not None:
        target = BASE_DIR / uploaded.name
        target.write_bytes(uploaded.getbuffer())
        grib_path = target
        st.success(f"Uploaded file saved as {target.name}")
    elif local_path.strip():
        candidate = Path(local_path.strip())
        if not candidate.is_absolute():
            candidate = BASE_DIR / candidate
        if candidate.exists():
            grib_path = candidate
    if grib_path:
        st.success(f"GloFAS file found: {grib_path.name} ({grib_path.stat().st_size/1024/1024:.2f} MB)")
        if st.button("Read GloFAS forecast file"):
            try:
                import xarray as xr
                ds = xr.open_dataset(str(grib_path), engine="cfgrib", backend_kwargs={"indexpath": ""})
                st.write("Dataset metadata")
                st.write(ds)
                st.caption("GloFAS discharge is a modelled river-flow variable (typically m³/s), not river stage or local sensor data.")
                numeric_vars = [v for v in ds.data_vars if getattr(ds[v].dtype, "kind", "") in "iuf"]
                if numeric_vars:
                    var = st.selectbox("Variable to inspect", numeric_vars)
                    arr = ds[var].to_dataframe(name="value").reset_index()
                    st.dataframe(arr.head(500), use_container_width=True)
                    time_cols = [c for c in arr.columns if "time" in c.lower() or "step" in c.lower() or "valid" in c.lower()]
                    if time_cols:
                        st.line_chart(arr.set_index(time_cols[0])["value"])
                ds.close()
            except ImportError:
                st.error("Install GRIB readers in your active .venv: pip install xarray cfgrib eccodes")
            except Exception as exc:
                st.error(f"Could not decode this GRIB file: {exc}. Check that cfgrib/eccodes are installed and the file is a valid GloFAS GRIB product.")
    else:
        st.warning("No GloFAS GRIB file found. Copy your successfully downloaded file into the same folder as app.py, or upload it above.")
    st.divider()
    st.subheader("Optional: retrieve a new GloFAS file")
    st.caption("The request must match the current EWDS dataset form and terms of use. Keep the selection small to avoid request-size limits.")
    dataset_name = st.text_input("Dataset identifier", value="cems-glofas-forecast")
    request_json = st.text_area("Exact request JSON from the EWDS 'Show API request code' form", value="", height=180)
    output_name = st.text_input("Output filename", value="glofas_new_download.grib")
    if st.button("Submit GloFAS retrieval"):
        try:
            import cdsapi
            payload = json.loads(request_json)
            if not payload:
                st.error("Paste the exact non-empty request dictionary first.")
            else:
                output = BASE_DIR / Path(output_name).name
                with st.spinner("Submitting request to Copernicus EWDS…"):
                    cdsapi.Client().retrieve(dataset_name, payload, str(output))
                st.success(f"Download completed: {output.name}")
        except ImportError:
            st.error("Install the CDS API client in this environment: pip install 'cdsapi>=0.7.7'")
        except Exception as exc:
            st.error(f"GloFAS retrieval failed: {exc}")

# ---------------------------- GIS MAP ----------------------------
elif page == "GIS Map":
    st.header("Geographic Information System")
    show_roads = st.checkbox("Show road network", True)
    show_crossings = st.checkbox("Show crossing candidates", True)
    show_destinations = st.checkbox("Show listed destinations", True)
    fig = go.Figure()
    if show_roads and "geometry" in physical_roads.columns:
        legend_added = False
        for _, r in physical_roads.iterrows():
            try:
                geom = wkt.loads(str(r["geometry"]))
                geoms = list(geom.geoms) if geom.geom_type == "MultiLineString" else [geom]
                for line in geoms:
                    coords = list(line.coords)
                    if len(coords) >= 2:
                        fig.add_trace(go.Scattermap(
                            lon=[p[0] for p in coords], lat=[p[1] for p in coords], mode="lines",
                            name="Road network", legendgroup="roads", showlegend=not legend_added,
                            line={"width": 2, "color": "#2878B5"},
                            text=[str(r["Road_ID"])] * len(coords),
                            hovertemplate="Road: %{text}<extra></extra>"))
                        legend_added = True
            except Exception:
                continue
    if show_crossings and {"Latitude", "Longitude"}.issubset(crossings.columns):
        cr = crossings.copy()
        cr["Latitude"] = pd.to_numeric(cr["Latitude"], errors="coerce")
        cr["Longitude"] = pd.to_numeric(cr["Longitude"], errors="coerce")
        cr = cr.dropna(subset=["Latitude", "Longitude"])
        if not cr.empty:
            hover_cols = [c for c in ["Nearest_Waterway", "Road_ID", "Structure_Status"] if c in cr.columns]
            custom = cr[hover_cols].astype(str).values if hover_cols else None
            fig.add_trace(go.Scattermap(lon=cr["Longitude"], lat=cr["Latitude"], mode="markers", name="Crossing candidates",
                marker={"size": 12, "color": "#E69F00"}, text=cr.get("Crossing_ID", pd.Series(["Crossing"]*len(cr))),
                customdata=custom, hovertemplate="<b>%{text}</b><br>" + "<br>".join([f"{c}: %{{customdata[{i}]}}" for i,c in enumerate(hover_cols)]) + "<extra></extra>"))
    if show_destinations and destinations is not None:
        d = destinations.copy()
        latc = "lat" if "lat" in d.columns else "Latitude"
        lonc = "lon" if "lon" in d.columns else "Longitude"
        if latc in d.columns and lonc in d.columns:
            d[latc] = pd.to_numeric(d[latc], errors="coerce")
            d[lonc] = pd.to_numeric(d[lonc], errors="coerce")
            d = d.dropna(subset=[latc, lonc])
            if not d.empty:
                namec = "name" if "name" in d.columns else d.columns[0]
                fig.add_trace(go.Scattermap(lon=d[lonc], lat=d[latc], mode="markers", name="Emergency destinations",
                    marker={"size": 13, "color": "#159D72"}, text=d[namec], hovertemplate="<b>%{text}</b><extra></extra>"))
    fig.update_layout(map={"style": "open-street-map", "center": {"lat": latitude, "lon": longitude}, "zoom": 12}, height=650,
                      margin={"l": 0, "r": 0, "t": 25, "b": 0}, legend={"orientation": "h"})
    st.plotly_chart(fig, use_container_width=True, config={"scrollZoom": True})
    st.caption(f"Road records: {len(physical_roads)} physical segments. Crossing points: {len(crossings)} records.")

# ---------------------------- FLOOD SCENARIO ----------------------------
elif page == "Flood Scenario Simulator":
    st.header("Flood-Related Road Closure Simulator")
    selected = st.multiselect("Select hypothetical unavailable crossings", list(crossing_roads.keys()))
    scenario, blocked_roads = graph_after_closures(selected)
    comps = sorted(nx.connected_components(scenario), key=len, reverse=True)
    base_comps = nx.number_connected_components(G) if G.number_of_nodes() else 0
    separated = G.number_of_nodes() - (len(comps[0]) if comps else 0)
    x, y, z = st.columns(3)
    x.metric("Baseline components", base_comps)
    y.metric("Scenario components", len(comps))
    z.metric("Associated road segments removed", len(blocked_roads))
    st.metric("Nodes outside largest connected component", separated)
    st.write("Component sizes:", [len(c) for c in comps])
    if selected:
        st.warning("These are user-selected hypothetical crossing closures, not automatically detected flood damage.")
    if st.button("Save scenario to database"):
        save_record("scenarios", {"closed_crossings": ",".join(selected), "components": len(comps),
                    "separated_nodes": separated, "route_status": "not_calculated", "details": json.dumps({"blocked_roads": sorted(blocked_roads), "component_sizes": [len(c) for c in comps]})})
        st.success("Scenario saved permanently in SQLite.")

# ---------------------------- EMERGENCY ROUTING ----------------------------
elif page == "Emergency Routing":
    st.header("Provisional Emergency Route Assessment")
    coord = node_coordinate_table()
    if coord.empty:
        st.error("Node coordinate CSV is missing or has no valid Node_ID/Latitude/Longitude records.")
    else:
        closed = st.multiselect("Hypothetically unavailable crossings", list(crossing_roads.keys()), key="route_closed")
        route_graph, blocked = graph_after_closures(closed)
        valid_ids = [n for n in coord["Node_ID"].tolist() if n in route_graph]
        if len(valid_ids) < 2:
            st.error("At least two coordinate-mapped nodes must also exist in the road graph.")
        else:
            origin = st.selectbox("Starting node", valid_ids, key="route_origin")
            dest_options = [n for n in valid_ids if n != origin]
            destination = st.selectbox("Destination node", dest_options, key="route_dest")
            if st.button("Calculate provisional shortest route"):
                try:
                    route = nx.shortest_path(route_graph, origin, destination, weight="length")
                    distance_m = sum(route_graph[u][v]["length"] for u, v in zip(route[:-1], route[1:]))
                    st.success(f"Modelled route found: {distance_m/1000:.2f} km")
                    st.write("Node sequence:", " → ".join(route))
                    route_coords = coord.set_index("Node_ID").loc[route].reset_index()
                    route_fig = go.Figure()
                    route_fig.add_trace(go.Scattermap(lon=route_coords["Longitude"], lat=route_coords["Latitude"], mode="lines+markers",
                        name="Calculated route", line={"width": 5, "color": "#D62728"}, text=route_coords["Node_ID"]))
                    route_fig.update_layout(map={"style": "open-street-map", "center": {"lat": float(route_coords["Latitude"].mean()), "lon": float(route_coords["Longitude"].mean())}, "zoom": 12}, height=500)
                    st.plotly_chart(route_fig, use_container_width=True)
                    save_record("scenarios", {"closed_crossings": ",".join(closed), "components": nx.number_connected_components(route_graph),
                        "separated_nodes": 0, "route_status": "route_found", "details": json.dumps({"origin": origin, "destination": destination, "route": route, "distance_m": distance_m})})
                except (nx.NetworkXNoPath, nx.NodeNotFound):
                    st.error("No connected route exists under the selected closure assumptions.")
                    save_record("scenarios", {"closed_crossings": ",".join(closed), "components": nx.number_connected_components(route_graph),
                        "separated_nodes": 0, "route_status": "no_route", "details": json.dumps({"origin": origin, "destination": destination})})
    st.caption("Shortest path is based on road-network length and selected closures. It is not certified for vehicle clearance, bridge capacity, water depth or live accessibility.")

# ---------------------------- OBSERVATIONS ----------------------------
elif page == "Environmental Observations":
    st.header("Environmental Observation Register")
    with st.form("observation_form", clear_on_submit=True):
        location = st.text_input("Observation location")
        rainfall = st.number_input("Observed rainfall (mm)", min_value=0.0, step=0.1)
        discharge = st.number_input("River discharge (m³/s), if measured", min_value=0.0, step=0.1)
        water_level = st.number_input("River water level (m), if measured", min_value=0.0, step=0.1)
        source = st.selectbox("Source", ["Manual field observation", "Installed sensor reading", "Official agency report", "Research dataset", "Demonstration entry"])
        notes = st.text_area("Notes")
        submitted = st.form_submit_button("Save observation")
    if submitted:
        save_record("observations", {"location": location, "rainfall_mm": rainfall, "river_discharge": discharge,
                    "water_level_m": water_level, "source": source, "notes": notes})
        st.success("Observation stored in SQLite.")
    st.dataframe(read_records("observations"), use_container_width=True, hide_index=True)

# ---------------------------- INCIDENTS ----------------------------
elif page == "Emergency Incidents":
    st.header("Emergency Incident Register")
    with st.form("incident_form", clear_on_submit=True):
        incident_type = st.selectbox("Incident type", ["River flooding", "Road inundation", "Bridge/crossing concern", "Landslide/slope failure", "Road blockage", "Medical emergency", "Evacuation", "Other"])
        location = st.text_input("Incident location")
        crossing_id = st.selectbox("Crossing reference", ["Not specified"] + list(crossing_roads))
        condition = st.selectbox("Reported road condition", ["Unknown", "Reported passable", "Restricted", "Reported closed", "Damage suspected"])
        vehicle = st.selectbox("Emergency vehicle readiness", ["Not assessed", "Available for assessment", "Under maintenance", "Deployment not confirmed"])
        notes = st.text_area("Incident details and evidence")
        submitted = st.form_submit_button("Register incident")
    if submitted:
        save_record("incidents", {"incident_type": incident_type, "location": location, "crossing_id": crossing_id,
                    "road_condition": condition, "vehicle_status": vehicle, "notes": notes})
        st.success("Incident saved permanently in SQLite.")
    st.subheader("Incident history")
    st.dataframe(read_records("incidents"), use_container_width=True, hide_index=True)

# ---------------------------- RECOVERY ----------------------------
elif page == "Infrastructure Recovery":
    st.header("Infrastructure Inspection and Recovery")
    with st.form("recovery_form", clear_on_submit=True):
        crossing_id = st.selectbox("Crossing", ["Not specified"] + list(crossing_roads))
        status = st.selectbox("Inspection status", ["Not inspected", "Inspection pending", "Inspected", "Further technical assessment required", "Repair in progress", "Restored"])
        priority = st.selectbox("Proposed priority", ["Unassessed", "High", "Medium", "Low"])
        findings = st.text_area("Inspection findings")
        action = st.text_area("Recommended next action")
        submitted = st.form_submit_button("Save recovery record")
    if submitted:
        save_record("recovery", {"crossing_id": crossing_id, "inspection_status": status, "priority": priority,
                    "findings": findings, "action": action})
        st.success("Recovery record saved permanently in SQLite.")
    st.subheader("Recovery register")
    st.dataframe(read_records("recovery"), use_container_width=True, hide_index=True)

# ---------------------------- DATABASE RECORDS ----------------------------
elif page == "Database Records":
    st.header("Persistent Database Records")
    for table in ["observations", "incidents", "recovery", "scenarios"]:
        st.subheader(table.replace("_", " ").title())
        st.dataframe(read_records(table), use_container_width=True, hide_index=True)
    st.caption(f"SQLite database file: {DB_FILE}")
    st.download_button("Download database backup", data=DB_FILE.read_bytes(), file_name=DB_FILE.name, mime="application/octet-stream")

st.divider()
st.caption("Bahrabise Flood-Resilient Transport System | Research decision-support prototype | Forecasts and routes require independent verification.")
