# Commodity price widgets

Embeddable commodity price cards in our own design. They update automatically from free, trusted sources, with no API keys, no servers and no running costs.

| Data | Source | Licence | How fresh |
|---|---|---|---|
| Brent, WTI, Henry Hub gas | U.S. Energy Information Administration (EIA), daily spot prices | Public domain (cite "U.S. EIA") | Daily close, usually 1 business day behind |
| Gold, silver, platinum, copper, aluminium, nickel, zinc, tin, iron ore, European gas, Japan LNG, coal, wheat, maize, soybeans, palm oil, coffee, cocoa, sugar, cotton, rubber, urea | World Bank Commodity Price Data ("Pink Sheet") | CC BY 4.0 (attribution shown on every widget) | Monthly average, published on the 2nd business day of each month |

Each widget shows its source, date, and whether the figure is a daily close or a monthly average.

## How it works

```
GitHub Action (twice a day)  ->  scripts/update_data.py  ->  docs/data.json
                                                              |
GitHub Pages serves docs/  ->  widget.html?c=brent  ->  iframe on a Valona dashboard
```

* `scripts/update_data.py` downloads the EIA and World Bank files and checks them: enough points, recent dates, and every expected column present. If anything looks wrong it keeps the previous `data.json` and fails the run, and GitHub then emails the repository owner. Bad numbers are never published.
* `docs/widget.html` is the card. It reloads `data.json` every 30 minutes, so open dashboards stay current.
* `docs/index.html` is the builder: preview a widget, set the look, and copy its iframe code.

## Setup (about 15 minutes, one time)

1. **Create a GitHub repository**, e.g. `commodity-widgets`, under a Valona GitHub organisation or account. It must be **public** for free GitHub Pages (the data is public anyway).
2. **Upload everything in this folder**, keeping the folder structure. This includes the hidden `.github/workflows/update-data.yml` file. The "Add file > Upload files" page accepts dragged-in folders.
3. **Turn on GitHub Pages**: Settings > Pages > Source "Deploy from a branch" > Branch `main`, folder `/docs` > Save. After a minute or two the site is live at
   `https://<account>.github.io/commodity-widgets/`
4. **Allow the update job to save data**: Settings > Actions > General > Workflow permissions > "Read and write permissions" > Save.
5. **Run it once**: Actions tab > "Update commodity prices" > Run workflow. From then on it runs by itself at 06:17 and 18:17 UTC.
6. **Ask Valona Customer Support to whitelist the domain** `<account>.github.io` for iframes on each platform that will show widgets. This is done once per platform. You can use the message below.
7. Open `https://<account>.github.io/commodity-widgets/`, pick a commodity, click **Copy embed code**, and paste it into a dashboard HTML widget.

### Message for Customer Support

> Hi, could you please add `<account>.github.io` to the iframe whitelist on `<platform>.valona.app`? We're embedding commodity price widgets (our own design, data from the U.S. EIA and World Bank) as iframes on dashboards. They're static pages with no login or tracking. Thanks!

## Widget options (URL parameters)

| Parameter | Values | Default |
|---|---|---|
| `c` | one id (`brent`), or several separated by commas for a list (`brent,wti,gold`) | `brent` |
| `theme` | `light`, `dark` | `light` |
| `size` | `std`, `compact` | `std` |
| `accent` | hex colour without `#`, e.g. `0f3b4c` | `e0a526` |
| `trend` | `0` hides the trend line | shown |

Ids: brent, wti, henryhub, gold, silver, platinum, copper, aluminium, nickel, zinc, tin, ironore, eugas, lng, coal, wheat, maize, soybeans, palmoil, coffee, cocoa, sugar, cotton, rubber, urea.

## Adding a commodity

Add a line to the `WB` list in `scripts/update_data.py`, using the column name exactly as it appears in the World Bank "Monthly Prices" sheet. About 70 commodities are available. Commit the change; the next run includes it.

## Good to know

* **Not real-time.** Free official sources don't publish live exchange prices. Live LME, CME or ICE prices need a paid licence (e.g. Trading Economics' API). The widget page can be switched to such a feed later without changing any embed codes.
* **EIA daily spot prices** are republished by EIA with permission from third-party providers. EIA data is generally public domain, but if a client-facing use is large or high-profile, a quick confirmation email to EIA (InfoCtr@eia.gov) is a sensible precaution.
* **GitHub turns off scheduled jobs** in a repository with no activity for 60 days. The daily data commits normally count as activity. If the widgets ever stop updating, check the Actions tab and re-enable the workflow.
