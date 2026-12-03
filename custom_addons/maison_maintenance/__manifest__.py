{
    'name': 'maison De La Sol - Maintenance Peralatan',
    'version': '17.0.1.3.0',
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
        'data/sample_data.xml',
        'views/stage_views.xml',
        'views/correction_views.xml',
        'views/request_views.xml',
        'views/equipment_views.xml',
        'views/cost_views.xml',
        'views/users_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web._assets_primary_variables': [
            ('prepend', 'maison_maintenance/static/src/scss/primary_variables.scss'),
        ],
        'web.assets_backend': [
            'maison_maintenance/static/src/scss/maison_theme.scss',
            'maison_maintenance/static/src/scss/maison_cmms.scss',
            'maison_maintenance/static/src/js/sparkline_field.js',
            'maison_maintenance/static/src/js/sparkline_field.xml',
            'maison_maintenance/static/src/js/dashboard.js',
            'maison_maintenance/static/src/js/dashboard.xml',
        ],
    },
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
