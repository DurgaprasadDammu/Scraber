import textwrap


def display_product_details(
  product_details: dict | None,
  target_price: float | None = None,
  alert_triggered: bool = False,
) -> None:
  """Print scraped product details in a structured, readable layout."""
  if not product_details:
    return

  line = '=' * 68
  wrapped_title = textwrap.fill(
    product_details['title'],
    width=68,
    initial_indent='Title  : ',
    subsequent_indent='         ',
  )
  print(f'\n{line}')
  print('PRODUCT DETAILS'.center(68))
  print(line)
  print(wrapped_title)
  print(f"Price  : {product_details['price']}")
  if target_price is not None:
    status = 'PRICE DROP ALERT!' if alert_triggered else 'Above target'
    print(f'Target : {target_price:,.2f} ({status})')
  print(f"URL    : {product_details['product_url']}")
  print(f'{line}\n')
