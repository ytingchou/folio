import unittest
from folio.coach import BY_ID,CoachPolicy,search

class CoachTests(unittest.TestCase):
    def test_chinese_and_english_intents(self):
        cases={
            "我想複製下週會議的簡報":"recurring",
            "主管review後要複製新版本":"versions",
            "忘記之前開的分頁":"timeline",
            "匯入失敗":"backup",
            "怎麼整理桌面的檔案":"organize",
            "weekly meeting":"recurring",
            "restore previous workspace":"timeline",
            "exact duplicate files":"family",
            "PowerShell current directory":"shell",
        }
        for q,expected in cases.items():
            self.assertEqual(search(q)[0].id,expected,q)
        self.assertEqual(search("zzzzzzzzzzzz"),[])
        self.assertGreaterEqual(len(BY_ID),15)

    def test_cooldown_dismiss_opt_out(self):
        p=CoachPolicy(cooldown=180)
        self.assertFalse(p.allow("not-an-event",now=0))
        self.assertFalse(p.allow("invalid-path",False,now=1))
        self.assertTrue(p.allow("invalid-path",now=2))
        self.assertFalse(p.allow("invalid-path",now=3))
        self.assertTrue(p.allow("invalid-path",now=185))
        p.dismiss("invalid-path")
        self.assertFalse(p.allow("invalid-path",now=1000))
        self.assertTrue(p.allow("import-error",now=1000))
