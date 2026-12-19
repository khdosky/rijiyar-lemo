import sys
import json
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from common import CATEGORY, BASE
from scrape import parse_year_cards,plan_years
from generate_json import build_year,publish

def card(y,l,a):
    return {"url":f"{CATEGORY}/year/{y}","text":f"Tafsirin Ramadan {y}\n{l} Darussa\n{a} da Sauti\nRaba"}
def row(y,day=1):
    return {"year":y,"lesson_url":f"{BASE}/lessons/ramadan-tafsir-{y}-day-{day:02d}","title":f"Tafsirin Ramadan {y} - Rana ta {day}","source_url":f"{BASE}/storage/audio/Tafsirin-Ramadan/Ramadan_Tafsir_{y}/{day:02d}.mp3","status":"verified","size_bytes":123}
class Tests(unittest.TestCase):
    def test_future_discovery(self):
        current=parse_year_cards([card(2025,27,27),card(2026,1,1),card(2027,2,2),card(3000,1,1)])
        self.assertEqual(set(current),{2025,2026,2027,3000})
        self.assertEqual(plan_years(current,{2025:{"lessons":27,"audio":27}}),[3000,2027,2026])
    def test_counts_changed(self):
        current=parse_year_cards([card(2025,27,27),card(2026,2,2)])
        self.assertEqual(plan_years(current,{2025:{"lessons":27,"audio":26},2026:{"lessons":2,"audio":2}}),[2026,2025])
    def test_full_scan(self):
        current=parse_year_cards([card(2025,27,27),card(2026,1,1)])
        self.assertEqual(plan_years(current,{2025:{"lessons":27,"audio":27},2026:{"lessons":1,"audio":1}},True),[2026,2025])
    def test_disappearance_fails(self):
        with self.assertRaises(ValueError):
            plan_years(parse_year_cards([card(2026,1,1)]),{2025:{"lessons":27,"audio":27}})
    def test_wrong_counts_fail(self):
        with self.assertRaises(ValueError): build_year(2027,[row(2027)],2,2)
        with self.assertRaises(ValueError): parse_year_cards([card(2027,1,2)])
    def test_no_audio(self):
        self.assertEqual(build_year(2027,[],0,0)["tracks"],[])
    def test_direct_publish(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            docs={y:build_year(y,[row(y)],1,1) for y in [2027,3000]}
            publish(docs,{y:{"lessons":1,"audio":1} for y in docs},root)
            index=json.loads((root/"collections.json").read_text())
            self.assertEqual([v["year"] for v in index["collections"]],[3000,2027])
            self.assertEqual(json.loads((root/"ramadan-tafsir/3000.json").read_text())["tracks"][0]["audio_url"],row(3000)["source_url"])
    def test_real_catalog(self):
        root=Path(__file__).resolve().parents[1]/"data"
        collections=json.loads((root/"collections.json").read_text())["collections"]
        state=json.loads((root/"catalogue-state.json").read_text())["years"]
        self.assertEqual({str(c["year"]) for c in collections},set(state))
        count=0; size=0; ids=set()
        for c in collections:
            tracks=json.loads((root/c["file"]).read_text())["tracks"]
            self.assertEqual(len(tracks),c["count"])
            self.assertEqual(len(tracks),state[str(c["year"])]["audio"])
            self.assertEqual(tracks, sorted(tracks,key=lambda t:(t["day"] is None,t["day"] or 0,t["title"],t["id"])))
            for t in tracks:
                self.assertTrue(t["audio_url"].startswith(BASE+"/"))
                self.assertNotIn(t["id"],ids)
                ids.add(t["id"]); size+=t["size_bytes"]
            count+=len(tracks)
        self.assertEqual(count,sum(v["audio"] for v in state.values()))
        self.assertTrue(size>0)
if __name__=="__main__":unittest.main()
