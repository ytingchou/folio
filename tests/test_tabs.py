import unittest
from folio.state import workspace, tab, validate, fresh
from folio.tabs import units, move, group_key

class TabTests(unittest.TestCase):
    def test_group_move_and_detach(self):
        w = workspace("Test")
        a = w["Tabs"][0]
        b, c = tab(), tab()
        w["Tabs"] += [b,c]
        w["Groups"] = [{"Id":"g","Name":"Group","Color":"#3B82F6","Collapsed":True}]
        b["GroupId"] = "g"
        self.assertEqual(units(w), [a["Id"],group_key("g"),c["Id"]])
        self.assertTrue(move(w,group_key("g"),c["Id"],True))
        self.assertEqual(units(w), [a["Id"],c["Id"],group_key("g")])
        move(w,a["Id"],group_key("g"))
        self.assertEqual(a["GroupId"],"g")
        move(w,b["Id"],c["Id"],False)
        self.assertIsNone(b["GroupId"])
        self.assertEqual(units(w)[0],b["Id"])
        s=fresh();s["Workspaces"]=[w];validate(s)
        self.assertTrue(w["Groups"][0]["Collapsed"])
