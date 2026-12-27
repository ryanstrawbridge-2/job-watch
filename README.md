# Job Watch

A phone app listing every new engineering job and internship at ~180 Seattle-area
companies, energy and aerospace first. GitHub Actions checks the boards twice a day
(`.github/workflows/watch.yml`), commits `docs/jobs.json`, and GitHub Pages serves the
app from `docs/`. Open the Pages link in Safari on iPhone, then Share > Add to Home Screen.

- `companies.json`: companies with readable job boards (`companies`), careers pages
  watched for any change (`manual`), and the title/location filters.
- `watch.py`: fetchers for Greenhouse, Ashby, Lever, Workday, SmartRecruiters, Workable,
  Eightfold, Oracle, UKG, Breezy, Rippling, Gem, ADP, Phenom, Radancy, DirectEmployers, Adzuna,
  Amazon and a JSON feed. Workday boards are searched with their own Seattle-area location filter.
- `geo.py`: miles from downtown Seattle for Washington place names.
- `data/seen.json`: history (first-seen and last-seen dates, page snapshots, per-board status).
- `tests/`: unit tests for the filters, levels, distance and match score:
  `python3 -m unittest discover -s tests`. They run on GitHub on every push (`tests.yml`),
  separately from the board checks so a failing test never stops the data.

Run locally: `python3 watch.py --dry-run`. Run in the cloud now: Actions tab > Check job
boards > Run workflow.

What counts: any title with "engineer"/"engineering", plus engineering internships and
co-ops; not senior/staff/principal/lead/manager, III+ or 3+ years, software, IT, data,
technician or sales. At least one site must be within 50 miles of Seattle (straight line).
Each role gets a level (internship, entry, mid, not stated) and a distance for the app's filters.

The app (`docs/index.html`) has LinkedIn-style filters: date found, experience level,
engineering type, industry, distance and company, plus sort, saved/hidden roles, a "new since
your last visit" count and grouping of the same role posted in several cities.

Civil, structural and electrical roles are dropped unless the title also names a
mechanical-side field (`off_field` and `keep_field` in `companies.json`). Boards marked
`blocked` (Workday sites behind a Cloudflare bot check) are not fetched; there is no
workaround on purpose, and the statewide feeds fill in what they can.

Match score: `profile` in `companies.json` sets the points per field word in the title
(capped), industry, level, distance and preferred companies, and penalties for IT or
field-service titles. Each role gets a 0-100 score and a reason such as "Strong:
propulsion, aerospace company, entry level". It reads only the title, so treat it as a
sort order, not a verdict. Sort by Best match in the app to see it.

Saved tab: each saved role has a status (Saved, Applied, Interviewing, Offer, Rejected,
Archived) and notes, kept on the phone with a copy of the role so it stays listed after
the posting closes. Export CSV writes them all to a spreadsheet file.

Companies tab > Board status: each board's last check, last success, postings read,
matches and error, plus the next scheduled run and a link to run it now on GitHub.

Blocked companies: the Fantastic.jobs feed on Apify (`apify` in `watch.py`, secret
`APIFY_TOKEN`) looks up companies whose boards refuse automated requests. Each job costs
credit (1.2 cents on the free plan, $5 a month), so it asks once a day for new roles and
every 13 days for the full list of open ones. Limits are in `companies.json`.
