"""Local administration commands; analyst accounts cannot be self-registered."""

import argparse
import getpass
import json
import os
from pathlib import Path

import joblib
import pandas as pd

from water_service import (
    PARAMETERS,
    _database_path,
    create_analyst,
    create_sample,
    get_identity_by_username,
    init_db,
)


ROOT = Path(__file__).parent


def main():
    parser = argparse.ArgumentParser(description='Kelola layanan triase kualitas air.')
    parser.add_argument('--db', help='Lokasi SQLite (default: WATER_APP_DB atau app_data).')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('init-db', help='Buat skema SQLite bila belum tersedia.')
    create_command = commands.add_parser(
        'create-analyst', help='Buat akun analis dengan kata sandi yang diminta.'
    )
    create_command.add_argument('username')
    seed_command = commands.add_parser(
        'seed-demo', help='Tambah satu sampel sintetis untuk akun warga.'
    )
    seed_command.add_argument('username')
    args = parser.parse_args()
    db_path = args.db or os.environ.get('WATER_APP_DB') or str(_database_path())
    init_db(db_path)

    if args.command == 'init-db':
        print(f'Skema siap: {db_path}')
        return
    if args.command == 'create-analyst':
        password = getpass.getpass('Kata sandi analis (minimal 12 karakter): ')
        confirmation = getpass.getpass('Ulangi kata sandi: ')
        if password != confirmation:
            parser.error('Konfirmasi kata sandi tidak cocok.')
        try:
            create_analyst(db_path, args.username, password)
        except ValueError as exc:
            parser.error(str(exc))
        print(f'Akun analis "{args.username}" berhasil dibuat.')
        return

    identity = get_identity_by_username(db_path, args.username)
    if identity is None or identity['role'] != 'citizen':
        parser.error('seed-demo memerlukan akun warga yang sudah terdaftar.')
    model_path = ROOT / 'model' / 'model.joblib'
    metadata_path = ROOT / 'model' / 'meta.json'
    with metadata_path.open(encoding='utf-8') as file:
        metadata = json.load(file)
    model = joblib.load(model_path)
    values = {
        'ph': 7.0,
        'Hardness': 190.0,
        'Solids': 20000.0,
        'Chloramines': 7.0,
        'Sulfate': 330.0,
        'Conductivity': 420.0,
        'Organic_carbon': 14.0,
        'Trihalomethanes': 66.0,
        'Turbidity': 4.0,
    }
    score = float(
        model.predict_proba(
            pd.DataFrame([{feature: values[feature] for feature in metadata['fitur']}])
        )[0, 1]
    )
    sample_id = create_sample(
        db_path,
        identity['id'],
        'SINTETIS - contoh demonstrasi',
        'Data sintetis; bukan hasil pengukuran lapangan.',
        values,
        score,
        metadata['delta'],
    )
    print(f'Sampel sintetis #{sample_id} berhasil ditambahkan untuk {args.username}.')


if __name__ == '__main__':
    main()
