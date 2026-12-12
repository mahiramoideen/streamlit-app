import pandas as pd

file = "excelmergeonline-2026-12-12 (1).xlsx"

exports = {
    "Bahrabise_Road_Network.csv": (
        "Bahrabise_Combined_Dataset_ (6)"
    ),
    "Bahrabise_Crossings.csv": (
        "Bahrabise_Combined_Dataset_ (2)"
    ),
    "Bahrabise_Bridges.csv": (
        "Bahrabise_Combined_Dataset_ (4)"
    ),
    "Bahrabise_Destinations.csv": (
        "excelmergeonline-2026-12-12 - c"
    ),
    "Bahrabise_Node_Elevations.csv": (
        "Bahrabise_Combined_Dataset_ (5)"
    ),
    "Bahrabise_Road_Gradient.csv": (
        "Bahrabise_Combined_Dataset_Impr"
    ),
}

for output, sheet in exports.items():
    df = pd.read_excel(file, sheet_name=sheet)
    df.to_csv(output, index=False)
    print(f"{output}: {len(df)} rows exported")

print("\nGIS data export completed.")
