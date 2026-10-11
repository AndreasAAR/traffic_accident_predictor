import requests
from bs4 import BeautifulSoup
import urllib.parse

url = "https://www.transportstyrelsen.se/sv/om-oss/statistik-och-analys/statistik-inom-vagtrafik/olycksstatistik/statistik-over-vagtrafikolyckor/"
try:
    response = requests.get(url, timeout=15)
    response.raise_for_status()
    soup = BeautifulSoup(response.content, "html.parser")
    
    excel_links = []
    for a in soup.find_all("a", href=True):
        if a["href"].lower().endswith(".xlsx"):
            full_url = urllib.parse.urljoin(url, a["href"])
            excel_links.append(full_url)
            
    print("Found Excel links:")
    for link in set(excel_links):
        print(link)
except Exception as e:
    print(f"Error: {e}")
