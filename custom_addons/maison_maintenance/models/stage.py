# -*- coding: utf-8 -*-
from odoo import fields, models

STAGE_ROLES = [
    ('new', 'Permintaan Baru'),
    ('scheduled', 'Dijadwalkan'),
    ('in_progress', 'Dalam Pengerjaan'),
    ('overdue', 'Terlambat'),
    ('verification', 'Menunggu Verifikasi'),
    ('done', 'Ditutup'),
    ('cancelled', 'Dibatalkan'),
]


class MaintenanceStage(models.Model):
    _inherit = 'maintenance.stage'

    maison_role = fields.Selection(
        STAGE_ROLES, string='Peran Status',
        help='Menghubungkan tahapan dengan tujuh status pada State Transition Diagram. '
             'Aturan perpindahan status, validasi, dan pengingat otomatis memakai peran ini, '
             'sehingga nama tahapan boleh diganti tanpa mengubah kode.')
