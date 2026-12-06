import os
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
import application_service as service
import feishu_applications as feishu
import server as boss


class WorkflowTests(unittest.TestCase):
    url = "https://example.jobs.feishu.cn/campus/position/123/detail"
    key = "example.jobs.feishu.cn:123"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.dict(os.environ, JOBDESK_DATA=temp.name))
        self.enterContext(patch.object(feishu, "DATA",Path(temp.name)/"provider"))
        self.live = self.enterContext(patch.object(service,"check_listing",return_value={
            "listing_state":"open", "published_on":"2026-12-05", "title":"Role",
            "platform":"feishu", "job_id":self.key, "url":self.url}))

    def prepare(self):
        return service.prepare_action(self.url,"Role","Company")["result"]

    def test_two_workers_and_recovery(self):
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: self.prepare(),range(2)))
        self.assertEqual(results.count("reserved"),1)
        self.assertEqual(feishu.lookup_job(self.url)["status"],"unverified")
        feishu.record_application(self.url,"Company","Role","深圳","submitted","application_history","Matched posting")
        self.assertEqual(self.prepare(),"provider_submitted")
        self.assertEqual(service.attempt_status("feishu",self.key)["state"],"confirmed")
        self.assertEqual(service.batch_report()[0]["count"],1)

    def test_old_history_blocks_without_browser(self):
        feishu.record_application(self.url,"Company","Role","","submitted","receipt","Received")
        self.assertEqual(self.prepare(),"provider_submitted")
        self.live.assert_not_called()

    def test_status_checked_before_acting(self):
        for state in ["unknown","closed","verification_required","login_required"]:
            self.live.return_value["listing_state"] = state
            self.assertEqual(self.prepare(),state)
        self.assertEqual(service.batch_report(),[])

    def test_date_boundaries(self):
        now = datetime(2026,12,5,16,1,tzinfo=timezone.utc)
        post = service.Posting(platform="boss",job_id="x",title="Agent",listing_state="open")
        rules = service.Rules(max_age_days=1,published_since=date(2026,12,5))
        with service.ledger() as db:
            for day,expected in [(None,"unknown_publication_date"),(4,"outside_publication_window"),(5,"eligible"),(7,"invalid_publication_date")]:
                post.published_on = date(2026,12,day) if day else None
                self.assertEqual(service.assess(db,post,rules,now),expected)

    def test_interest_is_soft(self):
        service.update_preferences(interests=["MCP"])
        jobs = [service.Posting(platform="boss",job_id=str(i),title="Engineer",description=d) for i,d in enumerate(["", "Works with MCP"])]
        rows=service.screen_jobs(jobs)
        self.assertEqual([r["job_id"] for r in rows],["1","0"])
        self.assertTrue(all(r["result"]=="eligible" for r in rows))

    def test_uncertain_boss_send_not_repeated(self):
        with patch.object(boss,"job",side_effect=TimeoutError) as send:
            with self.assertRaises(TimeoutError):
                boss.start_chat.fn("x","Company","Role")
            self.assertEqual(boss.start_chat.fn("x","Company","Role"),"already_attempted")
            self.assertEqual(send.call_count,1)
