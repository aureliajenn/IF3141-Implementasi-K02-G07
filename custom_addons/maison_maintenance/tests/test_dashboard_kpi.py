from datetime import date

from odoo.tests import TransactionCase, tagged
from odoo.tools.misc import formatLang

from odoo.addons.maison_maintenance.models.equipment import _month_ends, _rolling_counts, _uptime


@tagged('post_install', '-at_install')
class TestDashboardKpi(TransactionCase):

    def test_series_helpers(self):
        today = date(2026, 12, 3)
        ends = _month_ends(today)
        self.assertEqual((len(ends), ends[0], ends[-1]), (12, date(2026, 1, 31), today))
        self.assertEqual(_uptime([(date(2026, 12, 2), date(2026, 12, 9))], date(2026, 12, 1), today), 33)
        self.assertEqual(_uptime([], date(2026, 12, 1), today), 100)
        counts = _rolling_counts([today, date(2026, 11, 4), date(2026, 11, 3)], today)
        self.assertEqual(counts[-2:], [1, 2])

    def test_last_point_matches_tile_value(self):
        """Titik terakhir grafik harus sama dengan angka besar di tile yang sama."""
        Equipment = self.env['maintenance.equipment']
        kpi = Equipment.maison_dashboard_data()['kpi']
        self.assertEqual(kpi['open']['value'], str(kpi['open']['series'][-1]))
        self.assertEqual(kpi['damage']['value'], str(kpi['damage']['series'][-1]))
        self.assertEqual(kpi['cost']['value'], formatLang(self.env, kpi['cost']['series'][-1], digits=0))
        for eq in Equipment.search([]):
            k = eq.maison_kpi
            self.assertEqual(k['jobs']['value'], str(k['jobs']['series'][-1]), eq.name)
            self.assertEqual(k['damage']['value'], str(k['damage']['series'][-1]), eq.name)
            self.assertEqual(k['cost']['value'], formatLang(self.env, k['cost']['series'][-1], digits=0), eq.name)
            self.assertEqual(k['damage']['series'][-1], eq.damage_count, eq.name)
            self.assertEqual(k['cost']['series'][-1], eq.total_cost, eq.name)
