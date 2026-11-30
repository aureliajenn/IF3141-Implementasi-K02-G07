# -*- coding: utf-8 -*-
from odoo import _, api, fields, models

from .request import CONDITIONS

OPEN_ROLES = ('new', 'scheduled', 'in_progress', 'overdue', 'verification')


def _is_closed(req):
    role = req.stage_id.maison_role
    return role in ('done', 'cancelled') or (not role and req.stage_id.done)


def _is_repaired(req):
    role = req.stage_id.maison_role
    return role == 'done' or (not role and req.stage_id.done)


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'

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
            # Hanya perbaikan korektif berstatus Ditutup yang memiliki bukti tindakan (FR-06).
            repaired = corrective.filtered(
                lambda r: _is_repaired(r) and (r.repair_action or '').strip())
            open_corrective = corrective.filtered(lambda r: not _is_closed(r))
            live = reqs.filtered(lambda r: r.stage_id.maison_role != 'cancelled')
            eq.repair_count = len(repaired)
            eq.damage_count = len(corrective.filtered(
                lambda r: r.stage_id.maison_role != 'cancelled'))
            eq.total_cost = sum(live.mapped('total_cost'))
            eq.pending_cost = sum(live.mapped('pending_cost'))

            # Bukti masih rusak setelah perbaikan ke-N: laporan kerusakan baru, atau hasil
            # inspeksi/pemeriksaan ulang yang diverifikasi Coordinator.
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

    def _search_replacement_candidate(self, operator, value):
        equipments = self.sudo().search([])
        ids = equipments.filtered('replacement_candidate').ids
        positive = (operator == '=' and value) or (operator == '!=' and not value)
        return [('id', 'in' if positive else 'not in', ids)]
