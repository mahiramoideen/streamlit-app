
import cdsapi

dataset = "cems-glofas-forecast"

request = {
    "system_version": ["version_5_0"],
    "forcing": "ecmwf_ifs",
    "product_type": ["control_forecast"],
    "timespan": ["time_mean"],
    "variable": [
        "average_river_discharge_in_the_last_24_hours"
    ],
    "year": ["2026"],
    "month": ["12"],
    "day": ["09"],
    "leadtime_hour": ["24", "48", "72"],
    "data_format": "grib",
    "download_format": "unarchived",
    "area": [27.95, 85.70, 27.65, 86.10]
}

client = cdsapi.Client()

client.retrieve(
    dataset,
    request,
    "bahrabise_glofas.grib"
)

print("GloFAS download completed!")
