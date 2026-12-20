"""Streamlit interface for citizen water-sample submissions and analyst review."""

import json
import os
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import streamlit as st

from water_service import (
    PARAMETERS,
    authenticate,
    create_sample,
    delete_sample,
    get_identity,
    get_sample,
    init_db,
    list_samples,
    register_citizen,
    review_sample,
    update_sample,
)


ROOT = Path(__file__).parent
MODEL_PATH = ROOT / 'model' / 'model.joblib'
META_PATH = ROOT / 'model' / 'meta.json'
DATA_PATH = ROOT / 'water_potability.csv'
MODEL_RESULTS_PATH = ROOT / 'docs' / 'hasil_model.csv'
DATABASE_PATH = os.environ.get(
    'WATER_APP_DB', str(ROOT / 'app_data' / 'water_service.sqlite3')
)
MIN_PARAMETER = 5
STATUS_LABELS = {
    'pending': 'Menunggu tinjauan',
    'reviewed': 'Sudah ditinjau',
    'needs_retest': 'Perlu uji ulang',
}

st.set_page_config(page_title='Layanan Triase Kualitas Air', page_icon='💧')
init_db(DATABASE_PATH)


def apply_dashboard_style():
    st.markdown(
        """
        <style>
        [data-testid="stAppViewContainer"] {
            background: linear-gradient(135deg, #dceffa 0%, #f7fbfd 48%, #dcefe8 100%);
        }
        [data-testid="stMain"] {
            color: #17324d;
        }
        [data-testid="stMain"] h1,
        [data-testid="stMain"] h2,
        [data-testid="stMain"] h3,
        [data-testid="stMain"] h4 {
            color: #123746;
        }
        [data-testid="stMain"] [data-testid="stMarkdownContainer"] p {
            color: #35556a;
        }
        [data-testid="stMain"] [data-testid="stCaptionContainer"] p {
            color: #5d7180;
        }
        [data-testid="stMain"] [data-testid="stWidgetLabel"],
        [data-testid="stMain"] label {
            color: #244a5b;
        }
        [data-testid="stMain"] input,
        [data-testid="stMain"] textarea {
            color: #17324d;
            background-color: #ffffff;
        }
        [data-testid="stMain"] [data-testid="stMetricLabel"] p {
            color: #527081;
        }
        [data-testid="stMain"] [data-testid="stMetricValue"] {
            color: #123746;
        }
        [data-testid="stMain"] a {
            color: #11758c;
        }
        [data-testid="stMain"] button[kind="primary"],
        [data-testid="stMain"] [data-testid="stFormSubmitButton"] button,
        [data-testid="stMain"] [data-testid="stFormSubmitButton"] button p {
            color: #ffffff !important;
            background-color: #137c8b;
            border-color: #137c8b;
        }
        [data-testid="stMain"] [data-testid="stFormSubmitButton"] button:hover {
            background-color: #0e6471;
            border-color: #0e6471;
        }
        [data-testid="stMain"] input[type="checkbox"] {
            accent-color: #137c8b;
        }
        [data-testid="stHeader"] { background: rgba(248, 251, 253, 0.82); }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #123746 0%, #165565 100%);
        }
        [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
        [data-testid="stSidebar"] label,
        [data-testid="stSidebar"] [data-testid="stWidgetLabel"] {
            color: #f3f8fa;
        }
        [data-testid="stMetric"] {
            background: rgba(255, 255, 255, 0.88);
            border: 1px solid #d6e5ec;
            border-radius: 14px;
            padding: 14px 16px;
            box-shadow: 0 4px 14px rgba(20, 65, 78, 0.06);
        }
        [data-testid="stVerticalBlockBorderWrapper"] {
            border-color: #d6e5ec;
            border-radius: 14px;
            background: rgba(255, 255, 255, 0.48);
        }
        .block-container { max-width: 1440px; padding-top: 2rem; }
        </style>
        """,
        unsafe_allow_html=True,
    )


@st.cache_resource
def load_model():
    with META_PATH.open(encoding='utf-8') as file:
        metadata = json.load(file)
    return joblib.load(MODEL_PATH), metadata


@st.cache_data
def load_training_data():
    if not DATA_PATH.is_file():
        raise FileNotFoundError(f'Dataset analisis tidak ditemukan: {DATA_PATH}')
    return pd.read_csv(DATA_PATH).rename(columns={'Potability': 'kelas'})


def calculate_score(model, features, measurements):
    row = {feature: measurements.get(feature, np.nan) for feature in features}
    return float(model.predict_proba(pd.DataFrame([row], columns=features))[0, 1])


def queue_message(message):
    st.session_state['flash_message'] = message


def show_result(assessment):
    if assessment is None:
        st.warning('Belum ada hasil triase model untuk sampel ini.')
        return
    score = assessment['score']
    if assessment['indication'] == 'belum_dapat_ditentukan':
        st.warning(
            'Belum dapat ditentukan dengan data yang tersedia. Lengkapi pengukuran '
            'atau minta uji laboratorium.'
        )
    elif assessment['indication'] == 'indikasi_baik':
        st.success(
            'Indikasi model: kondisi baik. Ini bukan sertifikasi kelayakan air minum.'
        )
    else:
        st.error(
            'Indikasi model: perlu perhatian dan uji laboratorium. Jangan jadikan '
            'prediksi ini satu-satunya dasar keputusan konsumsi.'
        )
    st.metric('Skor model untuk kelas "baik"', f'{score:.2f}')


def sample_table(samples, include_owner=False):
    rows = []
    for sample in samples:
        row = {
            'ID': sample['id'],
            'Lokasi/kode': sample['location'],
            'Status': STATUS_LABELS.get(
                sample['review_status'], sample['review_status']
            ),
            'Dibuat': sample['created_at'],
        }
        if include_owner:
            row['Pemilik'] = sample['username']
        rows.append(row)
    return pd.DataFrame(rows)


def render_sample_dashboard(samples, include_owner=False):
    title = 'Dashboard analis' if include_owner else 'Dashboard warga'
    st.title(f'💧 {title}')
    st.caption(
        'Ringkasan pengajuan dan analisis data. Hubungan statistik bukan bukti '
        'sebab-akibat, dan prediksi model bukan sertifikasi keamanan air.'
    )

    counts = {
        status: sum(sample['review_status'] == status for sample in samples)
        for status in STATUS_LABELS
    }
    columns = st.columns(4)
    columns[0].metric('Total sampel', len(samples))
    columns[1].metric('Menunggu tinjauan', counts['pending'])
    columns[2].metric('Sudah ditinjau', counts['reviewed'])
    columns[3].metric('Perlu uji ulang', counts['needs_retest'])

    status_data = pd.DataFrame(
        {
            'Status': [STATUS_LABELS[status] for status in STATUS_LABELS],
            'Jumlah': [counts[status] for status in STATUS_LABELS],
        }
    )
    left, right = st.columns(2)
    with left, st.container(border=True):
        st.subheader('Status sampel')
        st.bar_chart(status_data, x='Status', y='Jumlah', color='#168aad')
    with right, st.container(border=True):
        st.subheader('Sampel terbaru')
        if samples:
            st.dataframe(
                sample_table(samples[:10], include_owner),
                hide_index=True,
                width='stretch',
            )
        else:
            st.info('Belum ada sampel yang diajukan.')

    if include_owner:
        st.subheader('Semua sampel')
        if samples:
            st.dataframe(
                sample_table(samples, include_owner=True),
                hide_index=True,
                width='stretch',
            )
        else:
            st.info('Daftar sampel akan tampil setelah ada pengajuan.')


def render_correlation_dashboard(metadata):
    st.title('Korelasi parameter')
    st.caption(
        'Peta warna membantu melihat hubungan linear pada dataset. Korelasi tidak '
        'menunjukkan sebab-akibat dan tidak menentukan kelayakan air minum.'
    )
    data = load_training_data()
    features = metadata['fitur']
    correlation = data[features + ['kelas']].corr(numeric_only=True)

    figure, axis = plt.subplots(figsize=(12, 8))
    figure.patch.set_facecolor('#f8fbfd')
    sns.heatmap(
        correlation,
        annot=True,
        fmt='.2f',
        cmap='RdBu_r',
        center=0,
        vmin=-1,
        vmax=1,
        square=True,
        linewidths=0.5,
        cbar_kws={'label': 'Koefisien korelasi'},
        annot_kws={'size': 8},
        ax=axis,
    )
    axis.set_title('Korelasi antar parameter dan kelas', pad=16, fontsize=14)
    axis.tick_params(axis='x', labelrotation=35)
    axis.tick_params(axis='y', labelrotation=0)
    figure.tight_layout()
    st.pyplot(
        figure,
        clear_figure=True,
        width='stretch',
        alt='Heatmap korelasi antar sembilan parameter kualitas air dan kelas dataset.',
    )

    target_correlations = (
        correlation['kelas']
        .drop('kelas')
        .sort_values(key=lambda values: values.abs(), ascending=False)
        .rename('Korelasi dengan kelas')
        .rename_axis('Parameter')
        .reset_index()
    )
    st.subheader('Korelasi setiap parameter dengan kelas')
    st.dataframe(
        target_correlations.style.background_gradient(
            cmap='RdBu_r', subset=['Korelasi dengan kelas'], vmin=-1, vmax=1
        ).format({'Korelasi dengan kelas': '{:.3f}'}),
        hide_index=True,
        width='stretch',
    )
    st.caption(
        'Kelas 0/1 mengikuti label pada dataset. Nilai mendekati nol berarti '
        'hubungan linear yang terukur lemah pada data ini.'
    )


def render_distribution_dashboard(metadata):
    st.title('Sebaran dan kelengkapan data')
    st.caption(
        'Grafik menggunakan dataset pelatihan, bukan hasil pengukuran sampel warga.'
    )
    data = load_training_data()
    features = metadata['fitur']
    parameter = st.selectbox('Pilih parameter', features)
    class_colors = {0: '#e76f51', 1: '#168aad'}

    left, right = st.columns(2)
    with left, st.container(border=True):
        st.subheader(f'Sebaran {parameter} menurut kelas')
        figure, axis = plt.subplots(figsize=(8, 4.5))
        figure.patch.set_facecolor('#f8fbfd')
        sns.histplot(
            data=data,
            x=parameter,
            hue='kelas',
            bins=30,
            element='step',
            stat='density',
            common_norm=False,
            palette=class_colors,
            ax=axis,
        )
        axis.set_xlabel(PARAMETERS[parameter])
        axis.set_ylabel('Kepadatan')
        axis.set_title(f'Sebaran {parameter}')
        figure.tight_layout()
        st.pyplot(
            figure,
            clear_figure=True,
            width='stretch',
            alt=f'Histogram sebaran {parameter} menurut kelas dataset.',
        )
    with right, st.container(border=True):
        st.subheader(f'Ringkasan {parameter} per kelas')
        figure, axis = plt.subplots(figsize=(8, 4.5))
        figure.patch.set_facecolor('#f8fbfd')
        sns.boxplot(
            data=data,
            x='kelas',
            y=parameter,
            color='#64b6ac',
            ax=axis,
        )
        axis.set_xlabel('Kelas dataset')
        axis.set_ylabel(PARAMETERS[parameter])
        axis.set_title(f'Perbandingan {parameter}')
        figure.tight_layout()
        st.pyplot(
            figure,
            clear_figure=True,
            width='stretch',
            alt=f'Boxplot perbandingan {parameter} menurut kelas dataset.',
        )

    missing = (
        data[features]
        .isna()
        .mean()
        .mul(100)
        .rename('Nilai hilang (%)')
        .rename_axis('Parameter')
        .reset_index()
        .sort_values('Nilai hilang (%)', ascending=False)
    )
    st.subheader('Nilai hilang per parameter')
    st.bar_chart(
        missing,
        x='Parameter',
        y='Nilai hilang (%)',
        color='#e9a23b',
    )
    st.dataframe(
        missing.style.format({'Nilai hilang (%)': '{:.1f}'}),
        hide_index=True,
        width='stretch',
    )


def render_model_dashboard(metadata):
    st.title('Model dan dataset')
    data = load_training_data()
    feature_columns = st.columns(3)
    feature_columns[0].metric('Model aktif', metadata['model'])
    feature_columns[1].metric('Jumlah sampel pelatihan', f'{len(data):,}')
    feature_columns[2].metric('Parameter', len(metadata['fitur']))

    st.subheader('Pentingnya fitur')
    importance = (
        pd.Series(metadata['importance'], name='Penurunan ROC-AUC')
        .sort_values()
        .rename_axis('Parameter')
        .reset_index()
    )
    st.bar_chart(
        importance,
        x='Parameter',
        y='Penurunan ROC-AUC',
        horizontal=True,
        color='#168aad',
    )
    st.caption(
        'Nilai berasal dari permutation importance. Nilai negatif atau kecil '
        'berarti fitur tidak meningkatkan skor pada evaluasi tersebut; bukan '
        'ukuran pengaruh sebab-akibat.'
    )

    st.subheader('Metrik evaluasi model')
    if MODEL_RESULTS_PATH.is_file():
        st.dataframe(
            pd.read_csv(MODEL_RESULTS_PATH),
            hide_index=True,
            width='stretch',
        )
    else:
        st.info('File metrik evaluasi belum tersedia di folder docs.')

    missing_count = int(data[metadata['fitur']].isna().sum().sum())
    st.info(
        f"Dataset memiliki {len(data):,} baris, {len(metadata['fitur'])} parameter, "
        f"dan {missing_count:,} nilai pengukuran kosong. Batas keputusan model "
        f"saat ini: delta {metadata['delta']:.2f}."
    )


def render_algorithm_dashboard(model_name, metadata):
    st.title(f'Performa {model_name}')
    st.caption(
        'Perbandingan memakai hasil evaluasi pada data uji yang sama. Nilai ini '
        'bukan jaminan performa pada sampel air baru.'
    )
    if not MODEL_RESULTS_PATH.is_file():
        st.error(f'File hasil evaluasi tidak ditemukan: {MODEL_RESULTS_PATH}')
        return

    results = pd.read_csv(MODEL_RESULTS_PATH)
    metric_labels = {
        'accuracy': 'Akurasi',
        'balanced_acc': 'Balanced accuracy',
        'precision': 'Precision',
        'recall': 'Recall',
        'f1': 'F1-score',
        'roc_auc': 'ROC-AUC',
    }
    required_columns = {'model', *metric_labels}
    missing_columns = required_columns - set(results.columns)
    if missing_columns:
        st.error(
            'Kolom hasil evaluasi tidak lengkap: '
            + ', '.join(sorted(missing_columns))
        )
        return

    algorithms = ['Random Forest', 'Logistic Regression']
    comparison = results[results['model'].isin(algorithms)].set_index('model')
    if any(algorithm not in comparison.index for algorithm in algorithms):
        st.error('Hasil evaluasi Random Forest atau Logistic Regression belum tersedia.')
        return
    if any(
        int((results['model'] == algorithm).sum()) != 1
        for algorithm in algorithms
    ):
        st.error('Hasil evaluasi memuat baris model yang ganda.')
        return

    selected = comparison.loc[model_name]
    top_metrics = st.columns(3)
    for column, metric in zip(
        top_metrics,
        ('f1', 'roc_auc', 'balanced_acc'),
    ):
        column.metric(metric_labels[metric], f"{float(selected[metric]):.3f}")

    chart_data = comparison.loc[algorithms, list(metric_labels)].rename(
        columns=metric_labels
    )
    chart_long = chart_data.reset_index().melt(
        id_vars='model',
        var_name='Metrik',
        value_name='Skor',
    )
    st.subheader('Perbandingan performa pada data uji')
    figure, axis = plt.subplots(figsize=(11, 5))
    figure.patch.set_facecolor('#f8fbfd')
    sns.barplot(
        data=chart_long,
        x='Metrik',
        y='Skor',
        hue='model',
        hue_order=algorithms,
        palette={'Random Forest': '#168aad', 'Logistic Regression': '#e9a23b'},
        ax=axis,
    )
    axis.set_ylim(0, 1)
    axis.set_ylabel('Skor (0-1)')
    axis.set_xlabel('')
    axis.tick_params(axis='x', labelrotation=15)
    axis.grid(axis='y', alpha=0.2)
    axis.legend(title='Algoritma')
    figure.tight_layout()
    st.pyplot(
        figure,
        clear_figure=True,
        width='stretch',
        alt='Grafik perbandingan metrik Random Forest dan Logistic Regression.',
    )

    st.dataframe(
        chart_data.style.format({label: '{:.3f}' for label in metric_labels.values()}),
        width='stretch',
    )
    st.info(
        f"Model yang digunakan untuk prediksi pengajuan saat ini adalah "
        f"{metadata['model']}. Menu ini membandingkan hasil evaluasi dan tidak "
        'mengganti model aktif.'
    )

    if model_name == 'Random Forest' and model_name == metadata['model']:
        importance = (
            pd.Series(metadata['importance'], name='Penurunan ROC-AUC')
            .sort_values()
            .rename_axis('Parameter')
            .reset_index()
        )
        st.subheader('Permutation importance Random Forest')
        st.bar_chart(
            importance,
            x='Parameter',
            y='Penurunan ROC-AUC',
            horizontal=True,
            color='#168aad',
        )
    elif model_name == 'Logistic Regression':
        st.caption(
            'Koefisien Logistic Regression tidak tersedia pada artefak aplikasi; '
            'grafik di atas hanya menampilkan metrik evaluasi yang tercatat.'
        )


def render_login():
    st.title('💧 Layanan Triase Kualitas Air')
    st.caption(
        'Catat hasil uji sampel dan minta tinjauan analis. Prediksi model hanya '
        'indikasi awal, bukan sertifikasi kelayakan air minum.'
    )
    mode = st.radio('Pilih tindakan', ('Masuk', 'Daftar sebagai warga'), horizontal=True)
    if mode == 'Masuk':
        with st.form('login_form'):
            username = st.text_input('Nama pengguna')
            password = st.text_input('Kata sandi', type='password')
            submitted = st.form_submit_button('Masuk')
        if submitted:
            identity = authenticate(DATABASE_PATH, username, password)
            if identity is None:
                st.error('Nama pengguna atau kata sandi tidak cocok.')
            else:
                st.session_state['user_id'] = identity['id']
                st.rerun()
    else:
        with st.form('registration_form'):
            username = st.text_input('Nama pengguna')
            password = st.text_input('Kata sandi (minimal 12 karakter)', type='password')
            confirmation = st.text_input('Ulangi kata sandi', type='password')
            submitted = st.form_submit_button('Buat akun warga')
        if submitted:
            if password != confirmation:
                st.error('Konfirmasi kata sandi tidak cocok.')
            else:
                try:
                    user_id = register_citizen(DATABASE_PATH, username, password)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.session_state['user_id'] = user_id
                    queue_message('Akun warga berhasil dibuat.')
                    st.rerun()
    st.info('Akun analis dibuat oleh pengelola melalui perintah lokal, bukan formulir publik.')


def measurement_form(prefix, current=None):
    current = current or {}
    values = {}
    columns = st.columns(3)
    for index, (parameter, unit) in enumerate(PARAMETERS.items()):
        column = columns[index % 3]
        with column:
            checked = st.checkbox(
                f'Ukur {parameter}',
                value=parameter in current,
                key=f'{prefix}_check_{parameter}',
            )
            value = st.number_input(
                f'{parameter} ({unit})',
                min_value=0.0,
                value=float(current.get(parameter, 0.0)),
                step=0.1,
                key=f'{prefix}_value_{parameter}',
            )
        if checked:
            values[parameter] = value
    return values


def render_citizen_submission(model, metadata, identity):
    st.title('Ajukan sampel')
    st.write(
        'Masukkan kode/lokasi dan hasil pengukuran yang tersedia. Sampel baru '
        'akan masuk antrean tinjauan analis.'
    )
    with st.form('new_sample_form'):
        location = st.text_input('Lokasi atau kode sampel')
        notes = st.text_area('Catatan tambahan (opsional)', max_chars=1000)
        measurements = measurement_form('new')
        submitted = st.form_submit_button('Ajukan untuk ditinjau')
    if submitted:
        try:
            score = calculate_score(model, metadata['fitur'], measurements)
            sample_id = create_sample(
                DATABASE_PATH,
                identity['id'],
                location,
                notes,
                measurements,
                score,
                metadata['delta'],
                MIN_PARAMETER,
            )
        except (ValueError, PermissionError) as exc:
            st.error(str(exc))
        else:
            queue_message(f'Sampel #{sample_id} berhasil diajukan.')
            st.rerun()


def render_citizen_history(model, metadata, identity):
    st.title('Sampel saya')
    samples = list_samples(DATABASE_PATH, identity['id'])
    if not samples:
        st.info('Belum ada sampel. Ajukan sampel pertama melalui menu Ajukan sampel.')
        return
    sample_ids = [sample['id'] for sample in samples]
    sample_id = st.selectbox(
        'Pilih sampel',
        sample_ids,
        format_func=lambda value: next(
            f"#{item['id']} · {item['location']} · "
            f"{STATUS_LABELS.get(item['review_status'], item['review_status'])}"
            for item in samples
            if item['id'] == value
        ),
    )
    sample = get_sample(DATABASE_PATH, identity['id'], sample_id)
    st.write(
        f"**Status tinjauan:** "
        f"{STATUS_LABELS.get(sample['review_status'], sample['review_status'])}"
    )
    if sample['notes']:
        st.write(f"**Catatan warga:** {sample['notes']}")
    st.dataframe(
        pd.DataFrame(
            [
                {'Parameter': name, 'Nilai': value, 'Satuan': PARAMETERS[name]}
                for name, value in sample['measurements'].items()
            ]
        ),
        hide_index=True,
        width='stretch',
    )
    show_result(sample['assessment'])
    if sample['review_note']:
        st.info(f"Catatan analis: {sample['review_note']}")

    if sample['review_status'] in ('pending', 'needs_retest'):
        if sample['review_status'] == 'needs_retest':
            st.info(
                'Perbarui hasil uji sesuai catatan analis. Menyimpan perubahan '
                'akan mengirim sampel kembali ke antrean.'
            )
        st.subheader('Ubah sampel')
        with st.form(f'edit_sample_{sample_id}'):
            location = st.text_input(
                'Lokasi atau kode sampel',
                value=sample['location'],
                key=f'edit_location_{sample_id}',
            )
            notes = st.text_area(
                'Catatan tambahan',
                value=sample['notes'],
                max_chars=1000,
                key=f'edit_notes_{sample_id}',
            )
            measurements = measurement_form(
                f'edit_{sample_id}', sample['measurements']
            )
            submitted = st.form_submit_button('Simpan perubahan')
        if submitted:
            try:
                score = calculate_score(model, metadata['fitur'], measurements)
                update_sample(
                    DATABASE_PATH,
                    identity['id'],
                    sample_id,
                    location,
                    notes,
                    measurements,
                    score,
                    metadata['delta'],
                    MIN_PARAMETER,
                )
            except (ValueError, PermissionError, LookupError) as exc:
                st.error(str(exc))
            else:
                queue_message('Sampel diperbarui dan dikirim kembali untuk ditinjau.')
                st.rerun()
        if sample['review_status'] == 'pending':
            confirm_delete = st.checkbox(
                'Saya memahami sampel yang dihapus tidak dapat dipulihkan.',
                key=f'confirm_delete_{sample_id}',
            )
            if st.button(
                'Hapus sampel',
                disabled=not confirm_delete,
                key=f'delete_sample_{sample_id}',
            ):
                try:
                    delete_sample(DATABASE_PATH, identity['id'], sample_id)
                except (ValueError, PermissionError, LookupError) as exc:
                    st.error(str(exc))
                else:
                    queue_message('Sampel berhasil dihapus.')
                    st.rerun()
    else:
        st.caption('Sampel terkunci setelah analis memberikan tinjauan.')


def render_analyst_queue(identity, samples):
    st.title('Antrean dan tinjauan sampel')
    if not samples:
        st.info('Belum ada sampel yang diajukan.')
        return
    st.dataframe(
        sample_table(samples, include_owner=True),
        hide_index=True,
        width='stretch',
    )
    pending = [sample for sample in samples if sample['review_status'] == 'pending']
    if not pending:
        st.info('Tidak ada sampel yang menunggu tinjauan.')
        return
    sample_ids = [sample['id'] for sample in pending]
    sample_id = st.selectbox(
        'Pilih sampel untuk ditinjau',
        sample_ids,
        format_func=lambda value: next(
            f"#{item['id']} · {item['username']} · {item['location']}"
            for item in pending
            if item['id'] == value
        ),
    )
    sample = get_sample(DATABASE_PATH, identity['id'], sample_id)
    st.write(f"**Catatan warga:** {sample['notes'] or '—'}")
    st.dataframe(
        pd.DataFrame(
            [
                {'Parameter': name, 'Nilai': value, 'Satuan': PARAMETERS[name]}
                for name, value in sample['measurements'].items()
            ]
        ),
        hide_index=True,
        width='stretch',
    )
    show_result(sample['assessment'])
    with st.form(f'review_sample_{sample_id}'):
        status = st.selectbox(
            'Keputusan tinjauan',
            options=('reviewed', 'needs_retest'),
            format_func=lambda value: (
                'Ditinjau - catatan diberikan'
                if value == 'reviewed'
                else 'Perlu uji ulang'
            ),
        )
        note = st.text_area(
            'Catatan analis (wajib bila perlu uji ulang)', max_chars=1000
        )
        submitted = st.form_submit_button('Simpan tinjauan')
    if submitted:
        try:
            review_sample(DATABASE_PATH, identity['id'], sample_id, status, note)
        except (ValueError, PermissionError, LookupError) as exc:
            st.error(str(exc))
        else:
            queue_message(
                'Tinjauan tersimpan; sampel kini terkunci dari perubahan warga.'
            )
            st.rerun()


def render_citizen(model, metadata, identity):
    samples = list_samples(DATABASE_PATH, identity['id'])
    page = st.sidebar.radio(
        'Menu warga',
        (
            'Dashboard',
            'Ajukan sampel',
            'Sampel saya',
            'Korelasi parameter',
            'Sebaran data',
            'Random Forest',
            'Logistic Regression',
        ),
        key='citizen_navigation',
    )
    if page == 'Dashboard':
        render_sample_dashboard(samples)
    elif page == 'Ajukan sampel':
        render_citizen_submission(model, metadata, identity)
    elif page == 'Sampel saya':
        render_citizen_history(model, metadata, identity)
    elif page == 'Korelasi parameter':
        render_correlation_dashboard(metadata)
    elif page == 'Random Forest':
        render_algorithm_dashboard('Random Forest', metadata)
    elif page == 'Logistic Regression':
        render_algorithm_dashboard('Logistic Regression', metadata)
    else:
        render_distribution_dashboard(metadata)


def render_analyst(identity, metadata):
    samples = list_samples(DATABASE_PATH, identity['id'])
    page = st.sidebar.radio(
        'Menu analis',
        (
            'Dashboard',
            'Antrean sampel',
            'Korelasi parameter',
            'Sebaran data',
            'Random Forest',
            'Logistic Regression',
            'Model dan dataset',
        ),
        key='analyst_navigation',
    )
    if page == 'Dashboard':
        render_sample_dashboard(samples, include_owner=True)
    elif page == 'Antrean sampel':
        render_analyst_queue(identity, samples)
    elif page == 'Korelasi parameter':
        render_correlation_dashboard(metadata)
    elif page == 'Sebaran data':
        render_distribution_dashboard(metadata)
    elif page == 'Random Forest':
        render_algorithm_dashboard('Random Forest', metadata)
    elif page == 'Logistic Regression':
        render_algorithm_dashboard('Logistic Regression', metadata)
    else:
        render_model_dashboard(metadata)


def main():
    apply_dashboard_style()
    user_id = st.session_state.get('user_id')
    if user_id is None:
        render_login()
        return
    try:
        identity = get_identity(DATABASE_PATH, user_id)
    except PermissionError:
        identity = None
    if identity is None:
        st.session_state.pop('user_id', None)
        st.warning('Sesi berakhir. Silakan masuk kembali.')
        st.rerun()
        return
    st.sidebar.write(f"Masuk sebagai **{identity['username']}** ({identity['role']})")
    if st.sidebar.button('Keluar'):
        st.session_state.pop('user_id', None)
        st.session_state.pop('flash_message', None)
        st.rerun()
    flash_message = st.session_state.pop('flash_message', None)
    if flash_message:
        st.success(flash_message)
    model, metadata = load_model()
    if identity['role'] == 'analyst':
        render_analyst(identity, metadata)
    else:
        render_citizen(model, metadata, identity)


main()
