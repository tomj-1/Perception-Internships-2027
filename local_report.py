"""Create untracked local reports from the same public snapshot."""

import csv
import json
import re
from collections import Counter
from pathlib import Path
from tracker import DB

snapshot = json.loads(DB.read_text())
sources = snapshot["sources"]
for ok, name in [(True, "working"), (False, "failed")]:
    subset = {k: v for k, v in sources.items() if v["ok"] == ok}
    print(name, len(subset), Counter(k.split(":")[0] for k in subset))
    print(
        "Unique labels excluding GitHub:",
        len(
            {
                re.sub("[^a-z0-9]", "", v["name"].lower())
                for k, v in subset.items()
                if not k.startswith("GitHub:")
            }
        ),
    )
    print(
        "with descriptions",
        sum(bool(v.get("read")) for v in subset.values()),
        "sector mentions",
        sum(bool(v.get("signals")) for v in subset.values()),
    )
    with open(name + ".csv", "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["Source", "Label", "Descriptions read", "Sector keywords", "Failure"]
        )
        for k, v in sorted(subset.items()):
            row = [
                k,
                v["name"],
                v.get("read", 0),
                ", ".join(v.get("signals", [])),
                v.get("error", ""),
            ]
            writer.writerow(
                ["'" + s if re.match(r"^\s*[=+@-]", str(s)) else s for s in row]
            )
print("matches", Counter((j["region"], j["summer"]) for j in snapshot["jobs"]))
markup = Path("site/index.html").read_text(encoding="utf8")
js = Path("site/app.js").read_text(encoding="utf8")
js = js.replace(
    "fetch('data.json',{cache:'no-store'}).then(r=>r.json())",
    "Promise.resolve(" + json.dumps(snapshot).replace("<", r"\u003c") + ")",
)
markup = markup.replace(
    "<link rel=stylesheet href=style.css>",
    "<style>" + Path("site/style.css").read_text(encoding="utf8") + "</style>",
)
markup = markup.replace("<script src=app.js></script>", "<script>" + js + "</script>")
Path("Fieldview.html").write_text(markup, encoding="utf8")
