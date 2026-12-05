# CivicLens AI - intermediate prototype

AI-assisted civic issue reporting: photo + description + location -> category, summary,
severity estimate, priority, duplicate flags, and an admin dashboard.
AI output is an ESTIMATE to support human review.

## Run
    pip install -r requirements.txt
    export GEMINI_API_KEY="your-key"      # optional; without it the app runs in demo mode
    export ADMIN_PASSWORD="choose-one"    # optional; default is admin123 (demo only)
    streamlit run app.py

## Files
- app.py    - Streamlit UI (report form + admin dashboard)
- ai.py     - Gemini image/text analysis with validated JSON + keyword fallback
- dedupe.py - duplicate flagging (text similarity + GPS distance)
- db.py     - SQLite storage

## Notes
- Gemini model name is set by GEMINI_MODEL (default gemini-2.5-flash); update if retired.
- Never commit your API key.
