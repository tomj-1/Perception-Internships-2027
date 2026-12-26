import unittest
from unittest.mock import patch

from tracker import classify, notify, refresh

source = "GH:fixture"
report = {source: {"ok": True, "name": "Example"}}


def row(
    body="Undergraduate computer vision YOLO ROS 2 Jetson paid internship",
    title="Software Intern Summer 2027",
):
    return [
        "Example",
        title,
        "Austin, TX",
        "https://example.org/job",
        body,
        "2026-11-01",
        "",
    ]


class Tracker(unittest.TestCase):
    def test_boilerplate_and_money(self):
        intro = "We raised $200 million. Our engineers build computer vision systems for enterprise customers across the country. "
        a = row(intro + "Application maintenance")
        b = row(intro + "Data engineering")
        b[3] += "2"
        self.assertEqual(
            refresh({}, report, [(source, a), (source, b)], "a")["jobs"], []
        )
        self.assertEqual(classify(source, a)["pay"], "Pay unclear")
        self.assertIsNone(classify(source, row(title="Spring '27 Intern")))
        self.assertIsNone(classify(source, row(title="Navigation Intern")))
        self.assertIsNone(classify(source, row(title="Graduate Intern")))

    def test_workday_duplicate(self):
        a, b = row(), row()
        a[3] = "https://company.wd1.myworkdayjobs.com/US/job/intern_254678"
        b[3] = "https://company.wd1.myworkdayjobs.com/Global/job/intern_254678-1"
        self.assertEqual(classify(source, a)["id"], classify(source, b)["id"])

    def test_filter(self):
        for s in [
            "Navigation and planning",
            "Backend APIs",
            "Computer vision unpaid internship",
            "Object detection PhD students required",
            "Computer vision must be pursuing a master’s degree",
        ]:
            self.assertIsNone(classify(source, row(s)))
        self.assertIsNone(classify(source, row(title="PhD Intern")))
        self.assertIsNone(classify(source, row(title="Summer 2026 Intern")))
        a = classify(source, row())
        self.assertTrue(a["summer"])
        self.assertEqual(a["region"], "US")
        self.assertGreater(
            a["score"], classify(source, row("image processing"))["score"]
        )

    def test_duplicates_and_expiry(self):
        b = row()
        b[3] += "?utm_source=x"
        d = refresh({}, report, [(source, row()), (source, b)], "a")
        self.assertEqual(len(d["jobs"]), 1)
        d = refresh(d, {source: {"ok": False}}, [], "b")
        d = refresh(d, report, [], "c")
        self.assertEqual(d["jobs"][0]["status"], "Unconfirmed")
        self.assertEqual(refresh(d, report, [], "d")["jobs"][0]["status"], "Expired")
        self.assertEqual(
            refresh(d, report, [(source, row())], "e")["jobs"][0]["discovered"], "a"
        )

    @patch("tracker.time.sleep")
    @patch("tracker.requests.post")
    def test_discord(self, post, sleep):
        d = refresh({}, report, [(source, row())], "a")
        post.return_value.status_code = 204
        for _ in range(2):
            notify(d, "https://discord.com/api/webhooks/1/mock")
        post.assert_called_once()
        self.assertEqual(
            post.call_args.kwargs["json"]["allowed_mentions"], {"parse": []}
        )

    @patch("tracker.requests.post")
    def test_failure(self, post):
        d = refresh({}, report, [(source, row())], "a")
        post.return_value.status_code = 500
        with self.assertRaises(RuntimeError):
            notify(d, "https://discord.com/api/webhooks/1/mock")
        self.assertEqual(d["sent"], [])
