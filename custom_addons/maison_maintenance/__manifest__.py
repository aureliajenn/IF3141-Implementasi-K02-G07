# -*- coding: utf-8 -*-
{
    'name': 'maison De La Sol - Maintenance Peralatan',
    'version': '17.0.1.2.0',
    'category': 'Manufacturing/Maintenance',
    'summary': 'Perluasan modul Maintenance: hasil inspeksi, verifikasi dan konfirmasi penutupan, '
               'biaya terperiksa, koreksi, kandidat penggantian, dan pengingat otomatis.',
    'description': """
Add-on kustomisasi untuk Sistem Maintenance Peralatan maison De La Sol (IF3141 K02 G07).
Tidak mengubah kode inti Odoo (DR-01); seluruh perubahan berupa pewarisan model dan tampilan.
    """,
    'author': 'Kelompok 07 - K02',
    'license': 'LGPL-3',
    'depends': ['maintenance'],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/data.xml',
        'data/master_data.xml',
        'data/sample_data.xml',  # data contoh; hapus baris ini untuk produksi
        'views/stage_views.xml',
        'views/correction_views.xml',
        'views/request_views.xml',
        'views/equipment_views.xml',
        'views/cost_views.xml',
        'views/users_views.xml',
        'views/menus.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
