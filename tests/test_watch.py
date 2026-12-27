"""Unit tests for the filters, levels, distance, match score and duplicate key. Run: python3 -m unittest -v"""
import io
import json
import os
import sys
import unittest
from datetime import timedelta
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import geo  # noqa: E402
import watch  # noqa: E402


def job(title, company='Test Co', sector='other', level=None, miles=10):
    return dict(title=title, company=company, sector=sector, level=level or watch.level_of(title), miles=miles)


class TitleFilter(unittest.TestCase):
    def test_keeps_hardware_roles(self):
        for t in ['Mechanical Engineer I', 'Propulsion Engineer II', 'Tooling Design Engineer',
                  'Hardware Integration Engineer', 'Mechanical Engineering Intern', 'Thermal Test Engineer']:
            self.assertTrue(watch.title_ok(t), t)

    def test_drops_senior_software_and_non_engineering(self):
        for t in ['Senior Mechanical Engineer', 'Staff Propulsion Engineer', 'Software Engineer', 'Engineering Manager',
                  'Machinist', 'Sales Engineer', 'Principal Thermal Engineer']:
            self.assertFalse(watch.title_ok(t), t)

    def test_civil_and_electrical_dropped_unless_mechanical_side(self):
        for t in ['Civil Engineer', 'Transportation Engineer', 'Electrical Engineer', 'FPGA Design Engineer', 'Substation Engineer']:
            self.assertFalse(watch.title_ok(t), t)
        for t in ['Electrical Test Engineer', 'Manufacturing Engineer, PCBA', 'Structures Engineer', 'GNC Engineer']:
            self.assertTrue(watch.title_ok(t), t)

    def test_clearwater_is_not_water(self):
        self.assertFalse(watch.F['off_field'].search('Mechanical Engineer - Clearwater, FL') and
                         not watch.F['keep_field'].search('Mechanical Engineer - Clearwater, FL'))

    def test_undergraduate_internships_kept(self):
        self.assertTrue(watch.title_ok('Footwear FEA Engineering Intern (Undergraduate)'))

    def test_entry_level_staff_is_not_senior(self):
        self.assertTrue(watch.title_ok('Entry-Level (Staff) Mechanical Engineer'))


class Level(unittest.TestCase):
    def test_levels(self):
        cases = {'Mechanical Engineer Intern': 'intern', 'Mechanical Engineer I': 'entry', 'New Grad Engineer': 'entry',
                 'Mechanical Engineer II': 'mid', 'Mechanical Engineer III': 'senior', 'Mechanical Engineer': 'none',
                 'Design Engineer (5+ years)': 'senior', 'Engineer (Associate or Experienced)': 'entry'}
        for t, want in cases.items():
            self.assertEqual(watch.level_of(t), want, t)


class Location(unittest.TestCase):
    def test_local(self):
        self.assertTrue(watch.local_ok('Redmond, WA'))
        self.assertTrue(watch.local_ok('Austin, TX; Seattle, WA'))
        self.assertFalse(watch.local_ok('Spokane, WA'))
        self.assertFalse(watch.local_ok('Kent, OH'))
        self.assertIsNone(watch.local_ok('Remote'))

    def test_miles(self):
        self.assertEqual(geo.place_miles('Seattle, WA'), 0)
        self.assertTrue(15 < geo.place_miles('Everett, WA') < 30)
        self.assertIsNone(geo.place_miles('Nowhere'))


class Score(unittest.TestCase):
    def test_range_and_reason(self):
        for t in ['Mechanical Engineer I', 'Project Engineer', 'Photonic IC Design Engineer', 'Engineer']:
            s, why = watch.score(job(t))
            self.assertTrue(0 <= s <= 100, (t, s))
            self.assertRegex(why, r'^(Strong|Moderate|Weak): ')

    def test_ranks_hardware_over_it(self):
        good = watch.score(job('Propulsion Engineer I', sector='aero', miles=5))[0]
        bad = watch.score(job('ERP Test Automation Engineer, SAP', sector='aero', miles=5))[0]
        self.assertGreater(good, bad + 20)

    def test_preferred_company_and_distance(self):
        base = watch.score(job('Mechanical Engineer', miles=40))[0]
        near = watch.score(job('Mechanical Engineer', miles=3))[0]
        pref = watch.score(job('Mechanical Engineer', company=watch.P['preferred'][0], miles=40))[0]
        self.assertGreater(near, base)
        self.assertEqual(pref - base, watch.P['preferred_points'])

    def test_unknown_distance(self):
        s, why = watch.score(job('Mechanical Engineer', miles=None))
        self.assertNotIn(' mi', why)


class Feed(unittest.TestCase):
    C = next(c for c in watch.CFG['companies'] if c['ats'] == 'apify')

    def ask(self, cache, jobs=()):
        """Runs the fetcher with a stand-in for the network; returns (request body or None, rows)."""
        sent = []

        def fake(req, timeout):
            sent.append(json.loads(req.data))
            return io.BytesIO(json.dumps(list(jobs)).encode())
        with mock.patch.dict(os.environ, APIFY_TOKEN='test'), mock.patch('urllib.request.urlopen', fake), mock.patch.object(watch, 'log'):
            rows = watch.apify(self.C, cache)
        return (sent[0] if sent else None), rows

    def test_asks_once_a_day_and_refreshes(self):
        ago = lambda h: (watch.now() - timedelta(hours=h)).isoformat()
        cache = {}
        self.assertEqual(self.ask(cache)[0]['timeRange'], '6m')
        self.assertIsNone(self.ask(cache)[0])  # second run the same day costs nothing
        self.assertEqual(self.ask({'_apify': dict(last=ago(24), full=ago(48))})[0]['timeRange'], '24h')
        self.assertEqual(self.ask({'_apify': dict(last=ago(70), full=ago(90))})[0]['timeRange'], '7d')
        self.assertEqual(self.ask({'_apify': dict(last=ago(24), full=ago(24 * 14))})[0]['timeRange'], '6m')

    def test_no_token_no_request(self):
        with mock.patch.dict(os.environ, clear=True), mock.patch('urllib.request.urlopen') as u, mock.patch.object(watch, 'log'):
            self.assertEqual(watch.apify(self.C, {}), [])
        u.assert_not_called()

    def test_roles_filed_under_our_names(self):
        job = dict(id=7, title='Propulsion Engineer I', organization='Blue Origin LLC', url='https://x.test/1',
                   locations_normalized=['Kent, Washington, United States'], date_posted='2026-12-26T10:00:00')
        with mock.patch.dict(watch.FETCH, apify=lambda c, k: self.ask({}, [job, dict(job, id=8, organization='Other Co')])[1]):
            _, total, hits, err = watch.check((self.C, {}))
        self.assertIsNone(err)
        self.assertEqual([(h['id'], h['company'], h['sector']) for h in hits], [('FJ|7', 'Blue Origin', 'aero')])
        self.assertLess(watch.job_miles(hits[0]), 25)

    def test_companies_exist(self):
        blocked = {c['name'] for c in watch.CFG['companies'] if c.get('blocked')}
        self.assertLessEqual(set(self.C['orgs'].values()), blocked)
        self.assertEqual(self.C['name'], watch.FEED)


class CompanyKey(unittest.TestCase):
    def test_suffixes_and_parentheses_ignored(self):
        self.assertEqual(watch._ckey('Boeing Company'), watch._ckey('The Boeing Co.'))
        self.assertEqual(watch._ckey('Helion Energy, Inc. (Everett)'), watch._ckey('Helion Energy'))
        self.assertNotEqual(watch._ckey('Blue Origin'), watch._ckey('Origin Materials'))


if __name__ == '__main__':
    unittest.main()
