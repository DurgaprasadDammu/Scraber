import csv
from datetime import datetime
import json
from pathlib import Path
from typing import Any

from tracker import config


def load_json_file(target_path: Path, default: Any) -> Any:
  """Load JSON data from disk, returning a default value if missing."""
  if not target_path.exists():
    return default
  with target_path.open('r', encoding='utf-8') as f:
    return json.load(f)


def save_json_file(target_path: Path, data: Any) -> None:
  """Persist JSON data to disk with readable formatting."""
  with target_path.open('w', encoding='utf-8') as f:
    json.dump(data, f, indent=2, ensure_ascii=False)
    f.write('\n')


def load_watchlist(watchlist_path: Path | None = None) -> list[dict]:
  """Load tracked products from watchlist.json."""
  return load_json_file(watchlist_path or config.WATCHLIST_FILE, [])


def save_watchlist(items: list[dict], watchlist_path: Path | None = None) -> None:
  """Persist tracked products to watchlist.json."""
  save_json_file(watchlist_path or config.WATCHLIST_FILE, items)


def load_telegram_config(config_path: Path | None = None) -> dict:
  """Load Telegram bot credentials from telegram_config.json."""
  return load_json_file(
    config_path or config.TELEGRAM_CONFIG_FILE,
    {'bot_token': '', 'chat_id': ''},
  )


def save_telegram_config(
  bot_token: str,
  chat_id: str,
  config_path: Path | None = None,
) -> None:
  """Save Telegram bot credentials to telegram_config.json."""
  save_json_file(
    config_path or config.TELEGRAM_CONFIG_FILE,
    {'bot_token': bot_token.strip(), 'chat_id': str(chat_id).strip()},
  )


def load_serpapi_config(config_path: Path | None = None) -> dict:
  """Load SerpApi credentials from serpapi_config.json."""
  return load_json_file(
    config_path or config.SERPAPI_CONFIG_FILE,
    {'api_key': ''},
  )


def save_serpapi_config(
  api_key: str,
  config_path: Path | None = None,
) -> None:
  """Save SerpApi API key to serpapi_config.json."""
  save_json_file(
    config_path or config.SERPAPI_CONFIG_FILE,
    {'api_key': api_key.strip()},
  )


def load_alert_state(state_path: Path | None = None) -> dict:
  """Load per-URL alert state used to avoid duplicate notifications."""
  return load_json_file(state_path or config.ALERT_STATE_FILE, {})


def save_alert_state(state: dict, state_path: Path | None = None) -> None:
  """Persist per-URL alert state to alert_state.json."""
  save_json_file(state_path or config.ALERT_STATE_FILE, state)


def log_price_history(
  product_details: dict,
  target_price: float | None = None,
  alert_triggered: bool = False,
  name: str = '',
  history_path: Path | None = None,
) -> None:
  """Append a price snapshot row to price_history.csv (Excel-compatible UTF-8 BOM)."""
  target_path = history_path or config.HISTORY_FILE
  file_exists = target_path.exists() and target_path.stat().st_size > 0
  with target_path.open('a', newline='', encoding='utf-8-sig') as f:
    writer = csv.DictWriter(f, fieldnames=config.CSV_FIELDS)
    if not file_exists:
      writer.writeheader()
    writer.writerow({
      'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
      'name': name,
      'title': product_details['title'],
      'price_display': product_details['price'],
      'price_numeric': (
        product_details['price_numeric']
        if product_details['price_numeric'] is not None
        else ''
      ),
      'target_price': target_price if target_price is not None else '',
      'alert_triggered': 'YES' if alert_triggered else 'NO',
      'url': product_details['product_url'],
    })
