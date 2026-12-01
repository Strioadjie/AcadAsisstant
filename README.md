# ACAD Assistant

Portal akademik berbasis web untuk dosen dan administrator dalam mengelola presensi mahasiswa, kuis evaluasi, dan pemantauan kelas.

## Fitur Utama

- **Presensi Mahasiswa (QR KTM & Mobile QR + GPS):** Pemindaian kartu tanda mahasiswa secara real-time (Barcode/QR dan teks fisik NIM/Nama) serta presensi mandiri mahasiswa menggunakan QR sesi, validasi lokasi kampus UNPAM, dan foto KTM.
- **Manajemen Kuis & Evaluasi:** Pembuatan soal Pilihan Ganda dan Essay secara manual maupun berbasis materi (PDF, Word, PowerPoint, teks/gambar), penerbitan tautan & PIN kuis, leaderboard, serta koreksi essay.
- **Asisten AI Akademik (Read-Only):** Tanya jawab data kelas (absensi per pertemuan, nilai kuis, rekap kehadiran, dan RPS) khusus dalam lingkup kelas yang diampu dosen, dilengkapi riwayat percakapan tersimpan.
- **Data Mahasiswa & Rekapitulasi:** Pemantauan kehadiran dan nilai per pertemuan maupun kumulatif, input nilai manual, serta ekspor rekap Excel.
- **Konsol Admin:** Pengelolaan akun dosen, pengaturan hak akses kelas per dosen, manajemen kelas & SKS, daftar mahasiswa per kelas, serta pembaruan semester massal.

## Arsitektur & Teknologi

- **Backend:** Python, FastAPI, Uvicorn (`api/index.py` untuk Vercel Serverless, `backend/app.py`)
- **Database:** PostgreSQL / Supabase (`psycopg2-binary` via `backend/database/db_compat.py`) dengan fallback SQLite lokal
- **Computer Vision & Dokumen:** OpenCV (`opencv-python-headless`), `zxing-cpp`, `rapidfuzz`, `pypdf`, `python-docx`, `python-pptx`, `openpyxl`
- **Frontend:** HTML, Tailwind CSS, JavaScript (`backend/static/`), `jsQR`

## Menjalankan Secara Lokal

1. Pastikan Python 3.11+ terpasang, lalu buat virtual environment dan pasang dependensi:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```
2. Siapkan berkas `.env` di root proyek:
   ```env
   DATABASE_URL=postgresql://postgres.<ref>:<password>@<host>:6543/postgres?sslmode=require
   GEMINI_API_KEY=your_gemini_api_key
   ```
3. Jalankan server:
   ```bash
   cd backend
   uvicorn app:app --host 0.0.0.0 --port 8000
   ```
4. Akses aplikasi di `http://localhost:8000`.

## Deployment (Vercel)

Proyek sudah dikonfigurasi untuk Vercel Serverless melalui `vercel.json` dan `api/index.py`:
1. Hubungkan repositori ke Vercel (**Framework Preset: Other**).
2. Tambahkan Environment Variables di Vercel Dashboard:
   - `DATABASE_URL`
   - `GEMINI_API_KEY`
3. Deploy.
