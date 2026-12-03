from datetime import date, timedelta
from itertools import accumulate

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.tools.misc import format_date, formatLang

from .request import CONDITIONS, JOB_TYPES

OPEN_ROLES = ('new', 'scheduled', 'in_progress', 'overdue', 'verification')


def _is_closed(req):
    role = req.stage_id.maison_role
    return role in ('done', 'cancelled') or (not role and req.stage_id.done)


def _is_repaired(req):
    role = req.stage_id.maison_role
    return role == 'done' or (not role and req.stage_id.done)



REPAIR_ROLES = ('in_progress', 'overdue', 'verification')


def _month_ends(today):
    """Tanggal akhir 12 bulan terakhir; bulan berjalan berakhir hari ini."""
    first = today.replace(day=1)
    return [min(first - relativedelta(months=i) + relativedelta(months=1, days=-1), today)
            for i in range(11, -1, -1)]


def _closed_on(req):
    return req.finish_date or req.close_date or req.request_date


def _open_backlog(reqs, ends):
    """Jumlah pekerjaan yang masih terbuka pada tiap tanggal (termasuk yang kelak dibatalkan)."""
    return [len(reqs.filtered(lambda r: r.request_date and r.request_date <= d
                              and not (_is_closed(r) and _closed_on(r) <= d)))
            for d in ends]


def _downtime(eq, corrective, today):
    """Rentang hari peralatan tidak tersedia, mengikuti aturan field Ketersediaan: perbaikan
    korektif yang dikerjakan, terlambat, atau menunggu verifikasi, ditambah kondisi tidak aman.
    Laporan yang masih baru/terjadwal belum dihitung karena peralatan masih dipakai.
    Riwayat status tidak menyimpan kapan perbaikan dimulai, jadi awalnya diambil dari tanggal laporan."""
    spans = []
    for r in corrective:
        role = r.stage_id.maison_role
        if not r.request_date or role == 'cancelled':
            continue
        if _is_closed(r):
            end = _closed_on(r)
        elif role in REPAIR_ROLES:
            end = today
        else:
            continue
        spans.append((r.request_date, max(end, r.request_date)))
    if eq.condition == 'tidak_aman':
        spans.append((today, today))
    return spans


def _uptime(spans, lo, hi):
    """Persen hari tersedia dalam [lo, hi]."""
    total = (hi - lo).days + 1
    down = set()
    for s, e in spans:
        a, b = max(s, lo), min(e, hi)
        down.update(a + timedelta(days=i) for i in range((b - a).days + 1))
    return round(100 * (total - len(down)) / total) if total > 0 else 100


def _rolling_counts(dates, today, windows=12, days=30):
    """Jumlah tanggal per jendela 30 hari; jendela terakhir berakhir hari ini."""
    out = []
    for i in range(windows - 1, -1, -1):
        hi = today - timedelta(days=days * i)
        lo = hi - timedelta(days=days - 1)
        out.append(sum(1 for d in dates if d and lo <= d <= hi))
    return out


def _checked_costs(reqs):
    """Baris biaya yang sudah diperiksa: definisi yang sama dengan total_cost pekerjaan."""
    return reqs.sudo().mapped('cost_ids').filtered(lambda c: c.check_status == 'checked')


class MaintenanceEquipment(models.Model):
    _name = 'maintenance.equipment'
    _inherit = ['maintenance.equipment', 'image.mixin']

    condition = fields.Selection(CONDITIONS, string='Kondisi', default='baik', tracking=True)
    safety_critical = fields.Boolean(
        'Berisiko Keselamatan',
        help='Tandai untuk peralatan berbahan gas, bertekanan, atau berdaya listrik besar (CR-05).')
    availability = fields.Selection([
        ('tersedia', 'Tersedia'),
        ('dalam_perbaikan', 'Dalam Perbaikan'),
        ('tidak_dapat_digunakan', 'Tidak Dapat Digunakan'),
    ], string='Ketersediaan', compute='_compute_availability')
    estimated_ready_date = fields.Date(
        'Perkiraan Siap Dipakai', compute='_compute_availability',
        help='Perkiraan selesai dari pekerjaan perbaikan yang sedang berjalan (IW-07).')

    maison_currency_id = fields.Many2one('res.currency', related='company_id.currency_id')
    repair_count = fields.Integer('Jumlah Perbaikan (Korektif Ditutup)', compute='_compute_maison_stats')
    damage_count = fields.Integer('Jumlah Kerusakan', compute='_compute_maison_stats')
    total_cost = fields.Monetary('Total Biaya Pemeliharaan (Sudah Diperiksa)',
                                 compute='_compute_maison_stats', currency_field='maison_currency_id')
    pending_cost = fields.Monetary('Biaya Menunggu Pemeriksaan', compute='_compute_maison_stats',
                                   currency_field='maison_currency_id')
    last_condition_evidence = fields.Char('Bukti Kondisi Terakhir', compute='_compute_maison_stats')
    replacement_candidate = fields.Boolean(
        'Kandidat Penggantian', compute='_compute_maison_stats',
        search='_search_replacement_candidate',
        help='Sudah diperbaiki (korektif, ditutup, memiliki tindakan) sebanyak batas yang '
             'ditetapkan dan masih rusak, dibuktikan hasil inspeksi terverifikasi atau laporan '
             'kerusakan baru. Sistem hanya menandai; keputusan penggantian ada pada manajemen.')

    maison_kpi = fields.Json(compute='_compute_maison_dashboard')
    uptime_pct = fields.Integer('Ketersediaan 12 Bulan (%)', compute='_compute_maison_dashboard')
    uptime_grade = fields.Char('Kelas Ketersediaan', compute='_compute_maison_dashboard')
    next_preventive_date = fields.Date('Jadwal Preventif Berikutnya',
                                       compute='_compute_maison_dashboard')
    days_to_preventive = fields.Integer('Hari Menuju Preventif', compute='_compute_maison_dashboard')
    avg_repair_cost = fields.Monetary('Rata-rata Biaya per Pekerjaan', compute='_compute_maison_dashboard',
                                      currency_field='maison_currency_id')
    year_cost = fields.Monetary('Biaya Tahun Ini', compute='_compute_maison_dashboard',
                                currency_field='maison_currency_id')
    year_job_count = fields.Integer('Pekerjaan Tahun Ini', compute='_compute_maison_dashboard')
    age_label = fields.Char('Umur Pakai', compute='_compute_maison_dashboard')
    cost_ratio_label = fields.Char('Biaya Pemeliharaan / Harga', compute='_compute_maison_dashboard')
    last_repair_id = fields.Many2one('maintenance.request', 'Perbaikan Terakhir',
                                     compute='_compute_maison_dashboard')
    last_repair_date = fields.Date('Tanggal Perbaikan Terakhir', compute='_compute_maison_dashboard')
    last_repair_job_type = fields.Selection(JOB_TYPES, 'Jenis Pekerjaan', compute='_compute_maison_dashboard')
    last_repair_action = fields.Text('Tindakan', compute='_compute_maison_dashboard')
    last_repair_condition = fields.Selection(CONDITIONS, 'Kondisi Sesudah',
                                             compute='_compute_maison_dashboard')
    last_repair_cost = fields.Monetary('Biaya Perbaikan', compute='_compute_maison_dashboard',
                                       currency_field='maison_currency_id')
    maison_cost_ids = fields.One2many('maison.maintenance.cost', 'equipment_id', string='Rincian Biaya')

    def _compute_maison_dashboard(self):
        today = fields.Date.context_today(self)
        ends = _month_ends(today)
        year_start = today.replace(month=1, day=1)
        for eq in self:
            all_reqs = eq.sudo().maintenance_ids.filtered(lambda r: not r.archive)
            reqs = all_reqs.filtered(lambda r: r.stage_id.maison_role != 'cancelled')
            corrective = reqs.filtered(lambda r: r.job_type == 'corrective')

            spans = _downtime(eq, corrective, today)
            pct = _uptime(spans, today - timedelta(days=364), today)
            jobs = _open_backlog(all_reqs, ends)
            damage = [len(corrective.filtered(lambda r: r.request_date and r.request_date <= d))
                      for d in ends]
            costs = _checked_costs(reqs)
            cost = [sum(c.effective_amount for c in costs if c.date <= d) for d in ends]

            eq.uptime_pct = pct
            eq.uptime_grade = 'A' if pct >= 95 else 'B' if pct >= 85 else 'C' if pct >= 70 else 'D'
            eq.maison_kpi = {
                'jobs': {'value': str(jobs[-1]), 'series': jobs},
                'damage': {'value': str(damage[-1]), 'series': damage},
                'cost': {'value': formatLang(self.env, cost[-1], digits=0), 'series': cost},
                'uptime': {'value': f'{pct}%',
                           'series': [_uptime(spans, d.replace(day=1), d) for d in ends]},
            }

            planned = reqs.filtered(lambda r: r.maintenance_type == 'preventive'
                                    and not _is_closed(r) and r.schedule_date)
            nxt = min(planned.mapped('schedule_date')).date() if planned else False
            eq.next_preventive_date = nxt
            eq.days_to_preventive = (nxt - today).days if nxt else 0

            repaired = reqs.filtered(_is_repaired).sorted(
                lambda r: r.finish_date or r.close_date or date.min, reverse=True)
            last = repaired[:1]
            eq.last_repair_id = last
            eq.last_repair_date = (last.finish_date or last.close_date) if last else False
            eq.last_repair_job_type = last.job_type
            eq.last_repair_action = last.repair_action
            eq.last_repair_condition = last.equipment_condition
            eq.last_repair_cost = last.total_cost

            eq.avg_repair_cost = eq.total_cost / len(reqs) if reqs else 0
            this_year = reqs.filtered(lambda r: r.request_date and r.request_date >= year_start)
            eq.year_cost = sum(this_year.mapped('total_cost'))
            eq.year_job_count = len(this_year)
            if eq.effective_date and eq.effective_date <= today:
                eq.age_label = _('%s tahun', round((today - eq.effective_date).days / 365.25, 1))
            else:
                eq.age_label = False
            eq.cost_ratio_label = f'{round(100 * eq.total_cost / eq.cost)}%' if eq.cost else False

    @api.model
    def maison_dashboard_data(self):
        """Data dasbor Ringkasan (client action maison_cmms_dashboard).

        Memakai hak akses pengguna yang membuka dasbor: yang tidak boleh dilihat tidak dihitung.
        """
        today = fields.Date.context_today(self)
        ends = _month_ends(today)

        reqs = self.env['maintenance.request'].search([('archive', '=', False)])
        live = reqs.filtered(lambda r: r.stage_id.maison_role != 'cancelled')
        open_reqs = live.filtered(lambda r: not _is_closed(r))
        corrective = live.filtered(lambda r: r.job_type == 'corrective')
        equipments = self.search([])

        jobs = _open_backlog(reqs, ends)
        damage = _rolling_counts(corrective.mapped('request_date'), today)
        costs = _checked_costs(live)
        cost = list(accumulate(
            sum(c.effective_amount for c in costs if d.replace(day=1) <= c.date <= d) for d in ends))
        uptimes = [eq.maison_kpi['uptime']['series'] for eq in equipments]
        uptime_series = [round(sum(s[i] for s in uptimes) / len(uptimes)) for i in range(12)] if uptimes else []
        uptime_now = round(sum(equipments.mapped('uptime_pct')) / len(equipments)) if equipments else 100

        def when(r):
            d = r.schedule_date.date() if r.schedule_date else r.request_date
            return format_date(self.env, d) if d else ''

        role_rank = {'overdue': 0, 'verification': 1, 'new': 2}
        attention = open_reqs.filtered(lambda r: r.stage_id.maison_role in role_rank).sorted(
            lambda r: (role_rank[r.stage_id.maison_role], r.schedule_date or fields.Datetime.now()))
        planned = open_reqs.filtered(
            lambda r: r.maintenance_type == 'preventive' and r.schedule_date
            and r.stage_id.maison_role != 'overdue').sorted('schedule_date')
        availability = dict(self._fields['availability']._description_selection(self.env))
        down = equipments.filtered(lambda e: e.availability != 'tersedia')
        hour = fields.Datetime.context_timestamp(self, fields.Datetime.now()).hour

        return {
            'greeting': _('Selamat pagi') if hour < 11 else _('Selamat siang') if hour < 15
            else _('Selamat sore') if hour < 18 else _('Selamat malam'),
            'user': self.env.user.name,
            'today': format_date(self.env, today, date_format='EEEE, d MMMM y'),
            'kpi': {
                'open': {'value': str(jobs[-1]), 'series': jobs},
                'damage': {'value': str(damage[-1]), 'series': damage},
                'cost': {'value': formatLang(self.env, cost[-1], digits=0), 'series': cost},
                'uptime': {'value': f'{uptime_now}%', 'series': uptime_series},
            },
            'overdue_count': len(open_reqs.filtered(lambda r: r.stage_id.maison_role == 'overdue')),
            'attention': [{
                'id': r.id, 'name': r.name, 'equipment': r.equipment_id.name or '',
                'date': when(r), 'stage': r.stage_id.name, 'role': r.stage_id.maison_role,
            } for r in attention[:7]],
            'status': {
                'total': len(equipments),
                'ok': len(equipments) - len(down),
                'repair': len(down.filtered(lambda e: e.availability == 'dalam_perbaikan')),
                'stopped': len(down.filtered(lambda e: e.availability == 'tidak_dapat_digunakan')),
            },
            'down': [{
                'id': e.id, 'name': e.name, 'state': availability.get(e.availability),
                'stopped': e.availability == 'tidak_dapat_digunakan',
                'ready': format_date(self.env, e.estimated_ready_date) if e.estimated_ready_date else '',
            } for e in down[:6]],
            'planned': [{
                'id': r.id, 'name': r.name, 'equipment': r.equipment_id.name or '', 'date': when(r),
                'days': (r.schedule_date.date() - today).days,
            } for r in planned[:5]],
            'candidates': [{
                'id': e.id, 'name': e.name, 'repairs': e.repair_count,
            } for e in equipments.filtered('replacement_candidate')[:4]],
        }

    def action_maison_plan_preventive(self):
        action = self.action_maison_report_damage()
        action['name'] = _('Pemeliharaan Preventif')
        action['context']['default_maintenance_type'] = 'preventive'
        return action

    def _maison_repair_threshold(self):
        value = self.env['ir.config_parameter'].sudo().get_param(
            'maison_maintenance.repair_threshold', 2)
        try:
            return int(value)
        except ValueError:
            return 2

    @api.depends('condition', 'maintenance_ids.stage_id', 'maintenance_ids.stage_id.maison_role',
                 'maintenance_ids.maintenance_type', 'maintenance_ids.estimated_finish')
    def _compute_availability(self):
        for eq in self:
            in_repair = eq.sudo().maintenance_ids.filtered(
                lambda r: r.maintenance_type == 'corrective'
                and r.stage_id.maison_role in ('in_progress', 'overdue', 'verification'))
            dates = [d for d in in_repair.mapped('estimated_finish') if d]
            eq.estimated_ready_date = max(dates) if dates else False
            if eq.condition == 'tidak_aman':
                eq.availability = 'tidak_dapat_digunakan'
            else:
                eq.availability = 'dalam_perbaikan' if in_repair else 'tersedia'

    @api.depends('maintenance_ids.stage_id', 'maintenance_ids.stage_id.maison_role',
                 'maintenance_ids.maintenance_type', 'maintenance_ids.job_type',
                 'maintenance_ids.total_cost', 'maintenance_ids.pending_cost',
                 'maintenance_ids.archive', 'maintenance_ids.repair_action',
                 'maintenance_ids.finish_date', 'maintenance_ids.inspection_date',
                 'maintenance_ids.equipment_condition', 'maintenance_ids.verify_result')
    def _compute_maison_stats(self):
        threshold = self._maison_repair_threshold()
        for eq in self:
            reqs = eq.sudo().maintenance_ids.filtered(lambda r: not r.archive)
            corrective = reqs.filtered(lambda r: r.job_type == 'corrective')
            repaired = corrective.filtered(
                lambda r: _is_repaired(r) and (r.repair_action or '').strip())
            open_corrective = corrective.filtered(lambda r: not _is_closed(r))
            live = reqs.filtered(lambda r: r.stage_id.maison_role != 'cancelled')
            eq.repair_count = len(repaired)
            eq.damage_count = len(corrective.filtered(
                lambda r: r.stage_id.maison_role != 'cancelled'))
            eq.total_cost = sum(live.mapped('total_cost'))
            eq.pending_cost = sum(live.mapped('pending_cost'))

            evidence = False
            if len(repaired) >= threshold:
                dates = sorted(d for d in repaired.mapped('finish_date') if d)
                ref_date = dates[threshold - 1] if len(dates) >= threshold else False
                if open_corrective:
                    evidence = _('Laporan kerusakan baru: %s', open_corrective[0].name)
                else:
                    for r in reqs.filtered(lambda x: x.job_type in ('inspection', 'preventive')
                                           and x.verify_result == 'accepted'
                                           and x.equipment_condition in ('rusak', 'tidak_aman')):
                        proof_date = r.inspection_date or r.finish_date
                        if not ref_date or (proof_date and proof_date >= ref_date):
                            evidence = _('Hasil inspeksi terverifikasi: %s', r.name)
                            break
            eq.last_condition_evidence = evidence
            eq.replacement_candidate = bool(len(repaired) >= threshold and evidence)

    def action_maison_report_damage(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Laporan Kerusakan'),
            'res_model': 'maintenance.request',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_equipment_id': self.id,
                'default_maintenance_type': 'corrective',
                'default_maintenance_team_id': self.maintenance_team_id.id,
            },
        }

    def _search_replacement_candidate(self, operator, value):
        equipments = self.sudo().search([])
        ids = equipments.filtered('replacement_candidate').ids
        positive = (operator == '=' and value) or (operator == '!=' and not value)
        return [('id', 'in' if positive else 'not in', ids)]
