"""SQLite persistence, authentication, authorization, and water-sample workflow."""

import hashlib
import hmac
import math
import os
import re
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path


PARAMETERS = {
    'ph': 'skala 0-14',
    'Hardness': 'mg/L',
    'Solids': 'ppm',
    'Chloramines': 'ppm',
    'Sulfate': 'mg/L',
    'Conductivity': 'µS/cm',
    'Organic_carbon': 'ppm',
    'Trihalomethanes': 'µg/L',
    'Turbidity': 'NTU',
}
ROLES = ('citizen', 'analyst')
PASSWORD_ITERATIONS = 310_000
MIN_PASSWORD_LENGTH = 12


def _database_path(db_path=None):
    if db_path is not None:
        return Path(db_path)
    configured = os.environ.get('WATER_APP_DB')
    return Path(configured) if configured else Path(__file__).parent / 'app_data' / 'water_service.sqlite3'


def _connect(db_path=None):
    path = _database_path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def init_db(db_path=None):
    with closing(_connect(db_path)) as conn:
        schema_path = Path(__file__).with_name('schema.sql')
        conn.executescript(schema_path.read_text(encoding='utf-8'))


def _validate_username(username):
    if not isinstance(username, str):
        raise ValueError('Nama pengguna harus berupa teks.')
    normalized = username.strip().lower()
    if not re.fullmatch(r'[a-z0-9_-]{3,32}', normalized):
        raise ValueError(
            'Nama pengguna harus 3-32 karakter: huruf, angka, garis bawah, atau tanda hubung.'
        )
    return normalized


def _password_digest(password, salt):
    return hashlib.pbkdf2_hmac(
        'sha256', password.encode('utf-8'), salt, PASSWORD_ITERATIONS
    )


def _create_account(db_path, username, password, role):
    init_db(db_path)
    username = _validate_username(username)
    if not isinstance(password, str) or len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f'Kata sandi harus minimal {MIN_PASSWORD_LENGTH} karakter.')
    if role not in ROLES:
        raise ValueError('Peran akun tidak valid.')
    salt = secrets.token_bytes(16)
    password_hash = f'{salt.hex()}:{_password_digest(password, salt).hex()}'
    try:
        with closing(_connect(db_path)) as conn, conn:
            cursor = conn.execute(
                'INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)',
                (username, password_hash, role),
            )
            return cursor.lastrowid
    except sqlite3.IntegrityError as exc:
        raise ValueError('Nama pengguna sudah digunakan.') from exc


def register_citizen(db_path, username, password):
    return _create_account(db_path, username, password, 'citizen')


def create_analyst(db_path, username, password):
    return _create_account(db_path, username, password, 'analyst')


def authenticate(db_path, username, password):
    try:
        username = _validate_username(username)
    except ValueError:
        return None
    if not isinstance(password, str):
        return None
    with closing(_connect(db_path)) as conn:
        row = conn.execute(
            'SELECT id, username, password_hash, role FROM users WHERE username = ?',
            (username,),
        ).fetchone()
    if row is None:
        return None
    try:
        salt_hex, digest_hex = row['password_hash'].split(':', 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except ValueError:
        return None
    if not hmac.compare_digest(_password_digest(password, salt), expected):
        return None
    return {'id': row['id'], 'username': row['username'], 'role': row['role']}


def _identity(conn, actor_id):
    row = conn.execute(
        'SELECT id, username, role FROM users WHERE id = ?', (actor_id,)
    ).fetchone()
    if row is None:
        raise PermissionError('Akun tidak ditemukan atau sesi tidak lagi berlaku.')
    return dict(row)


def get_identity(db_path, actor_id):
    with closing(_connect(db_path)) as conn:
        return _identity(conn, actor_id)


def get_identity_by_username(db_path, username):
    username = _validate_username(username)
    with closing(_connect(db_path)) as conn:
        row = conn.execute(
            'SELECT id, username, role FROM users WHERE username = ?', (username,)
        ).fetchone()
    return dict(row) if row else None


def _require_role(conn, actor_id, allowed_roles):
    identity = _identity(conn, actor_id)
    if identity['role'] not in allowed_roles:
        raise PermissionError('Peran akun tidak diizinkan untuk tindakan ini.')
    return identity


def validate_measurements(measurements):
    if not isinstance(measurements, dict):
        raise ValueError('Data parameter harus berupa pasangan nama dan nilai.')
    unknown = set(measurements) - set(PARAMETERS)
    if unknown:
        raise ValueError(f'Parameter tidak dikenal: {", ".join(sorted(unknown))}.')
    values = {}
    for parameter, raw_value in measurements.items():
        if isinstance(raw_value, bool):
            raise ValueError(f'Nilai {parameter} harus berupa angka.')
        try:
            value = float(raw_value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f'Nilai {parameter} harus berupa angka.') from exc
        if not math.isfinite(value) or value < 0:
            raise ValueError(f'Nilai {parameter} harus angka terbatas dan tidak negatif.')
        if parameter == 'ph' and value > 14:
            raise ValueError('Nilai pH harus berada pada rentang 0 sampai 14.')
        values[parameter] = value
    if not values:
        raise ValueError('Isi minimal satu parameter hasil pengukuran.')
    return values


def assess_score(score, measured_count, delta, min_parameters=5):
    score = float(score)
    delta = float(delta)
    if not math.isfinite(score) or not 0 <= score <= 1:
        raise ValueError('Skor model harus berada pada rentang 0 sampai 1.')
    if not math.isfinite(delta) or not 0 <= delta < 0.5:
        raise ValueError('Batas keyakinan model tidak valid.')
    if measured_count < min_parameters or abs(score - 0.5) < delta:
        return {'indication': 'belum_dapat_ditentukan', 'sufficient_data': False}
    indication = 'indikasi_baik' if score >= 0.5 else 'indikasi_kurang_baik'
    return {'indication': indication, 'sufficient_data': True}


def _validate_sample_text(location, notes):
    if not isinstance(location, str) or not location.strip():
        raise ValueError('Lokasi atau kode sampel wajib diisi.')
    if len(location.strip()) > 120:
        raise ValueError('Lokasi atau kode sampel maksimal 120 karakter.')
    if not isinstance(notes, str) or len(notes) > 1000:
        raise ValueError('Catatan maksimal 1000 karakter.')
    return location.strip(), notes.strip()


def _save_measurements(conn, sample_id, values):
    conn.execute('DELETE FROM measurements WHERE sample_id = ?', (sample_id,))
    conn.executemany(
        'INSERT INTO measurements (sample_id, parameter, value) VALUES (?, ?, ?)',
        [(sample_id, parameter, value) for parameter, value in values.items()],
    )


def _save_assessment(conn, sample_id, score, measured_count, delta, min_parameters):
    result = assess_score(score, measured_count, delta, min_parameters)
    conn.execute(
        """
        INSERT INTO assessments (sample_id, score, indication, sufficient_data)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(sample_id) DO UPDATE SET
            score = excluded.score,
            indication = excluded.indication,
            sufficient_data = excluded.sufficient_data,
            updated_at = CURRENT_TIMESTAMP
        """,
        (
            sample_id,
            float(score),
            result['indication'],
            int(result['sufficient_data']),
        ),
    )


def create_sample(
    db_path, actor_id, location, notes, measurements, score, delta, min_parameters=5
):
    location, notes = _validate_sample_text(location, notes)
    values = validate_measurements(measurements)
    assessment = assess_score(score, len(values), delta, min_parameters)
    with closing(_connect(db_path)) as conn, conn:
        _require_role(conn, actor_id, ('citizen',))
        cursor = conn.execute(
            'INSERT INTO samples (owner_id, location, notes) VALUES (?, ?, ?)',
            (actor_id, location, notes),
        )
        sample_id = cursor.lastrowid
        _save_measurements(conn, sample_id, values)
        _save_assessment(conn, sample_id, score, len(values), delta, min_parameters)
        return sample_id


def list_samples(db_path, actor_id):
    with closing(_connect(db_path)) as conn:
        identity = _identity(conn, actor_id)
        if identity['role'] == 'analyst':
            rows = conn.execute(
                """
                SELECT s.id, s.owner_id, u.username, s.location, s.review_status,
                       s.created_at, s.updated_at
                FROM samples s JOIN users u ON u.id = s.owner_id
                ORDER BY s.created_at DESC, s.id DESC
                """
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT s.id, s.owner_id, u.username, s.location, s.review_status,
                       s.created_at, s.updated_at
                FROM samples s JOIN users u ON u.id = s.owner_id
                WHERE s.owner_id = ?
                ORDER BY s.created_at DESC, s.id DESC
                """,
                (actor_id,),
            ).fetchall()
        return [dict(row) for row in rows]


def get_sample(db_path, actor_id, sample_id):
    with closing(_connect(db_path)) as conn:
        identity = _identity(conn, actor_id)
        row = conn.execute(
            """
            SELECT s.*, u.username AS owner_username
            FROM samples s JOIN users u ON u.id = s.owner_id
            WHERE s.id = ?
            """,
            (sample_id,),
        ).fetchone()
        if row is None:
            raise LookupError('Sampel tidak ditemukan.')
        if identity['role'] == 'citizen' and row['owner_id'] != actor_id:
            raise PermissionError('Anda hanya dapat melihat sampel milik sendiri.')
        result = dict(row)
        result['measurements'] = {
            measurement['parameter']: measurement['value']
            for measurement in conn.execute(
                'SELECT parameter, value FROM measurements WHERE sample_id = ?',
                (sample_id,),
            )
        }
        assessment = conn.execute(
            'SELECT score, indication, sufficient_data, updated_at '
            'FROM assessments WHERE sample_id = ?',
            (sample_id,),
        ).fetchone()
        result['assessment'] = dict(assessment) if assessment else None
        return result


def _editable_sample(conn, actor_id, sample_id, allow_retest=False):
    _require_role(conn, actor_id, ('citizen',))
    row = conn.execute(
        'SELECT owner_id, review_status FROM samples WHERE id = ?', (sample_id,)
    ).fetchone()
    if row is None:
        raise LookupError('Sampel tidak ditemukan.')
    if row['owner_id'] != actor_id:
        raise PermissionError('Anda hanya dapat mengubah sampel milik sendiri.')
    allowed_statuses = ('pending', 'needs_retest') if allow_retest else ('pending',)
    if row['review_status'] not in allowed_statuses:
        raise ValueError('Sampel yang sudah ditinjau tidak dapat diubah.')


def update_sample(
    db_path,
    actor_id,
    sample_id,
    location,
    notes,
    measurements,
    score,
    delta,
    min_parameters=5,
):
    location, notes = _validate_sample_text(location, notes)
    values = validate_measurements(measurements)
    assess_score(score, len(values), delta, min_parameters)
    with closing(_connect(db_path)) as conn, conn:
        _editable_sample(conn, actor_id, sample_id, allow_retest=True)
        conn.execute(
            """
            UPDATE samples
            SET location = ?, notes = ?, review_status = 'pending',
                review_note = '', reviewed_by = NULL, reviewed_at = NULL,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (location, notes, sample_id),
        )
        _save_measurements(conn, sample_id, values)
        _save_assessment(conn, sample_id, score, len(values), delta, min_parameters)


def delete_sample(db_path, actor_id, sample_id):
    with closing(_connect(db_path)) as conn, conn:
        _editable_sample(conn, actor_id, sample_id)
        conn.execute('DELETE FROM samples WHERE id = ?', (sample_id,))


def review_sample(db_path, actor_id, sample_id, status, note):
    if status not in ('reviewed', 'needs_retest'):
        raise ValueError('Status tinjauan tidak valid.')
    if not isinstance(note, str) or len(note) > 1000:
        raise ValueError('Catatan tinjauan maksimal 1000 karakter.')
    if status == 'needs_retest' and not note.strip():
        raise ValueError('Alasan uji ulang wajib dicatat.')
    with closing(_connect(db_path)) as conn, conn:
        _require_role(conn, actor_id, ('analyst',))
        row = conn.execute(
            'SELECT review_status FROM samples WHERE id = ?', (sample_id,)
        ).fetchone()
        if row is None:
            raise LookupError('Sampel tidak ditemukan.')
        if row['review_status'] != 'pending':
            raise ValueError('Sampel ini sudah ditinjau.')
        conn.execute(
            """
            UPDATE samples
            SET review_status = ?, review_note = ?, reviewed_by = ?,
                reviewed_at = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (status, note.strip(), actor_id, sample_id),
        )
