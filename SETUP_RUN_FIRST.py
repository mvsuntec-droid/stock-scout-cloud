"""
Run this ONCE after uploading to GitHub and cloning locally.
It renames the files to their correct hidden names.

Usage:
  python SETUP_RUN_FIRST.py
"""
import os
import shutil

base = os.path.dirname(os.path.abspath(__file__))

steps = []

# 1. Rename gitignore.txt -> .gitignore
src = os.path.join(base, "gitignore.txt")
dst = os.path.join(base, ".gitignore")
if os.path.exists(src) and not os.path.exists(dst):
    shutil.move(src, dst)
    steps.append("✅ Renamed gitignore.txt -> .gitignore")
elif os.path.exists(dst):
    steps.append("⏭  .gitignore already exists, skipped")

# 2. Rename streamlit_config/ -> .streamlit/
src = os.path.join(base, "streamlit_config")
dst = os.path.join(base, ".streamlit")
if os.path.exists(src) and not os.path.exists(dst):
    shutil.move(src, dst)
    steps.append("✅ Renamed streamlit_config/ -> .streamlit/")
elif os.path.exists(dst):
    steps.append("⏭  .streamlit/ already exists, skipped")

# 3. Create .streamlit/secrets.toml template if missing
secrets_path = os.path.join(base, ".streamlit", "secrets.toml")
if not os.path.exists(secrets_path):
    template = '''# Fill in your actual values before running the app
SUPABASE_URL      = "https://YOUR_PROJECT_ID.supabase.co"
SUPABASE_ANON_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."

# Optional - add at least one for AI Research
# ANTHROPIC_API_KEY = "sk-ant-..."
# ANTHROPIC_MODEL   = "claude-haiku-4-5-20251001"
# OPENAI_API_KEY    = "sk-..."
# OPENAI_MODEL      = "gpt-4o-mini"
'''
    os.makedirs(os.path.dirname(secrets_path), exist_ok=True)
    with open(secrets_path, "w") as f:
        f.write(template)
    steps.append("✅ Created .streamlit/secrets.toml template")

print("\n=== SETUP COMPLETE ===")
for s in steps:
    print(s)
print("""
Next steps:
  1. Edit .streamlit/secrets.toml with your Supabase keys
  2. pip install -r requirements.txt
  3. streamlit run app.py
""")
