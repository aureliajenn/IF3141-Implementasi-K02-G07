# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

# Jenis biaya mengikuti IW-05 (Milestone 3) dan UC-07: jasa servis, suku cadang, penggantian.
COST_TYPES = [
    ('jasa_vendor', 'Jasa Servis'),
    ('suku_cadang', 'Suku Cadang'),
    ('penggantian', 'Penggantian Komponen'),
]

CHECK_STATUS = [
    ('pending', 'Menunggu Pemeriksaan'),
    ('checked', 'Sudah Diperiksa'),
]

# Kolom nilai awal. Setelah biaya diperiksa (atau pernah dikoreksi) kolom ini terkunci;
# perubahan hanya lewat Catatan Koreksi (CR-01).
PROTECTED_FIELDS = {'request_id', 'date', 'cost_type', 'amount', 'receipt', 'receipt_filename'}


class MaisonMaintenanceCost(models.Model):
    """Tabel Biaya (D-06)."""
    _name = 'maison.maintenance.cost'
    _description = 'Biaya Pemeliharaan'
    _order = 'date desc, id desc'
    _rec_name = 'request_id'

    request_id = fields.Many2one('maintenance.request', string='Pekerjaan', required=True,
                                 ondelete='cascade', index=True)
    equipment_id = fields.Many2one('maintenance.equipment', string='Peralatan',
                                   related='request_id.equipment_id', store=True, index=True)
    company_id = fields.Many2one('res.company', related='request_id.company_id', store=True)
    currency_id = fields.Many2one('res.currency', related='company_id.currency_id')
    date = fields.Date('Tanggal Pengeluaran', required=True, default=fields.Date.context_today)
    cost_type = fields.Selection(COST_TYPES, string='Jenis Biaya', required=True,
                                 default='suku_cadang')
    amount = fields.Monetary('Nominal (Awal)', required=True, currency_field='currency_id')
    receipt = fields.Binary('Bukti Pengeluaran', attachment=True)
    receipt_filename = fields.Char('Nama Berkas Bukti')
    note = fields.Char('Keterangan')
    user_id = fields.Many2one('res.users', string='Dicatat Oleh', default=lambda s: s.env.uid,
                              readonly=True)
    record_time = fields.Datetime('Waktu Dicatat', default=fields.Datetime.now, readonly=True,
                                  copy=False)

    # Pemeriksaan oleh Engineering & Maintenance Coordinator (FR-07)
    check_status = fields.Selection(CHECK_STATUS, string='Status Pemeriksaan', default='pending',
                                    required=True, readonly=True, copy=False, index=True)
    checker_id = fields.Many2one('res.users', string='Diperiksa Oleh', readonly=True, copy=False)
    check_time = fields.Datetime('Waktu Pemeriksaan', readonly=True, copy=False)

    # Koreksi (CR-01): nilai awal tidak ditimpa; nilai berlaku dihitung dari koreksi terakhir.
    correction_ids = fields.One2many('maison.maintenance.correction', 'cost_id', string='Koreksi')
    effective_amount = fields.Monetary('Nominal Berlaku', compute='_compute_effective', store=True,
                                       currency_field='currency_id')
    effective_cost_type = fields.Selection(COST_TYPES, string='Jenis Biaya Berlaku',
                                           compute='_compute_effective', store=True)
    is_locked = fields.Boolean('Terkunci', compute='_compute_is_locked')

    @api.depends('amount', 'cost_type', 'correction_ids.new_amount', 'correction_ids.new_cost_type')
    def _compute_effective(self):
        for rec in self:
            amount, ctype = rec.amount, rec.cost_type
            for corr in rec.correction_ids.sorted(lambda c: (c.correction_time, c.id)):
                if corr.new_amount:
                    amount = corr.new_amount
                if corr.new_cost_type:
                    ctype = corr.new_cost_type
            rec.effective_amount = amount
            rec.effective_cost_type = ctype

    @api.depends('check_status', 'correction_ids')
    def _compute_is_locked(self):
        for rec in self:
            rec.is_locked = rec.check_status == 'checked' or bool(rec.correction_ids)

    @api.constrains('amount')
    def _check_amount(self):
        for rec in self:
            if rec.amount <= 0:
                raise ValidationError(_('Nominal biaya harus lebih besar dari nol.'))

    @api.constrains('amount', 'receipt', 'receipt_filename')
    def _check_receipt(self):
        # Impor data dummy (CSV) tidak membawa berkas; antarmuka tetap mewajibkan bukti.
        if self.env.context.get('import_file'):
            return
        for rec in self:
            if not rec.receipt:
                raise ValidationError(_(
                    'Bukti pengeluaran (nota atau invoice) wajib dilampirkan sebelum biaya disimpan.'))

    def write(self, vals):
        if PROTECTED_FIELDS & set(vals) and any(rec.is_locked for rec in self):
            raise UserError(_(
                'Biaya yang sudah diperiksa atau pernah dikoreksi tidak dapat diubah langsung. '
                'Gunakan tombol "Koreksi Biaya" agar nilai awal tetap tersimpan.'))
        return super().write(vals)

    def unlink(self):
        if any(rec.check_status == 'checked' or rec.correction_ids for rec in self):
            raise UserError(_('Biaya yang sudah diperiksa atau pernah dikoreksi tidak dapat dihapus.'))
        return super().unlink()

    def action_check(self):
        if not self.env.user.has_group('maintenance.group_equipment_manager'):
            raise UserError(_('Hanya Engineering & Maintenance Coordinator yang dapat memeriksa biaya.'))
        for rec in self.filtered(lambda r: r.check_status != 'checked'):
            rec.write({
                'check_status': 'checked',
                'checker_id': self.env.uid,
                'check_time': fields.Datetime.now(),
            })
        return True

    def action_open_correction(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Koreksi Biaya'),
            'res_model': 'maison.maintenance.correction',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_object_type': 'cost', 'default_cost_id': self.id},
        }
