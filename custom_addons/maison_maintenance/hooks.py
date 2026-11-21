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
