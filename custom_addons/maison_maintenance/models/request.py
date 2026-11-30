# -*- coding: utf-8 -*-
from datetime import timedelta

from markupsafe import Markup

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .stage import STAGE_ROLES

CONDITIONS = [
    ('baik', 'Baik'),
    ('perlu_perhatian', 'Perlu Perhatian'),
    ('rusak', 'Rusak'),
    ('tidak_aman', 'Tidak Aman (Tidak Dapat Digunakan)'),
]

JOB_TYPES = [
    ('corrective', 'Korektif'),
    ('preventive', 'Preventif'),
    ('inspection', 'Inspeksi'),
]

VERIFY_RESULTS = [
    ('accepted', 'Diterima'),
    ('rejected', 'Ditolak'),
]

# Penanda pada status Menunggu Verifikasi (diturunkan dari data verifikasi dan konfirmasi).
VERIFICATION_MARKERS = [
    ('wait_both', 'Menunggu verifikasi Coordinator dan konfirmasi pengguna peralatan'),
    ('wait_verify', 'Menunggu verifikasi Engineering & Maintenance Coordinator'),
    ('wait_confirm', 'Menunggu konfirmasi pengguna peralatan'),
]

OPS_APPROVAL_STATES = [
    ('none', 'Tidak Perlu Persetujuan'),
    ('pending', 'Menunggu Persetujuan Operational Manager'),
    ('approved', 'Disetujui'),
    ('rejected', 'Ditolak'),
]

# Perpindahan status yang sah, mengikuti State Transition Diagram (QR-01).
TRANSITIONS = {
    'new': {'scheduled', 'in_progress', 'cancelled'},
    'scheduled': {'in_progress', 'overdue', 'cancelled'},
    'in_progress': {'verification'},
    'overdue': {'in_progress', 'verification'},
    'verification': {'done', 'in_progress'},
    'done': set(),
    'cancelled': set(),
}


class MaisonMaintenanceStatusLog(models.Model):
    """Tabel Log Perubahan Status (D-08)."""
    _name = 'maison.maintenance.status.log'
    _description = 'Log Perubahan Status Pekerjaan'
    _order = 'change_time desc, id desc'

    request_id = fields.Many2one('maintenance.request', string='Pekerjaan', required=True,
                                 ondelete='cascade', index=True)
    change_time = fields.Datetime('Waktu Perubahan', required=True, default=fields.Datetime.now)
    stage_id = fields.Many2one('maintenance.stage', string='Status', required=True,
                               ondelete='restrict')
    cancel_reason = fields.Text('Alasan Pembatalan')
    delay_reason = fields.Text('Alasan Keterlambatan')
    user_id = fields.Many2one('res.users', string='Diubah Oleh')


class MaintenanceRequest(models.Model):
    _inherit = 'maintenance.request'

    stage_role = fields.Selection(related='stage_id.maison_role', string='Peran Status')
    # Teks nama peralatan untuk kolom daftar (tanpa aturan domain yang bergantung company_id).
    equipment_name = fields.Char(related='equipment_id.name', string='Peralatan')

    # Laporan kerusakan (D-04)
    incident_time = fields.Datetime('Waktu Kejadian')
    incident_location = fields.Char('Lokasi Kejadian')
    impact = fields.Char('Dampak Operasional')

    # Hasil inspeksi dan perbaikan (D-05)
    inspection_date = fields.Date('Tanggal Pemeriksaan', copy=False)
    inspection_result = fields.Text('Hasil Inspeksi', copy=False)
    equipment_condition = fields.Selection(CONDITIONS, string='Kondisi Peralatan', copy=False)
    damage_findings = fields.Text('Temuan Kerusakan', copy=False)
    repair_action = fields.Text('Tindakan Perbaikan', copy=False)
    executor_type = fields.Selection(
        [('internal', 'Internal'), ('vendor', 'Vendor')], string='Pelaksana', default='internal')
    vendor_id = fields.Many2one('res.partner', string='Vendor Servis')
    finish_date = fields.Date('Tanggal Selesai', copy=False)
    equipment_ready = fields.Boolean('Peralatan Siap Dipakai', copy=False)
    ready_confirm_time = fields.Datetime('Waktu Konfirmasi Kesiapan', readonly=True, copy=False)
    ready_confirmer_id = fields.Many2one('res.users', string='Dikonfirmasi Oleh', readonly=True,
                                         copy=False)
    # Jenis pekerjaan dan bukti kondisi (FR-06)
    job_type = fields.Selection(JOB_TYPES, string='Jenis Pekerjaan', compute='_compute_job_type',
                                store=True, readonly=False, copy=False)
    condition_evidence = fields.Binary('Bukti Kondisi Peralatan', attachment=True, copy=False)
    condition_evidence_filename = fields.Char('Nama Berkas Bukti Kondisi', copy=False)
    # Verifikasi oleh Engineering & Maintenance Coordinator (FR-05)
    verify_result = fields.Selection(VERIFY_RESULTS, string='Hasil Verifikasi', readonly=True,
                                     copy=False)
    verifier_id = fields.Many2one('res.users', string='Diverifikasi Oleh', readonly=True,
                                  copy=False)
    verify_time = fields.Datetime('Waktu Verifikasi', readonly=True, copy=False)
    verification_marker = fields.Selection(VERIFICATION_MARKERS, string='Penanda',
                                           compute='_compute_verification_marker')
    correction_ids = fields.One2many('maison.maintenance.correction', 'request_id',
                                     string='Koreksi')
    cancel_reason = fields.Text('Alasan Pembatalan', copy=False)
    # Alasan keterlambatan (UC-05 langkah 5b, CR-02)
    delay_reason = fields.Text(
        'Alasan Keterlambatan', copy=False, tracking=True,
        help='Wajib diisi sebelum pekerjaan berstatus Terlambat dilanjutkan, misalnya menunggu '
             'vendor servis atau suku cadang. Dibahas bersama petugas sebelum evaluasi (CR-02).')
    # Perkiraan selesai untuk area operasional (IW-07, DF-14)
    estimated_finish = fields.Date(
        'Perkiraan Selesai', copy=False, tracking=True,
        help='Perkiraan tanggal peralatan dapat dipakai kembali. Ditampilkan kepada pelapor '
             'area operasional sebagai status ketersediaan peralatan.')
    # Persetujuan waktu pelaksanaan oleh Operational Manager (UC-02, OW-04)
    ops_impact = fields.Boolean(
        'Berdampak pada Operasional', copy=False, tracking=True,
        help='Centang bila pekerjaan mengharuskan peralatan dihentikan sehingga mengganggu '
             'produksi atau pelayanan. Waktu pelaksanaan harus disetujui Operational Manager '
             'sebelum pekerjaan dimulai.')
    ops_approval_state = fields.Selection(
        OPS_APPROVAL_STATES, string='Persetujuan Waktu Pelaksanaan', default='none',
        readonly=True, copy=False, tracking=True)
    ops_approver_id = fields.Many2one('res.users', string='Disetujui Oleh', readonly=True,
                                      copy=False)
    ops_approval_time = fields.Datetime('Waktu Persetujuan', readonly=True, copy=False)
    ops_approval_note = fields.Char('Catatan Persetujuan', copy=False)
    last_reminder_date = fields.Date('Pengingat Terakhir', copy=False, readonly=True)

    # Biaya (D-06) dan log status (D-08)
    cost_ids = fields.One2many('maison.maintenance.cost', 'request_id', string='Biaya')
    maison_currency_id = fields.Many2one('res.currency', related='company_id.currency_id')
    total_cost = fields.Monetary('Total Biaya (Sudah Diperiksa)', compute='_compute_total_cost',
                                 store=True, currency_field='maison_currency_id')
    pending_cost = fields.Monetary('Biaya Menunggu Pemeriksaan', compute='_compute_total_cost',
                                   store=True, currency_field='maison_currency_id')
    status_log_ids = fields.One2many('maison.maintenance.status.log', 'request_id',
                                     string='Riwayat Status', copy=False)

    # ------------------------------------------------------------------
    # Compute / onchange
    # ------------------------------------------------------------------
    @api.depends('cost_ids.effective_amount', 'cost_ids.check_status')
    def _compute_total_cost(self):
        # Rekap hanya memuat biaya yang sudah diperiksa; sisanya dipisah (FR-07, FR-08).
        for rec in self:
            costs = rec.sudo().cost_ids
            rec.total_cost = sum(
                costs.filtered(lambda c: c.check_status == 'checked').mapped('effective_amount'))
            rec.pending_cost = sum(
                costs.filtered(lambda c: c.check_status != 'checked').mapped('effective_amount'))

    @api.depends('maintenance_type')
    def _compute_job_type(self):
        for rec in self:
            if rec.maintenance_type == 'preventive':
                if rec.job_type != 'inspection':
                    rec.job_type = 'preventive'
            else:
                rec.job_type = 'corrective'

    @api.depends('stage_id.maison_role', 'verify_result', 'equipment_ready')
    def _compute_verification_marker(self):
        for rec in self:
            marker = False
            if rec.stage_id.maison_role == 'verification':
                verified = rec.verify_result == 'accepted'
                if not verified and not rec.equipment_ready:
                    marker = 'wait_both'
                elif not verified:
                    marker = 'wait_verify'
                elif not rec.equipment_ready:
                    marker = 'wait_confirm'
            rec.verification_marker = marker

    @api.constrains('equipment_id', 'name')
    def _check_equipment_registered(self):
        # Laporan dan pekerjaan harus terhubung dengan peralatan terdaftar (QR-07, UC-06).
        if self.env.context.get('import_file'):
            return
        for rec in self:
            if not rec.equipment_id:
                raise ValidationError(_(
                    'Pilih peralatan terdaftar untuk pekerjaan "%s". Laporan kerusakan dan '
                    'pekerjaan pemeliharaan tidak boleh tanpa peralatan.', rec.name))

    @api.onchange('ops_impact')
    def _onchange_ops_impact(self):
        if not self.ops_impact and self.ops_approval_state == 'pending':
            self.ops_approval_state = 'none'

    @api.onchange('equipment_id')
    def _onchange_equipment_id_maison(self):
        if self.equipment_id:
            self.vendor_id = self.equipment_id.partner_id
            self.incident_location = self.equipment_id.location

    # ------------------------------------------------------------------
    # Create / write / unlink
    # ------------------------------------------------------------------
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('equipment_ready'):
                if not vals.get('ready_confirm_time'):
                    vals['ready_confirm_time'] = fields.Datetime.now()
                if not vals.get('ready_confirmer_id'):
                    vals['ready_confirmer_id'] = self.env.uid
        records = super().create(vals_list)
        for rec in records:
            rec._maison_log_status()
        records._maison_sync_unsafe_condition()
        # Pekerjaan yang sudah selesai dikerjakan, ditutup, atau dibatalkan tidak perlu aktivitas jadwal.
        records.filtered(
            lambda r: r.stage_id.maison_role in ('verification', 'done', 'cancelled')
        ).activity_unlink(['maintenance.mail_act_maintenance_request'])
        return records

    def write(self, vals):
        stage_changed = 'stage_id' in vals
        old_stages = {}
        if stage_changed:
            # 'archive' ditulis oleh tombol Batalkan / Buka Kembali bawaan Odoo.
            if 'archive' not in vals:
                self._maison_validate_stage_change(vals)
            old_stages = {rec.id: rec.stage_id.id for rec in self}
            old_role_map = {rec.id: rec.stage_id.maison_role for rec in self}
            new_stage = self.env['maintenance.stage'].browse(vals['stage_id'])
            if new_stage.maison_role == 'verification' and any(
                    rec.stage_id != new_stage for rec in self):
                # Setiap pengajuan ke Menunggu Verifikasi memulai verifikasi dan konfirmasi baru.
                vals = dict(vals)
                for key in ('verify_result', 'verifier_id', 'verify_time',
                            'ready_confirmer_id', 'ready_confirm_time', 'equipment_ready'):
                    vals.setdefault(key, False)
        if 'schedule_date' in vals and any(
                rec.ops_approval_state == 'approved' and rec.schedule_date
                and fields.Datetime.to_datetime(vals['schedule_date']) != rec.schedule_date
                for rec in self):
            # Waktu pelaksanaan berubah: persetujuan Operational Manager harus diulang.
            vals = dict(vals, ops_approval_state='pending', ops_approver_id=False,
                        ops_approval_time=False)
        if vals.get('equipment_ready'):
            vals = dict(vals)
            vals.setdefault('ready_confirm_time', fields.Datetime.now())
            vals.setdefault('ready_confirmer_id', self.env.uid)

        res = super().write(vals)

        if stage_changed:
            for rec in self:
                if old_stages.get(rec.id) != rec.stage_id.id:
                    rec._maison_log_status()
                    if rec.stage_id.maison_role == 'done':
                        rec._maison_finish()
                    if rec.stage_id.maison_role in ('verification', 'done', 'cancelled'):
                        # Pekerjaan teknisi selesai; tidak ada lagi tenggat jadwal yang perlu diingatkan.
                        rec.activity_unlink(['maintenance.mail_act_maintenance_request'])
                    elif old_role_map.get(rec.id) == 'verification':
                        rec.activity_update()
        if vals.get('equipment_condition') == 'tidak_aman':
            self._maison_sync_unsafe_condition()
        return res

    def unlink(self):
        for rec in self:
            if rec.stage_id.maison_role in ('done', 'cancelled'):
                raise UserError(_(
                    'Riwayat pekerjaan yang sudah ditutup tidak boleh dihapus. '
                    'Pekerjaan "%s" dapat diarsipkan bila perlu.', rec.name))
        return super().unlink()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _maison_validate_stage_change(self, vals):
        new_stage = self.env['maintenance.stage'].browse(vals['stage_id'])
        new_role = new_stage.maison_role
        if not new_role:
            return
        labels = dict(STAGE_ROLES)
        for rec in self:
            if rec.stage_id == new_stage:
                continue
            old_role = rec.stage_id.maison_role

            def val(fname, rec=rec):
                return vals[fname] if fname in vals else rec[fname]

            if old_role and new_role not in TRANSITIONS.get(old_role, set()):
                raise ValidationError(_(
                    'Perpindahan status dari "%(old)s" ke "%(new)s" tidak diperbolehkan '
                    'untuk pekerjaan "%(name)s".',
                    old=labels[old_role], new=labels[new_role], name=rec.name))

            if old_role == 'overdue' and new_role in ('in_progress', 'verification') \
                    and not (val('delay_reason') or '').strip():
                raise ValidationError(_(
                    'Isi "Alasan Keterlambatan" sebelum melanjutkan pekerjaan "%s" yang '
                    'berstatus Terlambat (misalnya menunggu vendor atau suku cadang).', rec.name))

            if new_role == 'in_progress' and val('ops_impact') \
                    and val('ops_approval_state') != 'approved':
                raise ValidationError(_(
                    'Pekerjaan "%s" berdampak pada operasional. Waktu pelaksanaan harus '
                    'disetujui Operational Manager sebelum pekerjaan dimulai.', rec.name))

            if new_role == 'cancelled' and not (val('cancel_reason') or '').strip():
                raise ValidationError(_(
                    'Isi "Alasan Pembatalan" sebelum membatalkan pekerjaan "%s".', rec.name))

            if new_role in ('verification', 'done'):
                missing = []
                if not val('inspection_result'):
                    missing.append(_('Hasil Inspeksi'))
                if not val('equipment_condition'):
                    missing.append(_('Kondisi Peralatan'))
                if new_role == 'done':
                    if val('job_type') == 'corrective' and not val('repair_action'):
                        missing.append(_('Tindakan Perbaikan'))
                    if val('verify_result') != 'accepted':
                        missing.append(_('Verifikasi (Diterima) oleh Engineering & Maintenance Coordinator'))
                    if not val('equipment_ready'):
                        missing.append(_('Konfirmasi "Peralatan Siap Dipakai" oleh pengguna peralatan'))
                if missing:
                    raise ValidationError(_(
                        'Pekerjaan "%(name)s" belum dapat dipindah ke "%(new)s". '
                        'Lengkapi dahulu: %(missing)s.',
                        name=rec.name, new=labels[new_role], missing=', '.join(missing)))
                if new_role == 'done' and val('equipment_condition') == 'tidak_aman':
                    raise ValidationError(_(
                        'Pekerjaan "%s" tidak dapat diselesaikan karena kondisi peralatan '
                        'masih Tidak Aman.', rec.name))

    # ------------------------------------------------------------------
    # Verifikasi, konfirmasi, dan penutupan pekerjaan (FR-05)
    # ------------------------------------------------------------------
    def _maison_stage_by_role(self, role):
        return self.env['maintenance.stage'].search([('maison_role', '=', role)], limit=1)

    def _maison_try_close(self):
        """Pekerjaan ditutup otomatis bila verifikasi diterima dan konfirmasi tercatat."""
        done_stage = self._maison_stage_by_role('done')
        if not done_stage:
            return
        for rec in self:
            if (rec.stage_id.maison_role == 'verification'
                    and rec.verify_result == 'accepted' and rec.equipment_ready):
                rec.sudo().write({'stage_id': done_stage.id})

    def action_maison_verify(self):
        """Coordinator menerima hasil pekerjaan."""
        if not self.env.user.has_group('maintenance.group_equipment_manager'):
            raise UserError(_('Hanya Engineering & Maintenance Coordinator yang dapat memverifikasi.'))
        for rec in self:
            if rec.stage_id.maison_role != 'verification':
                raise UserError(_(
                    'Pekerjaan "%s" harus berstatus Menunggu Verifikasi.', rec.name))
            missing = []
            if not rec.inspection_result:
                missing.append(_('Hasil Inspeksi'))
            if not rec.equipment_condition:
                missing.append(_('Kondisi Peralatan'))
            if rec.job_type == 'corrective' and not rec.repair_action:
                missing.append(_('Tindakan Perbaikan'))
            if missing:
                raise UserError(_(
                    'Catatan pekerjaan "%(name)s" belum lengkap: %(missing)s.',
                    name=rec.name, missing=', '.join(missing)))
            rec.write({
                'verify_result': 'accepted',
                'verifier_id': self.env.uid,
                'verify_time': fields.Datetime.now(),
            })
            rec._maison_try_close()
        return True

    def action_maison_reject(self):
        """Coordinator menolak hasil pekerjaan; pekerjaan kembali ke Dalam Pengerjaan."""
        if not self.env.user.has_group('maintenance.group_equipment_manager'):
            raise UserError(_('Hanya Engineering & Maintenance Coordinator yang dapat memverifikasi.'))
        progress = self._maison_stage_by_role('in_progress')
        if not progress:
            raise UserError(_('Tahapan dengan Peran Status "Dalam Pengerjaan" belum ada.'))
        for rec in self:
            if rec.stage_id.maison_role != 'verification':
                raise UserError(_(
                    'Pekerjaan "%s" harus berstatus Menunggu Verifikasi.', rec.name))
            rec.write({
                'verify_result': 'rejected',
                'verifier_id': self.env.uid,
                'verify_time': fields.Datetime.now(),
            })
            rec.write({'stage_id': progress.id})
        return True

    def action_maison_confirm_ready(self):
        """Pengguna peralatan (Head Bar atau Head Chef) mengonfirmasi peralatan siap."""
        user = self.env.user
        if not (user.has_group('maison_maintenance.group_ready_confirmer')
                or user.has_group('base.group_system')):
            raise UserError(_(
                'Hanya pengguna peralatan (Head Bar atau Head Chef) yang dapat mengonfirmasi kesiapan.'))
        for rec in self:
            if rec.stage_id.maison_role != 'verification':
                raise UserError(_(
                    'Pekerjaan "%s" harus berstatus Menunggu Verifikasi.', rec.name))
            rec.sudo().write({
                'equipment_ready': True,
                'ready_confirmer_id': self.env.uid,
                'ready_confirm_time': fields.Datetime.now(),
            })
            rec._maison_try_close()
        return True

    # ------------------------------------------------------------------
    # Persetujuan waktu pelaksanaan oleh Operational Manager (UC-02, OW-04)
    # ------------------------------------------------------------------
    def _maison_partners_of(self, group_xmlid):
        group = self.env.ref(group_xmlid, raise_if_not_found=False)
        if not group:
            return self.env['res.partner']
        return group.sudo().users.filtered('active').mapped('partner_id')

    def action_maison_request_ops_approval(self):
        if not self.env.user.has_group('maintenance.group_equipment_manager'):
            raise UserError(_('Hanya Engineering & Maintenance Coordinator yang dapat mengajukan '
                              'persetujuan waktu pelaksanaan.'))
        partners = self._maison_partners_of('maison_maintenance.group_ops_approver')
        for rec in self:
            if not rec.schedule_date:
                raise UserError(_('Isi "Tanggal Terjadwal" pekerjaan "%s" sebelum mengajukan '
                                  'persetujuan.', rec.name))
            rec.write({'ops_impact': True, 'ops_approval_state': 'pending',
                       'ops_approver_id': False, 'ops_approval_time': False})
            when = fields.Datetime.context_timestamp(rec, rec.schedule_date).strftime('%d/%m/%Y %H:%M')
            rec.message_post(
                body=Markup('<p>Mohon persetujuan waktu pelaksanaan <b>%s</b> untuk peralatan '
                            '<b>%s</b> pada <b>%s</b>. Peralatan akan dihentikan sementara.</p>')
                % (rec.name, rec.equipment_id.name or '-', when),
                subject=_('Persetujuan waktu pelaksanaan: %s', rec.name),
                partner_ids=partners.ids, message_type='comment',
                subtype_xmlid='mail.mt_comment')
        return True

    def _maison_check_ops_approver(self):
        if not (self.env.user.has_group('maison_maintenance.group_ops_approver')
                or self.env.user.has_group('base.group_system')):
            raise UserError(_('Hanya Operational Manager yang dapat menyetujui waktu pelaksanaan.'))

    def action_maison_ops_approve(self):
        self._maison_check_ops_approver()
        for rec in self:
            if rec.ops_approval_state != 'pending':
                raise UserError(_('Pekerjaan "%s" tidak sedang menunggu persetujuan.', rec.name))
            rec.sudo().write({'ops_approval_state': 'approved', 'ops_approver_id': self.env.uid,
                              'ops_approval_time': fields.Datetime.now()})
            rec.sudo().message_post(body=_('Waktu pelaksanaan disetujui oleh %s.', self.env.user.name),
                                    message_type='comment', subtype_xmlid='mail.mt_note')
        return True

    def action_maison_ops_reject(self):
        self._maison_check_ops_approver()
        for rec in self:
            if rec.ops_approval_state != 'pending':
                raise UserError(_('Pekerjaan "%s" tidak sedang menunggu persetujuan.', rec.name))
            rec.sudo().write({'ops_approval_state': 'rejected', 'ops_approver_id': self.env.uid,
                              'ops_approval_time': fields.Datetime.now()})
            rec.sudo().message_post(
                body=_('Waktu pelaksanaan ditolak oleh %(user)s. %(note)s',
                       user=self.env.user.name, note=rec.ops_approval_note or ''),
                message_type='comment', subtype_xmlid='mail.mt_note')
        return True

    def action_open_correction(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Koreksi Pekerjaan'),
            'res_model': 'maison.maintenance.correction',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_object_type': 'request', 'default_request_id': self.id},
        }

    def _maison_log_status(self):
        self.ensure_one()
        if not self.stage_id:
            return
        reason = self.cancel_reason if self.stage_id.maison_role == 'cancelled' else False
        logs = self.status_log_ids.sorted(lambda l: (l.change_time, l.id))
        left_overdue = bool(logs) and logs[-1].stage_id.maison_role == 'overdue'
        self.env['maison.maintenance.status.log'].sudo().create({
            'request_id': self.id,
            'stage_id': self.stage_id.id,
            'cancel_reason': reason,
            'delay_reason': self.delay_reason if left_overdue else False,
            'user_id': self.env.uid,
        })

    def _maison_finish(self):
        self.ensure_one()
        if not self.finish_date:
            self.write({'finish_date': fields.Date.context_today(self)})
        if self.equipment_id and self.equipment_condition:
            self.equipment_id.sudo().write({'condition': self.equipment_condition})

    def _maison_sync_unsafe_condition(self):
        """CR-05: peralatan yang dinyatakan tidak aman langsung tidak dapat digunakan."""
        for rec in self:
            if rec.equipment_id and rec.equipment_condition == 'tidak_aman':
                rec.equipment_id.sudo().write({'condition': 'tidak_aman'})

    # ------------------------------------------------------------------
    # Penjadwal harian: status Terlambat otomatis + pengingat
    # ------------------------------------------------------------------
    def _maison_escalate_overdue(self):
        """OW-07: pekerjaan terlambat diteruskan kepada Engineering & Maintenance Manager;
        bila berdampak pada produksi/pelayanan, Operational Manager turut diinformasikan."""
        managers = self._maison_partners_of('maison_maintenance.group_maintenance_manager')
        ops = self._maison_partners_of('maison_maintenance.group_ops_approver')
        for rec in self:
            partners = managers
            if (rec.impact or '').strip() or rec.ops_impact:
                partners |= ops
            if not partners:
                continue
            rec.with_context(mail_notrack=True).message_post(
                body=Markup('<p>Eskalasi: pekerjaan <b>%s</b> untuk peralatan <b>%s</b> melewati '
                            'jadwal dan berstatus Terlambat. Mohon tentukan tindak lanjut.</p>')
                % (rec.name, rec.equipment_id.name or '-'),
                subject=_('Eskalasi pekerjaan terlambat: %s', rec.name),
                partner_ids=partners.ids, message_type='comment',
                subtype_xmlid='mail.mt_comment')

    @api.model
    def _cron_update_overdue_and_remind(self):
        now = fields.Datetime.now()
        today = fields.Date.context_today(self)
        param = self.env['ir.config_parameter'].sudo()
        try:
            days = int(param.get_param('maison_maintenance.reminder_days', 1))
        except ValueError:
            days = 1

        # 1) Jadwal yang lewat tenggat berpindah ke status Terlambat (DF-05)
        overdue_stage = self.env['maintenance.stage'].search(
            [('maison_role', '=', 'overdue')], limit=1)
        if overdue_stage:
            late = self.search([
                ('archive', '=', False),
                ('schedule_date', '<', now),
                # STD: hanya pekerjaan Dijadwalkan yang tanggalnya terlewati menjadi Terlambat.
                ('stage_id.maison_role', '=', 'scheduled'),
            ])
            if late:
                late.write({'stage_id': overdue_stage.id})
                late._maison_escalate_overdue()

        # 2) Pengingat ke teknisi (FR-03, DF-04), maksimal sekali per hari per pekerjaan
        to_remind = self.search([
            ('archive', '=', False),
            ('user_id', '!=', False),
            ('schedule_date', '!=', False),
            ('schedule_date', '<=', now + timedelta(days=days)),
            ('stage_id.maison_role', 'in', ('scheduled', 'in_progress', 'overdue')),
            '|', ('last_reminder_date', '=', False), ('last_reminder_date', '<', today),
        ])
        for rec in to_remind:
            is_late = rec.schedule_date < now
            when = fields.Datetime.context_timestamp(rec, rec.schedule_date).strftime('%d/%m/%Y %H:%M')
            body = Markup(
                '<p>Pengingat pemeliharaan (%s): <b>%s</b> untuk peralatan <b>%s</b>, '
                'jadwal %s.</p>'
            ) % (
                'TERLAMBAT' if is_late else 'segera jatuh tempo',
                rec.name,
                rec.equipment_id.name or '-',
                when,
            )
            rec.with_context(mail_notrack=True).message_post(
                body=body,
                subject=_('Pengingat: %s', rec.name),
                partner_ids=[rec.user_id.partner_id.id],
                message_type='comment',
                subtype_xmlid='mail.mt_comment',
            )
            rec.with_context(mail_notrack=True).write({'last_reminder_date': today})
