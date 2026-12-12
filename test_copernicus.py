import cdsapi

try:
    client = cdsapi.Client()
    print("Copernicus API configuration loaded successfully!")
except Exception as e:
    print("Configuration error:", e)