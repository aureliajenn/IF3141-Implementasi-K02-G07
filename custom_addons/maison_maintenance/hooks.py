# -*- coding: utf-8 -*-
"""Mengisi 'Peran Status' pada tahapan yang sudah ada berdasarkan namanya."""

ROLE_BY_NAME = {
    'permintaan baru': 'new',
    'dijadwalkan': 'scheduled',
    'dalam pengerjaan': 'in_progress',
    'terlambat': 'overdue',
    'menunggu verifikasi': 'verification',
    'ditutup': 'done',
    'selesai': 'done',  # nama lama, tetap dikenali
    'dibatalkan': 'cancelled',
}


def post_init_hook(env):
    _assign_roles(env)
    _sync_stage_names(env)


def _assign_roles(env):
    Stage = env['maintenance.stage']
    for stage in Stage.search([]):
        if stage.maison_role:
            continue
        names = set()
        for lang in ('id_ID', 'en_US'):
            names.add((stage.with_context(lang=lang).name or '').strip().lower())
        for name in names:
            if name in ROLE_BY_NAME:
                stage.maison_role = ROLE_BY_NAME[name]
                break


def _sync_stage_names(env):
    """Nama tahapan sama di semua bahasa aktif (mis. id_ID) sesuai Peran Status."""
    from .models.stage import STAGE_ROLES
    labels = dict(STAGE_ROLES)
    langs = env['res.lang'].search([('active', '=', True)]).mapped('code')
    for stage in env['maintenance.stage'].search([('maison_role', '!=', False)]):
        for lang in langs:
            stage.with_context(lang=lang).name = labels[stage.maison_role]
    team = env.ref('maintenance.equipment_team_maintenance', raise_if_not_found=False)
    if team:
        for lang in langs:
            team.with_context(lang=lang).name = 'Engineering & Maintenance'
