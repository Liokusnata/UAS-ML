"""train.py - Triase Kondisi Kualitas Air (Project Akhir Machine Learning)
Jalankan dari folder utama:  python train.py
Keluaran: docs/*.png, docs/*.csv, model/model.joblib, model/meta.json
"""

import json, joblib, warnings
import numpy as np, pandas as pd
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt, seaborn as sns
from scipy.stats import mannwhitneyu
from sklearn.model_selection import (
    train_test_split,
    StratifiedKFold,
    GridSearchCV,
    cross_val_predict,
)
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.dummy import DummyClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
)

warnings.filterwarnings('ignore')
SEED = 42

# ------------ 1. DATA
df = pd.read_csv('water_potability.csv').rename(columns={'Potability': 'kelas'})
FITUR = [c for c in df.columns if c != 'kelas']
print('Ukuran data:', df.shape)
print('\nProporsi kelas:\n', df['kelas'].value_counts(normalize=True).round(3))
print('\nNilai hilang (jumlah dan proporsi):')
print(
    pd.DataFrame({'jumlah': df.isna().sum(), 'proporsi': df.isna().mean().round(3)})
)
print('\nStatistik deskriptif:\n', df[FITUR].describe().round(2).T)

# ------------ 2. EDA
fig, ax = plt.subplots(1, 3, figsize=(17, 4.5))
df['kelas'].value_counts().sort_index().plot.bar(
    ax=ax[0], color=['#c0504d', '#4f81bd'], rot=0
)
ax[0].set_title('Distribusi kelas (0 = kurang baik, 1 = baik)')
ax[0].set_xlabel('kelas')
ax[0].set_ylabel('jumlah sampel')
df.isna().mean().mul(100).plot.bar(ax=ax[1], color='#7f7f7f')
ax[1].set_title('Persentase nilai hilang per parameter')
ax[1].set_ylabel('%')
sns.heatmap(
    df.corr(),
    annot=True,
    fmt='.2f',
    cmap='coolwarm',
    center=0,
    ax=ax[2],
    annot_kws={'size': 7},
)
ax[2].set_title('Korelasi antar variabel')
plt.tight_layout()
plt.savefig('docs/eda1_kelas_hilang_korelasi.png', dpi=150)
plt.close()

fig, axs = plt.subplots(3, 3, figsize=(13, 10))
for a, c in zip(axs.ravel(), FITUR):
    sns.boxplot(data=df, x='kelas', y=c, ax=a, palette=['#c0504d', '#4f81bd'])
    a.set_title(c)
plt.tight_layout()
plt.savefig('docs/eda2_boxplot_per_kelas.png', dpi=150)
plt.close()

med = df.groupby('kelas')[FITUR].median().round(2).T
med.columns = ['median_kelas0', 'median_kelas1']
uji = []
for c in FITUR:
    a0 = df.loc[df.kelas == 0, c].dropna()
    a1 = df.loc[df.kelas == 1, c].dropna()
    uji.append(mannwhitneyu(a0, a1).pvalue)
med['p_MannWhitney'] = np.round(uji, 4)
print('\nMedian per kelas dan uji Mann-Whitney (asumsi A2):\n', med)
med.to_csv('docs/median_per_kelas.csv')

# Bukti asumsi A1: persentase sampel dalam rentang rujukan orientasi, per kelas
RUJUKAN = {
    'ph': (6.5, 8.5),
    'Turbidity': (0, 5),
    'Chloramines': (0, 4),
    'Trihalomethanes': (0, 80),
    'Sulfate': (0, 250),
    'Solids': (0, 1000),
}
baris = []
for f, (lo, hi) in RUJUKAN.items():
    ok = df[f].between(lo, hi).astype(float).where(df[f].notna())
    baris.append(
        {
            'parameter': f,
            'rujukan': f'{lo}-{hi}',
            '%dalam_rujukan_kelas0': round(ok[df.kelas == 0].mean() * 100, 1),
            '%dalam_rujukan_kelas1': round(ok[df.kelas == 1].mean() * 100, 1),
        }
    )
rujukan_df = pd.DataFrame(baris)
print('\nPersentase sampel dalam rentang rujukan (asumsi A1):\n', rujukan_df)
rujukan_df.to_csv('docs/persen_dalam_rujukan.csv', index=False)

# ------------ 3. SPLIT (sebelum imputasi/standardisasi)
X, y = df[FITUR], df['kelas']
Xtr, Xte, ytr, yte = train_test_split(
    X, y, test_size=0.2, stratify=y, random_state=SEED
)
print('\nLatih:', Xtr.shape, ' Uji:', Xte.shape)
cv = StratifiedKFold(5, shuffle=True, random_state=SEED)


def pipe(model, scale):
    steps = [('imp', SimpleImputer(strategy='median'))]
    if scale:
        steps.append(('sc', StandardScaler()))
    return Pipeline(steps + [('m', model)])


# ------------ 4. BASELINE DAN DUA MODEL
base = DummyClassifier(strategy='most_frequent').fit(Xtr, ytr)
lr = GridSearchCV(
    pipe(LogisticRegression(max_iter=1000, class_weight='balanced'), True),
    {'m__C': [0.01, 0.1, 1, 10]},
    cv=cv,
    scoring='f1',
).fit(Xtr, ytr)
rf = GridSearchCV(
    pipe(
        RandomForestClassifier(
            random_state=SEED, class_weight='balanced_subsample', n_jobs=-1
        ),
        False,
    ),
    {
        'm__n_estimators': [300, 600],
        'm__max_depth': [5, 10, None],
        'm__min_samples_leaf': [1, 5, 10],
    },
    cv=cv,
    scoring='f1',
).fit(Xtr, ytr)
print('\nCV F1 Logistic Regression:', round(lr.best_score_, 3), lr.best_params_)
print('CV F1 Random Forest      :', round(rf.best_score_, 3), rf.best_params_)

cv_tab = pd.DataFrame(
    [
        {
            'model': n,
            'F1_CV_rata2': g.best_score_,
            'F1_CV_std': g.cv_results_['std_test_score'][g.best_index_],
        }
        for n, g in [('Logistic Regression', lr), ('Random Forest', rf)]
    ]
).round(3)
print(cv_tab)
cv_tab.to_csv('docs/hasil_cv.csv', index=False)


def evaluasi(nama, model):
    p = model.predict_proba(Xte)[:, 1]
    yhat = model.predict(Xte)
    cm = confusion_matrix(yte, yhat)
    print(f'\nMatriks konfusi {nama} [[TN FP],[FN TP]]:', cm.tolist())
    return {
        'model': nama,
        'accuracy': accuracy_score(yte, yhat),
        'balanced_acc': balanced_accuracy_score(yte, yhat),
        'precision': precision_score(yte, yhat, zero_division=0),
        'recall': recall_score(yte, yhat),
        'f1': f1_score(yte, yhat),
        'roc_auc': roc_auc_score(yte, p),
    }


hasil = pd.DataFrame(
    [
        evaluasi('Baseline mayoritas', base),
        evaluasi('Logistic Regression', lr.best_estimator_),
        evaluasi('Random Forest', rf.best_estimator_),
    ]
).round(3)
print('\nHasil pada data uji:\n', hasil)
hasil.to_csv('docs/hasil_model.csv', index=False)

# ------------ 5. PEMILIHAN MODEL (dari CV data latih, bukan data uji)
nama, gs = max(
    [('Logistic Regression', lr), ('Random Forest', rf)],
    key=lambda t: t[1].best_score_,
)
model = gs.best_estimator_
print('\nModel terpilih berdasarkan F1 CV data latih:', nama)

# ------------ 6. ANALISIS KESALAHAN
proba = model.predict_proba(Xte)[:, 1]
err = Xte.copy()
err['y'] = yte
err['p'] = proba
err['salah'] = ((proba >= 0.5).astype(int) != yte).astype(int)
err['jumlah_hilang'] = Xte.isna().sum(axis=1)
print(
    '\nTingkat galat per kelas aktual:\n', err.groupby('y')['salah'].mean().round(3)
)
g_hilang = err.groupby('jumlah_hilang')['salah'].agg(['mean', 'count']).round(3)
print('\nTingkat galat menurut jumlah parameter hilang (asumsi A5):\n', g_hilang)
g_hilang.to_csv('docs/galat_per_jumlah_hilang.csv')
err['yakin'] = (err.p - 0.5).abs()
print(
    '\n10 salah prediksi paling yakin:\n',
    err[err.salah == 1].sort_values('yakin', ascending=False).head(10).round(2),
)
ringkas = err.groupby(['y', 'salah'])[FITUR].median().round(2)
print('\nMedian parameter pada kasus benar vs salah:\n', ringkas)
ringkas.to_csv('docs/median_benar_salah.csv')

plt.figure(figsize=(6, 4))
sns.histplot(
    data=err, x='p', hue='y', bins=25, palette=['#c0504d', '#4f81bd'], element='step'
)
plt.axvspan(0.4, 0.6, color='gray', alpha=0.15)
plt.xlabel('skor keyakinan kelas baik')
plt.title('Sebaran skor pada data uji')
plt.tight_layout()
plt.savefig('docs/skor_per_kelas.png', dpi=150)
plt.close()

# ------------ 7. ZONA TIDAK YAKIN (dipilih dari out-of-fold DATA LATIH)
oof = cross_val_predict(model, Xtr, ytr, cv=cv, method='predict_proba')[:, 1]
baris = []
for d in [0.0, 0.05, 0.10, 0.15, 0.20]:
    yk = np.abs(oof - 0.5) >= d
    baris.append(
        {
            'delta': d,
            'cakupan': yk.mean(),
            'akurasi_diputuskan': ((oof[yk] >= 0.5).astype(int) == ytr[yk]).mean(),
        }
    )
tab_delta = pd.DataFrame(baris).round(3)
print('\nPemilihan delta dari prediksi out-of-fold data latih:\n', tab_delta)
tab_delta.to_csv('docs/pilihan_delta_oof.csv', index=False)

DELTA = 0.10  # keputusan kelompok berdasarkan tabel di atas
rows = []
for d in [0.0, DELTA]:
    yk = np.abs(proba - 0.5) >= d
    rows.append(
        {
            'delta': d,
            'cakupan_uji': yk.mean(),
            'akurasi_diputuskan_uji': (
                (proba[yk] >= 0.5).astype(int) == yte[yk]
            ).mean(),
            'jumlah_ditunda': int((~yk).sum()),
        }
    )
tab_uji = pd.DataFrame(rows).round(3)
print('\nEfek zona tidak yakin pada data uji:\n', tab_uji)
tab_uji.to_csv('docs/efek_zona_tidak_yakin_uji.csv', index=False)

# ------------ 8. PENTINGNYA FITUR DAN PENYIMPANAN
pi = permutation_importance(
    model, Xte, yte, n_repeats=10, random_state=SEED, scoring='roc_auc'
)
imp = pd.Series(pi.importances_mean, index=FITUR).sort_values(ascending=False)
print('\nPermutation importance (penurunan ROC-AUC):\n', imp.round(4))
plt.figure(figsize=(6, 4))
imp.sort_values().plot.barh(color='#4f81bd')
plt.title('Pentingnya fitur (permutation importance)')
plt.xlabel('penurunan ROC-AUC')
plt.tight_layout()
plt.savefig('docs/importance.png', dpi=150)
plt.close()

joblib.dump(model, 'model/model.joblib')
json.dump(
    {
        'fitur': FITUR,
        'delta': DELTA,
        'model': nama,
        'importance': imp.round(4).to_dict(),
    },
    open('model/meta.json', 'w'),
)
print('\nSelesai. Model dan metadata tersimpan.')
