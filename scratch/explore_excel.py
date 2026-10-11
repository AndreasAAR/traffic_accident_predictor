import pandas as pd
import json

excel_path = 'data/trafikanalys/regional_arsstatistik.xlsx'
xl = pd.ExcelFile(excel_path)
print("Sheet names:")
for name in xl.sheet_names:
    print(f"- {name}")

    df = xl.parse(name, header=None, nrows=20)
    print(df.to_string())
    print("\n" + "="*80 + "\n")
