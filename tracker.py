import hashlib
import html
import json
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit

import requests

from sources import collect

DB = Path("site/data.json")
topics = r"\b(?:computer vision|machine vision|visual (?:locali[sz]ation|odometry|slam|perception)|(?:3d|embedded|robot|stereo) vision|image (?:processing|segmentation|recognition|analysis|classification)|object (?:detection|tracking|recognition)|sensor fusion|lidar perception|perception (?:systems?|algorithms?|engineer\w*|simulat\w*|validation|model\w*|stack|pipeline\w*)|3d reconstruction|point clouds?|camera calibration|yolo\w*)\b"
states = "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC".replace(
    " ", "|"
)


def plain(desc):
    return " ".join(re.sub("<[^>]*>", " ", html.unescape(html.unescape(desc))).split())


def context(body, match):
    return body[max(0, match.start() - 42) : match.end() + 42].casefold()


def classify(code, row, common=None):
    company, title, loc, url, desc, posted, pay = row
    if not url.startswith("https://") or not urlsplit(url).hostname:
        return
    body = plain(desc)
    text = (title + " " + body).lower()
    strong = re.search(topics + r"|perception|embedded vision", title, re.I)
    match = next(
        (
            m
            for m in re.finditer(topics, body, re.I)
            if strong or not common or common[code, context(body, m)] < 2
        ),
        None,
    )
    if not strong and re.search(
        r"business|operations|mechanical|sourcing|program manager|aviation modeling|body engineering",
        title,
        re.I,
    ):
        return
    if re.search(
        r"\b(?:master|grad intern|graduate intern|doctoral|phd|ph\.d)\b", title, re.I
    ) and not re.search(r"undergrad|bachelor|bs/", title, re.I):
        return
    if re.search(r"\b(?:spring|winter|fall|autumn)\b", title, re.I) and not re.search(
        "summer", title, re.I
    ):
        return
    if not match:
        return
    if re.search(
        r"\b(?:planning|navigation|backend|frontend|web development|marketing|sales|finance|human resources)\b",
        title,
        re.IGNORECASE,
    ) and not re.search(topics + "|perception", title, re.IGNORECASE):
        return
    if re.search(
        r"\bunpaid\b|(?:is|are|be) (?:an )?unpaid|non[- ]paid internship|without compensation|no compensation",
        text,
    ):
        return
    if re.search(
        r"\b(?:ph\.?d\.?|doctoral|master.s|masters|graduate student|mba)\b",
        title,
        re.IGNORECASE,
    ) and not re.search(r"undergrad|bachelor|\bbs\b", title, re.IGNORECASE):
        return
    ug = re.search(r"undergrad|bachelor|\bb\.?s\.?\b|sophomore|baccalaureate", text)
    if not ug and re.search(
        r"\b(?:graduate student|graduate degree|master.s|masters|m\.?s\.?|ph\.?d|doctoral)\b",
        text,
    ):
        return
    if re.search(
        r"(?:must|required to) (?:currently )?(?:be )?(?:pursu\w*|enrolled in) (?:a |an )?(?:master|ph\.?d|graduate|doctoral)",
        text,
    ):
        return
    if (
        re.search(
            r"\b(?:fall|spring|winter|summer) 202[4568]\b|(?:fall|spring|winter) 2027",
            title,
            re.IGNORECASE,
        )
        and "summer 2027" not in text
    ):
        return
    if (
        re.search(r"\b(?:summer 202[456]|202[456] summer)\b", text)
        and "2027" not in text
    ):
        return
    summer = bool(re.search(r"summer(?: of)?[ ,/-]*2027|2027[ /-]*summer", text))
    us = bool(
        re.search(r"\b(?:united states|usa|us|u\.s\.a?)\b", loc, re.IGNORECASE)
        or re.search(r",\s*(?:" + states + r")\b", loc)
    )
    if (
        re.search(
            r"\b(?:San Francisco|New York|Boston|Austin|NYC|SF Bay Area|Los Angeles|San Jose|Sioux Falls|Georgia Virtual|Seattle|Palo Alto|Sunnyvale|San Diego|Mountain View|San Mateo|Milpitas|Santa Clara)\b",
            loc,
            re.I,
        )
        or loc == "LA"
    ):
        us = True
    unknown = loc in ("Lafayette", "Remote - Global")
    region = (
        "US"
        if us
        else (
            "Unknown"
            if unknown
            or not loc
            or re.fullmatch(r"remote|hybrid|\d+ locations?", loc, re.IGNORECASE)
            else "International"
        )
    )
    skills = [
        x
        for x, p in [
            ("YOLO", "yolo"),
            ("ROS 2", r"ros ?2"),
            ("Jetson", "jetson"),
            ("TensorRT", "tensorrt"),
            ("FP16", "fp16"),
            ("Isaac Sim", "isaac sim"),
            ("Multi-camera", r"multi[- ]camera"),
            ("Autonomy", "autonomous vehicle"),
            ("Research", "research"),
        ]
        if re.search(p, text)
    ]
    money = re.finditer(
        r"(?:USD |CAD |[$€£])\s?\d[\d,.]*(?:\s*(?:to|[-–—−])\s*(?:USD |CAD |[$€£])?\s?\d[\d,.]*)?(?:\s*(?:per |/)(?:hour|hr|year|month|week|h))?",
        body,
        re.IGNORECASE,
    )
    money = next(
        (
            m
            for m in money
            if not re.match(
                r"\s*(?:[MBK]\b|million|billion|valuation|in funding)",
                body[m.end() :],
                re.I,
            )
            and re.search(
                r"range|salary|pay|hour|month|week|/hr|/h\b|compensation|stipend|wage|per year",
                body[max(0, m.start() - 60) : m.end() + 45],
                re.I,
            )
        ),
        None,
    )
    comp = ((pay or "") if len(pay or "") < 95 else "") or (
        money.group() + " · verify"
        if money
        else "Paid · rate unclear"
        if re.search(r"paid internship|paid intern\b", text)
        else "Pay unclear"
    )
    flags = []
    if not ug:
        flags.append("Degree unclear")
    if (
        re.search("graduat.{0,40}202[78]|junior or senior|penultimate", text)
        and "2029" not in text
    ):
        flags.append("Check June 2029")
    if ug and not re.search(r"sophomore|2029", text) and not flags:
        flags.append("Undergrad - verify year")
    if region != "US":
        flags.append("Check work permit")
    if "clearance" in text:
        flags.append("Check clearance")
    score = min(
        100,
        40
        + 20 * summer
        + 10 * bool(ug)
        + 10 * bool(re.search(topics + "|perception", title, re.IGNORECASE))
        + 5 * len(skills),
    )
    from urllib.parse import parse_qs

    parsed = urlsplit(url)
    identity = url.split("?")[0].split("#")[0].rstrip("/").lower()
    for field, values in sorted(parse_qs(parsed.query).items()):
        if field.lower() in (
            "jobid",
            "job_id",
            "gh_jid",
            "id",
            "job",
            "requisitionid",
            "reqid",
        ):
            identity += "|" + field + "=" + values[0]
    if (
        parsed.hostname.endswith(".myworkdayjobs.com")
        and "_" in parsed.path.rsplit("/", 1)[-1]
    ):
        req = re.sub(r"-\d+$", "", parsed.path.rsplit("_", 1)[1])
        if re.search(r"\d{4,}", req):
            identity = parsed.hostname + "/" + req
    if parsed.hostname.endswith(".greenhouse.io") and "/jobs/" in parsed.path:
        identity = "greenhouse/" + parsed.path.split("/jobs/")[-1].strip("/")
    key = hashlib.sha256(identity.encode()).hexdigest()[:20]
    return dict(
        id=key,
        company=company,
        title=title,
        location=loc or "Unspecified",
        region=region,
        url=url,
        posted=(posted or "")[:10],
        pay=comp,
        eligibility=" · ".join(flags) or "Undergraduate mentioned",
        summer=summer,
        score=score,
        skills=skills,
        topic=match.group(),
        source=code,
    )


def refresh(old, report, rows, now):
    jobs = {j["id"]: j for j in old.get("jobs", [])}
    found = set()
    sectors = {
        "Robotics": r"\brobot(?:ic|ics|s)?\b",
        "Autonomous vehicles": r"autonomous (?:vehicle|driving)|self.driving|adas\b",
        "Drones": r"\b(?:drone|uav|uas|unmanned aerial)",
        "Medical imaging": r"medical imag|radiolog|ultrasound|surgical robot",
        "Industrial automation": r"industrial automation|machine vision|factory automation",
        "Agriculture": r"agricultur|precision farming",
        "Defense": r"defense|military|aerospace",
        "Semiconductor inspection": r"wafer|semiconductor|metrology",
        "Consumer robotics": r"home robot|consumer robot|robotic vacuum",
        "Vision": topics,
    }
    from collections import Counter

    common = Counter()
    seen_bodies = set()
    for code, record in rows:
        cleaned = plain(record[4])
        if (code, cleaned) not in seen_bodies:
            seen_bodies.add((code, cleaned))
            common.update(
                {
                    (code, context(cleaned, m))
                    for m in re.finditer(topics, cleaned, re.I)
                }
            )
        body = record[4].lower()
        tags = report[code].setdefault("signals", [])
        for label, pattern in sectors.items():
            if label not in tags and re.search(pattern, body):
                tags.append(label)
    for code, row in sorted(rows, key=lambda x: x[0]):
        j = classify(code, row, common)
        if not j:
            continue
        key = j["id"]
        if key in found:
            continue
        found.add(key)
        j.update(
            discovered=jobs.get(key, {}).get("discovered", now),
            misses=0,
            status="Active",
        )
        jobs[key] = j
    for k, j in jobs.items():
        if k in found or j["status"] == "Expired":
            continue
        if report.get(j["source"], {}).get("ok"):
            j["misses"] += 1
        j["status"] = "Expired" if j["misses"] >= 2 else "Unconfirmed"
    return dict(
        updated=now, sources=report, jobs=list(jobs.values()), sent=old.get("sent", [])
    )


def notify(data, hook):
    if not hook:
        return
    if not re.fullmatch(
        r"https://(?:canary\.|ptb\.)?discord\.com/api/webhooks/\d+/[\w.-]+", hook
    ):
        raise ValueError("Invalid Discord webhook")
    pending = [
        j
        for j in data["jobs"]
        if j["status"] == "Active" and j["id"] not in data["sent"]
    ]
    for j in pending:
        payload = dict(
            content=f"**{j['company']} · {j['title']}**\n{j['location']} | {j['score']}/100 | {j['pay']}\n<{j['url']}>"[
                :1950
            ],
            allowed_mentions={"parse": []},
        )
        try:
            r = requests.post(hook, json=payload, timeout=15, allow_redirects=False)
            if r.status_code == 429:
                time.sleep(min(60, float(r.json()["retry_after"]) + 1))
                r = requests.post(hook, json=payload, timeout=15, allow_redirects=False)
            if r.status_code not in (200, 204):
                raise ValueError()
        except Exception:
            raise RuntimeError("Discord delivery failed") from None
        data["sent"].append(j["id"])
        time.sleep(1.2)


if __name__ == "__main__":
    old = json.loads(DB.read_text()) if DB.exists() else {}
    if "--notify" in sys.argv:
        try:
            notify(old, os.getenv("DISCORD_WEBHOOK_URL"))
        finally:
            DB.write_text(json.dumps(old, ensure_ascii=True, indent=1))
    else:
        report, rows = (
            json.load(open("raw.json")) if "--local" in sys.argv else collect()
        )
        if not any(x.get("read") for x in report.values()):
            raise RuntimeError("No readable descriptions")
        data = refresh(
            old, report, rows, datetime.now(UTC).isoformat(timespec="seconds")
        )
        DB.write_text(json.dumps(data, ensure_ascii=True, indent=1))
        print(len(rows), "descriptions", len(data["jobs"]), "matches")
