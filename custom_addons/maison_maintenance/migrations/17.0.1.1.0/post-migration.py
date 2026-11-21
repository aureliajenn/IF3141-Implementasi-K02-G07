# -*- coding: utf-8 -*-
"""Peningkatan ke 17.0.1.1.0: selaras dengan M3 revisi.

- Status akhir "Selesai" menjadi "Ditutup".
- Pekerjaan yang sudah ditutup diberi data verifikasi dan konfirmasi.
- Biaya pada pekerjaan yang sudah ditutup ditandai Sudah Diperiksa; biaya lain Menunggu Pemeriksaan.
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})

    # 1) Ganti nama tahapan (nama tahapan dapat diterjemahkan, jadi isi untuk kedua bahasa).
    for stage in env['maintenance.stage'].search([('maison_role', '=', 'done')]):
        for lang in ('en_US', 'id_ID'):
            stage.with_context(lang=lang).name = 'Ditutup'

    Users = env['res.users']
    admin = env.ref('base.user_admin', raise_if_not_found=False) or Users.browse(SUPERUSER_ID)
    coordinator = Users.search([('name', '=', 'Koordinator Maintenance')], limit=1) or admin

    # 2) Data verifikasi dan konfirmasi untuk pekerjaan yang sudah ditutup.
    Request = env['maintenance.request'].with_context(active_test=False)
    for req in Request.search([('stage_id.maison_role', '=', 'done')]):
        vals = {}
        if not req.verify_result:
            vals.update(verify_result='accepted', verifier_id=coordinator.id,
                        verify_time=req.write_date)
        if req.equipment_ready and not req.ready_confirmer_id:
            vals['ready_confirmer_id'] = (req.owner_user_id or admin).id
        if vals:
            req.write(vals)

    # 3) Status pemeriksaan biaya.
    Cost = env['maison.maintenance.cost']
    closed_costs = Cost.search([('request_id.stage_id.maison_role', '=', 'done'),
                                ('check_status', '!=', 'checked')])
    closed_costs.write({'check_status': 'checked', 'checker_id': coordinator.id,
                        'check_time': env.cr.now()})

    # 4) Hitung ulang total biaya (kini hanya biaya yang sudah diperiksa).
    Request.search([])._compute_total_cost()
