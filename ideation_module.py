"""
SAKEC TBI & Entrepreneurship and Incubation Cell — AI Ideation & Pre-Incubation Add-On Module
Drop-in database extension & REST API router sharing SAKEC_DB_PATH with the main SAKEC TBI platform.
Zero modifications to existing tables; seamless two-way sync to main `startups`, `digital_twins`,
`interns`, `documents`, `milestones`, `kpi_records`, `mentorship_sessions`, and `users` upon
Pre-Incubation approval.

Aligned with National Innovation and Startup Policy (NISP 2019), MoE's Innovation Cell (YUKTI-NIR),
and TRL/MRL/IRL frameworks.

Developed by Dr. Rohan Appasaheb Borgalli
"""

import hashlib
import html
import json
import os
import re
import secrets
import sqlite3
import threading
import urllib.parse
from datetime import datetime, timedelta

import ideation_ai

DB_PATH = os.environ.get("SAKEC_DB_PATH", "/tmp/sakec_tbi.db")
OFFICIAL_ONEDRIVE_URL = (
    "https://sakec-my.sharepoint.com/:f:/g/personal/incubation_sakec_ac_in/"
    "IgAJAYdJzW_jS5RWaH_v2-ZPAXcJTBSWYQIXD5b3L84ciRY?e=wC4Nf5"
)

IDEATION_SESSIONS = {}

DEPARTMENTS = [
    "Electronics & Telecommunication (EXTC)",
    "Computer Engineering (COMPS)",
    "Information Technology (IT)",
    "Artificial Intelligence & Data Science (AI&DS)",
    "Electronics & Computer Science (ECS)",
    "Cyber Security (CYSE)",
    "B.Voc / Interdisciplinary",
]

DOMAIN_THEMES = [
    "ICT / AI / ML / Cloud",
    "Healthcare & Biomedical",
    "Agriculture & Rural Development",
    "IoT / Robotics / Drones / Hardware",
    "Clean Energy / EV / Sustainability",
    "Smart Education & EdTech",
    "FinTech & Cybersecurity",
    "Smart Cities & Manufacturing",
    "Social Impact & Consumer Tech",
]

INNOVATION_TYPES = [
    "Product",
    "Process",
    "Service",
    "Marketplace / Platform",
    "Business Model",
]


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


_DB_INIT_LOCK = threading.Lock()
_DB_INITIALIZED_PATH = None


def get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 30000;")
    try:
        conn.execute("PRAGMA journal_mode = WAL;")
    except Exception:
        pass
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _table_exists(conn, table_name: str) -> bool:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table_name,)
    ).fetchone()
    return row is not None


def ensure_ideation_db():
    global _DB_INITIALIZED_PATH
    if _DB_INITIALIZED_PATH == DB_PATH:
        return
    with _DB_INIT_LOCK:
        if _DB_INITIALIZED_PATH == DB_PATH:
            return
        init_ideation_db()
        _DB_INITIALIZED_PATH = DB_PATH


def init_ideation_db():
    """Create ONLY additive tables for the AI Ideation & Pre-Incubation module."""
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS ideation_students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        full_name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT DEFAULT '',
        department TEXT NOT NULL DEFAULT 'Computer Engineering (COMPS)',
        prn TEXT DEFAULT '',
        academic_year_study TEXT DEFAULT 'TE (Third Year)',
        role TEXT NOT NULL DEFAULT 'student', -- 'student', 'mentor', 'admin'
        active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS student_ideas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        idea_code TEXT UNIQUE NOT NULL,
        student_id INTEGER NOT NULL,
        student_name TEXT NOT NULL,
        student_email TEXT NOT NULL,
        department TEXT NOT NULL,
        academic_year TEXT NOT NULL DEFAULT '2026-27',
        developed_as TEXT NOT NULL DEFAULT 'Independent Student Innovation',
        title TEXT NOT NULL,
        tagline TEXT DEFAULT '',
        domain_theme TEXT NOT NULL,
        innovation_type TEXT NOT NULL DEFAULT 'Product',
        problem_statement TEXT NOT NULL,
        proposed_solution TEXT NOT NULL,
        uniqueness TEXT DEFAULT '',
        target_customers TEXT DEFAULT '',
        competitors TEXT DEFAULT '',
        revenue_model TEXT DEFAULT '',
        trl_level INTEGER NOT NULL DEFAULT 2,
        mrl_level INTEGER NOT NULL DEFAULT 1,
        irl_level INTEGER NOT NULL DEFAULT 1,
        ip_potential TEXT NOT NULL DEFAULT 'Under Evaluation',
        ip_status TEXT DEFAULT 'Not Filed',
        video_prototype_url TEXT DEFAULT '',
        team_members_json TEXT DEFAULT '[]',
        feasibility_score INTEGER NOT NULL DEFAULT 0,
        feasibility_breakdown_json TEXT DEFAULT '{}',
        status TEXT NOT NULL DEFAULT 'Draft',
        verification_status TEXT NOT NULL DEFAULT 'Pending',
        verifier_remarks TEXT DEFAULT '',
        linked_startup_id INTEGER,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS idea_ai_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        idea_id INTEGER NOT NULL,
        stage_id TEXT NOT NULL,
        stage_title TEXT NOT NULL,
        prompt_used TEXT NOT NULL,
        ai_mode TEXT NOT NULL,
        analysis_markdown TEXT NOT NULL,
        feasibility_score INTEGER NOT NULL DEFAULT 0,
        created_by TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (idea_id) REFERENCES student_ideas(id) ON DELETE CASCADE
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS mentor_directory (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL,
        mentor_type TEXT NOT NULL, -- 'College Faculty' or 'Industry Mentor'
        organization TEXT NOT NULL,
        designation TEXT NOT NULL,
        department_or_sector TEXT NOT NULL,
        expertise_areas TEXT NOT NULL,
        email TEXT NOT NULL,
        linkedin_or_profile TEXT DEFAULT '',
        availability TEXT NOT NULL DEFAULT 'Open for Pre-Incubation Mentorship',
        active INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS mentor_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        idea_id INTEGER NOT NULL,
        mentor_id INTEGER NOT NULL,
        requested_by_name TEXT NOT NULL,
        requested_by_email TEXT NOT NULL,
        focus_area TEXT NOT NULL,
        student_message TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Pending', -- 'Pending', 'Accepted', 'Session Completed', 'Declined'
        mentor_feedback TEXT DEFAULT '',
        action_items TEXT DEFAULT '',
        readiness_rating INTEGER DEFAULT 0,
        session_date TEXT DEFAULT '',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        FOREIGN KEY (idea_id) REFERENCES student_ideas(id) ON DELETE CASCADE,
        FOREIGN KEY (mentor_id) REFERENCES mentor_directory(id) ON DELETE CASCADE
    );
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS idea_progress_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        idea_id INTEGER NOT NULL,
        milestone_title TEXT NOT NULL,
        stage_label TEXT NOT NULL,
        trl_level INTEGER NOT NULL DEFAULT 2,
        active_users INTEGER NOT NULL DEFAULT 0,
        evidence_url TEXT DEFAULT '',
        summary TEXT NOT NULL,
        synced_to_tbi INTEGER NOT NULL DEFAULT 0,
        logged_by TEXT NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (idea_id) REFERENCES student_ideas(id) ON DELETE CASCADE
    );
    """)

    conn.commit()
    _seed_ideation_defaults(conn)
    conn.close()


def _seed_ideation_defaults(conn):
    now = datetime.utcnow().isoformat() + "Z"

    # Seed default Faculty Incharge account in ideation_students ONLY as fallback when main `users` table isn't present
    existing_admin = conn.execute(
        "SELECT id FROM ideation_students WHERE username = 'rohan.borgalli'"
    ).fetchone()
    if not existing_admin:
        conn.execute(
            """INSERT INTO ideation_students
            (username, password_hash, full_name, email, phone, department, prn, academic_year_study, role, active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
            (
                "rohan.borgalli",
                hash_password("SakecTBI@2026"),
                "Dr. Rohan Appasaheb Borgalli",
                "incubation@sakec.ac.in",
                "+91 9821057992",
                "Electronics & Telecommunication (EXTC)",
                "FAC-TBI-001",
                "Faculty Incharge",
                "admin",
                now,
            ),
        )

    # Seed sample demo student account
    existing_stu = conn.execute(
        "SELECT id FROM ideation_students WHERE username = 'student.demo'"
    ).fetchone()
    if not existing_stu:
        conn.execute(
            """INSERT INTO ideation_students
            (username, password_hash, full_name, email, phone, department, prn, academic_year_study, role, active, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
            (
                "student.demo",
                hash_password("SakecIdea@2026"),
                "Aarav Kulkarni",
                "aarav.kulkarni@sakec.ac.in",
                "+91 9820001122",
                "Artificial Intelligence & Data Science (AI&DS)",
                "2024AIDS042",
                "TE (Third Year)",
                "student",
                now,
            ),
        )

    # Seed realistic College Faculty & Industry Mentor Directory
    mentor_count = conn.execute("SELECT COUNT(*) FROM mentor_directory").fetchone()[0]
    if mentor_count == 0:
        mentors = [
            (
                "Dr. Rohan Appasaheb Borgalli",
                "College Faculty",
                "SAKEC TBI & E&I Cell",
                "Faculty Incharge, SAKEC TBI & E&I Cell",
                "Electronics & Telecommunication (EXTC)",
                "Pre-Incubation Strategy, NISP/IPR Guidance, IoT & Embedded Systems, Startup Readiness",
                "incubation@sakec.ac.in",
                "https://www.sakec.ac.in/technology-business-incubator-tbi/",
                "Available — Tue & Thu (2:00 PM - 5:00 PM)",
            ),
            (
                "Prof. AI & Data Science Faculty Mentor",
                "College Faculty",
                "SAKEC Department of AI & DS",
                "Innovation & PoC Coordinator (AI&DS)",
                "Artificial Intelligence & Data Science (AI&DS)",
                "Applied AI/ML, Computer Vision, LLM Pipelines, Model Validation & Benchmarking",
                "aids.eicell@sakec.ac.in",
                "https://www.sakec.ac.in/",
                "Available — Mon & Wed (3:00 PM - 5:00 PM)",
            ),
            (
                "Prof. Computer & IT Systems Mentor",
                "College Faculty",
                "SAKEC Department of Computer Engineering",
                "Faculty Innovation Mentor (COMPS/IT)",
                "Computer Engineering (COMPS)",
                "Full-Stack SaaS Architecture, Cloud Scalability, FinTech & EdTech MVP Design",
                "comps.eicell@sakec.ac.in",
                "https://www.sakec.ac.in/",
                "Available — Wed & Fri (2:30 PM - 4:30 PM)",
            ),
            (
                "Prof. Cyber Security & IPR Coordinator",
                "College Faculty",
                "SAKEC IPR & Cyber Security Cell",
                "Faculty Mentor — IPR & Security",
                "Cyber Security (CYSE)",
                "Prior-Art Search, Provisional Patent Drafting, DPDP Act Compliance, AppSec",
                "ipr.cell@sakec.ac.in",
                "https://www.sakec.ac.in/",
                "Available — Thu (11:00 AM - 1:00 PM)",
            ),
            (
                "Industry Mentor — DeepTech & SaaS GTM",
                "Industry Mentor",
                "Mumbai Startup & SaaS Founder Network",
                "Founder & Fractional CTO (Alumni / Industry Partner)",
                "ICT / AI / ML / Cloud",
                "B2B Go-To-Market, Enterprise Pilot Sales, SaaS Unit Economics, Angel Pitching",
                "industry.saas@sakec.ac.in",
                "https://www.sakec.ac.in/technology-business-incubator-tbi/",
                "Available — Bi-weekly Virtual / Campus Clinic",
            ),
            (
                "Industry Mentor — Hardware, EV & Robotics",
                "Industry Mentor",
                "Maharashtra Industrial Automation & MedTech Panel",
                "Principal Hardware Architect & Product Advisor",
                "IoT / Robotics / Drones / Hardware",
                "DFM/BOM Optimization, PCB Prototyping, Hardware-as-a-Service, NIDHI-PRAYAS Grants",
                "industry.hardware@sakec.ac.in",
                "https://www.sakec.ac.in/technology-business-incubator-tbi/",
                "Available — Sat Virtual Office Hours",
            ),
            (
                "Industry Mentor — Registered Patent Agent & Legal",
                "Industry Mentor",
                "Mumbai IP & Startup Advisory Practice",
                "Registered Indian Patent Agent & Corporate Counsel",
                "IPR, Incorporation & Regulatory Compliance",
                "Indian Patent Filing, DPIIT Recognition, Pvt. Ltd. Incorporation, Founder Agreements",
                "industry.ipr@sakec.ac.in",
                "https://www.sakec.ac.in/technology-business-incubator-tbi/",
                "Available — By Appointment via E&I Cell",
            ),
        ]
        for m in mentors:
            conn.execute(
                """INSERT INTO mentor_directory
                (full_name, mentor_type, organization, designation, department_or_sector,
                 expertise_areas, email, linkedin_or_profile, availability, active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
                (*m, now),
            )

    # Seed 2 sample student ideas so E&I Cell analytics & demo views work out-of-the-box
    idea_count = conn.execute("SELECT COUNT(*) FROM student_ideas").fetchone()[0]
    if idea_count == 0:
        stu = conn.execute(
            "SELECT id, full_name, email, department FROM ideation_students WHERE username='student.demo'"
        ).fetchone()
        if stu:
            sample_ideas = [
                {
                    "idea_code": "SAKEC-EIC-2026-001",
                    "title": "KrishiPulse AI — Edge IoT Soil & Micro-Irrigation Advisor",
                    "tagline": "Low-cost LoRaWAN soil telemetry with vernacular Marathi/Hindi irrigation alerts for smallholder farms",
                    "department": "Electronics & Telecommunication (EXTC)",
                    "developed_as": "Academic Study Project",
                    "domain_theme": "Agriculture & Rural Development",
                    "innovation_type": "Product",
                    "problem_statement": "Small and marginal farmers in Maharashtra lose 25-35% of seasonal crop yield and overuse groundwater due to manual irrigation scheduling and lack of affordable real-time soil moisture and NPK diagnostics.",
                    "proposed_solution": "A solar-powered sub-INR 3,500 ESP32/LoRaWAN multi-depth soil sensor node paired with an edge-AI mobile app delivering daily Marathi/Hindi irrigation and fertigation schedules via SMS and WhatsApp.",
                    "uniqueness": "Works completely offline in low-connectivity rural pockets using LoRa gateway relay and costs 60% less than imported precision agri probes.",
                    "target_customers": "Farmer Producer Organizations (FPOs), horticulture growers in Nashik/Pune/Raigad, and agri-input cooperatives",
                    "competitors": "Manual soil testing labs, Fasal, CropIn (enterprise-priced)",
                    "revenue_model": "Hardware kit at INR 3,500 + INR 149/month SaaS advisory per acre through FPO bulk subscriptions",
                    "trl_level": 4,
                    "mrl_level": 3,
                    "irl_level": 2,
                    "ip_potential": "Yes — Patentable Hardware + Algorithm",
                    "ip_status": "Prior-Art Search In Progress",
                    "video_prototype_url": "https://www.sakec.ac.in/technology-business-incubator-tbi/",
                    "team_members_json": json.dumps([
                        {"name": "Aarav Kulkarni", "role": "Team Lead & AI", "dept": "AI&DS"},
                        {"name": "Sneha Deshmukh", "role": "Embedded Hardware", "dept": "EXTC"},
                        {"name": "Rohan Patil", "role": "Field Ops & Mobile", "dept": "IT"},
                    ]),
                    "status": "AI Evaluated",
                    "verification_status": "Recommended",
                },
                {
                    "idea_code": "SAKEC-EIC-2026-002",
                    "title": "CampusShield Zero-Trust Phishing & Credential Guard",
                    "tagline": "Lightweight browser & API shield detecting targeted academic and SME phishing lures in real time",
                    "department": "Cyber Security (CYSE)",
                    "developed_as": "Independent Student Innovation",
                    "domain_theme": "FinTech & Cybersecurity",
                    "innovation_type": "Service",
                    "problem_statement": "Indian colleges and MSMEs face rising credential theft, fake invoice links, and UPI/QR phishing attacks, while enterprise SIEM tools remain too expensive and complex to deploy.",
                    "proposed_solution": "An AI-assisted browser extension and lightweight DNS/API gateway that scores URLs, QR payloads, and spoofed institutional domains locally in under 80ms with zero PII upload.",
                    "uniqueness": "Privacy-preserving on-device detection tuned specifically for Indian banking, UPI, and university portal spoofing patterns.",
                    "target_customers": "Colleges, coaching institutes, and Mumbai MSMEs with 20-250 employees",
                    "competitors": "Generic antivirus browser plugins, enterprise CrowdStrike/Palo Alto suites",
                    "revenue_model": "B2B SaaS at INR 99/seat/month with free student/campus community tier",
                    "trl_level": 3,
                    "mrl_level": 2,
                    "irl_level": 2,
                    "ip_potential": "Yes — Copyright & Trade Secret",
                    "ip_status": "Evaluation Pending",
                    "video_prototype_url": "",
                    "team_members_json": json.dumps([
                        {"name": "Aarav Kulkarni", "role": "ML & Security", "dept": "AI&DS"},
                        {"name": "Meera Joshi", "role": "Cyber Security Lead", "dept": "CYSE"},
                    ]),
                    "status": "Draft",
                    "verification_status": "Pending",
                },
            ]
            for item in sample_ideas:
                feas = ideation_ai.compute_feasibility_score(item)
                conn.execute(
                    """INSERT INTO student_ideas
                    (idea_code, student_id, student_name, student_email, department, academic_year,
                     developed_as, title, tagline, domain_theme, innovation_type, problem_statement,
                     proposed_solution, uniqueness, target_customers, competitors, revenue_model,
                     trl_level, mrl_level, irl_level, ip_potential, ip_status, video_prototype_url,
                     team_members_json, feasibility_score, feasibility_breakdown_json, status,
                     verification_status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, '2026-27', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        item["idea_code"],
                        stu["id"],
                        stu["full_name"],
                        stu["email"],
                        item["department"],
                        item["developed_as"],
                        item["title"],
                        item["tagline"],
                        item["domain_theme"],
                        item["innovation_type"],
                        item["problem_statement"],
                        item["proposed_solution"],
                        item["uniqueness"],
                        item["target_customers"],
                        item["competitors"],
                        item["revenue_model"],
                        item["trl_level"],
                        item["mrl_level"],
                        item["irl_level"],
                        item["ip_potential"],
                        item["ip_status"],
                        item["video_prototype_url"],
                        item["team_members_json"],
                        feas["total_score"],
                        json.dumps(feas),
                        item["status"],
                        item["verification_status"],
                        now,
                        now,
                    ),
                )

    conn.commit()


def _next_idea_code(conn) -> str:
    year = datetime.utcnow().year
    row = conn.execute("SELECT COUNT(*) FROM student_ideas").fetchone()
    seq = (row[0] if row else 0) + 1
    while True:
        code = f"SAKEC-EIC-{year}-{seq:03d}"
        exists = conn.execute("SELECT 1 FROM student_ideas WHERE idea_code=?", (code,)).fetchone()
        if not exists:
            return code
        seq += 1


def _get_session_user(handler, parsed):
    auth_header = handler.headers.get("Authorization", "")
    token = None
    if auth_header.startswith("Bearer "):
        token = auth_header[7:].strip()
    if not token:
        q_tok = urllib.parse.parse_qs(parsed.query).get("token", [None])[0]
        if q_tok:
            token = q_tok.strip()
    if not token:
        return None
    return IDEATION_SESSIONS.get(token)


def _send_json(handler, data, status=200):
    body = json.dumps(data, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Access-Control-Allow-Origin", "*")
    handler.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
    handler.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
    handler.end_headers()
    handler.wfile.write(body)


def _send_html(handler, html_text, status=200):
    body = html_text.encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "text/html; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def _read_json_body(handler) -> dict:
    length = int(handler.headers.get("Content-Length", 0) or 0)
    if length <= 0:
        return {}
    raw = handler.rfile.read(length).decode("utf-8", errors="replace")
    try:
        return json.loads(raw)
    except Exception:
        return {}


def _is_admin(user: dict) -> bool:
    return bool(user and user.get("role") in ("admin", "faculty_incharge", "authority"))


def _promote_idea_to_main_tbi(conn, idea: dict, reviewer_name: str) -> dict:
    """
    Promotes an approved student Pre-Incubation idea directly into the main SAKEC TBI platform tables:
    `startups`, `digital_twins`, `interns`, `documents`, `milestones`, and `users`.
    """
    now = datetime.utcnow().isoformat() + "Z"
    if not _table_exists(conn, "startups"):
        return {
            "synced": False,
            "reason": "Main SAKEC TBI tables are not initialized in this SQLite file yet. Point SAKEC_DB_PATH to the shared sakec_tbi.db to enable automatic live sync.",
        }

    # If already linked, return existing startup_id
    if idea.get("linked_startup_id"):
        existing = conn.execute("SELECT id, name FROM startups WHERE id=?", (idea["linked_startup_id"],)).fetchone()
        if existing:
            return {"synced": True, "startup_id": existing["id"], "startup_name": existing["name"], "already_linked": True}

    base_name = (idea.get("title") or "Student Venture").strip()
    startup_name = base_name
    dup = conn.execute("SELECT id FROM startups WHERE name=?", (startup_name,)).fetchone()
    if dup:
        startup_name = f"{base_name} ({idea['idea_code']})"

    try:
        team = json.loads(idea.get("team_members_json") or "[]")
        if not isinstance(team, list):
            team = []
    except Exception:
        team = []

    team_size = max(1, len(team))
    feas_score = max(65, min(98, int(idea.get("feasibility_score") or 75)))
    trl = int(idea.get("trl_level") or 3)
    stage = "Prototype" if trl >= 3 else "Ideation"

    # 1. Insert into main `startups` table
    cur = conn.execute(
        """INSERT INTO startups
        (name, former_names, tagline, department, academic_year, active_years, incubation_type,
         founder_name, founder_email, founder_phone, pitch_deck_url, onedrive_folder_url,
         current_phase, health_score, stage, monthly_burn, cash_in_bank, runway_months,
         monthly_revenue, customer_count, team_size, investor_readiness_score, created_at, updated_at)
        VALUES (?, '', ?, ?, ?, ?, 'Pre-Incubation', ?, ?, '', ?, ?, 1, ?, ?, 0, 0, 12, 0, 0, ?, ?, ?, ?)""",
        (
            startup_name,
            idea.get("tagline") or idea.get("proposed_solution", "")[:140],
            idea.get("department") or "Interdisciplinary",
            idea.get("academic_year") or "2026-27",
            idea.get("academic_year") or "2026-27",
            idea.get("student_name") or "Student Founder",
            idea.get("student_email") or "incubation@sakec.ac.in",
            idea.get("video_prototype_url") or "",
            OFFICIAL_ONEDRIVE_URL,
            feas_score,
            stage,
            team_size,
            feas_score,
            now,
            now,
        ),
    )
    startup_id = cur.lastrowid

    # 2. Insert into main `digital_twins`
    if _table_exists(conn, "digital_twins"):
        conn.execute(
            """INSERT OR IGNORE INTO digital_twins
            (startup_id, business_model, target_market, value_proposition, product_roadmap,
             team_structure, sales_pipeline_stage, risk_assessment, tech_stack, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, 'Pre-Incubation Discovery', ?, ?, ?)""",
            (
                startup_id,
                idea.get("revenue_model") or "Pre-Incubation Model Under Validation",
                idea.get("target_customers") or idea.get("domain_theme"),
                idea.get("uniqueness") or idea.get("proposed_solution"),
                f"Current TRL {trl} ({idea.get('innovation_type', 'Product')}) — Advancing via SAKEC TBI Pre-Incubation",
                f"{team_size} Student Innovators ({idea.get('department')})",
                f"IP Potential: {idea.get('ip_potential')} | Competitors: {idea.get('competitors')}",
                idea.get("domain_theme") or "Emerging Tech",
                now,
            ),
        )

    # 3. Seed team members into `interns`
    if _table_exists(conn, "interns"):
        members = team if team else [{"name": idea.get("student_name"), "role": "Founder / Team Lead", "dept": idea.get("department")}]
        for mem in members:
            conn.execute(
                """INSERT INTO interns
                (startup_id, academic_year, semester, name, role, student_class, department,
                 prn, phone, email, timings, start_date, end_date, created_at)
                VALUES (?, ?, 'Odd/Even', ?, ?, 'Student Innovator', ?, '', '', ?, 'Flexible TBI Lab', ?, '', ?)""",
                (
                    startup_id,
                    idea.get("academic_year") or "2026-27",
                    mem.get("name") or idea.get("student_name"),
                    mem.get("role") or "Co-Founder",
                    mem.get("dept") or idea.get("department"),
                    idea.get("student_email") or "",
                    now[:10],
                    now,
                ),
            )

    # 4. Seed standard Pre-Incubation OneDrive `documents` checklist
    if _table_exists(conn, "documents"):
        pre_inc_docs = [
            ("Pre-Incubation Application", "SAKEC TBI Pre-Incubation Application Form"),
            ("Pitch Deck", "10-Slide Pre-Incubation Pitch Deck & AI Feasibility Dossier"),
            ("PoC / Prototype Evidence", "Working PoC / Prototype Video & Architecture Brief"),
            ("IPR / Prior-Art Report", "Prior-Art Search & Intellectual Property Disclosure"),
            ("Mentor Endorsement", "College & Industry Mentor Endorsement Note"),
        ]
        for doc_type, doc_title in pre_inc_docs:
            conn.execute(
                """INSERT INTO documents
                (startup_id, academic_year, doc_type, title, onedrive_url, status, uploaded_by, admin_remarks, updated_at)
                VALUES (?, ?, ?, ?, ?, 'Pending', ?, 'Auto-created on Pre-Incubation induction from AI Ideation Hub', ?)""",
                (
                    startup_id,
                    idea.get("academic_year") or "2026-27",
                    doc_type,
                    doc_title,
                    OFFICIAL_ONEDRIVE_URL,
                    idea.get("student_name") or "",
                    now,
                ),
            )

    # 5. Seed initial `milestones`
    if _table_exists(conn, "milestones"):
        target_30 = (datetime.utcnow() + timedelta(days=30)).strftime("%Y-%m-%d")
        target_90 = (datetime.utcnow() + timedelta(days=90)).strftime("%Y-%m-%d")
        conn.execute(
            """INSERT INTO milestones
            (startup_id, title, phase, target_date, status, verification_notes, completion_date, evidence_url, created_at)
            VALUES (?, 'Inducted into SAKEC TBI Pre-Incubation (from AI Ideation Hub)', 1, ?, 'Completed', ?, ?, ?, ?)""",
            (
                startup_id,
                now[:10],
                f"Approved by {reviewer_name} | Idea Code: {idea['idea_code']} | AI Feasibility: {feas_score}/100",
                now[:10],
                idea.get("video_prototype_url") or "",
                now,
            ),
        )
        conn.execute(
            """INSERT INTO milestones
            (startup_id, title, phase, target_date, status, verification_notes, created_at)
            VALUES (?, 'Complete 15 Customer Discovery Interviews & TRL+1 Prototype Demo', 1, ?, 'In Progress', 'Pre-Incubation 30-day target', ?)""",
            (startup_id, target_30, now),
        )
        conn.execute(
            """INSERT INTO milestones
            (startup_id, title, phase, target_date, status, verification_notes, created_at)
            VALUES (?, '90-Day Pre-Incubation Review & IPR / Seed Grant Filing', 2, ?, 'Pending', 'Pre-Incubation 90-day target', ?)""",
            (startup_id, target_90, now),
        )

    # 6. Create Founder account in main `users` table if not already existing
    founder_username = None
    if _table_exists(conn, "users"):
        stu_row = conn.execute(
            "SELECT username, password_hash, full_name, email FROM ideation_students WHERE id=?",
            (idea["student_id"],),
        ).fetchone()
        if stu_row:
            exists_u = conn.execute("SELECT id FROM users WHERE username=?", (stu_row["username"],)).fetchone()
            if not exists_u:
                conn.execute(
                    """INSERT INTO users
                    (username, password_hash, full_name, email, role, startup_id, designation, active, created_at)
                    VALUES (?, ?, ?, ?, 'founder', ?, 'Pre-Incubation Student Founder', 1, ?)""",
                    (
                        stu_row["username"],
                        stu_row["password_hash"],
                        stu_row["full_name"],
                        stu_row["email"],
                        startup_id,
                        now,
                    ),
                )
                founder_username = stu_row["username"]

    # Update idea record with linked_startup_id
    conn.execute(
        """UPDATE student_ideas
           SET linked_startup_id=?, status='Pre-Incubation Approved', verification_status='Recommended', updated_at=?
           WHERE id=?""",
        (startup_id, now, idea["id"]),
    )

    return {
        "synced": True,
        "startup_id": startup_id,
        "startup_name": startup_name,
        "founder_main_username": founder_username,
        "message": f"'{startup_name}' is now live in the main SAKEC TBI Platform under Pre-Incubation.",
    }


def _sync_progress_to_main_tbi(conn, idea: dict, milestone_title: str, stage_label: str, trl_level: int, active_users: int, evidence_url: str, summary: str) -> bool:
    """When an idea is linked to a main SAKEC TBI startup, reflect progress updates live in main tables."""
    startup_id = idea.get("linked_startup_id")
    if not startup_id or not _table_exists(conn, "startups"):
        return False

    now = datetime.utcnow().isoformat() + "Z"
    phase = 1 if trl_level <= 3 else (2 if trl_level <= 5 else (3 if trl_level <= 7 else 4))
    health = min(98, max(70, int(idea.get("feasibility_score") or 75) + min(15, trl_level * 2)))

    conn.execute(
        """UPDATE startups
           SET stage=?, current_phase=?, customer_count=?, health_score=?, updated_at=?
           WHERE id=?""",
        (stage_label, phase, active_users, health, now, startup_id),
    )

    if _table_exists(conn, "milestones"):
        conn.execute(
            """INSERT INTO milestones
            (startup_id, title, phase, target_date, status, verification_notes, completion_date, evidence_url, created_at)
            VALUES (?, ?, ?, ?, 'Completed', ?, ?, ?, ?)""",
            (
                startup_id,
                f"[Ideation Hub Sync] {milestone_title} (TRL {trl_level})",
                phase,
                now[:10],
                summary,
                now[:10],
                evidence_url or "",
                now,
            ),
        )

    if _table_exists(conn, "kpi_records"):
        conn.execute(
            """INSERT INTO kpi_records
            (startup_id, month, revenue, burn_rate, active_users, paying_customers, cac, ltv, notes, created_at)
            VALUES (?, ?, 0, 0, ?, 0, 0, 0, ?, ?)""",
            (
                startup_id,
                now[:7],
                active_users,
                f"Progress Sync from E&I Hub: {milestone_title} | TRL {trl_level} | {summary[:160]}",
                now,
            ),
        )
    return True


def _build_institutional_report_html(conn) -> str:
    """
    Generates a formal, printable Institutional Innovation & Pre-Incubation Analytics Report.
    Strictly avoids mentioning any accreditation body names while presenting structured
    department-wise metrics, TRL funnels, IPR pipeline, mentorship logs, and conversion impact.
    """
    ideas = [dict(r) for r in conn.execute("SELECT * FROM student_ideas ORDER BY created_at DESC").fetchall()]
    mentors = [dict(r) for r in conn.execute("SELECT * FROM mentor_directory WHERE active=1").fetchall()]
    mreqs = [dict(r) for r in conn.execute("""
        SELECT mr.*, si.title AS idea_title, si.department, md.full_name AS mentor_name, md.mentor_type
        FROM mentor_requests mr
        JOIN student_ideas si ON si.id = mr.idea_id
        JOIN mentor_directory md ON md.id = mr.mentor_id
        ORDER BY mr.created_at DESC
    """).fetchall()]
    ai_count = conn.execute("SELECT COUNT(*) FROM idea_ai_sessions").fetchone()[0]
    student_count = conn.execute("SELECT COUNT(*) FROM ideation_students WHERE role='student'").fetchone()[0]

    total_ideas = len(ideas)
    pre_inc_approved = sum(1 for i in ideas if i.get("linked_startup_id") or i.get("status") == "Pre-Incubation Approved")
    ip_candidates = sum(1 for i in ideas if "yes" in (i.get("ip_potential") or "").lower())
    avg_feas = round(sum(i.get("feasibility_score", 0) for i in ideas) / total_ideas, 1) if total_ideas else 0

    dept_stats = {}
    trl_stats = {i: 0 for i in range(1, 10)}
    for idea in ideas:
        d = idea.get("department") or "Other"
        dept_stats.setdefault(d, {"total": 0, "pre_inc": 0, "ip": 0, "avg_trl": []})
        dept_stats[d]["total"] += 1
        if idea.get("linked_startup_id") or idea.get("status") == "Pre-Incubation Approved":
            dept_stats[d]["pre_inc"] += 1
        if "yes" in (idea.get("ip_potential") or "").lower():
            dept_stats[d]["ip"] += 1
        t = max(1, min(9, int(idea.get("trl_level") or 1)))
        dept_stats[d]["avg_trl"].append(t)
        trl_stats[t] += 1

    dept_rows = ""
    for d, st in sorted(dept_stats.items()):
        avg_t = round(sum(st["avg_trl"]) / len(st["avg_trl"]), 1) if st["avg_trl"] else 0
        dept_rows += (
            f"<tr><td>{html.escape(d)}</td><td>{st['total']}</td><td>{avg_t}</td>"
            f"<td>{st['ip']}</td><td>{st['pre_inc']}</td></tr>"
        )
    if not dept_rows:
        dept_rows = "<tr><td colspan='5'>No student innovations recorded yet.</td></tr>"

    idea_rows = ""
    for i in ideas:
        tbi_flag = f"Synced (TBI #{i['linked_startup_id']})" if i.get("linked_startup_id") else i.get("status", "Draft")
        idea_rows += (
            f"<tr><td>{html.escape(i['idea_code'])}</td>"
            f"<td><strong>{html.escape(i['title'])}</strong><br><small>{html.escape(i['domain_theme'])} ({html.escape(i['innovation_type'])})</small></td>"
            f"<td>{html.escape(i['student_name'])}<br><small>{html.escape(i['department'])}</small></td>"
            f"<td>TRL {i['trl_level']}</td>"
            f"<td>{i['feasibility_score']}/100</td>"
            f"<td>{html.escape(i.get('ip_potential', ''))}</td>"
            f"<td>{html.escape(tbi_flag)}</td></tr>"
        )

    mentor_rows = ""
    for m in mreqs:
        mentor_rows += (
            f"<tr><td>{html.escape(m['idea_title'])}</td>"
            f"<td>{html.escape(m['mentor_name'])} ({html.escape(m['mentor_type'])})</td>"
            f"<td>{html.escape(m['focus_area'])}</td>"
            f"<td>{html.escape(m['status'])}</td>"
            f"<td>{html.escape(m.get('mentor_feedback') or 'Scheduled / Pending')}</td></tr>"
        )
    if not mentor_rows:
        mentor_rows = "<tr><td colspan='5'>No mentorship sessions logged yet.</td></tr>"

    gen_date = datetime.utcnow().strftime("%d %B %Y")
    college_mentors = sum(1 for m in mentors if m["mentor_type"] == "College Faculty")
    industry_mentors = sum(1 for m in mentors if m["mentor_type"] == "Industry Mentor")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>SAKEC E&amp;I Cell &amp; TBI — Innovation &amp; Pre-Incubation Report</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; color: #1b2432; margin: 28px; line-height: 1.45; }}
  .header {{ border-bottom: 3px solid #0b2545; padding-bottom: 12px; margin-bottom: 18px; display: flex; justify-content: space-between; align-items: flex-end; }}
  .header h1 {{ margin: 0; font-size: 20px; color: #0b2545; }}
  .header p {{ margin: 3px 0 0; font-size: 12px; color: #4a5568; }}
  .kpis {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; margin: 16px 0 22px; }}
  .kpi {{ background: #f4f7fb; border: 1px solid #d9e2ec; border-top: 3px solid #c99700; padding: 10px; border-radius: 6px; text-align: center; }}
  .kpi .val {{ font-size: 20px; font-weight: 700; color: #0b2545; }}
  .kpi .lbl {{ font-size: 11px; color: #52606d; margin-top: 2px; }}
  h2 {{ font-size: 15px; color: #0b2545; border-left: 4px solid #c99700; padding-left: 8px; margin-top: 22px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 8px; font-size: 12px; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 7px 8px; text-align: left; vertical-align: top; }}
  th {{ background: #0b2545; color: #fff; font-weight: 600; }}
  tr:nth-child(even) {{ background: #f8fafc; }}
  .sigs {{ display: flex; justify-content: space-between; margin-top: 42px; padding-top: 16px; }}
  .sig {{ width: 42%; border-top: 1px solid #334155; padding-top: 6px; font-size: 12px; }}
  .no-print {{ margin-bottom: 14px; }}
  .btn {{ background: #0b2545; color: #fff; border: none; padding: 8px 14px; border-radius: 5px; cursor: pointer; font-size: 12px; }}
  @media print {{ .no-print {{ display: none; }} body {{ margin: 12px; }} }}
</style>
</head>
<body>
  <div class="no-print">
    <button class="btn" onclick="window.print()">Print / Save Official PDF Report</button>
  </div>
  <div class="header">
    <div>
      <h1>Shah &amp; Anchor Kutchhi Engineering College (SAKEC), Mumbai</h1>
      <p><strong>Entrepreneurship &amp; Incubation Cell &amp; SAKEC TBI</strong> — Student Innovation, AI Feasibility &amp; Pre-Incubation Report</p>
      <p>Aligned with National Innovation and Startup Policy (NISP 2019) &amp; MoE Innovation Cell (YUKTI-NIR) Standards</p>
    </div>
    <div style="text-align:right;font-size:12px;">
      <div><strong>Generated On:</strong> {gen_date}</div>
      <div><strong>Academic Year:</strong> 2026-27</div>
    </div>
  </div>

  <div class="kpis">
    <div class="kpi"><div class="val">{student_count}</div><div class="lbl">Registered Innovators</div></div>
    <div class="kpi"><div class="val">{total_ideas}</div><div class="lbl">Structured Ideas Submitted</div></div>
    <div class="kpi"><div class="val">{avg_feas}/100</div><div class="lbl">Avg. AI Feasibility Score</div></div>
    <div class="kpi"><div class="val">{ip_candidates}</div><div class="lbl">IPR / Patent Candidates</div></div>
    <div class="kpi"><div class="val">{pre_inc_approved}</div><div class="lbl">Inducted to SAKEC TBI</div></div>
  </div>

  <h2>1. Department-Wise Innovation &amp; Pre-Incubation Distribution</h2>
  <table>
    <thead><tr><th>Department</th><th>Total Ideas</th><th>Avg. TRL</th><th>IPR Potential</th><th>Pre-Incubation Inducted</th></tr></thead>
    <tbody>{dept_rows}</tbody>
  </table>

  <h2>2. Student Innovation Repository (YUKTI-NIR &amp; TRL Aligned)</h2>
  <table>
    <thead><tr><th>Code</th><th>Innovation &amp; Domain</th><th>Lead Innovator &amp; Dept.</th><th>TRL</th><th>AI Score</th><th>IP Potential</th><th>Pipeline Status</th></tr></thead>
    <tbody>{idea_rows}</tbody>
  </table>

  <h2>3. Industry &amp; College Mentorship Engagement Log</h2>
  <p style="font-size:12px;color:#475569;">Active Mentor Pool: <strong>{college_mentors} College Faculty Mentors</strong> &amp; <strong>{industry_mentors} Industry Mentors</strong> | Total AI Research Sessions Completed: <strong>{ai_count}</strong></p>
  <table>
    <thead><tr><th>Innovation</th><th>Mentor &amp; Category</th><th>Focus Area</th><th>Status</th><th>Feedback / Outcome</th></tr></thead>
    <tbody>{mentor_rows}</tbody>
  </table>

  <div class="sigs">
    <div class="sig">
      <strong>Dr. Rohan Appasaheb Borgalli</strong><br>
      Faculty Incharge, SAKEC TBI &amp; Entrepreneurship and Incubation Cell<br>
      Shah &amp; Anchor Kutchhi Engineering College, Mumbai
    </div>
    <div class="sig">
      <strong>Dr. Bhavesh Patel</strong><br>
      Principal, Shah &amp; Anchor Kutchhi Engineering College<br>
      Chembur, Mumbai
    </div>
  </div>
  <p style="margin-top:24px;font-size:11px;color:#64748b;text-align:center;">
    SAKEC TBI AI Ideation &amp; Pre-Incubation Hub — Developed by Dr. Rohan Appasaheb Borgalli
  </p>
</body>
</html>"""


def handle_ideation_api(handler, method: str, parsed) -> bool:
    """
    Main API router for `/api/ideation/*`.
    Returns True if the request path was handled, False otherwise.
    """
    path = parsed.path.rstrip("/")
    if not path.startswith("/api/ideation"):
        return False
    try:
        return _handle_ideation_api_inner(handler, method, parsed, path)
    except Exception as exc:
        try:
            _send_json(handler, {"error": f"Server error: {str(exc)}"}, 500)
        except Exception:
            pass
        return True


def _handle_ideation_api_inner(handler, method: str, parsed, path: str) -> bool:
    if method == "OPTIONS":
        _send_json(handler, {"ok": True}, 200)
        return True

    # Ensure tables exist once per process (thread-safe, avoids SQLite lock storms)
    ensure_ideation_db()

    # 1. Public metadata (departments, domains, stages)
    if method == "GET" and path == "/api/ideation/meta":
        _send_json(handler, {
            "departments": DEPARTMENTS,
            "domain_themes": DOMAIN_THEMES,
            "innovation_types": INNOVATION_TYPES,
            "trl_definitions": ideation_ai.TRL_DEFINITIONS,
            "guided_stages": ideation_ai.GUIDED_STAGES,
            "gemini_live_enabled": bool(ideation_ai.GEMINI_API_KEY),
            "ai_providers": ideation_ai.PROVIDER_DEFAULTS,
            "official_onedrive_url": OFFICIAL_ONEDRIVE_URL,
        })
        return True

    # 2. Student Self-Registration
    if method == "POST" and path == "/api/ideation/register":
        body = _read_json_body(handler)
        full_name = (body.get("full_name") or "").strip()
        email = (body.get("email") or "").strip().lower()
        username = (body.get("username") or "").strip().lower()
        password = (body.get("password") or "").strip()
        department = (body.get("department") or DEPARTMENTS[1]).strip()
        prn = (body.get("prn") or "").strip()
        phone = (body.get("phone") or "").strip()
        year_study = (body.get("academic_year_study") or "TE (Third Year)").strip()

        if not full_name or not email or not password:
            _send_json(handler, {"error": "Full name, email, and password are required."}, 400)
            return True
        if len(password) < 6:
            _send_json(handler, {"error": "Password must be at least 6 characters."}, 400)
            return True
        if not username:
            username = re.sub(r"[^a-z0-9._-]", "", email.split("@")[0]) or f"stu_{secrets.token_hex(3)}"

        conn = get_conn()
        try:
            now = datetime.utcnow().isoformat() + "Z"
            cur = conn.execute(
                """INSERT INTO ideation_students
                (username, password_hash, full_name, email, phone, department, prn, academic_year_study, role, active, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'student', 1, ?)""",
                (username, hash_password(password), full_name, email, phone, department, prn, year_study, now),
            )
            conn.commit()
            user_obj = {
                "id": cur.lastrowid,
                "username": username,
                "full_name": full_name,
                "email": email,
                "department": department,
                "prn": prn,
                "role": "student",
                "source": "ideation_students",
            }
            token = secrets.token_urlsafe(32)
            IDEATION_SESSIONS[token] = user_obj
            _send_json(handler, {"token": token, "user": user_obj}, 201)
        except sqlite3.IntegrityError:
            _send_json(handler, {"error": f"Username '{username}' is already registered. Please sign in or choose another username."}, 409)
        finally:
            conn.close()
        return True

    # 3. Unified Login (checks main `users` table first for Faculty Incharge/Admin, then `ideation_students`)
    if method == "POST" and path == "/api/ideation/login":
        body = _read_json_body(handler)
        username = (body.get("username") or "").strip().lower()
        password = (body.get("password") or "").strip()
        if not username or not password:
            _send_json(handler, {"error": "Username and password are required."}, 400)
            return True

        pw_hash = hash_password(password)
        conn = get_conn()
        try:
            user_obj = None
            # Check main SAKEC TBI `users` table first so Faculty Incharge / Principal can use existing credentials
            if _table_exists(conn, "users"):
                row = conn.execute(
                    "SELECT * FROM users WHERE (lower(username)=? OR lower(email)=?) AND password_hash=? AND active=1",
                    (username, username, pw_hash),
                ).fetchone()
                if row:
                    user_obj = {
                        "id": row["id"],
                        "username": row["username"],
                        "full_name": row["full_name"],
                        "email": row["email"],
                        "department": row["designation"] or "SAKEC TBI",
                        "role": "admin" if row["role"] in ("faculty_incharge", "authority") else row["role"],
                        "source": "main_users",
                    }

            if not user_obj:
                row = conn.execute(
                    "SELECT * FROM ideation_students WHERE (lower(username)=? OR lower(email)=?) AND password_hash=? AND active=1",
                    (username, username, pw_hash),
                ).fetchone()
                if row:
                    user_obj = {
                        "id": row["id"],
                        "username": row["username"],
                        "full_name": row["full_name"],
                        "email": row["email"],
                        "department": row["department"],
                        "prn": row["prn"],
                        "role": row["role"],
                        "source": "ideation_students",
                    }

            if not user_obj:
                _send_json(handler, {"error": "Invalid credentials. New students can click 'Create Student Account'."}, 401)
                return True

            token = secrets.token_urlsafe(32)
            IDEATION_SESSIONS[token] = user_obj
            _send_json(handler, {"token": token, "user": user_obj})
        finally:
            conn.close()
        return True

    # All subsequent endpoints require authentication
    user = _get_session_user(handler, parsed)
    if not user:
        _send_json(handler, {"error": "Authentication required."}, 401)
        return True

    if method == "GET" and path == "/api/ideation/me":
        _send_json(handler, {"user": user})
        return True

    if method == "POST" and path == "/api/ideation/ai-test":
        body = _read_json_body(handler)
        res = ideation_ai.test_ai_connection(body.get("ai_config") or body)
        _send_json(handler, res, 200 if res.get("ok") else 400)
        return True

    # 4. Dashboard & Analytics
    if method == "GET" and path == "/api/ideation/dashboard":
        conn = get_conn()
        try:
            if _is_admin(user):
                ideas = [dict(r) for r in conn.execute("SELECT * FROM student_ideas ORDER BY updated_at DESC").fetchall()]
            else:
                ideas = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM student_ideas WHERE student_id=? OR lower(student_email)=? ORDER BY updated_at DESC",
                        (user["id"], user["email"].lower()),
                    ).fetchall()
                ]
            total_ideas = len(ideas)
            ai_evaluated = sum(1 for i in ideas if i["feasibility_score"] > 0)
            pre_inc_applied = sum(1 for i in ideas if i["status"] in ("Pre-Incubation Applied", "Pre-Incubation Approved"))
            synced_tbi = sum(1 for i in ideas if i.get("linked_startup_id"))
            avg_score = round(sum(i["feasibility_score"] for i in ideas) / total_ideas, 1) if total_ideas else 0

            dept_counts = {}
            trl_counts = {str(k): 0 for k in range(1, 10)}
            for i in ideas:
                dept_counts[i["department"]] = dept_counts.get(i["department"], 0) + 1
                t = str(max(1, min(9, int(i["trl_level"] or 1))))
                trl_counts[t] = trl_counts.get(t, 0) + 1

            mentor_total = conn.execute("SELECT COUNT(*) FROM mentor_directory WHERE active=1").fetchone()[0]
            ai_sessions = conn.execute("SELECT COUNT(*) FROM idea_ai_sessions").fetchone()[0]
            main_tbi_connected = _table_exists(conn, "startups")

            _send_json(handler, {
                "summary": {
                    "total_ideas": total_ideas,
                    "ai_evaluated": ai_evaluated,
                    "pre_incubation_pipeline": pre_inc_applied,
                    "synced_to_main_tbi": synced_tbi,
                    "avg_feasibility_score": avg_score,
                    "active_mentors": mentor_total,
                    "ai_research_runs": ai_sessions,
                    "main_tbi_connected": main_tbi_connected,
                },
                "department_breakdown": dept_counts,
                "trl_distribution": trl_counts,
                "recent_ideas": ideas[:10],
            })
        finally:
            conn.close()
        return True

    # 5. List / Create Student Ideas
    if path == "/api/ideation/ideas":
        conn = get_conn()
        try:
            if method == "GET":
                if _is_admin(user):
                    rows = conn.execute("SELECT * FROM student_ideas ORDER BY updated_at DESC").fetchall()
                else:
                    rows = conn.execute(
                        "SELECT * FROM student_ideas WHERE student_id=? OR lower(student_email)=? ORDER BY updated_at DESC",
                        (user["id"], user["email"].lower()),
                    ).fetchall()
                _send_json(handler, {"ideas": [dict(r) for r in rows]})
                return True

            if method == "POST":
                body = _read_json_body(handler)
                title = (body.get("title") or "").strip()
                problem = (body.get("problem_statement") or "").strip()
                solution = (body.get("proposed_solution") or "").strip()
                if not title or not problem or not solution:
                    _send_json(handler, {"error": "Idea title, problem statement, and proposed solution are required."}, 400)
                    return True

                now = datetime.utcnow().isoformat() + "Z"
                idea_code = _next_idea_code(conn)
                team_members = body.get("team_members") or []
                if isinstance(team_members, str):
                    try:
                        team_members = json.loads(team_members)
                    except Exception:
                        team_members = []
                if not team_members:
                    team_members = [{"name": user["full_name"], "role": "Team Lead", "dept": user.get("department", "")}]

                record = {
                    "title": title,
                    "tagline": (body.get("tagline") or "").strip(),
                    "department": (body.get("department") or user.get("department") or DEPARTMENTS[1]).strip(),
                    "academic_year": (body.get("academic_year") or "2026-27").strip(),
                    "developed_as": (body.get("developed_as") or "Independent Student Innovation").strip(),
                    "domain_theme": (body.get("domain_theme") or DOMAIN_THEMES[0]).strip(),
                    "innovation_type": (body.get("innovation_type") or "Product").strip(),
                    "problem_statement": problem,
                    "proposed_solution": solution,
                    "uniqueness": (body.get("uniqueness") or "").strip(),
                    "target_customers": (body.get("target_customers") or "").strip(),
                    "competitors": (body.get("competitors") or "").strip(),
                    "revenue_model": (body.get("revenue_model") or "").strip(),
                    "trl_level": max(1, min(9, int(body.get("trl_level") or 2))),
                    "mrl_level": max(1, min(9, int(body.get("mrl_level") or 1))),
                    "irl_level": max(1, min(9, int(body.get("irl_level") or 1))),
                    "ip_potential": (body.get("ip_potential") or "Under Evaluation").strip(),
                    "ip_status": (body.get("ip_status") or "Not Filed").strip(),
                    "video_prototype_url": (body.get("video_prototype_url") or "").strip(),
                    "team_members_json": json.dumps(team_members),
                }
                feas = ideation_ai.compute_feasibility_score(record)

                cur = conn.execute(
                    """INSERT INTO student_ideas
                    (idea_code, student_id, student_name, student_email, department, academic_year,
                     developed_as, title, tagline, domain_theme, innovation_type, problem_statement,
                     proposed_solution, uniqueness, target_customers, competitors, revenue_model,
                     trl_level, mrl_level, irl_level, ip_potential, ip_status, video_prototype_url,
                     team_members_json, feasibility_score, feasibility_breakdown_json, status,
                     verification_status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Draft', 'Pending', ?, ?)""",
                    (
                        idea_code,
                        user["id"],
                        user["full_name"],
                        user["email"],
                        record["department"],
                        record["academic_year"],
                        record["developed_as"],
                        record["title"],
                        record["tagline"],
                        record["domain_theme"],
                        record["innovation_type"],
                        record["problem_statement"],
                        record["proposed_solution"],
                        record["uniqueness"],
                        record["target_customers"],
                        record["competitors"],
                        record["revenue_model"],
                        record["trl_level"],
                        record["mrl_level"],
                        record["irl_level"],
                        record["ip_potential"],
                        record["ip_status"],
                        record["video_prototype_url"],
                        record["team_members_json"],
                        feas["total_score"],
                        json.dumps(feas),
                        now,
                        now,
                    ),
                )
                conn.commit()
                created = dict(conn.execute("SELECT * FROM student_ideas WHERE id=?", (cur.lastrowid,)).fetchone())
                _send_json(handler, {"idea": created, "feasibility": feas}, 201)
                return True
        finally:
            conn.close()

    # 6. Single Idea Operations: /api/ideation/ideas/<id>[/<action>]
    m_idea = re.match(r"^/api/ideation/ideas/(\d+)(?:/([a-z-]+))?$", path)
    if m_idea:
        idea_id = int(m_idea.group(1))
        action = m_idea.group(2)
        conn = get_conn()
        try:
            row = conn.execute("SELECT * FROM student_ideas WHERE id=?", (idea_id,)).fetchone()
            if not row:
                _send_json(handler, {"error": "Idea not found."}, 404)
                return True
            idea = dict(row)
            is_owner = (idea["student_id"] == user["id"]) or (idea["student_email"].lower() == user["email"].lower())
            if not is_owner and not _is_admin(user):
                _send_json(handler, {"error": "Access denied to this idea."}, 403)
                return True

            if action is None and method == "GET":
                sessions = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM idea_ai_sessions WHERE idea_id=? ORDER BY created_at DESC", (idea_id,)
                    ).fetchall()
                ]
                logs = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM idea_progress_logs WHERE idea_id=? ORDER BY created_at DESC", (idea_id,)
                    ).fetchall()
                ]
                _send_json(handler, {
                    "idea": idea,
                    "feasibility": ideation_ai.compute_feasibility_score(idea),
                    "ai_sessions": sessions,
                    "progress_logs": logs,
                })
                return True

            if action is None and method == "PUT":
                body = _read_json_body(handler)
                updatable = [
                    "title", "tagline", "department", "developed_as", "domain_theme", "innovation_type",
                    "problem_statement", "proposed_solution", "uniqueness", "target_customers",
                    "competitors", "revenue_model", "trl_level", "mrl_level", "irl_level",
                    "ip_potential", "ip_status", "video_prototype_url",
                ]
                for field in updatable:
                    if field in body:
                        idea[field] = body[field]
                if "team_members" in body and isinstance(body["team_members"], list):
                    idea["team_members_json"] = json.dumps(body["team_members"])
                feas = ideation_ai.compute_feasibility_score(idea)
                now = datetime.utcnow().isoformat() + "Z"
                conn.execute(
                    """UPDATE student_ideas SET
                       title=?, tagline=?, department=?, developed_as=?, domain_theme=?, innovation_type=?,
                       problem_statement=?, proposed_solution=?, uniqueness=?, target_customers=?,
                       competitors=?, revenue_model=?, trl_level=?, mrl_level=?, irl_level=?,
                       ip_potential=?, ip_status=?, video_prototype_url=?, team_members_json=?,
                       feasibility_score=?, feasibility_breakdown_json=?, updated_at=?
                       WHERE id=?""",
                    (
                        idea["title"], idea["tagline"], idea["department"], idea["developed_as"],
                        idea["domain_theme"], idea["innovation_type"], idea["problem_statement"],
                        idea["proposed_solution"], idea["uniqueness"], idea["target_customers"],
                        idea["competitors"], idea["revenue_model"], int(idea["trl_level"]),
                        int(idea["mrl_level"]), int(idea["irl_level"]), idea["ip_potential"],
                        idea["ip_status"], idea["video_prototype_url"], idea["team_members_json"],
                        feas["total_score"], json.dumps(feas), now, idea_id,
                    ),
                )
                conn.commit()
                updated = dict(conn.execute("SELECT * FROM student_ideas WHERE id=?", (idea_id,)).fetchone())
                _send_json(handler, {"idea": updated, "feasibility": feas})
                return True

            if action == "prompts" and method == "GET":
                prompts = ideation_ai.get_all_guided_prompts(idea)
                feas = ideation_ai.compute_feasibility_score(idea)
                sessions = [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM idea_ai_sessions WHERE idea_id=? ORDER BY created_at DESC", (idea_id,)
                    ).fetchall()
                ]
                _send_json(handler, {"idea": idea, "prompts": prompts, "feasibility": feas, "sessions": sessions})
                return True

            if action == "ai-evaluate" and method == "POST":
                body = _read_json_body(handler)
                stage_id = (body.get("stage_id") or "stage_1_problem").strip()
                custom_q = (body.get("custom_question") or "").strip()
                ai_cfg = body.get("ai_config") or {}
                prompt_ov = (body.get("prompt_override") or "").strip()
                client_txt = (body.get("client_live_text") or "").strip()
                client_mode = (body.get("client_live_mode") or "").strip()
                result = ideation_ai.run_ai_stage_analysis(idea, stage_id, custom_q, ai_config=ai_cfg, prompt_override=prompt_ov, client_live_text=client_txt, client_live_mode=client_mode)
                now = datetime.utcnow().isoformat() + "Z"

                conn.execute(
                    """INSERT INTO idea_ai_sessions
                    (idea_id, stage_id, stage_title, prompt_used, ai_mode, analysis_markdown, feasibility_score, created_by, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        idea_id,
                        result["stage_id"],
                        result["stage_title"],
                        result["prompt_used"],
                        result["ai_mode"],
                        result["analysis_markdown"],
                        result["feasibility"]["total_score"],
                        user["full_name"],
                        now,
                    ),
                )
                new_status = idea["status"]
                if new_status == "Draft":
                    new_status = "AI Evaluated"
                conn.execute(
                    """UPDATE student_ideas
                       SET feasibility_score=?, feasibility_breakdown_json=?, status=?, updated_at=?
                       WHERE id=?""",
                    (
                        result["feasibility"]["total_score"],
                        json.dumps(result["feasibility"]),
                        new_status,
                        now,
                        idea_id,
                    ),
                )
                conn.commit()
                _send_json(handler, result)
                return True

            if action == "apply-preincubation" and method == "POST":
                body = _read_json_body(handler)
                remarks = (body.get("statement_of_purpose") or "Interested in SAKEC TBI Pre-Incubation support.").strip()
                now = datetime.utcnow().isoformat() + "Z"
                conn.execute(
                    """UPDATE student_ideas
                       SET status='Pre-Incubation Applied', verifier_remarks=?, updated_at=?
                       WHERE id=?""",
                    (remarks, now, idea_id),
                )
                conn.commit()
                _send_json(handler, {
                    "ok": True,
                    "status": "Pre-Incubation Applied",
                    "message": "Pre-Incubation application submitted to SAKEC TBI Faculty Incharge for review.",
                })
                return True

            if action == "promote" and method == "POST":
                if not _is_admin(user):
                    _send_json(handler, {"error": "Only SAKEC TBI Faculty Incharge / Admin can approve and promote to the main platform."}, 403)
                    return True
                sync_res = _promote_idea_to_main_tbi(conn, idea, user["full_name"])
                conn.commit()
                _send_json(handler, sync_res)
                return True

            if action == "reject" and method == "POST":
                if not _is_admin(user):
                    _send_json(handler, {"error": "Only Admin / Faculty Incharge can update verification status."}, 403)
                    return True
                body = _read_json_body(handler)
                remarks = (body.get("remarks") or "Needs refinement before Pre-Incubation induction.").strip()
                now = datetime.utcnow().isoformat() + "Z"
                conn.execute(
                    "UPDATE student_ideas SET status='Needs Revision', verification_status='Needs Revision', verifier_remarks=?, updated_at=? WHERE id=?",
                    (remarks, now, idea_id),
                )
                conn.commit()
                _send_json(handler, {"ok": True, "message": "Idea marked as Needs Revision with feedback."})
                return True

            if (action == "delete" and method == "POST") or (action is None and method == "DELETE"):
                if not _is_admin(user):
                    _send_json(handler, {"error": "Only Admin / Faculty Incharge can delete ideas."}, 403)
                    return True
                conn.execute("DELETE FROM student_ideas WHERE id=?", (idea_id,))
                conn.commit()
                _send_json(handler, {"ok": True, "message": f"Deleted idea {idea['idea_code']} ({idea['title']})."})
                return True

            if action == "progress":
                if method == "GET":
                    logs = [
                        dict(r)
                        for r in conn.execute(
                            "SELECT * FROM idea_progress_logs WHERE idea_id=? ORDER BY created_at DESC", (idea_id,)
                        ).fetchall()
                    ]
                    _send_json(handler, {"progress_logs": logs})
                    return True
                if method == "POST":
                    body = _read_json_body(handler)
                    m_title = (body.get("milestone_title") or "").strip()
                    summary = (body.get("summary") or "").strip()
                    if not m_title or not summary:
                        _send_json(handler, {"error": "Milestone title and progress summary are required."}, 400)
                        return True
                    trl_new = max(1, min(9, int(body.get("trl_level") or idea["trl_level"])))
                    stage_lbl = (body.get("stage_label") or ("Prototype" if trl_new >= 3 else "Ideation")).strip()
                    active_u = max(0, int(body.get("active_users") or 0))
                    ev_url = (body.get("evidence_url") or "").strip()
                    now = datetime.utcnow().isoformat() + "Z"

                    # Update idea TRL & recalculate feasibility
                    idea["trl_level"] = trl_new
                    feas = ideation_ai.compute_feasibility_score(idea)
                    conn.execute(
                        "UPDATE student_ideas SET trl_level=?, feasibility_score=?, feasibility_breakdown_json=?, updated_at=? WHERE id=?",
                        (trl_new, feas["total_score"], json.dumps(feas), now, idea_id),
                    )
                    synced = _sync_progress_to_main_tbi(conn, idea, m_title, stage_lbl, trl_new, active_u, ev_url, summary)
                    conn.execute(
                        """INSERT INTO idea_progress_logs
                        (idea_id, milestone_title, stage_label, trl_level, active_users, evidence_url, summary, synced_to_tbi, logged_by, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                        (idea_id, m_title, stage_lbl, trl_new, active_u, ev_url, summary, 1 if synced else 0, user["full_name"], now),
                    )
                    conn.commit()
                    _send_json(handler, {
                        "ok": True,
                        "synced_to_main_tbi": synced,
                        "new_trl": trl_new,
                        "feasibility": feas,
                        "message": "Progress logged and reflected live in the main SAKEC TBI platform." if synced else "Progress logged in Ideation Hub.",
                    }, 201)
                    return True
        finally:
            conn.close()

    # 7. Mentor Directory
    if path == "/api/ideation/mentors":
        conn = get_conn()
        try:
            if method == "GET":
                mentors = [dict(r) for r in conn.execute("SELECT * FROM mentor_directory WHERE active=1 ORDER BY mentor_type, full_name").fetchall()]
                _send_json(handler, {"mentors": mentors})
                return True
            if method == "POST":
                if not _is_admin(user):
                    _send_json(handler, {"error": "Only Admin / Faculty Incharge can add mentors."}, 403)
                    return True
                body = _read_json_body(handler)
                full_name = (body.get("full_name") or "").strip()
                mentor_type = (body.get("mentor_type") or "Industry Mentor").strip()
                org = (body.get("organization") or "").strip()
                desig = (body.get("designation") or "").strip()
                sector = (body.get("department_or_sector") or "").strip()
                expertise = (body.get("expertise_areas") or "").strip()
                email = (body.get("email") or "").strip()
                avail = (body.get("availability") or "Open for Mentorship").strip()
                if not full_name or not email:
                    _send_json(handler, {"error": "Mentor full name and email are required."}, 400)
                    return True
                now = datetime.utcnow().isoformat() + "Z"
                cur = conn.execute(
                    """INSERT INTO mentor_directory
                    (full_name, mentor_type, organization, designation, department_or_sector, expertise_areas, email, availability, active, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
                    (full_name, mentor_type, org, desig, sector, expertise, email, avail, now),
                )
                conn.commit()
                _send_json(handler, {"id": cur.lastrowid, "ok": True, "message": f"Mentor '{full_name}' added."}, 201)
                return True
        finally:
            conn.close()

    # 7b. Single Mentor Edit / Delete (Admin only — supports both PUT/DELETE and POST /update or /delete)
    m_mentor = re.match(r"^/api/ideation/mentors/(\d+)(?:/(update|delete))?$", path)
    if m_mentor:
        mentor_id = int(m_mentor.group(1))
        m_act = m_mentor.group(2)
        if not _is_admin(user):
            _send_json(handler, {"error": "Only Admin / Faculty Incharge can edit or remove mentors."}, 403)
            return True
        conn = get_conn()
        try:
            existing = conn.execute("SELECT * FROM mentor_directory WHERE id=?", (mentor_id,)).fetchone()
            if not existing:
                _send_json(handler, {"error": "Mentor not found."}, 404)
                return True

            if (m_act == "delete" and method == "POST") or (m_act is None and method == "DELETE"):
                conn.execute("UPDATE mentor_directory SET active=0 WHERE id=?", (mentor_id,))
                conn.commit()
                _send_json(handler, {"ok": True, "message": f"Mentor '{existing['full_name']}' removed from active directory."})
                return True

            if (m_act == "update" and method == "POST") or (m_act is None and method == "PUT"):
                body = _read_json_body(handler)
                full_name = (body.get("full_name") or existing["full_name"]).strip()
                mentor_type = (body.get("mentor_type") or existing["mentor_type"]).strip()
                org = (body.get("organization") or existing["organization"]).strip()
                desig = (body.get("designation") or existing["designation"]).strip()
                sector = (body.get("department_or_sector") or existing["department_or_sector"]).strip()
                expertise = (body.get("expertise_areas") or existing["expertise_areas"]).strip()
                email = (body.get("email") or existing["email"]).strip()
                avail = (body.get("availability") or existing["availability"]).strip()
                conn.execute(
                    """UPDATE mentor_directory
                       SET full_name=?, mentor_type=?, organization=?, designation=?,
                           department_or_sector=?, expertise_areas=?, email=?, availability=?
                       WHERE id=?""",
                    (full_name, mentor_type, org, desig, sector, expertise, email, avail, mentor_id),
                )
                conn.commit()
                _send_json(handler, {"ok": True, "message": f"Mentor '{full_name}' updated successfully."})
                return True
        finally:
            conn.close()

    # 8. Mentor Requests & Feedback
    if path == "/api/ideation/mentor-requests":
        conn = get_conn()
        try:
            if method == "GET":
                if _is_admin(user):
                    rows = conn.execute("""
                        SELECT mr.*, si.title AS idea_title, si.idea_code, md.full_name AS mentor_name, md.mentor_type, md.email AS mentor_email
                        FROM mentor_requests mr
                        JOIN student_ideas si ON si.id = mr.idea_id
                        JOIN mentor_directory md ON md.id = mr.mentor_id
                        ORDER BY mr.created_at DESC
                    """).fetchall()
                else:
                    rows = conn.execute("""
                        SELECT mr.*, si.title AS idea_title, si.idea_code, md.full_name AS mentor_name, md.mentor_type, md.email AS mentor_email
                        FROM mentor_requests mr
                        JOIN student_ideas si ON si.id = mr.idea_id
                        JOIN mentor_directory md ON md.id = mr.mentor_id
                        WHERE si.student_id=? OR lower(si.student_email)=?
                        ORDER BY mr.created_at DESC
                    """, (user["id"], user["email"].lower())).fetchall()
                _send_json(handler, {"requests": [dict(r) for r in rows]})
                return True

            if method == "POST":
                body = _read_json_body(handler)
                idea_id = int(body.get("idea_id") or 0)
                mentor_id = int(body.get("mentor_id") or 0)
                focus = (body.get("focus_area") or "Idea Feasibility & Pre-Incubation Guidance").strip()
                msg = (body.get("student_message") or "").strip()
                if not idea_id or not mentor_id or not msg:
                    _send_json(handler, {"error": "Select an idea, a mentor, and enter your mentoring question."}, 400)
                    return True
                now = datetime.utcnow().isoformat() + "Z"
                cur = conn.execute(
                    """INSERT INTO mentor_requests
                    (idea_id, mentor_id, requested_by_name, requested_by_email, focus_area, student_message, status, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'Pending', ?, ?)""",
                    (idea_id, mentor_id, user["full_name"], user["email"], focus, msg, now, now),
                )
                conn.commit()
                _send_json(handler, {"id": cur.lastrowid, "ok": True, "message": "Mentor guidance request submitted."}, 201)
                return True
        finally:
            conn.close()

    m_mreq = re.match(r"^/api/ideation/mentor-requests/(\d+)$", path)
    if m_mreq and method == "PUT":
        req_id = int(m_mreq.group(1))
        if not _is_admin(user) and user.get("role") != "mentor":
            _send_json(handler, {"error": "Only Faculty Incharge / Mentors can update mentorship session feedback."}, 403)
            return True
        body = _read_json_body(handler)
        conn = get_conn()
        try:
            mr = conn.execute("""
                SELECT mr.*, si.linked_startup_id, md.full_name AS mentor_name, md.email AS mentor_email
                FROM mentor_requests mr
                JOIN student_ideas si ON si.id = mr.idea_id
                JOIN mentor_directory md ON md.id = mr.mentor_id
                WHERE mr.id=?
            """, (req_id,)).fetchone()
            if not mr:
                _send_json(handler, {"error": "Mentor request not found."}, 404)
                return True
            status = (body.get("status") or "Session Completed").strip()
            feedback = (body.get("mentor_feedback") or "").strip()
            actions = (body.get("action_items") or "").strip()
            rating = max(1, min(5, int(body.get("readiness_rating") or 4)))
            sdate = (body.get("session_date") or datetime.utcnow().strftime("%Y-%m-%d")).strip()
            now = datetime.utcnow().isoformat() + "Z"

            conn.execute(
                """UPDATE mentor_requests
                   SET status=?, mentor_feedback=?, action_items=?, readiness_rating=?, session_date=?, updated_at=?
                   WHERE id=?""",
                (status, feedback, actions, rating, sdate, now, req_id),
            )
            conn.execute(
                "UPDATE student_ideas SET status=CASE WHEN status IN ('Draft','AI Evaluated') THEN 'Mentor Assigned' ELSE status END, updated_at=? WHERE id=?",
                (now, mr["idea_id"]),
            )
            # Sync to main `mentorship_sessions` if linked to a main TBI startup
            if mr["linked_startup_id"] and _table_exists(conn, "mentorship_sessions") and feedback:
                conn.execute(
                    """INSERT INTO mentorship_sessions
                    (startup_id, mentor_name, mentor_email, session_date, focus_area, feedback, health_rating, action_items, status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Completed', ?)""",
                    (
                        mr["linked_startup_id"],
                        mr["mentor_name"],
                        mr["mentor_email"],
                        sdate,
                        mr["focus_area"],
                        feedback,
                        rating,
                        actions,
                        now,
                    ),
                )
            conn.commit()
            _send_json(handler, {"ok": True, "status": status})
        finally:
            conn.close()
        return True

    # 9. Official Institutional E&I Cell Innovation Report (Printable HTML/PDF)
    if method == "GET" and path == "/api/ideation/report":
        conn = get_conn()
        try:
            report_html = _build_institutional_report_html(conn)
            _send_html(handler, report_html, 200)
        finally:
            conn.close()
        return True

    _send_json(handler, {"error": "Unknown ideation endpoint."}, 404)
    return True