from odoo import api, fields, models

TRACKED_GROUP_PREFIXES = ('maison_maintenance.', 'maintenance.')
TRACKED_GROUPS = ('base.group_system', 'base.group_erp_manager')


class MaisonAccessLog(models.Model):
    """Riwayat pemberian dan pencabutan hak akses (kelas RiwayatAkses)."""
    _name = 'maison.access.log'
    _description = 'Riwayat Akses Pengguna'
    _order = 'action_time desc, id desc'

    user_id = fields.Many2one('res.users', string='Pengguna', required=True, ondelete='cascade',
                              index=True)
    action_time = fields.Datetime('Waktu Tindakan', required=True, default=fields.Datetime.now)
    action = fields.Selection([
        ('granted', 'Diberikan'),
        ('revoked', 'Dicabut'),
        ('deactivated', 'Akun Dinonaktifkan'),
        ('activated', 'Akun Diaktifkan'),
    ], string='Tindakan Akses', required=True)
    group_id = fields.Many2one('res.groups', string='Hak Akses', ondelete='set null')
    reason = fields.Char('Alasan')
    actor_id = fields.Many2one('res.users', string='Pelaku', default=lambda s: s.env.uid)


class ResUsers(models.Model):
    _inherit = 'res.users'

    maison_access_log_ids = fields.One2many('maison.access.log', 'user_id', string='Riwayat Akses')
    access_change_reason = fields.Char(
        'Alasan Perubahan Akses', compute='_compute_access_change_reason',
        inverse='_inverse_access_change_reason',
        help='Diisi saat menambah/mencabut hak akses atau menonaktifkan akun. '
             'Alasan disimpan pada Riwayat Akses.')

    maison_role_ids = fields.Many2many(
        'res.groups', string='Peran Maison De La Sol', compute='_compute_maison_role_ids',
        inverse='_inverse_maison_role_ids',
        domain=lambda self: [('category_id', '=', self.env.ref(
            'maison_maintenance.module_category_maison', raise_if_not_found=False).id or 0)],
        help='Grup hak akses Maison sesuai kelompok peran AR-07.')

    @api.model
    def _maison_role_groups(self):
        category = self.env.ref('maison_maintenance.module_category_maison', raise_if_not_found=False)
        if not category:
            return self.env['res.groups']
        return self.env['res.groups'].sudo().search([('category_id', '=', category.id)])

    @api.depends('groups_id')
    def _compute_maison_role_ids(self):
        roles = self._maison_role_groups()
        for user in self:
            user.maison_role_ids = user.groups_id & roles

    def _inverse_maison_role_ids(self):
        roles = self._maison_role_groups()
        for user in self:
            wanted = user.maison_role_ids & roles
            current = user.groups_id & roles
            commands = [(4, g.id) for g in wanted - current] + [(3, g.id) for g in current - wanted]
            if commands:
                user.write({'groups_id': commands})

    def _compute_access_change_reason(self):
        for user in self:
            user.access_change_reason = False

    def _inverse_access_change_reason(self):
        pass

    @api.model
    def _maison_tracked_groups(self):
        groups = self.env['res.groups']
        data = self.env['ir.model.data'].sudo().search([
            ('model', '=', 'res.groups'),
            ('module', 'in', ('maison_maintenance', 'maintenance')),
        ])
        groups |= self.env['res.groups'].browse(data.mapped('res_id'))
        for xmlid in TRACKED_GROUPS:
            group = self.env.ref(xmlid, raise_if_not_found=False)
            if group:
                groups |= group
        return groups

    def _maison_log_access(self, before, reason):
        Log = self.env['maison.access.log'].sudo()
        tracked = self._maison_tracked_groups()
        for user in self:
            old_groups, old_active = before[user.id]
            new_groups = user.groups_id & tracked
            for group in new_groups - old_groups:
                Log.create({'user_id': user.id, 'action': 'granted', 'group_id': group.id,
                            'reason': reason})
            for group in old_groups - new_groups:
                Log.create({'user_id': user.id, 'action': 'revoked', 'group_id': group.id,
                            'reason': reason})
            if old_active != user.active:
                Log.create({'user_id': user.id,
                            'action': 'activated' if user.active else 'deactivated',
                            'reason': reason})

    @api.model_create_multi
    def create(self, vals_list):
        reasons = [vals.pop('access_change_reason', False) for vals in vals_list]
        users = super(ResUsers, self.with_context(
            maison_access_reason=next((r for r in reasons if r), False) or 'Akun baru')).create(vals_list)
        users = users.with_context(maison_access_reason=False)
        if not self.env.context.get('install_mode'):
            tracked = self._maison_tracked_groups()
            Log = self.env['maison.access.log'].sudo()
            for user, reason in zip(users, reasons):
                for group in user.groups_id & tracked:
                    Log.create({'user_id': user.id, 'action': 'granted', 'group_id': group.id,
                                'reason': reason or 'Akun baru'})
        return users

    def write(self, vals):
        reason = vals.pop('access_change_reason', False) or self.env.context.get('maison_access_reason')
        if reason:
            self = self.with_context(maison_access_reason=reason)
        relevant = any(k == 'groups_id' or k == 'active' or k.startswith(('in_group_', 'sel_groups_'))
                       for k in vals)
        if not relevant:
            return super().write(vals)
        tracked = self._maison_tracked_groups()
        before = {u.id: (u.groups_id & tracked, u.active) for u in self.with_context(active_test=False)}
        res = super().write(vals)
        self._maison_log_access(before, reason)
        return res
