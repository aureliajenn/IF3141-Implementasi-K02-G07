# -*- coding: utf-8 -*-
"""17.0.1.3.0: jenis biaya disederhanakan sesuai IW-05 (jasa servis, suku cadang, penggantian).

Nilai lama yang tidak lagi ada dipetakan ke 'jasa_vendor' (Jasa Servis) agar data lama tetap
terbaca. Data biaya dan koreksi tidak dihapus (CR-01).
"""

OLD_TO_NEW = {
    'jasa_internal': 'jasa_vendor',
    'transportasi': 'jasa_vendor',
    'lainnya': 'jasa_vendor',
}


def migrate(cr, version):
    if not version:
        return
    for table, columns in (
        ('maison_maintenance_cost', ('cost_type', 'effective_cost_type')),
        ('maison_maintenance_correction', ('new_cost_type',)),
    ):
        cr.execute("SELECT to_regclass(%s)", (table,))
        if not cr.fetchone()[0]:
            continue
        for column in columns:
            for old, new in OLD_TO_NEW.items():
                cr.execute(f"UPDATE {table} SET {column} = %s WHERE {column} = %s", (new, old))
