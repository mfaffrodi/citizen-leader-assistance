# WargaKita — PWA Kelola Data Warga

Aplikasi PWA multi-tenant untuk pimpinan warga (Camat, Lurah, RW, RT).

**Production:** https://wargakita.ndstudio.id

## Stack

- Frontend: Vue 3 + Vuetify + Vite PWA + Leaflet (static build → Nginx)
- Backend: FastAPI + PostgreSQL/PostGIS + Tesseract OCR (systemd)
- Integrasi GDrive: Google OAuth + Drive API (per user)
- Reverse proxy: Nginx + Certbot

## Setup Awal Server

```bash
# 1. Config admin + Google OAuth env
bash scripts/create_config.sh
cp .env.example config/wargakita.env
# Edit config/admin.yaml dan isi GOOGLE_* di config/wargakita.env

# 2. Database
python3 scripts/init_db.py

# 3. Backend venv
cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 4. Frontend dependencies (untuk build)
cd ../frontend && npm install

# 5. Systemd service
sudo cp deploy/wargakita.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now wargakita

# 6. Nginx + SSL
sudo cp deploy/nginx/wargakita.ndstudio.id /etc/nginx/sites-available/
sudo ln -sf /etc/nginx/sites-available/wargakita.ndstudio.id /etc/nginx/sites-enabled/
sudo certbot certonly --webroot -w /var/www/wargakita.ndstudio.id -d wargakita.ndstudio.id
sudo nginx -t && sudo systemctl reload nginx

# 7. Deploy pertama
bash scripts/deploy.sh
```

## Deploy Perubahan

Setelah mengubah kode frontend atau backend:

```bash
bash scripts/deploy.sh
```

Script ini akan build frontend, sinkronkan ke `/var/www/wargakita.ndstudio.id`, restart API, dan reload Nginx.

## Google OAuth (Import GDrive)

Isi `config/wargakita.env` (lihat `config/wargakita.env.example`):

| Variabel | Keterangan |
|----------|------------|
| `GOOGLE_CLIENT_ID` | OAuth 2.0 Client ID (Web) |
| `GOOGLE_CLIENT_SECRET` | OAuth 2.0 Client Secret |

Di [Google Cloud Console](https://console.cloud.google.com/):

1. Aktifkan **Google Drive API**
2. Buat OAuth Client (Web) dengan redirect URI:
   - `https://wargakita.ndstudio.id/api/auth/google/callback` (login)
   - `https://wargakita.ndstudio.id/api/import/gdrive/callback` (import GDrive)
3. Restart API setelah mengisi env: `sudo systemctl restart wargakita`

## Setup Awal Aplikasi

1. Buka https://wargakita.ndstudio.id/setup
2. Masukkan password dari `config/admin.yaml`
3. Buat tenant pertama
4. Di halaman **Import Foto**, hubungkan Google Drive lalu jelajahi/pilih folder sumber

## Default Login

- Username: `admin` (setelah setup, gunakan email yang didaftarkan)
- Password: dari config → diganti saat setup
