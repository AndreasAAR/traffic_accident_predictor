import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))
import re
import html
import json
import glob
import datetime
import requests
from collections import defaultdict
from ingestion.db_logger import log_fetch

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
DEFAULT_OUTPUT_DIR = os.path.join(REPO_ROOT, "data", "polisen")
POLISEN_BASE_URL = "https://polisen.se"
REQUEST_HEADERS = {"User-Agent": "TrafficIncidentLakehouse/1.0 (Research; Sweden Traffic Safety Analytics)"}

SWEDISH_NUMBER_WORDS = {
    "en": 1, "ett": 1, "två": 2, "tre": 3, "fyra": 4, "fem": 5,
    "sex": 6, "sju": 7, "åtta": 8, "nio": 9, "tio": 10,
    "elva": 11, "tolv": 12, "tretton": 13, "fjorton": 14, "femton": 15
}

VEHICLE_TYPE_PATTERNS = {
    "passenger_car": re.compile(
        r"\b(personbil\w*|bilar\w*|bil\b|bilen\b|bilens\b|bilist\w*|bilförar\w*|skåpbil\w*|paketbil\w*|taxi\w*|husbil\w*|pickup\w*|kombi\b|suv\b|suven\b|elbil\w*|lätt\s+lastbil\w*|lätta\s+lastbil\w*)",
        re.I,
    ),
    "heavy_truck": re.compile(
        r"(?<!lätt\s)(?<!lätta\s)\b(lastbil\w*|långtradare\w*|timmerbil\w*|tankbil\w*|dragbil\w*|tungt\s+fordon|tunga\s+fordon|kranbil\w*|sopbil\w*|plogbil\w*|flisbil\w*|betongbil\w*|grusbil\w*|lastbilssläp\w*|ekipage\w*)",
        re.I,
    ),
    "bus": re.compile(
        r"\b(buss\b|bussen\b|bussar\w*|busschaufför\w*|bussförar\w*|skolbuss\w*|stadsbuss\w*|linjebuss\w*)",
        re.I,
    ),
    "motorcycle_moped": re.compile(
        r"\b(motorcyk\w*|mc\b|mc-|moped\w*|fyrhjuling\w*|snöskoter\w*|skoter\w*)",
        re.I,
    ),
    "tractor_work_vehicle": re.compile(
        r"\b(a-traktor\w*|epa-traktor\w*|epa\b|traktor\w*|hjullastare\w*|grävmaskin\w*|arbetsfordon\w*|truck\b|trucken\b)",
        re.I,
    ),
    "bicycle_scooter": re.compile(
        r"(?<!motor)\b(cykel\b|cykeln\b|cyklar\w*|cyklist\w*|elcyk\w*|elsparkcyk\w*|sparkcyk\w*)",
        re.I,
    ),
    "pedestrian": re.compile(
        r"\b(fotgängar\w*|gående\b|gångtrafikant\w*)",
        re.I,
    ),
    "rail": re.compile(
        r"\b(tåg\b|tåget\b|persontåg\w*|godståg\w*|pendeltåg\w*|spårvagn\w*|tunnelban\w*)",
        re.I,
    ),
}

HEAVY_VEHICLE_CATEGORIES = {"heavy_truck", "bus"}
VULNERABLE_ROAD_USER_CATEGORIES = {"bicycle_scooter", "pedestrian", "motorcycle_moped"}


def extract_vehicle_signals(text: str) -> dict:
    """
    Extracts normalized English snake_case vehicle and road-user categories from Swedish
    Polisen incident text while avoiding place-name false positives (e.g. busshållplats,
    cykelbana, övergångsställe).
    """
    if not text:
        return {
            "vehicle_types": [],
            "has_heavy_vehicle": False,
            "has_vulnerable_road_user": False,
            "is_multi_vehicle_type": False,
        }

    detected = sorted(
        category
        for category, pattern in VEHICLE_TYPE_PATTERNS.items()
        if pattern.search(text)
    )
    return {
        "vehicle_types": detected,
        "has_heavy_vehicle": any(cat in HEAVY_VEHICLE_CATEGORIES for cat in detected),
        "has_vulnerable_road_user": any(cat in VULNERABLE_ROAD_USER_CATEGORIES for cat in detected),
        "is_multi_vehicle_type": len(detected) >= 2,
    }

def extract_article_payload(html_content: str) -> dict:
    """
    Extracts clean editorial text, title, metadata, and domain signals from a Polisen event webpage.
    Strips away header, navigation menus, social links, and footer boilerplate.
    """
    # 1. Title
    h1_match = re.search(r"<h1>\s*(.*?)\s*</h1>", html_content, re.DOTALL)
    title = html.unescape(h1_match.group(1)).strip() if h1_match else ""

    # 2. Preamble
    pre_match = re.search(r'<p class="preamble">\s*(.*?)\s*</p>', html_content, re.DOTALL)
    preamble = html.unescape(pre_match.group(1)).strip() if pre_match else ""

    # 3. Editorial Body
    body_match = re.search(r'<div class="text-body editorial-html">\s*(.*?)\s*</div>\s*<div class="page-meta-data">', html_content, re.DOTALL)
    if body_match:
        raw_body = body_match.group(1)
        clean_body = re.sub(r'<[^>]+>', '\n', raw_body)
        clean_body = html.unescape(clean_body)
        clean_body = "\n".join([line.strip() for line in clean_body.splitlines() if line.strip()])
    else:
        clean_body = ""

    # 4. Author & Published / Updated Time
    author_match = re.search(r'<dt\s*>Text av</dt>\s*<dd>(.*?)</dd>', html_content)
    author = html.unescape(author_match.group(1)).strip() if author_match else ""

    pub_match = re.search(r'<dt\s*>Publicerad</dt>\s*<dd>\s*<time datetime="(.*?)">', html_content)
    if not pub_match:
        pub_match = re.search(r'<time datetime="(.*?)">', html_content)
    pub_time = pub_match.group(1) if pub_match else ""

    combined_text = f"{title}\n{preamble}\n{clean_body}"

    # 5. Domain Signal Extraction: Traffic & Collision Indicators
    traffic_pattern = re.compile(
        r'\b(trafikolycka|trafikhinder|singelolycka|kollision|viltolyck|mitträcke|halka|avåkning|påkörd|bilbrand|seriekrock|vägbanan|körfält)\b',
        re.I
    )
    has_traffic = bool(traffic_pattern.search(combined_text))

    # 6. Injury / Ambulance Severity Indicators
    injury_pattern = re.compile(
        r'\b(ambulans|personskada|personskador|sjukhus|allvarligt skadad|svårt skadad|trauma|vårdas|omkom|avlidit|livshotande)\b',
        re.I
    )
    has_injury = bool(injury_pattern.search(combined_text))

    # 7. Road Blockage / Obstruction Indicators
    blockage_pattern = re.compile(
        r'\b(avstängd|avstängt|blockerar|blockerad|stopp i trafiken|bärgare|bärgningsarbete|begränsad framkomlighet|södergående|norrgående)\b',
        re.I
    )
    has_road_blockage = bool(blockage_pattern.search(combined_text))

    # 8. Weather & Road Surface Mentions on-site
    weather_pattern = re.compile(
        r'\b(halka|svartis|ishalka|snömodd|snöfall|snöstorm|drivor|slask|underkylt|dimma|vattenplaning|halt på platsen)\b',
        re.I
    )
    mentions_weather = bool(weather_pattern.search(combined_text))

    # 9. Extract Viltolyckor Count
    vilt_count = 0
    vilt_match = re.search(
        r'\b(\d+|en|ett|två|tre|fyra|fem|sex|sju|åtta|nio|tio|elva|tolv|tretton|fjorton|femton)\s+viltolyck',
        combined_text,
        re.I
    )
    if vilt_match:
        val = vilt_match.group(1).lower()
        if val.isdigit():
            vilt_count = int(val)
        else:
            vilt_count = SWEDISH_NUMBER_WORDS.get(val, 1)

    # 10. Extract Highway / Road Numbers (e.g. E4, E6, E18, E20, Rv 40, Lv 222)
    road_matches = set(re.findall(r'\b(E\s*\d+|riksväg\s*\d+|rv\s*\d+|länsväg\s*\d+|lv\s*\d+|väg\s*\d+)\b', combined_text, re.I))
    extracted_roads = sorted([re.sub(r'\s+', '', r).upper() for r in road_matches])

    # 11. Relevant Traffic Sentence Snippets
    snippets = []
    for sentence in re.split(r'[.!?]\s+', clean_body):
        if traffic_pattern.search(sentence):
            snippets.append(sentence.strip())

    # 12. Vehicle & Road-User Type Extraction
    vehicle_signals = extract_vehicle_signals(combined_text)

    return {
        "title": title,
        "preamble": preamble,
        "body_text": clean_body,
        "author": author,
        "published_datetime": pub_time,
        "has_traffic_incident": has_traffic,
        "has_injury": has_injury,
        "has_road_blockage": has_road_blockage,
        "mentions_weather": mentions_weather,
        "viltolyckor_mentioned": vilt_count,
        "extracted_roads": extracted_roads,
        "traffic_snippets": snippets,
        "vehicle_types": vehicle_signals["vehicle_types"],
        "has_heavy_vehicle": vehicle_signals["has_heavy_vehicle"],
        "has_vulnerable_road_user": vehicle_signals["has_vulnerable_road_user"],
        "is_multi_vehicle_type": vehicle_signals["is_multi_vehicle_type"],
    }


def fetch_and_save_articles(
    events: list, 
    output_dir: str = DEFAULT_OUTPUT_DIR, 
    only_categories: tuple = None,
    max_fetches: int = None
) -> dict:
    """
    Idempotently fetches and caches full editorial text for Polisen events.
    Strictly deduplicates by parent_event_id: existing records are NEVER re-fetched.
    
    :param events: List of event dicts from polisen_fetcher.
    :param output_dir: Destination directory for partitioned article files.
    :param only_categories: Tuple of categories to filter for (e.g. ('Trafikolycka', 'Sammanfattning...')). None = all events.
    :param max_fetches: Optional safety limit on new HTTP calls per run.
    """
    os.makedirs(output_dir, exist_ok=True)
    
    # Filter target events
    target_events = []
    for e in events:
        ev_type = e.get("type", "")
        ev_name = e.get("name", "")
        if only_categories:
            if not any(cat.lower() in ev_type.lower() or cat.lower() in ev_name.lower() for cat in only_categories):
                continue
        target_events.append(e)

    # Group target events by month (YYYY_MM)
    events_by_month = defaultdict(list)
    for event in target_events:
        dt_str = event.get("datetime", "")
        if len(dt_str) >= 7:
            month_key = dt_str[:7].replace("-", "_")
            events_by_month[month_key].append(event)

    total_new = 0
    total_skipped = 0

    session = requests.Session()
    session.headers.update(REQUEST_HEADERS)

    # Cross-month global article tracking: map parent_event_id -> existing month_key
    global_known_articles = {}
    for existing_file in glob.glob(os.path.join(output_dir, "polisen_articles_*.json")):
        m = re.search(r"polisen_articles_(\d{4}_\d{2})\.json$", os.path.basename(existing_file))
        file_month = m.group(1) if m else None
        try:
            with open(existing_file, "r", encoding="utf-8") as f:
                for item in json.load(f):
                    if isinstance(item, dict) and item.get("parent_event_id") is not None:
                        try:
                            global_known_articles[int(item["parent_event_id"])] = file_month
                        except (ValueError, TypeError):
                            global_known_articles[item["parent_event_id"]] = file_month
        except Exception:
            pass

    for month_key, month_events in events_by_month.items():
        filepath = os.path.join(output_dir, f"polisen_articles_{month_key}.json")
        existing_articles = {}
        
        # Load existing articles and index by integer parent_event_id for strict deduplication
        if os.path.exists(filepath):
            with open(filepath, "r", encoding="utf-8") as f:
                try:
                    for item in json.load(f):
                        if not isinstance(item, dict):
                            continue
                        p_id = item.get("parent_event_id")
                        if p_id is not None:
                            try:
                                existing_articles[int(p_id)] = item
                            except (ValueError, TypeError):
                                existing_articles[p_id] = item
                except json.JSONDecodeError:
                    print(f"Warning: Could not decode {filepath}. Rebuilding partition.")

        new_in_month = 0
        for ev in month_events:
            raw_id = ev.get("id")
            if raw_id is None:
                continue
            try:
                parent_id = int(raw_id)
            except (ValueError, TypeError):
                parent_id = raw_id

            # Strict Deduplication: Skip if already fetched and cached in this or any partition
            if parent_id in existing_articles or parent_id in global_known_articles:
                total_skipped += 1
                continue

            if max_fetches is not None and total_new >= max_fetches:
                break

            url_path = ev.get("url", "")
            if not url_path:
                continue

            full_url = url_path if url_path.startswith("http") else f"{POLISEN_BASE_URL}{url_path}"

            try:
                resp = session.get(full_url, timeout=10)
                if resp.status_code == 200:
                    payload = extract_article_payload(resp.text)
                    dt_raw = ev.get("datetime", "")
                    event_date = dt_raw[:10] if len(dt_raw) >= 10 else ""

                    # Combine event summary + full article text for vehicle extraction
                    summary_plus_article = "\n".join([
                        ev.get("name", ""),
                        ev.get("summary", ""),
                        payload["title"],
                        payload["preamble"],
                        payload["body_text"],
                    ])
                    vehicle_signals = extract_vehicle_signals(summary_plus_article)

                    article_record = {
                        "parent_event_id": parent_id,
                        "parent_event_name": ev.get("name", ""),
                        "event_type": ev.get("type", ""),
                        "event_datetime": dt_raw,
                        "event_date": event_date,
                        "county_name": ev.get("location", {}).get("name", ""),
                        "gps": ev.get("location", {}).get("gps", ""),
                        "url": full_url,
                        "title": payload["title"],
                        "preamble": payload["preamble"],
                        "body_text": payload["body_text"],
                        "author": payload["author"],
                        "published_datetime": payload["published_datetime"],
                        "has_traffic_incident": payload["has_traffic_incident"],
                        "has_injury": payload["has_injury"],
                        "has_road_blockage": payload["has_road_blockage"],
                        "mentions_weather": payload["mentions_weather"],
                        "viltolyckor_mentioned": payload["viltolyckor_mentioned"],
                        "extracted_roads": payload["extracted_roads"],
                        "traffic_snippets": payload["traffic_snippets"],
                        "vehicle_types": vehicle_signals["vehicle_types"],
                        "has_heavy_vehicle": vehicle_signals["has_heavy_vehicle"],
                        "has_vulnerable_road_user": vehicle_signals["has_vulnerable_road_user"],
                        "is_multi_vehicle_type": vehicle_signals["is_multi_vehicle_type"],
                        "scraped_at": datetime.datetime.now(datetime.timezone.utc).isoformat()
                    }
                    existing_articles[parent_id] = article_record
                    global_known_articles[parent_id] = month_key
                    new_in_month += 1
                    total_new += 1
            except Exception as e:
                print(f"Error fetching article {full_url}: {e}")

        # If new records were added, save back sorted by datetime descending
        if new_in_month > 0 or not os.path.exists(filepath):
            sorted_articles = sorted(
                existing_articles.values(),
                key=lambda x: x.get("event_datetime", ""),
                reverse=True
            )
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(sorted_articles, f, ensure_ascii=False, indent=2)
            print(f"[{month_key}] Saved {new_in_month} new articles. Total in partition: {len(sorted_articles)}")

    if total_new > 0:
        log_fetch(
            source_name="Polisen Event Articles",
            status="SUCCESS",
            new_records_added=total_new,
            file_modified="polisen_articles_*.json"
        )

    return {
        "target_events_count": len(target_events),
        "new_articles_saved": total_new,
        "already_cached_skipped": total_skipped
    }


def enrich_cached_articles(data_dir: str = DEFAULT_OUTPUT_DIR) -> dict:
    """
    Idempotently enriches already-cached polisen_articles_*.json partitions offline
    with vehicle & road-user signals (zero HTTP requests). Joins event summaries from
    matching polisen_events_*.json files when available for maximum coverage.
    """
    event_summaries = {}
    for ef in sorted(glob.glob(os.path.join(data_dir, "polisen_events_*.json"))):
        try:
            with open(ef, "r", encoding="utf-8") as f:
                for ev in json.load(f):
                    if isinstance(ev, dict) and ev.get("id") is not None:
                        try:
                            event_summaries[int(ev["id"])] = ev.get("summary", "") or ""
                        except (ValueError, TypeError):
                            event_summaries[ev["id"]] = ev.get("summary", "") or ""
        except Exception:
            pass

    files_updated = 0
    records_updated = 0
    total_records = 0

    for af in sorted(glob.glob(os.path.join(data_dir, "polisen_articles_*.json"))):
        with open(af, "r", encoding="utf-8") as f:
            articles = json.load(f)

        file_changed = False
        for rec in articles:
            if not isinstance(rec, dict):
                continue
            total_records += 1
            p_id = rec.get("parent_event_id")
            try:
                lookup_id = int(p_id) if p_id is not None else None
            except (ValueError, TypeError):
                lookup_id = p_id

            combined_text = "\n".join([
                rec.get("parent_event_name", "") or "",
                event_summaries.get(lookup_id, ""),
                rec.get("title", "") or "",
                rec.get("preamble", "") or "",
                rec.get("body_text", "") or "",
            ])
            signals = extract_vehicle_signals(combined_text)

            record_changed = False
            for field, val in signals.items():
                if rec.get(field) != val:
                    rec[field] = val
                    record_changed = True

            if record_changed:
                file_changed = True
                records_updated += 1

        if file_changed:
            with open(af, "w", encoding="utf-8") as f:
                json.dump(articles, f, ensure_ascii=False, indent=2)
            files_updated += 1

    return {
        "files_updated": files_updated,
        "records_updated": records_updated,
        "total_records": total_records,
    }


def backfill_stored_event_articles(
    data_dir: str = DEFAULT_OUTPUT_DIR, 
    only_traffic_and_summaries: bool = False,
    max_fetches: int = None
):
    """
    Iterates through all local polisen_events_*.json and fetches full articles for missing records.
    """
    event_files = sorted(glob.glob(os.path.join(data_dir, "polisen_events_*.json")))
    filter_cats = ("trafik", "hinder", "sammanfattning", "djur", "olycka") if only_traffic_and_summaries else None
    
    for ef in event_files:
        with open(ef, "r", encoding="utf-8") as f:
            try:
                events = json.load(f)
                print(f"Processing {os.path.basename(ef)} ({len(events)} events)...")
                fetch_and_save_articles(
                    events, 
                    output_dir=data_dir, 
                    only_categories=filter_cats,
                    max_fetches=max_fetches
                )
            except Exception as e:
                print(f"Error reading {ef}: {e}")


if __name__ == "__main__":
    backfill_stored_event_articles()
