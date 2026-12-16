# Federal supply opportunity finder

A free, screened list of open federal solicitations for ordinary commercial supplies, rebuilt every day
from the SAM.gov Contract Opportunities public data extract published by the U.S. General Services Administration.

Live site: https://existhq.github.io/federal-supply-finder/

- `make.py` downloads the public extract, screens it (`screen/screen.json`: commercial supply categories only;
  services, weapons, controlled and export-restricted items excluded) and builds the static site into `site/dist`.
- `.github/workflows/publish.yml` runs it daily and publishes to the `gh-pages` branch.

This repository holds only the public website. It contains no accounts, keys or personal data.

Browse by category: https://existhq.github.io/federal-supply-finder/categories.html ·
Free daily feed: https://existhq.github.io/federal-supply-finder/feed.xml
