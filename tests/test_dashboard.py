import importlib.util
import json
from pathlib import Path
import unittest
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('pipeline',ROOT/'analysis/build_dashboard_data.py')
p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)

class TestDashboard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.customers,cls.tx,cls.tp=p.load_data(ROOT/'data')
        cls.data=p.build_data(cls.customers,cls.tx,cls.tp)
        cls.c=p.prepare_customers(cls.customers,cls.tx)
    def test_customer_facts(self):
        dates=pd.to_datetime(self.customers.first_purchase_date)
        pd.testing.assert_series_equal(dates,self.c.first_purchase_date,check_names=False)
        self.assertListEqual(self.customers.is_active_last_6m.tolist(),self.c.active.tolist())
        self.assertTrue(self.c.loc[self.c.n_tx.eq(0),'first_purchase_date'].isna().all())
    def test_cohorts(self):
        curve=self.data['cohortes_retention']
        self.assertEqual(curve[0]['retention_pct'],100)
        self.assertEqual(curve[0]['eligible_clients'],self.data['overview']['nb_acheteurs'])
        self.assertTrue(any(x['active_clients']==0 for x in self.data['cohortes_matrice']))
        self.assertTrue(all(x['active_clients']<=x['eligible_clients'] for x in curve))
        self.assertTrue(all(pd.Period(x['cohort_month'],'M')+x['month_number']<=pd.Period('2026-07','M') for x in self.data['cohortes_matrice']))
    def test_scores_ties(self):
        s=p.score(pd.Series([1,1,2,3,3]));self.assertEqual(s.iloc[0],s.iloc[1]);self.assertEqual(s.iloc[3],s.iloc[4])
    def test_generated_dashboard(self):
        expected=json.loads((ROOT/'dashboard/vca_dashboard_data.json').read_text())
        self.assertEqual(expected,self.data)
        for file in ('docs/index.html','dashboard/vca_client_insight_dashboard.html'):
            html=(ROOT/file).read_text()
            payload=html.split('const DATA = ',1)[1].split(';\n',1)[0]
            actual=json.loads(payload)
            self.assertEqual(actual,{k:v for k,v in expected.items() if k not in {'cohortes_matrice','aov_frequence_par_marche','rfm_par_marche'}})
            self.assertNotIn("18 420",html);self.assertNotIn("41,8",html)
        self.assertAlmostEqual(self.data['overview']['panier_moyen_eur'],self.tx.amount_eur.mean(),places=2)
        self.assertEqual(sum(r['nb_clients'] for r in self.data['rfm_segments']),self.data['overview']['nb_acheteurs'])
if __name__=='__main__': unittest.main()
