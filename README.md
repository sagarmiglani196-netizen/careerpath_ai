# CareerPath AI — AI-Powered Career Guidance & Skill Gap Analyzer

Built right inside `c:\Users\sagar\OneDrive\Desktop\careerpath_ai`, preserving your existing `venv\` and all 9 original MySQL table names and columns from `init_db.py`.

## Quick Run (Windows PowerShell)

```powershell
cd C:\Users\sagar\OneDrive\Desktop\careerpath_ai
.\venv\Scripts\Activate.ps1

# 1. Install packages into your existing venv
pip install -r requirements.txt

# 2. Configure .env (put your MySQL password for user `sagar` and a random SECRET_KEY)
Copy-Item .env.example .env
notepad .env

# 3. Safely migrate your existing 9 tables & seed 55 skills, 12 careers, 48 resources + admin
python init_db.py

# 4. Prepare dataset, train ML model & evaluate metrics
python ml\prepare_dataset.py
python ml\train_model.py
python ml\evaluate_model.py

# 5. Run the Flask web app
python app.py
```

Open **http://127.0.0.1:5000** in your browser.
