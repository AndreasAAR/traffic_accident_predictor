"""
Compatibility module: routes summary processing through polisen_article_fetcher.py
"""
from ingestion.polisen_article_fetcher import (
    extract_article_payload,
    fetch_and_save_articles,
    backfill_stored_event_articles,
    DEFAULT_OUTPUT_DIR,
)

def process_summary_events(events: list, output_dir: str = DEFAULT_OUTPUT_DIR, max_fetches: int = None) -> dict:
    """Processes specifically summary events for backward compatibility."""
    res = fetch_and_save_articles(
        events=events,
        output_dir=output_dir,
        only_categories=("sammanfattning",),
        max_fetches=max_fetches,
    )
    res["new_summaries_saved"] = res.get("new_articles_saved", 0)
    return res

def scrape_all_stored_summaries(data_dir: str = DEFAULT_OUTPUT_DIR, max_fetches: int = None):
    return backfill_stored_event_articles(
        data_dir=data_dir,
        only_traffic_and_summaries=True,
        max_fetches=max_fetches,
    )
