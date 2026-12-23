import os
from pathlib import Path
import re
from urllib.parse import urlparse
import requests

from tracker import config
from tracker.storage import load_serpapi_config

ASIN_PATTERN = re.compile(r'(?:/dp/|/gp/(?:aw/d|product)/)([A-Z0-9]{10})')


def extract_amazon_asin(url: str) -> str | None:
  """Extract the 10-character Amazon ASIN from a product URL."""
  match = ASIN_PATTERN.search(url)
  return match.group(1) if match else None


def extract_amazon_domain(url: str) -> str:
  """Return the Amazon marketplace domain (e.g. 'amazon.in') for a URL."""
  host = (urlparse(url).hostname or '').lower()
  if host.startswith('www.'):
    host = host[4:]
  if host.startswith('amazon.'):
    return host
  return 'amazon.in'


def clean_amazon_url(url: str) -> str:
  """Shorten Amazon product URLs to their canonical /dp/<ASIN> form when possible."""
  match = re.search(
    r'(https?://[^/]+).*?(?:/dp/|/gp/(?:aw/d|product)/)([A-Z0-9]{10})', url
  )
  if match:
    return f'{match.group(1)}/dp/{match.group(2)}'
  return url


def parse_price(price_text: str) -> float | None:
  """Extract a numeric float from a formatted price string like '₹64,990.00'."""
  cleaned = price_text.replace(',', '')
  match = re.search(r'\d+(?:\.\d+)?', cleaned)
  return float(match.group(0)) if match else None


def get_serpapi_key(config_path: Path | None = None) -> str:
  """Resolve SerpApi API key from SERPAPI_API_KEY env var or serpapi_config.json."""
  cfg = load_serpapi_config(config_path)
  return os.environ.get('SERPAPI_API_KEY', '').strip() or cfg.get('api_key', '').strip()


def _redact_key(message: str, api_key: str) -> str:
  """Avoid leaking the API key in logged request exceptions."""
  return message.replace(api_key, '***') if api_key else message


def get_product_details_via_serpapi(
  product_url: str,
  api_key: str,
) -> dict | None:
  """Fetch product title and price via SerpApi's amazon_product engine."""
  asin = extract_amazon_asin(product_url)
  if not asin:
    print('Could not fetch product details')
    print(f'Failed with exception: Could not extract ASIN from URL: {product_url}')
    return None

  amazon_domain = extract_amazon_domain(product_url)
  params = {
    'engine': 'amazon_product',
    'asin': asin,
    'amazon_domain': amazon_domain,
    'api_key': api_key,
  }

  try:
    response = requests.get(config.SERPAPI_ENDPOINT, params=params, timeout=30)
    response.raise_for_status()
    payload = response.json()

    if payload.get('error'):
      raise ValueError(f"SerpApi error: {payload['error']}")

    product_results = payload.get('product_results') or {}
    title = (product_results.get('title') or '').strip()
    raw_price = product_results.get('price')
    extracted_price = product_results.get('extracted_price')

    if not title:
      raise ValueError('Product title missing in SerpApi response')

    if raw_price is None and extracted_price is None:
      availability = product_results.get('availability')
      if isinstance(availability, dict):
        avail_text = (availability.get('raw') or '').strip()
      else:
        avail_text = str(availability or '').strip()
      if avail_text and 'unavailable' in avail_text.lower():
        raise ValueError(f'Product is currently unavailable ({avail_text})')
      raise ValueError('Product price missing in SerpApi response')

    if raw_price is not None:
      price_display = str(raw_price).strip()
    else:
      currency_prefix = '₹' if amazon_domain == 'amazon.in' else ''
      price_display = f'{currency_prefix}{float(extracted_price):,.2f}'

    if extracted_price is not None:
      price_numeric = float(extracted_price)
    else:
      price_numeric = parse_price(price_display)

    return {
      'title': title,
      'price': price_display,
      'price_numeric': price_numeric,
      'product_url': clean_amazon_url(product_url),
    }
  except Exception as e:
    print('Could not fetch product details')
    print(f'Failed with exception: {_redact_key(str(e), api_key)}')
    return None


def get_product_details(product_url: str) -> dict | None:
  """Fetch a product's title, price, and canonical URL using SerpApi."""
  api_key = get_serpapi_key()
  if not api_key:
    print(
      'SerpApi is not configured yet. '
      'Run with --setup-serpapi or edit serpapi_config.json.'
    )
    return None

  return get_product_details_via_serpapi(product_url, api_key)
