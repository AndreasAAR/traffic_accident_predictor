import pandas as pd
import requests
import io

URL = "https://www.transportstyrelsen.se/globalassets/global/press/statistik/olycksstatistik/regional_arsstatistik.xlsx"
response = requests.get(URL)
excel_data = io.BytesIO(response.content)

df = pd.read_excel(excel_data, sheet_name="Län_Månad (P+S)", header=None)
print("Counties found:")
counties = df[0].dropna().unique()
print(counties)
