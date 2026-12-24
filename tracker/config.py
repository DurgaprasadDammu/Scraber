from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
WATCHLIST_FILE = BASE_DIR / 'watchlist.json'
HISTORY_FILE = BASE_DIR / 'price_history.csv'
EXCEL_HISTORY_FILE = BASE_DIR / 'price_history.xlsx'
ALERTS_LOG_FILE = BASE_DIR / 'alerts.log'
TELEGRAM_CONFIG_FILE = BASE_DIR / 'telegram_config.json'
SERPAPI_CONFIG_FILE = BASE_DIR / 'serpapi_config.json'
ALERT_STATE_FILE = BASE_DIR / 'alert_state.json'
PID_FILE = BASE_DIR / 'tracker.pid'
TRACKER_LOG_FILE = BASE_DIR / 'tracker.log'

DEFAULT_INTERVAL_MINUTES = 1440
SERPAPI_ENDPOINT = 'https://serpapi.com/search.json'

HEADERS = {
  'User-Agent': (
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
    'AppleWebKit/537.36 (KHTML, like Gecko) '
    'Chrome/120.0.0.0 Safari/537.36'
  ),
  'Accept-Language': 'en-IN,en-US;q=0.9,en;q=0.8',
}

CSV_FIELDS = [
  'date',
  'name',
  'title',
  'price_display',
  'price_numeric',
  'target_price',
  'alert_triggered',
  'url',
]
