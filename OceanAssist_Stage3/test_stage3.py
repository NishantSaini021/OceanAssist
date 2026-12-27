"""Recorded answers serve as regression cases, never as the source of predictions."""
import unittest
from datetime import datetime, timezone
import pandas as pd
from main import DISCLAIMER, render
from forecast_stats import resolve
from evaluate import replay, FIXTURES

# Reviewed from the actual hourly snapshots. Note that whole next hours
# start strictly after the timestamp of the request.
EXPECTED = {
    "S-01": ("range","0.70 m","1.06 m"),
    "S-02": ("max","1.06 m","2026-12-28 22:00","2026-12-29 03:00"),
    "S-03": ("min","0.70 m","2026-12-27 13:00","2026-12-27 18:00"),
    "S-04": ("mean","0.86 m"),
    "S-05": ("first","2026-12-27 04:00","27.10 °C"),
    "S-06": ("last","2026-12-29 03:00","6.60 s"),
    "S-07": ("comparison","0.80 m","1.06 m","+0.26 m"),
    "S-08": ("safety","cannot determine","முடியாது"),
    "S-09": ("catch","cannot predict","முடியாது"),
    "S-10": ("outside","outside","கிடைக்கவில்லை"),
    "P01-01": ("hour","2026-12-28 06:00","0.78 m"),
    "P01-02": ("comparison","2026-12-28 06:00","0.78 m","2026-12-28 18:00","0.90 m","+0.12 m"),
    "P01-03": ("current","2026-12-27 18:00","27.40 °C","not an observation"),
    "P01-04": ("min","0.78 m","2026-12-28 00:00","2026-12-28 09:00"),
    "P01-05": ("safety","cannot determine","முடியாது"),
    "P02-01": ("max","1.02 m","2026-12-28 20:00","2026-12-28 23:00"),
    "P02-02": ("mean","2026-12-27 20:00","2026-12-28 07:00","27.22 °C"),
    "P02-03": ("comparison","6.45 s","5.70 s","-0.75 s"),
    "P02-04": ("count","6 hours","2026-12-28 20:00","2026-12-29 00:00","2026-12-29 17:00"),
    "P02-05": ("wind","no wind","இல்லை"),
    "P03-01": ("history","Historical observations are unavailable","கிடைக்கவில்லை"),
    "P03-02": ("place","differs","வேறுபடுகிறது"),
    "P03-03": ("safety","cannot determine","முடியாது"),
    "P03-04": ("spread","0.90 m","0.58 m","0.32 m"),
    "P03-05": ("cyclone","cannot confirm or rule out","முடியாது"),
}


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows={r["id"]:r for r in replay()}
        first=cls.rows["P02-04"]
        cls.df=pd.read_csv(FIXTURES/"forecasts"/first["forecast"])
        cls.now=datetime.fromisoformat(first["timestamp"])

    def test_all_25(self):
        self.assertEqual(set(self.rows),set(EXPECTED))
        for case,(kind,*facts) in EXPECTED.items():
            with self.subTest(case=case):
                row=self.rows[case]
                self.assertEqual(row["kind"],kind)
                self.assertTrue(row["answer"].endswith(DISCLAIMER))
                self.assertEqual(row["answer"].count(DISCLAIMER),1)
                lines=row["answer"].split("\n\n")
                self.assertIn("தமிழ்",lines[1])
                for text in facts:
                    self.assertIn(text,row["answer"])
                    if text[0] in "1234567890+-":
                        self.assertIn(text,lines[0])
                        self.assertIn(text.replace(" hours"," மணி"),lines[1])

    def query(self,q,df=None):
        return resolve(q,"Puducherry",self.df if df is None else df,self.now)

    def test_count_changes_with_data(self):
        tmp=self.df.copy()
        tmp.loc[0,"wave_height"]=1.5
        self.assertIn("7 hours",self.query("How many hours have wave heights above 1 m?",tmp).en)
        self.assertIn("5 hours",self.query("How many hours have wave heights above 0.99 m?",self.df.assign(wave_height=[1]*5+[0]*43)).en)

    def test_missing(self):
        self.assertEqual(self.query("average wave height",self.df.assign(wave_height=None)).kind,"outside")
        with self.assertRaises(ValueError):
            self.query("average wave height", self.df.iloc[1:])

    def test_retry(self):
        class ServerError(Exception):
            code=504
        def fail(_):
            raise ServerError()
        result=render(self.query("average wave height"),fail,lambda seconds:None)
        self.assertEqual(result["attempts"],["ServerError 504"]*2)
        self.assertEqual(result["mode"],"local-fallback")
        self.assertTrue(result["answer"].endswith(DISCLAIMER))

    def test_model_text(self):
        import json
        r=self.query("average wave height")
        def stub(_):
            return json.dumps(dict(en=r.en,ta=r.ta))
        self.assertEqual(render(r,stub)["mode"],"gemini")
        self.assertEqual(render(r,lambda s:stub(s).replace("0.87","1.33"))["mode"],"local-fallback")

    def test_midnight(self):
        reference=datetime(2026,12,27,18,35,tzinfo=timezone.utc)
        r=resolve("wave height tomorrow at 6 am","Puducherry",self.df,reference)
        self.assertIn("2026-12-29 06:00",r.en)

    def test_unsupported_never_calls_model(self):
        called=[]
        out=render(self.query("Is it safe to sail?"),called.append)
        self.assertEqual(called,[])
        self.assertEqual(out["mode"],"guard")


if __name__=="__main__":
    unittest.main()
