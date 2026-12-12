
import streamlit as st
from gis_map import render_gis_map

st.set_page_config(
    page_title="Bahrabise Flood Resilience System",
    page_icon="🌊",
    layout="wide"
)

st.title("🌊 Bahrabise Flood-Resilient Transport System")
st.caption("Integrated Flood Monitoring and Transport Decision Support")

st.info(
    "Research prototype using project study data and hypothetical "
    "infrastructure-closure scenarios. This is not a live monitoring system."
)

# --------------------------------------------------
# 1. PROJECT OVERVIEW
# --------------------------------------------------

st.header("1. Project Overview")

col1, col2, col3 = st.columns(3)

col1.metric("Network Nodes", "87")
col2.metric("Physical Road Segments", "86")
col3.metric("Network Length", "28.704 km")

st.divider()
render_gis_map()

st.divider()
# --------------------------------------------------
# 2. ROAD-NETWORK RESILIENCE SIMULATOR
# --------------------------------------------------

st.header("2. Road-Network Resilience Simulator")

st.write(
    "Select crossings assumed to be unavailable in a hypothetical "
    "flood scenario."
)

crossings = ["C01", "C02", "C05"]

selected = st.multiselect(
    "Select unavailable crossings:",
    crossings,
    placeholder="Choose one or more crossings"
)

if selected:
    st.write("Selected unavailable crossings:", ", ".join(selected))
else:
    st.write("No crossings selected.")

scenario = set(selected)

if scenario == {"C01", "C02"}:
    st.error("High network disruption scenario")
    st.metric("Connected destination pairs", "2 / 10")
    st.warning(
        "The project assessment found that only 2 of 10 destination "
        "pairs remain connected when C01 and C02 are unavailable."
    )

elif scenario == {"C01", "C02", "C05"}:
    st.error("Multiple-crossing disruption scenario")
    st.metric("Connected destination pairs", "2 / 10")
    st.warning(
        "The project assessment found that only 2 of 10 destination "
        "pairs remain connected when C01, C02 and C05 are unavailable."
    )

elif not selected:
    st.info("Select a documented closure scenario to view its result.")

else:
    st.warning(
        "No calculated connectivity result is available for this exact "
        "combination. No result has been estimated."
    )

st.caption(
    "These are hypothetical closure scenarios, not confirmed flood damage. "
    "C02 is an unverified crossing candidate."
)

st.divider()

# --------------------------------------------------
# 3. FLOOD MONITORING INPUT MODULE
# --------------------------------------------------

st.header("4. Flood Monitoring and Observation Input")

st.write(
    "Enter field observations or monitoring readings. "
    "These inputs are manually supplied and are not live sensor data."
)

with st.form("flood_monitoring_form"):

    st.subheader("Hydrometeorological observations")

    rainfall = st.number_input(
        "Observed rainfall (mm)",
        min_value=0.0,
        max_value=1000.0,
        value=0.0,
        step=1.0
    )

    water_level = st.number_input(
        "Observed river water level (m)",
        min_value=0.0,
        max_value=100.0,
        value=0.0,
        step=0.1
    )

    water_trend = st.selectbox(
        "Observed water-level trend",
        [
            "Unknown / not measured",
            "Rising",
            "Stable",
            "Falling"
        ]
    )

    source = st.selectbox(
        "Observation source",
        [
            "Manual field observation",
            "Official monitoring station",
            "Research / historical dataset",
            "Demonstration input"
        ]
    )

    concern = st.selectbox(
        "Observed field conditions",
        [
            "No reported concern",
            "Heavy rainfall reported",
            "Rapidly rising water reported",
            "Road inundation reported",
            "Debris or erosion observed",
            "Bridge or crossing damage suspected"
        ]
    )

    submitted = st.form_submit_button("Submit observations")

if submitted:

    st.session_state["monitoring_data"] = {
        "rainfall": rainfall,
        "water_level": water_level,
        "trend": water_trend,
        "source": source,
        "concern": concern
    }

    st.success("Observation entry recorded for this application session.")

if "monitoring_data" in st.session_state:

    data = st.session_state["monitoring_data"]

    st.subheader("Submitted observation summary")

    col1, col2 = st.columns(2)

    col1.metric("Entered rainfall", f"{data['rainfall']:.1f} mm")
    col2.metric("Entered water level", f"{data['water_level']:.1f} m")

    st.write("**Water-level trend:**", data["trend"])
    st.write("**Observation source:**", data["source"])
    st.write("**Reported conditions:**", data["concern"])

    if data["concern"] != "No reported concern":
        st.warning(
            "A field concern has been reported. "
            "This should be reviewed by the responsible authority "
            "and verified before operational decisions are made."
        )
    else:
        st.info(
            "Observation recorded. This does not establish that "
            "conditions are safe."
        )

    st.caption(
        "No automatic flood threshold or emergency classification is "
        "applied. Local calibrated thresholds and verified measurements "
        "are required before operational warning decisions."
    )

else:
    st.info("No monitoring observations have been submitted yet.")

st.divider()

st.caption(
    "Bahrabise Flood-Resilient Transport System | Academic research prototype"
)


# --------------------------------------------------
# 4. EMERGENCY TRANSPORTATION RESPONSE
# --------------------------------------------------

st.header("4. Emergency Transportation Response")

st.write(
    "Record an incident and assess the availability of transport "
    "infrastructure for emergency response planning."
)

with st.form("emergency_response_form"):

    st.subheader("Incident information")

    incident_type = st.selectbox(
        "Incident type",
        [
            "River flooding",
            "Road inundation",
            "Bridge or crossing concern",
            "Landslide or slope failure",
            "Other transport disruption"
        ]
    )

    incident_location = st.text_input(
        "Incident location or crossing reference",
        placeholder="Example: C01 or location description"
    )

    crossing_status = st.selectbox(
        "Reported crossing condition",
        [
            "Not assessed",
            "Reported accessible",
            "Access restricted",
            "Reported unavailable",
            "Condition unknown"
        ]
    )

    vehicle_status = st.selectbox(
        "Rescue vehicle readiness",
        [
            "Not assessed",
            "Available for assessment",
            "Under maintenance",
            "Deployment not confirmed"
        ]
    )

    response_notes = st.text_area(
        "Incident and response notes",
        placeholder="Record verified observations and actions required."
    )

    response_submitted = st.form_submit_button(
        "Record emergency response assessment"
    )

if response_submitted:

    st.session_state["response_data"] = {
        "incident": incident_type,
        "location": incident_location,
        "crossing": crossing_status,
        "vehicle": vehicle_status,
        "notes": response_notes
    }

    st.success("Emergency response assessment recorded.")

if "response_data" in st.session_state:

    response = st.session_state["response_data"]

    st.subheader("Emergency response summary")

    st.write("**Incident:**", response["incident"])
    st.write("**Location:**", response["location"] or "Not specified")
    st.write("**Crossing condition:**", response["crossing"])
    st.write("**Vehicle readiness:**", response["vehicle"])

    st.write("**Response notes:**")
    st.write(response["notes"] or "No notes entered.")

    if response["crossing"] in [
        "Access restricted",
        "Reported unavailable",
        "Condition unknown",
        "Not assessed"
    ]:
        st.warning(
            "Do not assume this crossing is safe for emergency vehicle "
            "passage. Verification and an alternative-route assessment "
            "are required."
        )

    if response["vehicle"] != "Available for assessment":
        st.info(
            "Vehicle deployment has not been confirmed. "
            "Operational readiness must be checked."
        )

    st.caption(
        "This module records planning information. It does not dispatch "
        "vehicles, verify road conditions, or certify safe routes."
    )

else:
    st.info("No emergency response assessment has been recorded.")


# --------------------------------------------------
# 5. INFRASTRUCTURE RECOVERY AND RESTORATION
# --------------------------------------------------

st.header("5. Infrastructure Recovery and Restoration")

st.write(
    "Record inspection findings and organise proposed restoration "
    "priorities. These entries are not verified damage assessments."
)

with st.form("recovery_form"):

    st.subheader("Crossing inspection record")

    recovery_crossing = st.selectbox(
        "Crossing reference",
        ["C01", "C02", "C05"]
    )

    inspection_status = st.selectbox(
        "Inspection status",
        [
            "Not inspected",
            "Inspection completed",
            "Further technical assessment required"
        ]
    )

    damage_observation = st.selectbox(
        "Inspection finding",
        [
            "Not assessed",
            "No visible damage reported",
            "Scour suspected",
            "Debris accumulation observed",
            "Structural damage suspected",
            "Approach road damage observed",
            "Access obstruction observed"
        ]
    )

    restoration_priority = st.selectbox(
        "Proposed restoration priority",
        [
            "Not assigned",
            "High",
            "Medium",
            "Low"
        ]
    )

    required_action = st.selectbox(
        "Recommended next action",
        [
            "Field inspection",
            "Hydraulic and scour assessment",
            "Structural engineering assessment",
            "Debris clearance assessment",
            "Approach road inspection",
            "Detailed restoration planning",
            "No action specified"
        ]
    )

    recovery_notes = st.text_area(
        "Inspection and restoration notes",
        placeholder="Enter findings, evidence and limitations."
    )

    recovery_submitted = st.form_submit_button(
        "Save inspection record"
    )

if recovery_submitted:

    record = {
        "crossing": recovery_crossing,
        "inspection": inspection_status,
        "finding": damage_observation,
        "priority": restoration_priority,
        "action": required_action,
        "notes": recovery_notes
    }

    if "recovery_records" not in st.session_state:
        st.session_state["recovery_records"] = []

    st.session_state["recovery_records"].append(record)

    st.success("Inspection record saved for this session.")

# DISPLAY SAVED RECORDS

if st.session_state.get("recovery_records"):

    st.subheader("Recovery assessment register")

    st.dataframe(
        st.session_state["recovery_records"],
        use_container_width=True
    )

    st.caption(
        "Priority assignments are planning inputs. They must be "
        "supported by verified inspection findings and engineering review."
    )

else:

    st.info("No infrastructure recovery records have been entered.")

st.divider()

st.caption(
    "Restoration decisions require field verification, technical "
    "assessment and approval by the responsible engineering authority."
)

