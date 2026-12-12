import pandas as pd

file = "excelmergeonline-2026-12-12 (1).xlsx"
sheet = "Bahrabise_Combined_Dataset_ (6)"

df = pd.read_excel(file, sheet_name=sheet)

print("Columns:", df.columns.tolist())
print("Rows:", len(df))
print(df[["Road_ID", "highway", "length", "geometry"]].head())

df.to_csv("Bahrabise_Road_Network.csv", index=False)
print("\nExported: Bahrabise_Road_Network.csv")
