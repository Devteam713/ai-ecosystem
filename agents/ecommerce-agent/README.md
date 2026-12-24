# E-commerce Agent

Store math over data **you supply**: product catalog (SKU/price/cost/
stock, duplicate/missing-SKU issues), margin & markup calculator,
price-for-target-margin including fees, inventory low-stock alerts with
suggested reorder quantities, order analytics from CSV (revenue, AOV, top
products, refund rate), and a listing-quality checklist score.
Python 3.12, standard library only; no network.
**No store connection is built or claimed** — nothing reads or changes
Shopify/Amazon/etc., and nothing is ordered automatically. Missing fields
are unavailable with a reason, never invented. Example data is labeled
synthetic everywhere.

## Quick start

```bash
cd ~/workspace/ecommerce-agent
python3 -m ecommerce demo                    # labeled synthetic sample
python3 -m ecommerce catalog   catalog.json  # {products:[{sku,price,cost,stock}]}
python3 -m ecommerce inventory catalog.json
python3 -m ecommerce orders    orders.csv    # order_id,sku,quantity,amount,status
python3 -m ecommerce listing   listing.json
python3 -m ecommerce margin 60 24 --fee-pct 3 --fee-flat 0.30
python3 -m ecommerce price-for-margin 24 50 --fee-pct 3 --fee-flat 0.30
python3 -m unittest discover -s tests -v     # 11 tests
```

JSON on stdout. Exit codes: **0** ok, **2** usage/input error.

## Layout

```
ecommerce/core.py            catalog, margin, pricing, inventory, orders, listing
ecommerce/cli.py             argparse subcommands + demo
ecommerce/langchain_tools.py 3 tools (plain functions if langchain_core absent)
examples/                    synthetic catalog JSON + orders CSV (labeled)
learning.py / LEARNING.md    fleet feedback hook
```

## Demo (real run, synthetic data, 2026-12-24)

4 synthetic products, inventory at cost **2073.00**; margin example
60.00 price / 24.00 cost / 3%+0.30 fees → profit **33.90**, margin
**56.5%**, markup 150%; price for 50% margin incl. fees **51.70**;
2 inventory alerts (low stock + out of stock); orders: revenue **325.00**,
AOV **65.00**, 5 orders, refund rate 16.67%, top SKU SYN-001 (240.00);
listing quality **80%** (missing return_policy, dimensions).
Sample numbers only — not a real store.

## Honest limits / gates

- Real numbers need Erik's catalog/order export. A live store connector
  is a separate, explicitly-approved step with its own credentials.
- Listing score is checklist completeness, not a sales/ranking prediction.
- Refund rate counts rows whose status contains "refund"; revenue
  excludes refunded rows (stated method, adjust upstream if yours differs).

## License

MIT — see LICENSE.
