import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from common import *
from transfer import object_key
from generate_json import generate

ROW={"year":2025,"title":"Tafsirin Ramadan 2025 - Rana ta 27","lesson_url":BASE+"/lessons/ramadan-tafsir-2025-day-27-2025-27","source_url":BASE+"/storage/audio/Tafsirin-Ramadan/Ramadan_Tafsir_2025/27.mp3","size_bytes":1234}

class Tests(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(sum(v[0] for v in YEAR_COUNTS.values()),449)
        self.assertEqual(sum(v[1] for v in YEAR_COUNTS.values()),437)
    def test_permission_required(self):
        with patch.dict("os.environ",{},clear=True), self.assertRaises(SystemExit):
            require_permission()
        with patch.dict("os.environ",{"REDISTRIBUTION_CONFIRMATION":"I_HAVE_WRITTEN_PERMISSION"},clear=True),self.assertRaises(SystemExit):
            require_permission()
        with patch.dict("os.environ",{"REDISTRIBUTION_CONFIRMATION":"I_HAVE_WRITTEN_PERMISSION","PERMISSION_REFERENCE":"test fixture"},clear=True):
            require_permission()
    def test_key(self):
        self.assertEqual(object_key(ROW),"ramadan-tafsir/2025/ramadan-tafsir-2025-day-27-2025-27/27.mp3")
        with self.assertRaises(ValueError): object_key({**ROW,"source_url":"https://example.org/27.mp3"})
        with self.assertRaises(ValueError): object_key({**ROW,"year":2026})
    def test_json(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            generate([{**ROW,"key":object_key(ROW)}],"https://audio.example.com",root)
            year=read_json(root/"ramadan-tafsir/2025.json")
            index=read_json(root/"collections.json")
            self.assertEqual(year["tracks"][0]["day"],27)
            self.assertEqual(index["collections"][0]["count"],1)
            self.assertTrue(year["tracks"][0]["audio_url"].endswith("/27.mp3"))
    def test_type(self):
        self.assertTrue(audio_type("audio/mpeg"))
        self.assertFalse(audio_type("text/html"))
if __name__=="__main__": unittest.main()
