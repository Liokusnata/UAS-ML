"""Generate editable project hand-in documents, diagrams, and an eight-slide deck."""

from pathlib import Path

import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from pptx import Presentation
from pptx.dml.color import RGBColor as PptRGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches as PptInches, Pt as PptPt


ROOT = Path(__file__).resolve().parents[1]
NAVY = '17324D'
TEAL = '1B6C75'
PALE = 'EAF1F5'
GRAY = '52616B'


def shade_cell(cell, fill):
    properties = cell._tc.get_or_add_tcPr()
    shading = OxmlElement('w:shd')
    shading.set(qn('w:fill'), fill)
    properties.append(shading)


def set_cell_text(cell, text, *, bold=False, color=None, size=9):
    cell.text = ''
    paragraph = cell.paragraphs[0]
    paragraph.paragraph_format.space_after = Pt(1)
    run = paragraph.add_run(str(text))
    run.bold = bold
    run.font.name = 'Aptos'
    run.font.size = Pt(size)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def add_table(doc, headers, rows, widths=None, font_size=8.5):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = 'Table Grid'
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for index, header in enumerate(headers):
        set_cell_text(table.rows[0].cells[index], header, bold=True, color='FFFFFF', size=font_size)
        shade_cell(table.rows[0].cells[index], NAVY)
    for row in rows:
        cells = table.add_row().cells
        for index, value in enumerate(row):
            set_cell_text(cells[index], value, size=font_size)
            if len(table.rows) % 2 == 0:
                shade_cell(cells[index], 'F4F7F9')
    if widths:
        for row in table.rows:
            for index, width in enumerate(widths):
                row.cells[index].width = Inches(width)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)
    return table


def configure_doc(doc, *, compact=False):
    section = doc.sections[0]
    section.top_margin = Inches(0.55 if compact else 0.65)
    section.bottom_margin = Inches(0.55 if compact else 0.65)
    section.left_margin = Inches(0.62)
    section.right_margin = Inches(0.62)
    normal = doc.styles['Normal']
    normal.font.name = 'Aptos'
    normal.font.size = Pt(9 if compact else 10)
    normal.font.color.rgb = RGBColor.from_string(GRAY)
    normal.paragraph_format.space_after = Pt(4)
    normal.paragraph_format.line_spacing = 1.03
    for style_name, size in [('Title', 23), ('Heading 1', 16), ('Heading 2', 12)]:
        style = doc.styles[style_name]
        style.font.name = 'Aptos Display'
        style.font.size = Pt(size if not compact else size - 2)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(NAVY)
        style.paragraph_format.space_before = Pt(6)
        style.paragraph_format.space_after = Pt(4)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = footer.add_run('Project Akhir PBKK · Layanan Triase Kualitas Air · ')
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor.from_string(GRAY)
    field = OxmlElement('w:fldSimple')
    field.set(qn('w:instr'), 'PAGE')
    footer._p.append(field)


def add_bullets(doc, items):
    for item in items:
        paragraph = doc.add_paragraph(style='List Bullet')
        paragraph.paragraph_format.space_after = Pt(2)
        paragraph.add_run(item)


def add_callout(doc, text):
    table = doc.add_table(rows=1, cols=1)
    table.style = 'Table Grid'
    cell = table.cell(0, 0)
    shade_cell(cell, PALE)
    set_cell_text(cell, text, bold=True, color=NAVY, size=9)
    doc.add_paragraph().paragraph_format.space_after = Pt(0)


def create_diagram():
    figure, axes = plt.subplots(
        2, 1, figsize=(12, 6), gridspec_kw={'height_ratios': [1, 1.35]}
    )
    figure.patch.set_facecolor('white')
    for axis in axes:
        axis.set_xlim(-0.2, 10.2)
        axis.set_ylim(-0.22, 2.35)
        axis.axis('off')

    def box(axis, x, y, width, height, label, fill='#EAF1F5'):
        patch = FancyBboxPatch(
            (x, y),
            width,
            height,
            boxstyle='round,pad=0.08',
            edgecolor=f'#{TEAL}',
            facecolor=fill,
            linewidth=1.5,
        )
        axis.add_patch(patch)
        axis.text(
            x + width / 2,
            y + height / 2,
            label,
            ha='center',
            va='center',
            color=f'#{NAVY}',
            fontsize=10,
            weight='bold',
        )

    def arrow(axis, start, end, label=''):
        axis.annotate(
            '',
            xy=end,
            xytext=start,
            arrowprops={'arrowstyle': '->', 'color': f'#{TEAL}', 'lw': 1.5},
        )
        if label:
            axis.text(
                (start[0] + end[0]) / 2,
                (start[1] + end[1]) / 2 + 0.12,
                label,
                ha='center',
                fontsize=8,
                color=f'#{GRAY}',
            )

    axes[0].set_title('Arsitektur aplikasi (deployment lokal)', loc='left', color=f'#{NAVY}', weight='bold')
    box(axes[0], 0.2, 0.75, 1.4, 0.65, 'Browser')
    box(axes[0], 2.1, 0.75, 1.8, 0.65, 'app.py\nStreamlit')
    box(axes[0], 4.6, 0.75, 2.1, 0.65, 'water_service.py')
    box(axes[0], 7.5, 0.75, 1.8, 0.65, 'SQLite')
    box(axes[0], 2.1, 0.0, 1.8, 0.5, 'Model + metadata')
    arrow(axes[0], (1.6, 1.08), (2.1, 1.08), 'UI')
    arrow(axes[0], (3.9, 1.08), (4.6, 1.08), 'validasi/akses')
    arrow(axes[0], (6.7, 1.08), (7.5, 1.08), 'data')
    arrow(axes[0], (3.0, 0.75), (3.0, 0.5))

    axes[1].set_title('ERD ringkas (4 entitas berelasi)', loc='left', color=f'#{NAVY}', weight='bold')
    box(axes[1], 0.4, 1.0, 1.8, 0.8, 'users\nid, username, role')
    box(axes[1], 3.2, 1.0, 2.3, 0.8, 'samples\nowner_id, status, lokasi')
    box(axes[1], 7.3, 1.0, 2.2, 0.8, 'measurements\nsample_id, parameter')
    box(axes[1], 3.2, 0.05, 2.3, 0.65, 'assessments\nscore, indikasi')
    arrow(axes[1], (2.2, 1.4), (3.2, 1.4), '1 : banyak')
    arrow(axes[1], (5.5, 1.4), (7.3, 1.4), '1 : banyak')
    arrow(axes[1], (4.35, 1.0), (4.35, 0.7))
    axes[1].text(4.5, 0.83, '1 : 0..1', fontsize=8, color=f'#{GRAY}')
    axes[1].text(
        6.05,
        0.22,
        'reviewed_by juga mereferensikan users (analis)',
        fontsize=8.5,
        color=f'#{GRAY}',
    )
    figure.tight_layout(pad=1.4)
    output = ROOT / 'diagrams' / 'Arsitektur_dan_ERD.png'
    figure.savefig(output, dpi=180, bbox_inches='tight')
    plt.close(figure)
    return output


def create_proposal():
    doc = Document()
    configure_doc(doc, compact=True)
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run('PROPOSAL PROJECT AKHIR\nPEMROGRAMAN BERBASIS KERANGKA KERJA')
    run.bold = True
    run.font.size = Pt(17)
    run.font.color.rgb = RGBColor.from_string(NAVY)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run('Sistem Pengajuan dan Triase Awal Kualitas Air Berbasis Web').bold = True
    doc.add_paragraph('Kelompok: [isi]     Anggota/NPM: [isi tiga nama dan NPM]')
    rows = [
        (
            'Masalah, pengguna, solusi sekarang',
            'Warga/peserta simulasi yang memperoleh hasil uji perlu mencatatnya dan meminta tindak lanjut. Prototipe awal hanya memberi prediksi satu kali tanpa akun, riwayat, atau proses tinjauan. Solusi berjalan saat ini perlu dikonfirmasi melalui observasi/wawancara.',
        ),
        (
            'Asumsi awal dan bukti yang dibutuhkan',
            'Hipotesis: pengguna butuh riwayat sampel; analis butuh antrean dan alasan tindak lanjut; skor model dapat membantu triase. Validasi melalui wawancara singkat dan uji tugas dengan minimal dua peserta; belum ada hasil pengguna yang diklaim.',
        ),
        (
            'Kebutuhan, alur, framework',
            'Warga mendaftar, mengirim/memperbarui/melihat hasil; analis meninjau dan memberi status. Streamlit + Python + SQLite, dengan pemisahan antarmuka, service layer, basis data, dan model. Konfirmasi kepada dosen bahwa Streamlit termasuk framework yang dipelajari.',
        ),
        (
            'Dua alternatif dan pilihan',
            'A: halaman prediksi tanpa akun—cepat, tetapi tanpa riwayat/peran. B: pengajuan tersimpan + antrean analis—lebih utuh dan akses dapat diuji. Pilih B untuk memenuhi kebutuhan layanan dan otorisasi.',
        ),
        (
            'Kontribusi orisinal',
            'Zona abstain: kurang dari lima parameter atau skor terlalu dekat ambang menghasilkan “belum dapat ditentukan”. Permintaan uji ulang oleh analis mengembalikan sampel ke antrean setelah warga mengubah data.',
        ),
        (
            'Ukuran efektivitas',
            'Tingkat keberhasilan tugas dan median waktu/langkah/kesalahan sebelum-sesudah. Definisi tugas dan proses manual harus disepakati; data baseline dan hasil dua peserta masih harus dikumpulkan.',
        ),
    ]
    add_table(doc, ['Komponen', 'Rencana kelompok'], rows, widths=[1.55, 5.55], font_size=8)
    add_callout(
        doc,
        'Batasan: prediksi dari dataset publik dengan asal pengukuran belum diverifikasi; bukan sertifikasi air aman. Nama anggota dan hasil observasi harus diisi kelompok.',
    )
    doc.save(ROOT / 'proposal' / 'Proposal_1_Halaman.docx')


def create_report(diagram_path):
    doc = Document()
    configure_doc(doc)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run('LAPORAN PROJECT AKHIR')
    run.bold = True
    run.font.size = Pt(25)
    run.font.color.rgb = RGBColor.from_string(NAVY)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run('Sistem Pengajuan dan Triase Awal Kualitas Air Berbasis Web')
    run.bold = True
    run.font.size = Pt(18)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run('Pemrograman Berbasis Kerangka Kerja · Informatika · Universitas Bengkulu')
    doc.add_paragraph()
    add_table(
        doc,
        ['Identitas kelompok', 'Isian'],
        [
            ('Kelompok / kelas', '[isi]'),
            ('Anggota 1 / NPM', '[isi]'),
            ('Anggota 2 / NPM', '[isi]'),
            ('Anggota 3 / NPM', '[isi]'),
            ('Periode pengerjaan', '[isi sesuai kalender kelompok]'),
        ],
        widths=[2.1, 4.7],
    )
    doc.add_heading('Ringkasan', level=1)
    doc.add_paragraph(
        'Proyek mengembangkan prototipe triase kualitas air menjadi layanan lokal untuk mengajukan sampel, menyimpan pengukuran, dan meminta tinjauan analis. Aplikasi memakai Streamlit, SQLite, autentikasi kata sandi yang di-hash, dan model klasifikasi yang telah dilatih. Uji teknis mencakup alur dua peran, CRUD, validasi, serta keputusan “belum dapat ditentukan”. Data model berasal dari dataset publik yang konteks dan lisensinya perlu diverifikasi. Uji dengan calon pengguna dan metrik efektivitas belum dilakukan dalam paket ini.'
    )
    add_callout(
        doc,
        'Isi identitas kelompok dan lengkapi bukti uji pengguna sebelum pengumpulan. Hasil uji sintetis bukan observasi peserta.',
    )

    doc.add_page_break()
    doc.add_heading('1. Masalah, pengguna, dan spesifikasi', level=1)
    doc.add_paragraph(
        'Prototipe awal menampilkan prediksi untuk nilai yang dimasukkan, tetapi tidak menyimpan riwayat, tidak mengikat sampel pada pemilik, dan tidak menyediakan tindak lanjut. Layanan yang dibuat memisahkan dua peran: warga mengirim data dan melihat status; analis memeriksa antrean, memberi catatan, serta meminta uji ulang.'
    )
    doc.add_heading('Asumsi awal dan cara mengujinya', level=2)
    add_bullets(
        doc,
        [
            'Hipotesis, belum fakta pengguna: riwayat sampel membantu warga melacak tindak lanjut.',
            'Hipotesis, belum fakta pengguna: analis membutuhkan status dan alasan untuk memprioritaskan pengajuan.',
            'Hipotesis, perlu diuji: pengguna memahami satuan parameter dan batasan prediksi.',
            'Bukti yang direncanakan: wawancara/observasi singkat dan uji tugas pada sedikitnya dua peserta dengan data sintetis.',
        ],
    )
    doc.add_heading('Kebutuhan fungsional', level=2)
    add_bullets(
        doc,
        [
            'Autentikasi warga; pendaftaran publik hanya membuat peran warga.',
            'CRUD sampel dan pengukuran oleh pemilik sebelum tinjauan; isolasi data dilakukan di server.',
            'Analis memiliki antrean seluruh sampel dan dapat memberi status ditinjau atau perlu uji ulang dengan alasan.',
            'Warga dapat memperbarui sampel uji ulang; perubahan mengembalikannya ke antrean. Sampel final terkunci.',
            'Validasi input dan batas keyakinan model mencegah indikasi otomatis saat data tidak cukup.',
        ],
    )
    doc.add_paragraph(
        'Alur utama: warga masuk → memasukkan kode/lokasi, catatan opsional, dan parameter yang tersedia → sistem menyimpan sampel dan indikasi model → analis meninjau → warga melihat status atau mengirim hasil uji ulang. Data pribadi nyata tidak diperlukan.'
    )

    doc.add_page_break()
    doc.add_heading('2. Alternatif desain dan arsitektur', level=1)
    add_table(
        doc,
        ['Alternatif', 'Manfaat', 'Keterbatasan', 'Keputusan'],
        [
            (
                'A. Prediksi satu halaman tanpa akun/riwayat',
                'Cepat dibuat; cocok untuk demo model awal.',
                'Tidak ada pemilik, kontrol akses, status, atau proses tindak lanjut.',
                'Tidak dipilih sebagai layanan akhir.',
            ),
            (
                'B. Pengajuan tersimpan + antrean analis',
                'Riwayat, peran, status, dan otorisasi dapat diuji.',
                'Perlu basis data lokal serta operasi akun dan peninjauan.',
                'Dipilih; tetap sederhana dengan Streamlit + SQLite.',
            ),
        ],
        widths=[1.5, 1.75, 2.05, 1.5],
        font_size=8,
    )
    doc.add_paragraph(
        'Streamlit dipertahankan karena prototipe yang tersedia sudah memakai framework ini dan fokus iterasi adalah memperbaiki alur layanan. Konfirmasi kepada dosen bahwa framework tersebut memenuhi materi mata kuliah. Pemisahan setara MVC: app.py untuk antarmuka/alur; water_service.py untuk validasi, otorisasi, dan transaksi; SQLite untuk persistensi; model/ untuk inferensi.'
    )
    doc.add_picture(str(diagram_path), width=Inches(6.7))
    doc.add_paragraph(
        'ERD: users memiliki banyak samples; setiap sample memiliki banyak measurements dan nol/satu assessment. reviewed_by pada samples mereferensikan pengguna berperan analis.'
    )

    doc.add_page_break()
    doc.add_heading('3. Implementasi dan kontribusi orisinal', level=1)
    add_table(
        doc,
        ['Komponen', 'Tanggung jawab'],
        [
            ('app.py', 'Formulir warga, riwayat, antrean analis, pesan hasil, dan alur UI.'),
            ('water_service.py', 'Hash kata sandi, autentikasi, validasi input, query terikat parameter, serta otorisasi sisi server.'),
            ('schema.sql', 'Skema SQLite idempoten untuk users, samples, measurements, assessments, dan indeks antrean.'),
            ('manage.py', 'Inisialisasi basis data, pembuatan akun analis melalui prompt tersembunyi, dan data demo sintetis.'),
            ('model/', 'Pipeline klasifikasi tersimpan dan metadata fitur/ambang.'),
        ],
        widths=[1.7, 5.1],
    )
    doc.add_heading('Keamanan, validasi, dan penanganan batas', level=2)
    add_bullets(
        doc,
        [
            'Kata sandi di-hash dengan PBKDF2-HMAC-SHA256 bersalt; tidak ada kredensial bawaan di source.',
            'Pendaftaran tidak menerima parameter peran analis. Operasi memeriksa identitas/peran database di lapisan layanan.',
            'Query memakai parameter SQL; foreign key dan constraint status/rentang skor menjaga konsistensi.',
            'Nilai di luar domain, pH di atas 14, lokasi kosong, nilai tak terbatas, dan sampel tanpa parameter ditolak.',
            'Sampel perlu minimal lima parameter dan skor di luar zona 0.4–0.6 untuk memperoleh indikasi; selain itu status abstain.',
        ],
    )
    doc.add_heading('Kontribusi di luar CRUD', level=2)
    doc.add_paragraph(
        'Kontribusi utama adalah zona abstain yang menolak membuat keputusan model ketika pengukuran kurang atau skor terlalu dekat ambang. Status “perlu uji ulang” menjadi alur siklus tertutup: warga memperbarui hasil, catatan keputusan sebelumnya dibersihkan, lalu sampel kembali ke antrean analis. Prediksi tidak menggantikan tinjauan atau uji laboratorium.'
    )

    doc.add_page_break()
    doc.add_heading('4. Pengujian teknis dan evaluasi model', level=1)
    doc.add_paragraph(
        'Jalankan `python -m unittest discover -s tests -v`. Pada verifikasi paket, 13 tes layanan otomatis lulus; berkas lengkap tersimpan di evidence/hasil_pengujian.txt. Uji UI lokal juga memeriksa pendaftaran, pengajuan lima parameter, dan pemberian status oleh analis tanpa exception.'
    )
    add_table(
        doc,
        ['Kelompok skenario', 'Hasil verifikasi'],
        [
            ('Normal: daftar, masuk, buat, baca, ubah, hapus sampel', 'Lulus dalam tes layanan otomatis.'),
            ('Input kosong, pH di luar rentang, negatif, NaN/inf, skor tak valid', 'Ditolak; tes validasi lulus.'),
            ('Akses tanpa izin: warga membaca sampel lain / meninjau', 'Ditolak; tes otorisasi lulus.'),
            ('Batas alur: keputusan final terkunci; uji ulang wajib alasan', 'Terkunci/ditolak sesuai aturan; tes lulus.'),
            ('Kasus batas: skor dekat ambang atau pengukuran kurang', 'Belum dapat ditentukan; tes lulus.'),
            ('Reintegrasi: sampel uji ulang diperbarui', 'Status kembali ke antrean; tes lulus.'),
        ],
        widths=[3.35, 3.45],
    )
    doc.add_heading('Evaluasi model yang tersedia (bukan uji pengguna)', level=2)
    add_table(
        doc,
        ['Metrik model', 'Hasil'],
        [
            ('Dataset latihan/uji', '3.276 baris; 9 fitur; dataset publik, konteks perlu verifikasi.'),
            ('Model terpilih / F1 validasi silang', 'Random Forest / 0,510.'),
            ('Uji terpisah: accuracy / balanced accuracy', '0,654 / 0,618.'),
            ('Uji terpisah: F1 / ROC-AUC', '0,505 / 0,660.'),
        ],
        widths=[3.4, 3.4],
    )
    add_callout(
        doc,
        'Angka ini mengukur prediksi pada dataset tersebut. Angka ini tidak mengukur kemudahan penggunaan, tidak membuktikan kelayakan air, dan belum divalidasi untuk Bengkulu.',
    )

    doc.add_page_break()
    doc.add_heading('5. Revisi, efektivitas, dan refleksi', level=1)
    doc.add_heading('Revisi berdasarkan bukti teknis', level=2)
    doc.add_paragraph(
        'Uji integrasi menemukan pesan sukses form hilang ketika aplikasi langsung rerun setelah penyimpanan. Revisi: pesan disimpan sebagai flash message di session state, lalu ditampilkan pada rerun berikutnya. Uji UI setelah revisi mengonfirmasi pesan pendaftaran dan pengajuan muncul tanpa exception. Ini temuan uji sistem, bukan umpan balik dua calon pengguna.'
    )
    doc.add_heading('Uji pengguna dan efektivitas — belum diisi', level=2)
    doc.add_paragraph(
        'Panduan mensyaratkan dua calon pengguna/peserta simulasi, tingkat keberhasilan tugas, dan satu metrik tambahan sebelum-sesudah. Pengujian tersebut belum dilakukan sehingga hasilnya tidak direkayasa. Gunakan templates/Uji_Pengguna_dan_Efektivitas.docx: catat baseline proses manual, tugas yang sama pada aplikasi, waktu/langkah/kesalahan, temuan, revisi nyata, lalu uji ulang.'
    )
    add_table(
        doc,
        ['Metrik', 'Manual (n=__)','Aplikasi (n=__)','Status'],
        [
            ('Keberhasilan tugas = berhasil/semua tugas', '[isi setelah uji]', '[isi setelah uji]', 'Belum diuji'),
            ('Waktu median / langkah / kesalahan', '[isi setelah uji]', '[isi setelah uji]', 'Belum diuji'),
        ],
        widths=[2.4, 1.45, 1.45, 1.5],
        font_size=8,
    )
    doc.add_heading('Keterbatasan dan langkah berikut', level=2)
    add_bullets(
        doc,
        [
            'Dataset tidak memiliki provenance, konteks lokasi/musim, atau lisensi yang tercatat dalam file proyek; verifikasi dan kutip sebelum publikasi.',
            'Model bukan alat kesehatan atau sertifikasi air; perlu validasi domain/laboratorium sebelum pemakaian riil.',
            'Database lokal dan dua peran cukup untuk prototipe, bukan untuk deployment publik tanpa pengerasan tambahan.',
            'Lengkapi nama/NPM, pembagian kontribusi, peer assessment, hasil peserta, logbook dan refleksi individual 200–300 kata.',
        ],
    )
    doc.add_heading('Referensi dan penggunaan AI', level=2)
    doc.add_paragraph(
        'Universitas Bengkulu, Panduan Project Akhir Pemrograman Berbasis Kerangka Kerja, materi yang diberikan kelompok. Anderson & Krathwohl (eds.), A Taxonomy for Learning, Teaching, and Assessing (2001); Mezirow, Transformative Dimensions of Adult Learning (1991), sebagaimana dicantumkan panduan. Dataset water_potability.csv: sumber/lisensi perlu dilengkapi dari asal dataset.'
    )
    doc.add_paragraph(
        'AI generatif digunakan sebagai pendukung penyusunan kode, pengujian, dan dokumen. Kelompok harus memverifikasi kode, memahami alur dan keputusan, memeriksa lisensi, serta mengganti template refleksi dengan refleksi autentik.'
    )
    doc.save(ROOT / 'laporan' / 'Laporan_Project_Akhir.docx')


def create_user_test_template():
    doc = Document()
    configure_doc(doc, compact=True)
    doc.add_heading('Lembar Uji Pengguna dan Efektivitas', level=0)
    doc.add_paragraph(
        'Isi hanya setelah sesi sungguhan dengan sedikitnya dua peserta. Gunakan data sintetis, kode peserta, dan jangan merekayasa baseline atau hasil.'
    )
    tasks = [
        'Warga masuk/daftar dan mengajukan satu sampel sintetis dengan lima parameter.',
        'Warga menemukan status dan skor indikasi sampel.',
        'Warga mengoreksi satu nilai sebelum analis meninjau.',
        'Analis memberi status perlu uji ulang beserta alasan.',
        'Warga memperbarui hasil uji dan mengirimkannya kembali ke antrean.',
    ]
    for participant in (1, 2):
        if participant == 2:
            doc.add_page_break()
        doc.add_heading(f'Peserta {participant} (kode anonim)', level=1)
        add_table(
            doc,
            ['Metadata sesi', 'Isian'],
            [
                ('Tanggal / perangkat', ''),
                ('Peran simulasi', ''),
                ('Pengalaman memakai aplikasi sejenis', ''),
                ('Proses manual pembanding (jelaskan)', ''),
            ],
            widths=[2.2, 4.9],
        )
        add_table(
            doc,
            ['Tugas', 'Manual berhasil / waktu / langkah / error', 'Aplikasi berhasil / waktu / langkah / error'],
            [(task, '', '') for task in tasks],
            widths=[2.7, 2.2, 2.2],
            font_size=7.5,
        )
        doc.add_paragraph('Komentar/masalah yang benar-benar diamati (kutip hanya dengan izin):')
        for _ in range(3):
            doc.add_paragraph('________________________________________________________________________________')
    doc.add_page_break()
    doc.add_heading('Ringkasan hasil dan revisi', level=1)
    add_table(
        doc,
        ['Indikator', 'Manual (n=__)', 'Aplikasi (n=__)', 'Definisi/perhitungan'],
        [
            ('Tingkat keberhasilan tugas', '', '', 'Jumlah tugas berhasil ÷ jumlah tugas'),
            ('Waktu median', '', '', 'Median detik pada tugas setara'),
            ('Langkah atau kesalahan', '', '', 'Definisi sama pada kedua kondisi'),
        ],
        widths=[1.8, 1.35, 1.35, 2.6],
    )
    for prompt in (
        'Temuan paling penting dan bukti tugas:',
        'Asumsi yang berubah setelah pengujian:',
        'Perubahan aplikasi yang dibuat (file dan perilaku):',
        'Hasil pengujian ulang:',
        'Keterbatasan (jumlah peserta, simulasi, perangkat):',
    ):
        doc.add_paragraph(prompt)
        doc.add_paragraph('________________________________________________________________________________')
    doc.save(ROOT / 'templates' / 'Uji_Pengguna_dan_Efektivitas.docx')


def create_logbook_reflections():
    doc = Document()
    configure_doc(doc, compact=True)
    doc.add_heading('Logbook Kontribusi dan Refleksi Individu', level=0)
    doc.add_paragraph(
        'Template kelompok tiga orang. Ganti placeholder dengan nama/NPM dan catatan aktivitas yang benar-benar terjadi. Jangan membuat kontribusi atau refleksi atas nama orang lain.'
    )
    doc.add_heading('Logbook kelompok', level=1)
    add_table(
        doc,
        ['Hari/tanggal', 'Nama/NPM', 'Aktivitas dan hasil', 'Bukti/tautan'],
        [('', '', '', '') for _ in range(12)],
        widths=[1.1, 1.4, 2.9, 1.7],
        font_size=8,
    )
    doc.add_paragraph(
        'Peran yang direncanakan (bukan catatan kontribusi aktual): anggota 1—backend/data; anggota 2—frontend/integrasi; anggota 3—QA/pengembangan. Semua anggota perlu berkontribusi dan memahami keseluruhan sistem.'
    )
    reflections = [
        'Apa asumsi awal Anda tentang masalah dan pengguna?',
        'Bukti apa dari observasi/wawancara atau pengujian yang mengubah asumsi?',
        'Keputusan arsitektur atau kode apa yang benar-benar Anda kontribusikan? Cantumkan bukti.',
        'Apa yang diperbaiki setelah pengujian dan apa hasil uji ulang?',
        'Apa yang akan Anda lakukan berbeda pada proyek berikutnya?',
    ]
    for member in range(1, 4):
        doc.add_page_break()
        doc.add_heading(f'Refleksi Individu — Anggota {member}', level=1)
        doc.add_paragraph('Nama: ______________________________    NPM: ______________________________')
        doc.add_paragraph(
            'Tulis 200–300 kata secara individual. Gunakan pertanyaan pemandu berikut; sertakan bukti dan perubahan perspektif yang autentik.'
        )
        for question in reflections:
            paragraph = doc.add_paragraph(style='List Bullet')
            paragraph.add_run(question)
        for _ in range(9):
            doc.add_paragraph('________________________________________________________________________________')
        doc.add_paragraph('Jumlah kata (200–300): ______')
    doc.add_page_break()
    doc.add_heading('Peer assessment (isi dengan bukti)', level=1)
    add_table(
        doc,
        ['Nama rekan', 'Kontribusi (1–4)', 'Kolaborasi (1–4)', 'Tanggung jawab (1–4)', 'Bukti singkat'],
        [('', '', '', '', ''), ('', '', '', '', '')],
        widths=[1.4, 1.25, 1.25, 1.35, 2.0],
        font_size=8,
    )
    doc.add_paragraph(
        'Skor sejawat bukan nilai otomatis; dosen memverifikasi lewat logbook, hasil kerja, dan tanya jawab. Isikan hanya bila benar-benar dilakukan.'
    )
    doc.save(ROOT / 'templates' / 'Logbook_dan_Refleksi.docx')


def add_slide_text(slide, title, bullets, number, *, dark=False):
    bg = PptRGBColor(23, 50, 77) if dark else PptRGBColor(248, 250, 252)
    fg = PptRGBColor(255, 255, 255) if dark else PptRGBColor(23, 50, 77)
    accent = PptRGBColor(47, 150, 153)
    background = slide.background.fill
    background.solid()
    background.fore_color.rgb = bg
    bar = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, 0, 0, PptInches(0.17), PptInches(7.5)
    )
    bar.fill.solid()
    bar.fill.fore_color.rgb = accent
    bar.line.fill.background()
    title_box = slide.shapes.add_textbox(
        PptInches(0.65), PptInches(0.35), PptInches(12.0), PptInches(0.75)
    )
    title_frame = title_box.text_frame
    title_frame.clear()
    title_run = title_frame.paragraphs[0].add_run()
    title_run.text = title
    title_run.font.name = 'Aptos Display'
    title_run.font.size = PptPt(28)
    title_run.font.bold = True
    title_run.font.color.rgb = fg
    content = slide.shapes.add_textbox(
        PptInches(0.85), PptInches(1.35), PptInches(11.6), PptInches(5.35)
    )
    frame = content.text_frame
    frame.clear()
    frame.word_wrap = True
    for index, bullet in enumerate(bullets):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.text = bullet
        paragraph.level = 0
        paragraph.font.name = 'Aptos'
        paragraph.font.size = PptPt(20)
        paragraph.font.color.rgb = fg
        paragraph.space_after = PptPt(14)
    footer = slide.shapes.add_textbox(
        PptInches(11.8), PptInches(7.06), PptInches(0.8), PptInches(0.25)
    )
    paragraph = footer.text_frame.paragraphs[0]
    paragraph.alignment = PP_ALIGN.RIGHT
    run = paragraph.add_run()
    run.text = f'{number} / 8'
    run.font.size = PptPt(10)
    run.font.color.rgb = fg


def create_presentation(diagram_path):
    prs = Presentation()
    prs.slide_width = PptInches(13.333)
    prs.slide_height = PptInches(7.5)
    layout = prs.slide_layouts[6]
    slides = [
        (
            'Layanan Triase Kualitas Air',
            [
                'Sistem pengajuan sampel dan tinjauan analis berbasis Streamlit + SQLite',
                'Project Akhir Pemrograman Berbasis Kerangka Kerja',
                'Kelompok/anggota/NPM: [lengkapi]',
            ],
            True,
        ),
        (
            'Masalah dan asumsi',
            [
                'Prototipe awal hanya memberi prediksi; tidak menyimpan riwayat atau tindak lanjut.',
                'Pengguna: warga yang mengirim hasil uji; analis yang memberi tinjauan.',
                'Asumsi tentang kebutuhan masih hipotesis—validasi pengguna belum dilakukan.',
            ],
            False,
        ),
        (
            'Membandingkan alternatif',
            [
                'A — form prediksi tanpa akun: cepat, tetapi tanpa pemilik, status, dan riwayat.',
                'B — pengajuan tersimpan + antrean analis: akses dan tindak lanjut dapat diuji.',
                'Dipilih B dengan cakupan lokal sederhana dan satu alur layanan utama.',
            ],
            False,
        ),
        (
            'Arsitektur dan ERD',
            [
                'UI Streamlit → service layer untuk validasi/otorisasi → SQLite dan model lokal.',
                'Empat entitas berelasi: users, samples, measurements, assessments.',
                'Peran warga dan analis diperiksa lagi pada layanan, bukan hanya pada UI.',
            ],
            False,
        ),
        (
            'Demo alur',
            [
                'Warga mengajukan kode/lokasi anonim dan parameter yang benar-benar tersedia.',
                'Sampel sintetis demo menghasilkan skor 0,31 dan status pending tinjauan.',
                'Analis meninjau; permintaan uji ulang dapat diperbarui dan dikirim kembali.',
            ],
            False,
        ),
        (
            'Inovasi dan perlindungan',
            [
                'Zona abstain: <5 parameter atau skor 0,4–0,6 → belum dapat ditentukan.',
                'PBKDF2-HMAC-SHA256 bersalt; akun analis dibuat via CLI, tanpa kata sandi bawaan.',
                'Prediksi adalah indikasi awal, bukan sertifikasi atau dasar tunggal konsumsi.',
            ],
            False,
        ),
        (
            'Bukti uji teknis',
            [
                '13 tes layanan otomatis mencakup CRUD, validasi, akses tanpa izin, dan batas alur.',
                'Model: F1 CV 0,510; uji terpisah accuracy 0,654; ROC-AUC 0,660.',
                'Dataset publik dan metrik model belum membuktikan keamanan air atau kegunaan aplikasi.',
            ],
            False,
        ),
        (
            'Evaluasi dan langkah selanjutnya',
            [
                'Uji dua calon pengguna, ukur keberhasilan tugas dan waktu/langkah/error sebelum-sesudah.',
                'Hasil uji pengguna, logbook, refleksi 200–300 kata, nama/NPM masih perlu diisi.',
                'Sesi: 5 menit paparan · 5 menit demo · 5 menit tanya jawab individu.',
            ],
            False,
        ),
    ]
    for index, (title, bullets, dark) in enumerate(slides, start=1):
        slide = prs.slides.add_slide(layout)
        add_slide_text(slide, title, bullets, index, dark=dark)
        if index == 1:
            subtitle = slide.shapes.add_textbox(
                PptInches(0.88), PptInches(4.9), PptInches(10.8), PptInches(0.6)
            )
            run = subtitle.text_frame.paragraphs[0].add_run()
            run.text = 'Data sintetis untuk demonstrasi · Bukan sertifikasi kelayakan air'
            run.font.size = PptPt(16)
            run.font.color.rgb = PptRGBColor(183, 222, 222)
        if index == 4:
            picture = slide.shapes.add_picture(
                str(diagram_path),
                PptInches(3.8),
                PptInches(3.8),
                width=PptInches(5.7),
            )
            picture.crop_bottom = 0.02
    prs.save(ROOT / 'presentasi' / 'Presentasi_Project_Akhir.pptx')


def main():
    diagram = create_diagram()
    create_proposal()
    create_report(diagram)
    create_user_test_template()
    create_logbook_reflections()
    create_presentation(diagram)
    print('Proposal, laporan, template, diagram, dan presentasi berhasil dibuat.')


if __name__ == '__main__':
    main()
