import pandas as pd

file = "excelmergeonline-2026-12-12 (1).xlsx"

sheets = [
    "Bahrabise_Combined_Dataset_ (2)",
    "Bahrabise_Combined_Dataset_ (4)",
    "excelmergeonline-2026-12-12 - c",
    "Bahrabise_Combined_Dataset_ (5)",
]

for sheet in sheets:
    df = pd.read_excel(file, sheet_name=sheet)
    print("\n" + "=" * 70)
    print("SHEET:", sheet)
    print("COLUMNS:", df.columns.tolist())
    print(df.head(3).to_string(index=False))
