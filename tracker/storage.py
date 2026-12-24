import csv
from datetime import datetime
import json
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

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


def _parse_optional_float(value: Any) -> float | None:
  """Convert a CSV numeric field into a float if non-empty."""
  if value is None or value == '':
    return None
  try:
    return float(value)
  except (TypeError, ValueError):
    return None


def export_history_to_excel(
  csv_path: Path | None = None,
  excel_path: Path | None = None,
) -> bool:
  """Build a styled Excel workbook (price_history.xlsx) from price_history.csv."""
  source_csv = csv_path or config.HISTORY_FILE
  target_excel = excel_path or config.EXCEL_HISTORY_FILE
  if not source_csv.exists():
    return False

  with source_csv.open('r', newline='', encoding='utf-8-sig') as f:
    rows = list(csv.DictReader(f))

  wb = Workbook()
  ws = wb.active
  ws.title = 'Price History'

  headers = [
    'Date & Time',
    'Product',
    'Price',
    'Target Price',
    'Alert Sent',
    'Amazon Link',
    'Full Title',
  ]
  widths = [20, 24, 15, 15, 12, 38, 48]

  header_fill = PatternFill(start_color='1F4E78', end_color='1F4E78', fill_type='solid')
  header_font = Font(name='Calibri', size=11, bold=True, color='FFFFFF')
  stripe_fill = PatternFill(start_color='F7F9FC', end_color='F7F9FC', fill_type='solid')
  alert_yes_fill = PatternFill(start_color='E2EFDA', end_color='E2EFDA', fill_type='solid')
  alert_yes_font = Font(name='Calibri', size=11, bold=True, color='274E13')
  alert_no_font = Font(name='Calibri', size=11, color='595959')
  link_font = Font(name='Calibri', size=11, color='0563C1', underline='single')
  body_font = Font(name='Calibri', size=11)
  thin_side = Side(style='thin', color='D9E1F2')
  cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

  ws.append(headers)
  ws.row_dimensions[1].height = 24
  for col_idx, width in enumerate(widths, start=1):
    cell = ws.cell(row=1, column=col_idx)
    cell.fill = header_fill
    cell.font = header_font
    cell.alignment = Alignment(horizontal='center', vertical='center')
    cell.border = cell_border
    ws.column_dimensions[get_column_letter(col_idx)].width = width

  for row_idx, row in enumerate(rows, start=2):
    price_val = _parse_optional_float(row.get('price_numeric'))
    target_val = _parse_optional_float(row.get('target_price'))
    alert_flag = (row.get('alert_triggered') or 'NO').strip().upper()
    url = (row.get('url') or '').strip()

    ws.append([
      row.get('date', ''),
      row.get('name') or 'Amazon Product',
      price_val if price_val is not None else row.get('price_display', ''),
      target_val if target_val is not None else '',
      alert_flag,
      url,
      row.get('title', ''),
    ])

    is_striped = row_idx % 2 == 1
    for col_idx in range(1, len(headers) + 1):
      cell = ws.cell(row=row_idx, column=col_idx)
      cell.font = body_font
      cell.border = cell_border
      if is_striped:
        cell.fill = stripe_fill

      if col_idx in (1, 5):
        cell.alignment = Alignment(horizontal='center', vertical='center')
      elif col_idx in (3, 4):
        cell.alignment = Alignment(horizontal='right', vertical='center')
        if isinstance(cell.value, (int, float)):
          cell.number_format = '₹#,##0.00'
      elif col_idx == 7:
        cell.alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)
      else:
        cell.alignment = Alignment(horizontal='left', vertical='center')

    alert_cell = ws.cell(row=row_idx, column=5)
    if alert_flag == 'YES':
      alert_cell.fill = alert_yes_fill
      alert_cell.font = alert_yes_font
    else:
      alert_cell.font = alert_no_font

    link_cell = ws.cell(row=row_idx, column=6)
    if url:
      link_cell.hyperlink = url
      link_cell.font = link_font

  ws.freeze_panes = 'A2'
  ws.auto_filter.ref = f'A1:G{max(1, len(rows) + 1)}'

  try:
    wb.save(target_excel)
    return True
  except PermissionError:
    print(f'Note: Close {target_excel.name} in Excel so it can be updated.')
    return False


def log_price_history(
  product_details: dict,
  target_price: float | None = None,
  alert_triggered: bool = False,
  name: str = '',
  history_path: Path | None = None,
  excel_path: Path | None = None,
) -> None:
  """Append a price snapshot row to CSV and refresh the Excel history workbook."""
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

  export_history_to_excel(
    csv_path=target_path,
    excel_path=excel_path or (
      target_path.with_suffix('.xlsx') if history_path else config.EXCEL_HISTORY_FILE
    ),
  )
