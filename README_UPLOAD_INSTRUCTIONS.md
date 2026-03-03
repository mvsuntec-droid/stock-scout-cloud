# 📋 Upload Instructions (Read This First)

## Why some files look different

Chrome blocks uploading files/folders that start with a dot (like `.gitignore`, `.streamlit/`).
So they have been renamed for upload:

| File in this ZIP | Actual name needed |
|------------------|--------------------|
| `gitignore.txt` | `.gitignore` |
| `streamlit_config/` folder | `.streamlit/` folder |

## ✅ Steps after uploading to GitHub

### Step 1 — Clone your repo locally
```bash
git clone https://github.com/YOUR_USERNAME/stock-scout-cloud.git
cd stock-scout-cloud
```

### Step 2 — Run the setup script ONCE
```bash
python SETUP_RUN_FIRST.py
```
This renames `gitignore.txt` → `.gitignore` and `streamlit_config/` → `.streamlit/` automatically.

### Step 3 — Add your secrets
Edit `.streamlit/secrets.toml` (created by setup script) and fill in your Supabase keys.

### Step 4 — Install and run
```bash
pip install -r requirements.txt
streamlit run app.py
```

## For Streamlit Cloud deployment
You do NOT need `.gitignore` or `.streamlit/` on GitHub —
Streamlit Cloud uses its own Secrets panel (Settings → Secrets).
The `streamlit_config/config.toml` file IS needed — Streamlit Cloud
will auto-detect it after the setup script renames it.

