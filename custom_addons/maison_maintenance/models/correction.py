# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from odoo.tools.misc import formatLang

from .cost import COST_TYPES


class MaisonMaintenanceCorrection(models.Model):
    """Tabel Koreksi (D-10). Catatan koreksi tidak dapat diubah atau dihapus (CR-01)."""
    _name = 'maison.maintenance.correction'
    _description = 'Catatan Koreksi'
    _order = 'correction_time desc, id desc'

    object_type = fields.Selection(
        [('cost', 'Biaya'), ('request', 'Pekerjaan')], string='Jenis Objek', required=True,
        default='cost')
    cost_id = fields.Many2one('maison.maintenance.cost', string='Biaya', ondelete='restrict',
                              index=True)
    request_id = fields.Many2one('maintenance.request', string='Pekerjaan', ondelete='restrict',
                                 index=True)
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    field_label = fields.Char('Data yang Dikoreksi')
    old_value = fields.Text('Nilai Sebelum')
    new_value = fields.Text('Nilai Sesudah')
    new_amount = fields.Monetary('Nominal Baru', currency_field='currency_id')
    new_cost_type = fields.Selection(COST_TYPES, string='Jenis Biaya Baru')
    reason = fields.Text('Alasan Koreksi', required=True)
    user_id = fields.Many2one('res.users', string='Dikoreksi Oleh', default=lambda s: s.env.uid,
                              readonly=True)
    correction_time = fields.Datetime('Waktu Koreksi', default=fields.Datetime.now, readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        costs_to_reset = self.env['maison.maintenance.cost']
        for vals in vals_list:
            if not (vals.get('reason') or '').strip():
                raise ValidationError(_('Alasan koreksi wajib diisi.'))
            if vals.get('object_type', 'cost') == 'cost':
                cost = self.env['maison.maintenance.cost'].browse(vals.get('cost_id'))
                if not cost:
                    raise ValidationError(_('Pilih biaya yang akan dikoreksi.'))
                if not (vals.get('new_amount') or vals.get('new_cost_type')):
                    raise ValidationError(_('Isi nominal baru atau jenis biaya baru.'))
                if vals.get('new_amount') and vals['new_amount'] <= 0:
                    raise ValidationError(_('Nominal baru harus lebih besar dari nol.'))
                type_labels = dict(COST_TYPES)
                def money(value, cost=cost):
                    return formatLang(self.env, value, currency_obj=cost.currency_id)

                vals['old_value'] = _('Nominal: %(amount)s; Jenis: %(type)s',
                                      amount=money(cost.effective_amount),
                                      type=type_labels.get(cost.effective_cost_type, ''))
                new_parts = []
                if vals.get('new_amount'):
                    new_parts.append(_('Nominal: %s', money(vals['new_amount'])))
                if vals.get('new_cost_type'):
                    new_parts.append(_('Jenis: %s', type_labels.get(vals['new_cost_type'], '')))
                vals['new_value'] = '; '.join(new_parts)
                vals['field_label'] = _('Nominal / Jenis Biaya')
                costs_to_reset |= cost
            else:
                if not vals.get('request_id'):
                    raise ValidationError(_('Pilih pekerjaan yang akan dikoreksi.'))
                if not (vals.get('field_label') and vals.get('new_value')):
                    raise ValidationError(_('Isi data yang dikoreksi dan nilai sesudahnya.'))
        records = super().create(vals_list)
        # Biaya yang dikoreksi kembali menunggu pemeriksaan Coordinator.
        costs_to_reset.sudo().write({
            'check_status': 'pending', 'checker_id': False, 'check_time': False})
        return records

    def write(self, vals):
        raise UserError(_('Catatan koreksi tidak dapat diubah. Buat koreksi baru bila diperlukan.'))

    def unlink(self):
        raise UserError(_('Catatan koreksi tidak dapat dihapus.'))
