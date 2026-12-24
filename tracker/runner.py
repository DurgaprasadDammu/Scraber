import ctypes
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys
import time

from tracker import config
from tracker.display import display_product_details
from tracker.notifier import notify_price_drop, send_telegram_message
from tracker.scraper import clean_amazon_url, get_product_details, parse_price
from tracker.storage import (
  load_alert_state,
  load_watchlist,
  log_price_history,
  save_alert_state,
  save_serpapi_config,
  save_telegram_config,
  save_watchlist,
)

PROCESS_TERMINATE = 0x0001
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
STILL_ACTIVE = 259


def is_process_alive(pid: int) -> bool:
  """Return True if a Windows process with the given PID is still running."""
  if pid <= 0:
    return False
  handle = ctypes.windll.kernel32.OpenProcess(
    PROCESS_QUERY_LIMITED_INFORMATION, False, pid
  )
  if not handle:
    return False
  try:
    exit_code = ctypes.c_ulong()
    if ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
      return exit_code.value == STILL_ACTIVE
    return False
  finally:
    ctypes.windll.kernel32.CloseHandle(handle)


def get_tracker_status(pid_path: Path | None = None) -> tuple[bool, int | None]:
  """Check whether the background tracker is running and return (running, pid)."""
  target_pid_file = pid_path or config.PID_FILE
  if not target_pid_file.exists():
    return False, None
  try:
    pid = int(target_pid_file.read_text(encoding='utf-8').strip())
  except ValueError:
    target_pid_file.unlink(missing_ok=True)
    return False, None

  if is_process_alive(pid):
    return True, pid

  target_pid_file.unlink(missing_ok=True)
  return False, None


def should_send_alert(url: str, numeric_price: float | None, alert_triggered: bool) -> bool:
  """Avoid repeating identical alerts while alerting again on a deeper drop."""
  state = load_alert_state()
  if not alert_triggered or numeric_price is None:
    if url in state:
      del state[url]
      save_alert_state(state)
    return False

  last_alerted_price = state.get(url)
  if last_alerted_price is None or numeric_price < float(last_alerted_price):
    state[url] = numeric_price
    save_alert_state(state)
    return True
  return False


def evaluate_and_record(
  product_details: dict,
  target_price: float | None = None,
  name: str = '',
  notify: bool = True,
  respect_cooldown: bool = True,
) -> bool:
  """Log price history, print details, and trigger an alert if below target."""
  numeric_price = product_details.get('price_numeric')
  alert_triggered = (
    numeric_price is not None
    and target_price is not None
    and numeric_price <= target_price
  )

  display_product_details(
    product_details,
    target_price=target_price,
    alert_triggered=alert_triggered,
  )
  log_price_history(
    product_details,
    target_price=target_price,
    alert_triggered=alert_triggered,
    name=name,
  )

  if alert_triggered and target_price is not None:
    should_notify = (
      should_send_alert(product_details['product_url'], numeric_price, True)
      if respect_cooldown
      else True
    )
    label = name or product_details['title'][:50]
    print(
      f"*** ALERT: {label} dropped to {product_details['price']} "
      f'(target: {target_price:,.2f}) ***\n'
    )
    if notify and should_notify:
      notify_price_drop(product_details, target_price=target_price, name=name)
    elif notify and not should_notify:
      print('(Already alerted at this or lower price; skipping duplicate notification.)\n')
  elif respect_cooldown:
    should_send_alert(product_details['product_url'], numeric_price, False)

  return alert_triggered


def add_to_watchlist() -> None:
  """Prompt the user to add a product URL and target price to watchlist.json."""
  url = clean_amazon_url(input('Enter product URL: ').strip())
  if not url:
    print('No URL entered.')
    return

  name = input('Short name (optional, press Enter to skip): ').strip()
  target_raw = input('Target alert price (e.g. 58000, or Enter for none): ').strip()
  target_price = parse_price(target_raw) if target_raw else None

  items = load_watchlist()
  items.append({'name': name, 'url': url, 'target_price': target_price})
  save_watchlist(items)
  print(f'Added to {config.WATCHLIST_FILE.name}. Total tracked products: {len(items)}')


def setup_telegram() -> None:
  """Interactive setup wizard for Telegram Bot alerts."""
  print('\n--- Telegram Bot Setup ---')
  print('1. Open Telegram and message @BotFather -> send /newbot -> copy the Bot Token.')
  print('2. Message your new bot once, or message @userinfobot to get your numeric Chat ID.\n')
  bot_token = input('Enter Telegram Bot Token: ').strip()
  chat_id = input('Enter your Telegram Chat ID: ').strip()
  if not bot_token or not chat_id:
    print('Setup cancelled: both bot token and chat ID are required.')
    return

  save_telegram_config(bot_token, chat_id)
  print(f'Saved credentials to {config.TELEGRAM_CONFIG_FILE.name}.')
  if send_telegram_message('Amazon Price Tracker connected! You will get alerts here.'):
    print('Test message sent! Check your Telegram on mobile.')
  else:
    print('Saved config, but test message failed. Double-check token/chat ID and that you messaged your bot first.')


def setup_serpapi() -> None:
  """Interactive setup wizard for SerpApi credentials."""
  print('\n--- SerpApi Setup ---')
  print('1. Sign up free at https://serpapi.com/ (250 free requests/month).')
  print('2. Copy your API key from Dashboard -> Your Account -> Api Key.\n')
  api_key = input('Enter SerpApi API Key: ').strip()
  if not api_key:
    print('Setup cancelled: API key is required.')
    return

  save_serpapi_config(api_key)
  print(f'Saved API key to {config.SERPAPI_CONFIG_FILE.name}.')
  print('Run `scrab.py` to test fetching your watchlist, or start `start_tracker.bat` (every 24 hours).')


def test_telegram() -> bool:
  """Send a test Telegram message using the saved configuration."""
  ok = send_telegram_message('Test alert from your Amazon Price Tracker!')
  if ok:
    print('Test Telegram message sent successfully!')
  return ok


def check_watchlist(delay_seconds: float = 2.5) -> None:
  """Check every product in watchlist.json, log history, and trigger alerts."""
  items = load_watchlist()
  if not items:
    print(f'No products found in {config.WATCHLIST_FILE}. Run with --add to add one.')
    return

  print(f'Checking {len(items)} product(s) at {datetime.now():%Y-%m-%d %H:%M:%S}...')
  for idx, item in enumerate(items):
    url = item['url']
    target = item.get('target_price')
    name = item.get('name', '')

    details = get_product_details(url)
    if details:
      evaluate_and_record(details, target_price=target, name=name)

    if idx < len(items) - 1:
      time.sleep(delay_seconds)

  print(f'Price history saved to: {config.EXCEL_HISTORY_FILE}')


def run_background_loop(interval_minutes: float, headless: bool = False) -> None:
  """Run check_watchlist continuously until stopped, recording PID and logs."""
  if interval_minutes <= 0:
    raise ValueError('Interval minutes must be greater than 0')

  log_file = None
  if headless:
    log_file = config.TRACKER_LOG_FILE.open('a', encoding='utf-8', buffering=1)
    sys.stdout = log_file
    sys.stderr = log_file

  config.PID_FILE.write_text(str(os.getpid()), encoding='utf-8')
  print(f'\n[{datetime.now():%Y-%m-%d %H:%M:%S}] Tracker started (PID={os.getpid()}, interval={interval_minutes} min)')
  try:
    while True:
      check_watchlist()
      sys.stdout.flush()
      time.sleep(interval_minutes * 60)
  except KeyboardInterrupt:
    print('Tracker stopped by user.')
  finally:
    config.PID_FILE.unlink(missing_ok=True)
    if log_file:
      log_file.close()


def start_background_tracker(interval_minutes: float = config.DEFAULT_INTERVAL_MINUTES) -> bool:
  """Launch the tracker silently in the background using pythonw.exe."""
  running, existing_pid = get_tracker_status()
  if running:
    print(f'Tracker is already running in the background (PID: {existing_pid}).')
    return False

  python_exe = Path(sys.executable)
  pythonw_exe = python_exe.with_name('pythonw.exe')
  executable = str(pythonw_exe if pythonw_exe.exists() else python_exe)
  script_path = str(config.BASE_DIR / 'scrab.py')

  creationflags = getattr(subprocess, 'DETACHED_PROCESS', 0x00000008) | getattr(
    subprocess, 'CREATE_NEW_PROCESS_GROUP', 0x00000200
  )
  proc = subprocess.Popen(
    [executable, script_path, '--loop', str(interval_minutes), '--headless'],
    cwd=str(config.BASE_DIR),
    stdout=subprocess.DEVNULL,
    stderr=subprocess.DEVNULL,
    stdin=subprocess.DEVNULL,
    creationflags=creationflags,
  )

  # Wait briefly for tracker.pid to confirm startup
  for _ in range(15):
    time.sleep(0.2)
    running, pid = get_tracker_status()
    if running:
      print(f'Background tracker started (PID: {pid}, checking every {interval_minutes:g} min).')
      print(f'Logs: {config.TRACKER_LOG_FILE}')
      return True

  print(f'Launched process (PID: {proc.pid}). Check {config.TRACKER_LOG_FILE} for status.')
  return True


def terminate_process(pid: int) -> bool:
  """Force-terminate a Windows process directly via Win32 API."""
  if pid <= 0:
    return False
  handle = ctypes.windll.kernel32.OpenProcess(PROCESS_TERMINATE, False, pid)
  if not handle:
    return False
  try:
    return bool(ctypes.windll.kernel32.TerminateProcess(handle, 1))
  finally:
    ctypes.windll.kernel32.CloseHandle(handle)


def stop_background_tracker() -> bool:
  """Stop the running background tracker using tracker.pid."""
  running, pid = get_tracker_status()
  if not running or pid is None:
    print('Background tracker is not running.')
    return False

  error_detail = ''
  try:
    result = subprocess.run(
      ['taskkill', '/PID', str(pid), '/T', '/F'],
      capture_output=True,
      text=True,
      timeout=5,
    )
    if result.returncode != 0:
      error_detail = result.stderr.strip() or result.stdout.strip()
  except subprocess.TimeoutExpired:
    error_detail = 'taskkill timed out'
  except OSError as e:
    error_detail = str(e)

  if is_process_alive(pid):
    terminate_process(pid)
    for _ in range(10):
      if not is_process_alive(pid):
        break
      time.sleep(0.1)

  if not is_process_alive(pid):
    config.PID_FILE.unlink(missing_ok=True)
    print(f'Background tracker stopped (PID: {pid}).')
    return True

  print(f'Could not stop PID {pid}: {error_detail or "process is still running"}')
  return False


def print_tracker_status() -> None:
  """Display whether the background tracker is running and recent log activity."""
  running, pid = get_tracker_status()
  if running:
    print(f'Tracker status: RUNNING (PID: {pid})')
  else:
    print('Tracker status: STOPPED')

  if config.TRACKER_LOG_FILE.exists():
    lines = config.TRACKER_LOG_FILE.read_text(encoding='utf-8', errors='replace').splitlines()
    if lines:
      print('\nRecent log lines:')
      for line in lines[-6:]:
        print(f'  {line}')
