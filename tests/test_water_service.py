import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from water_service import (
    assess_score,
    authenticate,
    create_analyst,
    create_sample,
    delete_sample,
    get_sample,
    init_db,
    list_samples,
    register_citizen,
    review_sample,
    update_sample,
)


class WaterServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / 'test.sqlite3'
        init_db(self.db_path)
        self.citizen_id = register_citizen(
            self.db_path, 'warga_satu', 'KataSandiWarga123'
        )
        self.other_citizen_id = register_citizen(
            self.db_path, 'warga_dua', 'KataSandiWarga456'
        )
        self.analyst_id = create_analyst(
            self.db_path, 'analis_satu', 'KataSandiAnalis123'
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def create_test_sample(self, owner_id=None):
        return create_sample(
            self.db_path,
            owner_id or self.citizen_id,
            'Lokasi simulasi',
            'Data sintetis untuk pengujian.',
            {'ph': 7.0, 'Hardness': 190.0, 'Solids': 20000.0},
            0.72,
            0.10,
        )

    def test_password_authentication_and_hash_storage(self):
        self.assertEqual(
            authenticate(self.db_path, 'warga_satu', 'KataSandiWarga123')['id'],
            self.citizen_id,
        )
        self.assertIsNone(
            authenticate(self.db_path, 'warga_satu', 'kata-sandi-salah')
        )
        import sqlite3

        with closing(sqlite3.connect(self.db_path)) as conn:
            stored = conn.execute(
                'SELECT password_hash FROM users WHERE id = ?', (self.citizen_id,)
            ).fetchone()[0]
        self.assertNotIn('KataSandiWarga123', stored)

    def test_citizen_registration_cannot_create_analyst_role(self):
        from water_service import register_citizen

        new_id = register_citizen(self.db_path, 'warga_tiga', 'KataSandiWarga789')
        self.assertEqual(
            authenticate(self.db_path, 'warga_tiga', 'KataSandiWarga789')['role'],
            'citizen',
        )
        self.assertNotEqual(new_id, self.analyst_id)

    def test_samples_are_visible_only_to_owner_and_analyst(self):
        sample_id = self.create_test_sample()
        self.assertEqual([row['id'] for row in list_samples(self.db_path, self.citizen_id)], [sample_id])
        self.assertEqual(list_samples(self.db_path, self.other_citizen_id), [])
        self.assertEqual(
            get_sample(self.db_path, self.analyst_id, sample_id)['owner_id'],
            self.citizen_id,
        )
        with self.assertRaises(PermissionError):
            get_sample(self.db_path, self.other_citizen_id, sample_id)

    def test_citizen_cannot_review_a_sample(self):
        sample_id = self.create_test_sample()
        with self.assertRaises(PermissionError):
            review_sample(
                self.db_path, self.citizen_id, sample_id, 'reviewed', 'Diperiksa.'
            )

    def test_analyst_can_review_and_locks_sample_from_edits(self):
        sample_id = self.create_test_sample()
        review_sample(
            self.db_path, self.analyst_id, sample_id, 'reviewed', 'Tinjauan simulasi.'
        )
        sample = get_sample(self.db_path, self.citizen_id, sample_id)
        self.assertEqual(sample['review_status'], 'reviewed')
        self.assertEqual(sample['review_note'], 'Tinjauan simulasi.')
        with self.assertRaises(ValueError):
            update_sample(
                self.db_path,
                self.citizen_id,
                sample_id,
                'Lokasi baru',
                '',
                {'ph': 7.0},
                0.7,
                0.1,
            )

    def test_update_changes_sample_and_measurements(self):
        sample_id = self.create_test_sample()
        update_sample(
            self.db_path,
            self.citizen_id,
            sample_id,
            'Lokasi revisi',
            'Catatan revisi',
            {'ph': 7.2, 'Turbidity': 2.0},
            0.61,
            0.1,
        )
        sample = get_sample(self.db_path, self.citizen_id, sample_id)
        self.assertEqual(sample['location'], 'Lokasi revisi')
        self.assertEqual(sample['notes'], 'Catatan revisi')
        self.assertEqual(sample['measurements'], {'ph': 7.2, 'Turbidity': 2.0})
        self.assertEqual(sample['assessment']['score'], 0.61)

    def test_delete_removes_pending_sample_and_related_records(self):
        sample_id = self.create_test_sample()
        delete_sample(self.db_path, self.citizen_id, sample_id)
        self.assertEqual(list_samples(self.db_path, self.citizen_id), [])
        with self.assertRaises(LookupError):
            get_sample(self.db_path, self.citizen_id, sample_id)

    def test_invalid_measurement_inputs_are_rejected(self):
        for invalid_value in (-1, float('nan'), float('inf'), 15):
            with self.subTest(value=invalid_value):
                with self.assertRaises(ValueError):
                    create_sample(
                        self.db_path,
                        self.citizen_id,
                        'Lokasi',
                        '',
                        {'ph': invalid_value},
                        0.5,
                        0.1,
                    )
        with self.assertRaises(ValueError):
            create_sample(
                self.db_path, self.citizen_id, 'Lokasi', '', {}, 0.5, 0.1
            )

    def test_invalid_location_and_assessment_score_are_rejected(self):
        with self.assertRaises(ValueError):
            create_sample(
                self.db_path, self.citizen_id, '   ', '', {'ph': 7}, 0.5, 0.1
            )
        with self.assertRaises(ValueError):
            create_sample(
                self.db_path, self.citizen_id, 'Lokasi', '', {'ph': 7}, 1.1, 0.1
            )

    def test_retest_requires_reason(self):
        sample_id = self.create_test_sample()
        with self.assertRaises(ValueError):
            review_sample(self.db_path, self.analyst_id, sample_id, 'needs_retest', '')
        review_sample(
            self.db_path, self.analyst_id, sample_id, 'needs_retest', 'Data kurang.'
        )
        self.assertEqual(
            get_sample(self.db_path, self.citizen_id, sample_id)['review_status'],
            'needs_retest',
        )

    def test_requested_retest_can_be_updated_and_returns_to_queue(self):
        sample_id = self.create_test_sample()
        review_sample(
            self.db_path, self.analyst_id, sample_id, 'needs_retest', 'Data kurang.'
        )
        update_sample(
            self.db_path,
            self.citizen_id,
            sample_id,
            'Lokasi hasil uji ulang',
            'Data terbaru.',
            {'ph': 7.1, 'Turbidity': 2.0},
            0.63,
            0.1,
        )
        sample = get_sample(self.db_path, self.citizen_id, sample_id)
        self.assertEqual(sample['review_status'], 'pending')
        self.assertEqual(sample['review_note'], '')
        self.assertIsNone(sample['reviewed_by'])
        self.assertEqual(sample['measurements'], {'ph': 7.1, 'Turbidity': 2.0})

    def test_analyst_cannot_submit_citizen_sample(self):
        with self.assertRaises(PermissionError):
            self.create_test_sample(self.analyst_id)

    def test_insufficient_or_uncertain_scores_do_not_decide(self):
        self.assertEqual(
            assess_score(0.9, 4, 0.1)['indication'], 'belum_dapat_ditentukan'
        )
        self.assertEqual(
            assess_score(0.55, 5, 0.1)['indication'], 'belum_dapat_ditentukan'
        )
        self.assertEqual(
            assess_score(0.8, 5, 0.1)['indication'], 'indikasi_baik'
        )
        self.assertEqual(
            assess_score(0.2, 5, 0.1)['indication'], 'indikasi_kurang_baik'
        )


if __name__ == '__main__':
    unittest.main()
