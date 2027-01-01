# Teacher Jobs Tracker
Chemistry, physics and science teaching jobs: on-site in Riyadh, online in Saudi Arabia and the Gulf.
- `scraper.py` checks public pages (LinkedIn, Bayt, TES, Teach Away, public Telegram channels) every 30 minutes through GitHub Actions.
- Results: `docs/jobs.json`, shown by `docs/index.html` on GitHub Pages.
- New jobs open an issue assigned to the owner, so GitHub emails the alert. No passwords are stored.
