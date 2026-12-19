# SAKEC TBI — AI Ideation & Pre-Incubation Add-On Module
**Zero-Disruption Integration Guide for GitHub & Render**  
*Developed by Dr. Rohan Appasaheb Borgalli — Faculty Incharge, SAKEC TBI & Entrepreneurship and Incubation Cell*

---

## What Is Included (100% Additional Files Only)
No existing files in your live `https://github.com/rohanAB111/SAKEC_TBI` repository are overwritten or modified:

1. `ideation_ai.py` — Integrated AI Market Research, 100-Point Feasibility Rubric & 6-Stage Guided Prompt Framework (uses live Gemini API if `GEMINI_API_KEY` is set, and works 100% out-of-the-box via the built-in domain-aware AI engine).
2. `ideation_module.py` — Additive SQLite tables (`ideation_students`, `student_ideas`, `idea_ai_sessions`, `mentor_directory`, `mentor_requests`, `idea_progress_logs`), REST API (`/api/ideation/*`), two-way live sync to the main SAKEC TBI tables (`startups`, `digital_twins`, `interns`, `documents`, `milestones`, `kpi_records`, `mentorship_sessions`, `users`), and Printable Official E&I Cell Innovation Report.
3. `ideation_server.py` — Standalone HTTP server **and** optional 3-line mount dispatcher for your existing `server.py`.
4. `static/ideation.html`, `static/ideation.css`, `static/ideation.js` — Complete offline-ready SAKEC Navy & Gold frontend.

---

## Option A: 100% Zero-Touch Deployment on Render (Recommended First)
Keep `https://sakec-tbi.onrender.com/` completely untouched while launching the AI Ideation Hub immediately:

1. In your GitHub repo (`rohanAB111/SAKEC_TBI`), click **Add file -> Upload files** and upload:
   - `ideation_ai.py`, `ideation_module.py`, `ideation_server.py` in the root folder.
   - `ideation.html`, `ideation.css`, `ideation.js` inside the `static/` folder.
2. On **Render Dashboard**, click **New -> Web Service** and connect the same `rohanAB111/SAKEC_TBI` repo:
   - **Name:** `sakec-tbi-ideation`
   - **Build Command:** `pip install -r requirements.txt` (or leave empty — pure Python stdlib)
   - **Start Command:** `python3 ideation_server.py`
   - **Environment Variables (Optional):**
     - `GEMINI_API_KEY`: *(optional)* paste a Google AI Studio key to enable live Gemini 2.5 Flash responses (if omitted, the built-in AI Market Research & Feasibility Engine runs automatically).
     - `SAKEC_DB_PATH`: set to the same persistent disk path as your main service (e.g., `/var/data/sakec_tbi.db`) if using a shared Render Disk.

---

## Option B: Serve Directly Under `https://sakec-tbi.onrender.com/ideation` (Same Render Service & Live Shared DB)
Because both modules share the exact same SQLite database (`SAKEC_DB_PATH`) when running inside the same Render service, approving a student's Pre-Incubation application **immediately creates the Pre-Incubation startup, OneDrive checklist, team roster, milestones, and founder login inside your live main platform**—and every student progress update reflects live in `https://sakec-tbi.onrender.com/`.

Whenever you are ready to mount it on the main URL, upload the 6 additional files above and add these **3 lines** inside `server.py` (in `do_GET`, `do_POST`, `do_PUT`, `do_OPTIONS` right at the top of each method):

```python
import ideation_server  # near top of server.py

# Inside do_GET / do_POST / do_PUT / do_OPTIONS:
if ideation_server.handle_ideation_request(self, self.command):
    return
```

Then visit `https://sakec-tbi.onrender.com/ideation`.

---

## Default Access Credentials
- **Faculty Incharge / E&I Cell Admin:** Use your existing SAKEC TBI credentials (`rohan.borgalli` / `SakecTBI@2026`).
- **Demo Student Account:** `student.demo` / `SakecIdea@2026`
- **All SAKEC Students:** Can click **Create Student Account** to self-register with their SAKEC email, Department, and PRN.
