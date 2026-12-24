import argparse

from tracker import config
from tracker.runner import (
  add_to_watchlist,
  check_watchlist,
  evaluate_and_record,
  print_tracker_status,
  run_background_loop,
  setup_serpapi,
  setup_telegram,
  start_background_tracker,
  stop_background_tracker,
  test_telegram,
)
from tracker.scraper import get_product_details


def main() -> None:
  """CLI entrypoint for the Amazon price tracker."""
  parser = argparse.ArgumentParser(
    description='Amazon price tracker with CSV history and Telegram price-drop alerts.'
  )
  parser.add_argument('--add', action='store_true', help='Add a product to watchlist.json')
  parser.add_argument('--url', help='Check a single product URL instead of watchlist.json')
  parser.add_argument('--target', type=float, help='Optional target price when using --url')
  parser.add_argument(
    '--loop',
    type=float,
    metavar='MINUTES',
    help='Keep running and re-check the watchlist every N minutes',
  )
  parser.add_argument(
    '--headless',
    action='store_true',
    help='Redirect output to tracker.log (used automatically by --start)',
  )
  parser.add_argument(
    '--start',
    action='store_true',
    help='Start the tracker silently in the background',
  )
  parser.add_argument(
    '--stop',
    action='store_true',
    help='Stop the background tracker',
  )
  parser.add_argument(
    '--status',
    action='store_true',
    help='Check whether the background tracker is running',
  )
  parser.add_argument(
    '--interval',
    type=float,
    default=config.DEFAULT_INTERVAL_MINUTES,
    metavar='MINUTES',
    help=f'Check interval in minutes for --start (default: {config.DEFAULT_INTERVAL_MINUTES})',
  )
  parser.add_argument(
    '--setup-serpapi',
    action='store_true',
    help='Configure your SerpApi API key in serpapi_config.json',
  )
  parser.add_argument(
    '--setup-telegram',
    action='store_true',
    help='Configure your Telegram bot token and chat ID',
  )
  parser.add_argument(
    '--test-telegram',
    action='store_true',
    help='Send a test notification to Telegram',
  )
  args = parser.parse_args()

  if args.setup_serpapi:
    setup_serpapi()
    return

  if args.setup_telegram:
    setup_telegram()
    return

  if args.test_telegram:
    test_telegram()
    return

  if args.start:
    start_background_tracker(interval_minutes=args.interval)
    return

  if args.stop:
    stop_background_tracker()
    return

  if args.status:
    print_tracker_status()
    return

  if args.add:
    add_to_watchlist()
    return

  if args.url:
    details = get_product_details(args.url.strip())
    if details:
      evaluate_and_record(details, target_price=args.target, respect_cooldown=False)
      print(f'Price history saved to: {config.EXCEL_HISTORY_FILE}')
    return

  if args.loop:
    run_background_loop(interval_minutes=args.loop, headless=args.headless)
  else:
    check_watchlist()


if __name__ == '__main__':
  main()
