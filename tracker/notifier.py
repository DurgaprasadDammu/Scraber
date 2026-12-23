import base64
from datetime import datetime
import os
from pathlib import Path
import subprocess
import requests

from tracker import config
from tracker.storage import load_telegram_config


def append_alert_log(
  title: str,
  message: str,
  alerts_log_path: Path | None = None,
) -> None:
  """Append an alert entry to alerts.log."""
  log_path = alerts_log_path or config.ALERTS_LOG_FILE
  timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
  with log_path.open('a', encoding='utf-8') as f:
    f.write(f'[{timestamp}] {title} | {message}\n')


def get_telegram_credentials(config_path: Path | None = None) -> tuple[str, str]:
  """Resolve Telegram bot token and chat ID from env vars or telegram_config.json."""
  cfg = load_telegram_config(config_path)
  token = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip() or cfg.get('bot_token', '').strip()
  chat_id = os.environ.get('TELEGRAM_CHAT_ID', '').strip() or str(cfg.get('chat_id', '')).strip()
  return token, chat_id


def send_telegram_message(
  message: str,
  config_path: Path | None = None,
) -> bool:
  """Send a Telegram message using the official Bot API."""
  token, chat_id = get_telegram_credentials(config_path)
  if not token or not chat_id:
    print('Telegram is not configured yet. Run with --setup-telegram or edit telegram_config.json.')
    return False

  api_url = f'https://api.telegram.org/bot{token}/sendMessage'
  try:
    response = requests.post(
      api_url,
      json={
        'chat_id': chat_id,
        'text': message,
        'disable_web_page_preview': False,
      },
      timeout=15,
    )
    response.raise_for_status()
    return True
  except Exception as e:
    print(f'Failed to send Telegram alert: {e}')
    return False


def send_windows_notification(title: str, message: str) -> None:
  """Show a non-blocking Windows tray balloon notification."""
  ps_title = title.replace("'", "''")
  ps_message = message.replace("'", "''")
  ps_script = (
    'Add-Type -AssemblyName System.Windows.Forms; '
    '$n = New-Object System.Windows.Forms.NotifyIcon; '
    '$n.Icon = [System.Drawing.SystemIcons]::Information; '
    '$n.Visible = $true; '
    f"$n.ShowBalloonTip(8000, '{ps_title}', '{ps_message}', "
    '[System.Windows.Forms.ToolTipIcon]::Info); '
    'Start-Sleep -Seconds 9; '
    '$n.Dispose()'
  )
  encoded = base64.b64encode(ps_script.encode('utf-16le')).decode('ascii')
  try:
    subprocess.Popen(
      ['powershell', '-NoProfile', '-WindowStyle', 'Hidden', '-EncodedCommand', encoded],
      stdout=subprocess.DEVNULL,
      stderr=subprocess.DEVNULL,
    )
  except Exception:
    pass


def notify_price_drop(
  product_details: dict,
  target_price: float,
  name: str = '',
) -> bool:
  """Log a price drop alert and deliver Telegram + Windows notifications."""
  label = name or product_details['title'][:60]
  summary = (
    f"{label} dropped to {product_details['price']} "
    f'(target: {target_price:,.2f})'
  )
  append_alert_log('Price Drop Alert', f"{summary} | {product_details['product_url']}")

  telegram_text = (
    'Amazon Price Drop Alert!\n\n'
    f'Product: {label}\n'
    f"Current Price: {product_details['price']}\n"
    f'Your Target: {target_price:,.2f}\n'
    f"Link: {product_details['product_url']}"
  )
  sent_telegram = send_telegram_message(telegram_text)
  send_windows_notification('Amazon Price Drop Alert!', summary)
  return sent_telegram
