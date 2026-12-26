import collections
import concurrent.futures as cf
import html
import json
import re
import threading
import time
from datetime import UTC, datetime
from urllib.parse import urlsplit

import requests

thread = threading.local()
locks = collections.defaultdict(threading.Lock)
after = {}


def fetch(url, payload=None, raw=False):
    h = urlsplit(url).hostname
    with locks[h]:
        delay = after.get(h, 0) - time.time()
        if delay > 5:
            raise ValueError("Rate limit cooldown")
        time.sleep(max(0, delay))
        after[h] = time.time() + 0.65
    if not hasattr(thread, "client"):
        thread.client = requests.Session()
    r = thread.client.request(
        "GET" if payload is None else "POST",
        url,
        json=payload,
        timeout=18,
        headers={"User-Agent": "PerceptionInternshipsBoard/1.0"},
    )
    if r.status_code == 429:
        delay = r.headers.get("Retry-After", "")
        after[h] = time.time() + max(60, int(delay) if delay.isdigit() else 180)
        raise ValueError("Rate limited")
    r.raise_for_status()
    return r.text if raw else r.json()


def discover(report):
    boards = {}

    def add(url, name=""):
        p = urlsplit(html.unescape(url))
        parts = p.path.strip("/").split("/")
        h = p.hostname or ""
        kind = {
            "boards.greenhouse.io": "GH",
            "job-boards.greenhouse.io": "GH",
            "jobs.lever.co": "Lever",
            "jobs.ashbyhq.com": "Ashby",
            "jobs.smartrecruiters.com": "Smart",
        }.get(h)
        key = parts[0]
        if re.fullmatch(r"[\w-]+\.wd\d+\.myworkdayjobs\.com", h):
            kind = "Workday"
            key = (
                h
                + "/"
                + parts[
                    1
                    if re.fullmatch("[a-z]{2}-[A-Z]{2}", parts[0]) and len(parts) > 1
                    else 0
                ]
            )
        if (
            kind
            and re.fullmatch(r"[\w.-]+(?:/[\w.-]+)?", key)
            and ".." not in key
            and key not in ("embed", "jobs", "job")
        ):
            boards.setdefault(kind + ":" + key, name or key.split(".")[0])

    for repo, path in [
        ("SimplifyJobs", "dev/.github/scripts/listings.json"),
        ("vanshb03", "main/README.md"),
    ]:
        try:
            url = f"https://raw.githubusercontent.com/{repo}/Summer2027-Internships/{path}"
            if repo == "SimplifyJobs":
                for row in fetch(url):
                    if row["category"] in ("Hardware", "AI/ML/Data") or re.search(
                        "robot|vision|perception|autonom|embedded|imaging|drone",
                        row["title"] + row["company_name"],
                        re.IGNORECASE,
                    ):
                        add(row["url"], row["company_name"])
            else:
                for link in re.findall(r'https://[^" <>)\s]+', fetch(url, raw=True)):
                    add(link)
            report["GitHub:" + repo] = dict(ok=True, name=repo)
        except Exception as e:
            report["GitHub:" + repo] = dict(ok=False, name=repo, error=str(e)[:150])
    for kind, keys in {
        "GH": "andurilindustries appliedintuition skydio zipline figureai covariant robustai carbonrobotics dexterity torcrobotics aurorainnovation waymo nuro dustyrobotics intrinsic sanas verkada isomorphiclabs neocis planetlabs spacex shieldai symbotic fordav gatikai Kodiak stryker zoox waabi ouster serverobotics clearpathrobotics bostondynamics",
        "Lever": "zoox waabi skydio shieldai dexterity plusai ANYbotics agile-robots maymobility autonomous-solutions",
        "Ashby": "physicalintelligence fieldai figure Apptronik 1x robotics SkildAI wayve geometricintelligence sanctuaryai cartesian AgilityRobotics",
        "Smart": "Intuitive BoschGroup WesternDigital UniversalRobots",
        "Workday": "nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite amd.wd1.myworkdayjobs.com/AMD asml.wd3.myworkdayjobs.com/ASML br.wd3.myworkdayjobs.com/External",
    }.items():
        for key in keys.split():
            boards.setdefault(kind + ":" + key, key.split(".")[0])
    boards["Careers:Amazon"] = "Amazon"
    return boards


intern = r"\b(?:intern(?:ship|ships|s)?|co[- ]?op|stage|praktikum|working student|stagiaire|trainee)\b"


def scan(item):
    code, name = item
    kind, k = code.split(":")
    rows = []

    def emit(title, loc, url, body, date="", pay=""):
        if re.search(intern, title, re.IGNORECASE) and url.startswith("https://"):
            rows.append([name, title, loc, url, body, date, pay])

    state = dict(name=name, ok=True)
    try:
        if kind == "GH":
            base = f"https://boards-api.greenhouse.io/v1/boards/{k}"
            data = fetch(base + "/jobs")
            for j in data["jobs"]:
                if re.search(intern, j["title"], re.IGNORECASE):
                    rows.append(
                        [
                            name,
                            j["title"],
                            j["location"]["name"],
                            j["absolute_url"],
                            "",
                            j.get("first_published", ""),
                            "",
                            base + "/jobs/" + str(j["id"]),
                        ]
                    )
        if kind == "Lever":
            for j in fetch(f"https://api.lever.co/v0/postings/{k}?mode=json"):
                emit(
                    j["text"],
                    j["categories"].get("location", ""),
                    j["hostedUrl"],
                    j["descriptionPlain"]
                    + " "
                    + " ".join(l["content"] for l in j.get("lists", []))
                    + " "
                    + j.get("additionalPlain", ""),
                    datetime.fromtimestamp(j["createdAt"] / 1000, UTC).isoformat()
                    if j.get("createdAt")
                    else "",
                    j.get("salaryDescriptionPlain", ""),
                )
        if kind == "Ashby":
            for j in fetch(
                f"https://api.ashbyhq.com/posting-api/job-board/{k}?includeCompensation=true"
            )["jobs"]:
                emit(
                    j["title"],
                    j["location"],
                    j["jobUrl"],
                    j["descriptionPlain"],
                    j["publishedAt"],
                    (j.get("compensation") or {}).get("compensationTierSummary", ""),
                )
        if kind == "Smart":
            base = f"https://api.smartrecruiters.com/v1/companies/{k}/postings"
            for j in fetch(base + "?q=intern&limit=100")["content"]:
                l = j["location"]
                rows.append(
                    [
                        name,
                        j["name"],
                        ", ".join(
                            filter(
                                None, [l.get("city"), l.get("region"), l.get("country")]
                            )
                        ),
                        f"https://jobs.smartrecruiters.com/{k}/{j['id']}",
                        "",
                        j.get("releasedDate", ""),
                        "",
                        base + "/" + j["id"],
                    ]
                )
        if kind == "Workday":
            h, s = k.split("/")
            base = "https://" + h + "/wday/cxs/" + h.split(".")[0] + "/" + s
            for offset in range(0, 100, 20):
                page = fetch(
                    base + "/jobs",
                    dict(
                        searchText="intern", limit=20, offset=offset, appliedFacets={}
                    ),
                )["jobPostings"]
                for j in page:
                    if re.search(intern, j["title"], re.IGNORECASE):
                        path = j["externalPath"]
                        rows.append(
                            [
                                name,
                                j["title"],
                                j.get("locationsText", ""),
                                "https://" + k + path,
                                "",
                                "",
                                "",
                                base + path,
                            ]
                        )
                if len(page) < 20:
                    break
        if kind == "Careers":
            for j in fetch(
                "https://www.amazon.jobs/en/search.json?base_query=computer%20vision%20intern&result_limit=100"
            )["jobs"]:
                emit(
                    j["title"],
                    j["location"],
                    "https://www.amazon.jobs" + j["job_path"],
                    j["description"] + " " + j["basic_qualifications"],
                    j.get("posted_date", ""),
                )
    except Exception as e:
        state.update(ok=False, error=str(e)[:160])
    state["candidates"] = len(rows)
    return code, state, rows


def relevant(title):
    return re.search(intern, title, re.IGNORECASE) and re.search(
        r"vision|perception|sensor|imag|robot|engineer|software|research|learning|autonom|simulat|3d|ai\b|algorithm|validation|scientist|technical|camera|lidar|radar|computer|embedded|deep|artificial|optical|r&d|data science|inspection",
        title,
        re.IGNORECASE,
    )


def detail(row):
    if len(row) == 8:
        uri = row[7]
        data = fetch(uri)
        if "greenhouse.io" in uri:
            row[4] = data["content"]
        elif "smartrecruiters" in uri:
            row[4] = " ".join(
                v.get("text", "") for v in data["jobAd"]["sections"].values()
            )
            row[3] = data.get("postingUrl") or row[3]
        else:
            d = data["jobPostingInfo"]
            row[4] = d["jobDescription"]
            row[5] = d.get("startDate", "")
            row[2] = (
                ", ".join(
                    filter(
                        None, [d.get("location")] + (d.get("additionalLocations") or [])
                    )
                )
                or row[2]
            )
    if not row[4]:
        raise ValueError("No description")
    return row[:7]


def collect():
    report = {}
    boards = discover(report)
    print("Boards", len(boards), report, flush=True)
    tasks = []
    with cf.ThreadPoolExecutor(20) as pool:
        for n, f in enumerate(
            cf.as_completed([pool.submit(scan, item) for item in boards.items()]), 1
        ):
            if n % 200 == 0:
                print(n, "boards checked", flush=True)
            code, state, rows = f.result()
            report[code] = state
            state["read"] = 0
            for row in rows:
                if relevant(row[1]):
                    tasks.append((code, row))
    print(
        "Board responses",
        sum(v["ok"] for v in report.values()),
        "details",
        len(tasks),
        flush=True,
    )
    output = []
    with cf.ThreadPoolExecutor(20) as pool:
        futures = {pool.submit(detail, r): c for c, r in tasks}
        for n, f in enumerate(cf.as_completed(futures), 1):
            if n % 500 == 0:
                print(n, "details checked", flush=True)
            c = futures[f]
            try:
                output.append([c, f.result()])
                report[c]["read"] += 1
            except Exception as e:
                report[c].update(ok=False, error="Detail: " + str(e)[:130])
    return report, output


if __name__ == "__main__":
    json.dump(collect(), open("raw.json", "w"))
