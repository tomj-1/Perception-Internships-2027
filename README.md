# Fieldview

A public Summer 2027 internship dashboard. The static site contains only the public snapshot. Application choices and the previous visit timestamp live in browser localStorage on the Pages origin. Other scripts on that origin could access them. Clearing browser data removes them.

## Pipeline

Python 3.13, requests, and GitHub Actions. Install with `pip install -r requirements.txt`, run `python -m unittest`, then `python tracker.py`. Serve with `python -m http.server 8000 --bind 127.0.0.1 --directory site`. The optional browser_test.py uses Playwright with Edge and isolated test data.

Discovery reads links from [SimplifyJobs](https://github.com/SimplifyJobs/Summer2027-Internships) and [Vansh](https://github.com/vanshb03/Summer2027-Internships). It combines recognized board identifiers with seed candidates, including unverified identifiers. No upstream job descriptions are published. Candidates can include universities, agencies, unrelated employers and duplicate labels. A successful source means a readable endpoint, not an endorsement or independently verified corporate identity.

Each refresh reads public board feeds. Workday searches the first 100 intern results, SmartRecruiters and Amazon request up to 100. The first pass uses internship and technical title terms for detail requests. The second requires perception terminology in the body. Non-English listings, generic titles and unsupported careers systems may be missed. Score starts at 40, adds 20 for season, 10 for undergraduate language, 10 for title fit and 5 per matching skill, capped at 100. These are heuristics. Compensation snippets may reflect other benefits. Check original listings.

A stable URL identifies a posting. Two successful scans without a match mark it expired. An outage leaves prior results unconfirmed. The site reports partial results if a detail request fails. Each host is throttled and HTTP 429 triggers backoff. Remove disallowed sources before operating if their terms change.

## Cloud

Use a public GitHub repository on the main branch with Pages set to GitHub Actions. Run Refresh internships manually for the first deployment. Subsequent runs are scheduled at minute 23 every six hours UTC and can be delayed by GitHub. Review Actions for failed runs. GitHub may disable schedules on inactive repositories. The workflow commits its public snapshot to main.

Optional Discord notifications use a repository Actions secret named DISCORD_WEBHOOK_URL. Set it with `gh secret set DISCORD_WEBHOOK_URL` at the private prompt. The first configured run sends active matches, then only previously unsent IDs. Partial delivery receipts are persisted on ordinary failures. No employer contact or submission is implemented.
