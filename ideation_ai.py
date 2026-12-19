"""
SAKEC TBI & Entrepreneurship and Incubation Cell — Integrated Multi-Provider AI Engine
Market Research, Feasibility Evaluation & 6-Stage Guided Prompt Framework
Aligned with NISP 2019, MoE's Innovation Cell (MIC) / YUKTI-NIR & TRL/MRL/IRL Standards.

Pure Python 3 standard library (`urllib.request`, zero external pip dependencies).
Supports user-supplied OR server-configured API keys for:
  - Google Gemini (gemini-2.5-flash, gemini-2.0-flash, etc.)
  - OpenAI (gpt-4o-mini, gpt-4o, etc.)
  - Groq (llama-3.3-70b-versatile, etc.)
  - OpenRouter (any model)
  - Any Custom OpenAI-Compatible API endpoint (DeepSeek, Mistral, Together, Perplexity, etc.)
  - Built-in SAKEC Domain-Aware Offline Engine (automatic fallback when no key is supplied)

Developed by Dr. Rohan Appasaheb Borgalli
"""

import json
import os
import re
import urllib.request
import urllib.error
from datetime import datetime

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()

PROVIDER_DEFAULTS = {
    "gemini": {
        "label": "Google Gemini",
        "default_model": "gemini-2.5-flash",
        "base_url": "https://generativelanguage.googleapis.com/v1beta",
    },
    "openai": {
        "label": "OpenAI",
        "default_model": "gpt-4o-mini",
        "base_url": "https://api.openai.com/v1/chat/completions",
    },
    "groq": {
        "label": "Groq",
        "default_model": "llama-3.3-70b-versatile",
        "base_url": "https://api.groq.com/openai/v1/chat/completions",
    },
    "openrouter": {
        "label": "OpenRouter",
        "default_model": "google/gemini-2.0-flash-exp:free",
        "base_url": "https://openrouter.ai/api/v1/chat/completions",
    },
    "custom": {
        "label": "Custom OpenAI-Compatible API",
        "default_model": "gpt-4o-mini",
        "base_url": "",
    },
    "builtin": {
        "label": "Built-in Offline SAKEC Engine",
        "default_model": "sakec-heuristic-v1",
        "base_url": "",
    },
}

# Domain market intelligence benchmarks (India & Global context)
DOMAIN_BENCHMARKS = {
    "ICT / AI / ML / Cloud": {
        "tam_india": "INR 1,25,000+ Cr ($15B+ India AI & SaaS market by 2027)",
        "sam_segment": "INR 8,500 Cr addressable SME, campus, and enterprise automation segment",
        "som_3yr": "INR 1.5 Cr - 6 Cr realistic 3-year capture (0.02% - 0.07% SAM)",
        "cagr": "24% - 31% CAGR",
        "grants": "MeitY TIDE 2.0, DST NIDHI-PRAYAS (up to INR 10 Lakh), MSInS Startup Grant, AWS/Google Cloud Startup Credits",
        "ip_focus": "Software copyright, novel ML pipeline/algorithm patent (with technical effect under Indian Patents Act Sec 3(k)), proprietary dataset moat",
        "key_risks": "High model/API compute cost, rapid commoditization by global incumbents, DPDP Act 2023 data privacy compliance",
        "typical_competitors": "Global SaaS suites, domestic vertical AI startups, open-source self-hosted workflows",
    },
    "Healthcare & Biomedical": {
        "tam_india": "INR 3,10,000+ Cr ($37B+ Indian MedTech & Digital Health market)",
        "sam_segment": "INR 14,000 Cr urban/semi-urban diagnostics, telemedicine, and assistive care segment",
        "som_3yr": "INR 2 Cr - 8 Cr across Mumbai/Maharashtra clinics, hospitals, and B2C care",
        "cagr": "18% - 22% CAGR",
        "grants": "BIRAC BIG (Biotechnology Ignition Grant up to INR 50 Lakh), DST NIDHI-PRAYAS, ICMR MedTech Innovation Grant",
        "ip_focus": "Utility patent on device/sensor hardware, design registration, clinical validation dataset, CDSCO Class A/B regulatory dossier",
        "key_risks": "CDSCO medical device licensing timelines, clinical trial validation costs, hospital procurement cycles",
        "typical_competitors": "Imported MedTech OEMs, domestic diagnostic chains, consumer health-tech apps",
    },
    "Agriculture & Rural Development": {
        "tam_india": "INR 2,00,000+ Cr ($24B+ Indian AgriTech & precision farming opportunity)",
        "sam_segment": "INR 12,000 Cr Maharashtra & Western India FPO, supply-chain, and smart irrigation market",
        "som_3yr": "INR 1.2 Cr - 5 Cr via FPO partnerships, Krishi Vigyan Kendras, and agri-input dealers",
        "cagr": "20% - 25% CAGR",
        "grants": "RKVY-RAFTAAR (up to INR 25 Lakh), NABARD Agri-Startup Fund, DST NIDHI-PRAYAS, MSInS Agri Challenge",
        "ip_focus": "Hardware/IoT sensor patent, regional crop advisory ML model, vernacular UX copyright",
        "key_risks": "Seasonal cash flows, rural connectivity/hardware durability, farmer price sensitivity & trust building",
        "typical_competitors": "Regional agri-input platforms, drone-as-a-service vendors, state extension portals",
    },
    "IoT / Robotics / Drones / Hardware": {
        "tam_india": "INR 95,000+ Cr ($11.5B+ India Industrial IoT, Robotics & Autonomous Systems market)",
        "sam_segment": "INR 7,200 Cr smart manufacturing, campus/industrial automation, and inspection segment",
        "som_3yr": "INR 1.8 Cr - 7 Cr via B2B pilot deployments and Hardware-as-a-Service (HaaS)",
        "cagr": "21% - 27% CAGR",
        "grants": "DST NIDHI-PRAYAS (INR 10 Lakh prototype grant), MeitY SAMRIDH, iDEX (Defence/Aerospace), MSME Idea Hackathon",
        "ip_focus": "Mechanical & embedded circuit patent, industrial design registration, firmware copyright, DGCA/BIS compliance",
        "key_risks": "BOM cost fluctuations, PCB/component supply chain lead times, field maintenance & calibration",
        "typical_competitors": "Imported Chinese/EU hardware OEMs, domestic system integrators, custom PLC vendors",
    },
    "Clean Energy / EV / Sustainability": {
        "tam_india": "INR 2,50,000+ Cr ($30B+ India EV, CleanTech & Waste-to-Value market)",
        "sam_segment": "INR 18,000 Cr urban charging, micro-mobility, smart metering, and circular waste segment",
        "som_3yr": "INR 2 Cr - 9 Cr across Mumbai MMR housing societies, municipal bodies, and fleet operators",
        "cagr": "26% - 34% CAGR",
        "grants": "MNRE CleanTech Innovation Fund, DST Clean Energy Grant, SIDBI Green Finance, MSInS Sustainability Challenge",
        "ip_focus": "BMS/power electronics patent, process patent for recycling/energy recovery, ARAI/BIS safety certifications",
        "key_risks": "High initial capex, safety/thermal certification requirements, municipal/DISCOM approvals",
        "typical_competitors": "Established EV OEMs, municipal waste contractors, battery-swapping networks",
    },
    "Smart Education & EdTech": {
        "tam_india": "INR 85,000+ Cr ($10B+ Indian Higher-Ed, Upskilling & Campus Tech market)",
        "sam_segment": "INR 6,500 Cr engineering/skill-development institutions and B2C exam/career prep segment",
        "som_3yr": "INR 80 Lakh - 3.5 Cr via B2B institutional SaaS and student freemium subscriptions",
        "cagr": "16% - 21% CAGR",
        "grants": "AICTE/MIC YUKTI Innovation Challenge, MSME Innovative Scheme, Google/Microsoft EdTech Accelerators",
        "ip_focus": "Adaptive learning engine copyright, proprietary assessment rubrics, trademarked brand",
        "key_risks": "High B2C student acquisition cost (CAC), seasonal academic buying cycles, free YouTube/open alternatives",
        "typical_competitors": "Large Indian EdTech unicorns, LMS providers, free MOOCs and AI tutors",
    },
    "FinTech & Cybersecurity": {
        "tam_india": "INR 1,80,000+ Cr ($21B+ Indian FinTech, RegTech & Cyber Defense market)",
        "sam_segment": "INR 11,000 Cr SME compliance, fraud detection, and enterprise security segment",
        "som_3yr": "INR 1.5 Cr - 6 Cr via B2B SaaS security audits and API-first integrations",
        "cagr": "22% - 28% CAGR",
        "grants": "CERT-In / MeitY Cyber Security Grand Challenge, RBI Regulatory Sandbox, DST NIDHI-EIR",
        "ip_focus": "Detection engine patent, cryptographic/zero-trust architecture IP, SOC2 / ISO 27001 readiness",
        "key_risks": "RBI/SEBI/CERT-In regulatory compliance, enterprise trust barrier for student teams, liability exposure",
        "typical_competitors": "Global cybersecurity suites, domestic VAPT firms, banking API aggregators",
    },
}

DEFAULT_BENCHMARK = {
    "tam_india": "INR 75,000+ Cr ($9B+ Indian digital & consumer innovation market)",
    "sam_segment": "INR 5,000 Cr regional Maharashtra & metro-city serviceable market",
    "som_3yr": "INR 75 Lakh - 3 Cr realistic 3-year pilot-to-growth target",
    "cagr": "16% - 22% CAGR",
    "grants": "DST NIDHI-PRAYAS (INR 10 Lakh), MSME Idea Hackathon (up to INR 15 Lakh), Startup India Seed Fund Scheme (SISFS), MSInS",
    "ip_focus": "Provisional patent filing via SAKEC IPR Cell, trademark registration, software/design copyright",
    "key_risks": "Customer acquisition cost, early retention/product-market fit validation, working capital management",
    "typical_competitors": "Existing manual/legacy workflows, regional service providers, horizontal digital platforms",
}

TRL_DEFINITIONS = {
    1: "TRL 1 — Basic Principles Observed & Reported (Ideation)",
    2: "TRL 2 — Technology Concept & Application Formulated",
    3: "TRL 3 — Experimental Proof of Concept (PoC)",
    4: "TRL 4 — Technology Validated in Lab Environment",
    5: "TRL 5 — Technology Validated in Relevant Environment",
    6: "TRL 6 — System/Prototype Demonstrated in Relevant Environment",
    7: "TRL 7 — System Prototype Demonstration in Operational Environment",
    8: "TRL 8 — Actual System Completed & Qualified",
    9: "TRL 9 — Actual System Proven in Commercial Operations",
}

GUIDED_STAGES = [
    {
        "stage_id": "stage_1_problem",
        "step_number": 1,
        "title": "Problem Discovery & Customer Empathy",
        "subtitle": "Validate pain-point urgency, Jobs-to-be-Done (JTBD), and early adopter persona",
        "framework": "Design Thinking + Value Proposition Canvas",
        "deliverable": "Validated Problem Statement & 15-Interview Discovery Guide",
    },
    {
        "stage_id": "stage_2_market",
        "step_number": 2,
        "title": "Market Research & Sizing (TAM / SAM / SOM)",
        "subtitle": "Estimate India & Mumbai-MMR market potential, growth drivers, and policy tailwinds",
        "framework": "Bottom-Up & Top-Down Market Sizing + PESTEL",
        "deliverable": "Market Sizing Brief & Customer Acquisition Channels",
    },
    {
        "stage_id": "stage_3_competition",
        "step_number": 3,
        "title": "Competitive Landscape, Moat & IPR Strategy",
        "subtitle": "Benchmark alternatives, define unfair advantage, and evaluate patent/copyright scope",
        "framework": "Porter's 5 Forces + Blue Ocean Strategy + Indian IPR Check",
        "deliverable": "Competitor Matrix & Prior-Art / IP Filing Checklist",
    },
    {
        "stage_id": "stage_4_technical",
        "step_number": 4,
        "title": "Technical Feasibility & TRL 1-9 Roadmap",
        "subtitle": "Assess architecture, PoC/MVP build plan, BOM/cloud costs, and TRL advancement",
        "framework": "MoE/YUKTI TRL-MRL-IRL Maturity Framework",
        "deliverable": "90-Day Prototype Architecture & Risk Register",
    },
    {
        "stage_id": "stage_5_business",
        "step_number": 5,
        "title": "Lean Canvas, Unit Economics & Grant Funding",
        "subtitle": "Design INR pricing, revenue model, CAC/LTV targets, and non-dilutive grant fit",
        "framework": "Ash Maurya Lean Canvas + NISP 2019 Funding Pathways",
        "deliverable": "1-Page Lean Canvas & 12-Month Financial Assumptions",
    },
    {
        "stage_id": "stage_6_preincubation",
        "step_number": 6,
        "title": "Pre-Incubation Pitch & Go-To-Market Plan",
        "subtitle": "Structure a 10-slide pitch deck, campus pilot plan, and SAKEC TBI selection readiness",
        "framework": "SAKEC TBI Pre-Incubation Selection Rubric",
        "deliverable": "10-Slide Pitch Outline & Pre-Incubation Readiness Checklist",
    },
]


def _get_benchmark(domain: str) -> dict:
    if not domain:
        return DEFAULT_BENCHMARK
    dl = domain.lower()
    for key, val in DOMAIN_BENCHMARKS.items():
        tokens = [t.strip().lower() for t in re.split(r"[/,&]+", key)]
        if any(t and t in dl for t in tokens):
            return val
    return DEFAULT_BENCHMARK


def build_stage_prompt(idea: dict, stage_id: str) -> dict:
    """Build a tailored, copy-ready & executable prompt for a given stage."""
    stage = next((s for s in GUIDED_STAGES if s["stage_id"] == stage_id), GUIDED_STAGES[0])
    title = idea.get("title") or "Untitled Student Innovation"
    domain = idea.get("domain_theme") or "General Technology"
    inn_type = idea.get("innovation_type") or "Product"
    problem = idea.get("problem_statement") or "Not yet detailed"
    solution = idea.get("proposed_solution") or "Not yet detailed"
    uniqueness = idea.get("uniqueness") or "Not yet detailed"
    customers = idea.get("target_customers") or "Indian consumers / SMEs"
    competitors = idea.get("competitors") or "Existing manual or digital alternatives"
    revenue = idea.get("revenue_model") or "To be determined"
    trl = int(idea.get("trl_level") or 2)
    ip_pot = idea.get("ip_potential") or "Under Evaluation"

    context_block = (
        f"Innovation Title: {title}\n"
        f"Domain / Theme: {domain} | Type: {inn_type} | Current Maturity: TRL {trl}\n"
        f"Problem Statement: {problem}\n"
        f"Proposed Solution: {solution}\n"
        f"Uniqueness / Differentiation: {uniqueness}\n"
        f"Target Customers: {customers}\n"
        f"Known Competitors: {competitors}\n"
        f"Revenue Model: {revenue} | IP Potential: {ip_pot}"
    )

    stage_instructions = {
        "stage_1_problem": (
            "Act as a Startup Mentor & Design Thinking Coach at an Indian Engineering TBI.\n"
            "Analyze the innovation below and provide:\n"
            "1. Refined Problem Statement (Who, What pain, Frequency, Quantified Cost of inaction).\n"
            "2. Primary & Secondary Customer Personas (focusing on Mumbai/Maharashtra & India).\n"
            "3. 8 non-leading Customer Discovery Interview Questions (Mom Test style).\n"
            "4. Top 3 critical assumptions that must be validated before building."
        ),
        "stage_2_market": (
            "Act as a Venture Market Research Analyst specializing in Indian deep-tech & student startups.\n"
            "Using the innovation details below, produce:\n"
            "1. Top-down and Bottom-up TAM, SAM, and 3-year SOM estimates in INR.\n"
            "2. Key Indian market trends, regulatory/policy tailwinds, and adoption barriers.\n"
            "3. Beachhead market recommendation (first 50 paying/pilot users).\n"
            "4. Recommended primary & secondary research sources to verify numbers."
        ),
        "stage_3_competition": (
            "Act as a Competitive Intelligence & Indian IPR Strategist.\n"
            "Evaluate the innovation below and deliver:\n"
            "1. Direct vs. Indirect Competitor comparison across price, features, and gaps.\n"
            "2. Sustainable Differentiation / Unfair Advantage (Moat) analysis.\n"
            "3. Intellectual Property strategy (Patentability under Indian Patents Act, Copyright, Design, Trademark) and prior-art search keywords.\n"
            "4. Defensive risks if an incumbent copies the idea."
        ),
        "stage_4_technical": (
            "Act as a Principal Systems Architect & TRL Evaluator.\n"
            "Assess the technical feasibility of the innovation below:\n"
            "1. Recommended MVP / PoC Architecture (hardware/software stack, open-source tools, APIs).\n"
            "2. Concrete milestones to advance from current TRL to TRL+2 within 90 days.\n"
            "3. Estimated Prototype BOM / Cloud Infrastructure Cost in INR for student budget.\n"
            "4. Top 4 technical or compliance risks and practical engineering mitigations."
        ),
        "stage_5_business": (
            "Act as a Startup CFO & Incubator Program Director.\n"
            "Build a commercial viability brief for the innovation below:\n"
            "1. Complete Lean Canvas summary (Channels, Revenue Streams, Cost Structure, Key Metrics).\n"
            "2. Suggested INR pricing tiers and illustrative Unit Economics (CAC, LTV, Gross Margin).\n"
            "3. Eligible Indian Student/Startup Grants (DST NIDHI-PRAYAS, MSME, BIRAC, MSInS, SISFS).\n"
            "4. 6-month Pre-Incubation budget allocation plan."
        ),
        "stage_6_preincubation": (
            "Act as a SAKEC TBI Pre-Incubation Selection Panelist.\n"
            "Prepare the student founder for Pre-Incubation induction:\n"
            "1. 10-Slide Pre-Incubation Pitch Deck structure customized to this idea.\n"
            "2. 90-Day Campus & Industry Pilot Execution Plan with measurable KPIs.\n"
            "3. Recommended College Faculty & Industry Mentor expertise required.\n"
            "4. Top 5 tough panel questions and crisp model answers."
        ),
    }

    prompt_text = f"{stage_instructions.get(stage_id, stage_instructions['stage_1_problem'])}\n\n--- IDEA CONTEXT ---\n{context_block}"
    return {
        "stage_id": stage["stage_id"],
        "step_number": stage["step_number"],
        "title": stage["title"],
        "subtitle": stage["subtitle"],
        "framework": stage["framework"],
        "deliverable": stage["deliverable"],
        "prompt": prompt_text,
    }


def get_all_guided_prompts(idea: dict) -> list:
    return [build_stage_prompt(idea, s["stage_id"]) for s in GUIDED_STAGES]


def compute_feasibility_score(idea: dict) -> dict:
    """Deterministic, transparent 100-point Idea Feasibility Rubric across 6 weighted dimensions."""
    def _text_depth(val: str, ideal_words: int) -> float:
        words = len(re.findall(r"\w+", val or ""))
        if words == 0:
            return 0.0
        return min(1.0, words / float(ideal_words))

    problem_d = _text_depth(idea.get("problem_statement", ""), 28)
    solution_d = _text_depth(idea.get("proposed_solution", ""), 30)
    unique_d = _text_depth(idea.get("uniqueness", ""), 20)
    cust_d = _text_depth(idea.get("target_customers", ""), 14)
    comp_d = _text_depth(idea.get("competitors", ""), 12)
    rev_d = _text_depth(idea.get("revenue_model", ""), 14)

    trl = max(1, min(9, int(idea.get("trl_level") or 2)))
    mrl = max(1, min(9, int(idea.get("mrl_level") or 1)))
    irl = max(1, min(9, int(idea.get("irl_level") or 1)))
    ip_pot = (idea.get("ip_potential") or "").lower()
    has_demo = 1.0 if (idea.get("video_prototype_url") or "").strip() else 0.0

    try:
        team = json.loads(idea.get("team_members_json") or "[]")
        team_count = max(1, len(team) if isinstance(team, list) else 1)
    except Exception:
        team_count = 1

    dim_ps = round(6 + 7 * problem_d + 7 * solution_d, 1)
    dim_mkt = round(5 + 8 * cust_d + 4 * comp_d + 3 * min(1.0, mrl / 5.0), 1)
    dim_tech = round(4 + 7 * min(1.0, trl / 6.0) + 2.5 * solution_d + 1.5 * has_demo, 1)
    ip_bonus = 3.5 if ("yes" in ip_pot or "patent" in ip_pot or "filed" in ip_pot) else (1.5 if "eval" in ip_pot else 0.5)
    dim_ip = round(4 + 6.5 * unique_d + ip_bonus + 1.0 * comp_d, 1)
    dim_biz = round(4 + 8 * rev_d + 3 * min(1.0, irl / 5.0), 1)
    team_factor = min(1.0, team_count / 3.0)
    dim_team = round(5 + 6 * team_factor + 2.5 * has_demo + 1.5 * min(1.0, trl / 4.0), 1)

    dimensions = [
        {"name": "Problem-Solution Fit", "score": min(20, round(dim_ps)), "max": 20},
        {"name": "Market Viability & Demand", "score": min(20, round(dim_mkt)), "max": 20},
        {"name": "Technical & TRL Readiness", "score": min(15, round(dim_tech)), "max": 15},
        {"name": "Innovation & IP Potential", "score": min(15, round(dim_ip)), "max": 15},
        {"name": "Business Model & Viability", "score": min(15, round(dim_biz)), "max": 15},
        {"name": "Team & Execution Readiness", "score": min(15, round(dim_team)), "max": 15},
    ]
    total = sum(d["score"] for d in dimensions)

    if total >= 82:
        tier = "Fast-Track Pre-Incubation Ready"
        recommendation = "Strong feasibility across technical, market, and execution dimensions. Recommended for immediate Pre-Incubation induction and seed grant application."
        pre_inc_eligible = True
    elif total >= 68:
        tier = "Pre-Incubation Recommended"
        recommendation = "Solid foundation with clear problem-solution alignment. Assign a College & Industry Mentor and apply for SAKEC TBI Pre-Incubation."
        pre_inc_eligible = True
    elif total >= 52:
        tier = "PoC & Validation Stage"
        recommendation = "Promising concept. Complete customer discovery interviews, refine unit economics, and build a TRL 3-4 working PoC before Pre-Incubation review."
        pre_inc_eligible = False
    else:
        tier = "Early Ideation — Needs Refinement"
        recommendation = "Expand problem depth, customer segmentation, and competitive differentiation using the 6-Stage Guided Prompt Framework."
        pre_inc_eligible = False

    return {
        "total_score": total,
        "max_score": 100,
        "readiness_tier": tier,
        "pre_incubation_eligible": pre_inc_eligible,
        "recommendation": recommendation,
        "trl_label": TRL_DEFINITIONS.get(trl, f"TRL {trl}"),
        "dimensions": dimensions,
    }


def _call_gemini_api(prompt: str, api_key: str, model: str = "") -> tuple:
    """Call Google Gemini REST API using pure Python urllib. Returns (text, error_msg)."""
    key = (api_key or "").strip()
    if not key:
        return "", "Missing Gemini API key."
    mdl = (model or GEMINI_MODEL or "gemini-2.5-flash").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:generateContent?key={key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.45, "maxOutputTokens": 2048},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=35) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            candidates = data.get("candidates") or []
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                text = "\n".join(p.get("text", "") for p in parts if p.get("text")).strip()
                if text:
                    return text, ""
            return "", "Gemini returned an empty response."
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        try:
            msg = json.loads(err_body).get("error", {}).get("message", err_body[:260])
        except Exception:
            msg = err_body[:260]
        return "", f"Gemini HTTP {e.code}: {msg}"
    except Exception as e:
        return "", f"Gemini connection error: {str(e)}"


def _call_openai_compatible_api(prompt: str, api_key: str, model: str, endpoint_url: str, provider_label: str) -> tuple:
    """Call OpenAI, Groq, OpenRouter, or any OpenAI-compatible Chat Completions endpoint."""
    key = (api_key or "").strip()
    if not key:
        return "", f"Missing {provider_label} API key."
    if not endpoint_url:
        return "", f"Missing API endpoint URL for {provider_label}."
    url = endpoint_url.strip()
    if not url.endswith("/chat/completions") and not url.endswith("/completions"):
        url = url.rstrip("/") + "/chat/completions"

    payload = {
        "model": model.strip(),
        "messages": [
            {
                "role": "system",
                "content": "You are an expert Indian Startup Mentor, Venture Market Researcher, and TBI Evaluator at Shah & Anchor Kutchhi Engineering College (SAKEC TBI). Provide structured, actionable, India-grounded responses in Markdown.",
            },
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.45,
        "max_tokens": 1800,
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Authorization": f"Bearer {key}",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    }
    if "openrouter.ai" in url.lower():
        headers["HTTP-Referer"] = "https://sakec-tbi.onrender.com/ideation"
        headers["X-Title"] = "SAKEC TBI AI Ideation Hub"

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=35) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            choices = data.get("choices") or []
            if choices:
                msg = choices[0].get("message", {}).get("content", "").strip()
                if msg:
                    return msg, ""
            return "", f"{provider_label} returned an empty response."
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="replace")
        try:
            parsed_e = json.loads(err_body)
            msg = parsed_e.get("error", {}).get("message", err_body[:260]) if isinstance(parsed_e.get("error"), dict) else str(parsed_e.get("error", err_body[:260]))
        except Exception:
            msg = err_body[:260]
        return "", f"{provider_label} HTTP {e.code}: {msg}"
    except Exception as e:
        return "", f"{provider_label} connection error: {str(e)}"


def call_live_llm(prompt: str, ai_config: dict = None) -> tuple:
    """
    Dispatch to the requested live AI provider (user BYOK key or server GEMINI_API_KEY).
    Returns (response_text, mode_label, error_message).
    """
    cfg = ai_config or {}
    provider = (cfg.get("provider") or "").strip().lower()
    api_key = (cfg.get("api_key") or "").strip()
    model = (cfg.get("model") or "").strip()
    base_url = (cfg.get("base_url") or "").strip()

    # If user explicitly picked builtin, skip external APIs
    if provider == "builtin":
        return "", "SAKEC Built-in AI Feasibility & Research Engine", ""

    # If no user key provided, fall back to server-level GEMINI_API_KEY if configured
    if not api_key:
        if GEMINI_API_KEY:
            text, err = _call_gemini_api(prompt, GEMINI_API_KEY, model or GEMINI_MODEL)
            if text:
                return text, f"Gemini Live AI ({model or GEMINI_MODEL})", ""
            return "", "", err
        return "", "", ""

    if not provider or provider == "gemini":
        candidates = []
        for m in [model or PROVIDER_DEFAULTS["gemini"]["default_model"], "gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-2.0-flash"]:
            if m and m not in candidates:
                candidates.append(m)
        last_err = ""
        for mdl in candidates:
            text, err = _call_gemini_api(prompt, api_key, mdl)
            if text:
                return text, f"Google Gemini ({mdl})", ""
            last_err = err
            if "API_KEY_INVALID" in err or "400" in err or "403" in err:
                break
        return "", f"Google Gemini ({candidates[0]})", last_err

    if provider in ("openai", "groq", "openrouter", "custom"):
        pdef = PROVIDER_DEFAULTS[provider]
        url = base_url or pdef["base_url"]
        candidates = [model or pdef["default_model"]]
        if provider == "groq":
            for fm in ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "gemma2-9b-it"]:
                if fm not in candidates:
                    candidates.append(fm)
        last_err = ""
        for mdl in candidates:
            text, err = _call_openai_compatible_api(prompt, api_key, mdl, url, pdef["label"])
            if text:
                return text, f"{pdef['label']} ({mdl})", ""
            last_err = err
            if "401" in err or "invalid_api_key" in err.lower():
                break
        return "", f"{pdef['label']} ({candidates[0]})", last_err

    return "", "", f"Unsupported AI provider: {provider}"


def test_ai_connection(ai_config: dict) -> dict:
    """Quick 1-click verification for user-supplied API keys."""
    text, mode, err = call_live_llm("Reply in one short sentence confirming connection to SAKEC TBI AI Ideation Hub.", ai_config)
    if text:
        return {"ok": True, "mode": mode, "reply": text[:200]}
    return {"ok": False, "error": err or "No API key provided. Using Built-in Offline Engine."}


def _generate_heuristic_stage_report(idea: dict, stage_id: str, feasibility: dict) -> str:
    """Domain-aware structured AI Market Research & Feasibility report (works offline 100%)."""
    title = idea.get("title") or "Student Innovation"
    domain = idea.get("domain_theme") or "General Technology"
    inn_type = idea.get("innovation_type") or "Product"
    problem = idea.get("problem_statement") or "Unresolved user pain point in target segment"
    solution = idea.get("proposed_solution") or "Technology-enabled solution"
    uniqueness = idea.get("uniqueness") or "Focused campus/regional innovation approach"
    customers = idea.get("target_customers") or "Urban Indian early adopters & SMEs"
    competitors = idea.get("competitors") or "Legacy manual processes & existing apps"
    revenue = idea.get("revenue_model") or "Subscription / Pay-per-use"
    trl = int(idea.get("trl_level") or 2)
    bm = _get_benchmark(domain)

    if stage_id == "stage_1_problem":
        return (
            f"### 1. Problem-Solution Diagnosis for {title}\n"
            f"- **Core Pain Point:** {problem}\n"
            f"- **Proposed Value Delivery ({inn_type}):** {solution}\n"
            f"- **Severity Assessment:** Strongest traction occurs when the target user ({customers}) experiences this problem weekly or incurs direct financial/time loss.\n\n"
            f"### 2. Primary Early Adopter Persona\n"
            f"- **Beachhead Segment:** {customers} within Mumbai MMR / Maharashtra ecosystem.\n"
            f"- **Buying Trigger:** High cost, slow turnaround, or poor accuracy of current alternatives ({competitors}).\n\n"
            f"### 3. Recommended Customer Discovery Questions (Run 15 Interviews)\n"
            f"1. Walk me through the last time you faced this exact issue—what did you do?\n"
            f"2. What was the hardest or most expensive part of handling it?\n"
            f"3. Which tools or workarounds ({competitors}) are you currently paying for or using?\n"
            f"4. How much time or INR/month does this problem currently cost you?\n"
            f"5. If a working prototype solved this tomorrow, what is the #1 reason you would still hesitate to adopt it?\n\n"
            f"### 4. Critical Assumptions to Validate First\n"
            f"- Customers recognize the problem as urgent enough to switch from existing habits.\n"
            f"- Your core differentiator ({uniqueness}) is verifiable in a 5-minute demo.\n"
            f"- Early adopters are willing to sign a Letter of Intent (LoI) or paid pilot."
        )

    if stage_id == "stage_2_market":
        return (
            f"### 1. India & Regional Market Sizing ({domain})\n"
            f"- **TAM (Total Addressable Market):** {bm['tam_india']}\n"
            f"- **SAM (Serviceable Available Market):** {bm['sam_segment']}\n"
            f"- **SOM (3-Year Target Obtainable Market):** {bm['som_3yr']}\n"
            f"- **Sector Growth Trajectory:** {bm['cagr']}\n\n"
            f"### 2. Beachhead Go-To-Market Focus\n"
            f"- Start with a tightly bounded pilot cohort of **30 to 50 users** from `{customers}` in Mumbai/Chembur/Navi Mumbai before expanding pan-India.\n"
            f"- Validate bottom-up sizing: *(Number of target customers in MMR) x (Expected Annual Contract Value in INR)*.\n\n"
            f"### 3. Policy & Ecosystem Tailwinds\n"
            f"- Strong alignment with Digital India, Startup India, Maharashtra State Innovation Society (MSInS), and sector-specific public procurement via GeM Startup Runway.\n"
            f"- **Primary Verification Checklist:** Collect 20+ structured survey responses, 5 industry expert calls, and benchmark 3 competitor pricing pages."
        )

    if stage_id == "stage_3_competition":
        return (
            f"### 1. Competitive Landscape & Positioning\n"
            f"- **Identified Alternatives:** {competitors}\n"
            f"- **Industry Benchmark Players:** {bm['typical_competitors']}\n"
            f"- **Your Stated Differentiation:** {uniqueness}\n\n"
            f"### 2. Sustainable Moat Strategy\n"
            f"- Competing solely on lower price is fragile; build defensibility around **proprietary workflow data, localized India-first UX, domain partnerships, or patented engineering**.\n\n"
            f"### 3. IPR & Prior-Art Action Plan\n"
            f"- **Recommended IP Pathway:** {bm['ip_focus']}\n"
            f"- **Immediate Step:** Run a prior-art search on *InPASS (Indian Patent Advanced Search System)* and *Google Patents* using core technical keywords from `{title}` before publishing papers or open-sourcing code.\n"
            f"- **Institutional Support:** Coordinate with SAKEC IPR Cell for provisional patent drafting and NISP 2019 IP ownership documentation."
        )

    if stage_id == "stage_4_technical":
        next_trl = min(9, trl + 2)
        return (
            f"### 1. Technical Maturity & TRL Advancement\n"
            f"- **Current Level:** {TRL_DEFINITIONS.get(trl, f'TRL {trl}')}\n"
            f"- **90-Day Target:** Advance to **TRL {next_trl}** with a demonstrable functional prototype tested outside the lab.\n\n"
            f"### 2. Lean Prototype Build Plan\n"
            f"- **Phase A (Weeks 1-4):** Architecture freeze, core module/sensor/API proof-of-concept using SAKEC department lab infrastructure.\n"
            f"- **Phase B (Weeks 5-8):** End-to-end working MVP integrating `{solution}` with real sample data.\n"
            f"- **Phase C (Weeks 9-12):** Controlled pilot with 10-20 target users ({customers}), latency/accuracy benchmarking, and demo video recording.\n\n"
            f"### 3. Key Technical & Compliance Risks\n"
            f"- **Primary Risks:** {bm['key_risks']}\n"
            f"- **Mitigation:** Build modularly, keep initial BOM/cloud spend under INR 25,000-50,000 via student/startup credits, and document test logs weekly."
        )

    if stage_id == "stage_5_business":
        return (
            f"### 1. Commercial Model & Unit Economics\n"
            f"- **Revenue Model:** {revenue}\n"
            f"- **Pricing Strategy:** Offer a low-friction 30-day pilot (or freemium tier) converting to a recurring monthly/annual INR plan with target Gross Margin > 55% (software) or > 35% (hardware+SaaS).\n"
            f"- **Key Metrics to Track:** Monthly Active Users (MAU), Pilot-to-Paid Conversion %, Customer Acquisition Cost (CAC), and 90-day Retention.\n\n"
            f"### 2. Non-Dilutive Grant & Seed Funding Pathways\n"
            f"- **High-Fit Schemes for {domain}:** {bm['grants']}\n"
            f"- **SAKEC TBI Support:** Pre-Incubation workspace, faculty/industry mentorship, DPIIT Startup India recognition guidance, and investor pitch preparation.\n\n"
            f"### 3. Recommended 6-Month Pre-Incubation Budget Split\n"
            f"- 45% Prototype/Cloud/BOM | 20% Customer Pilot & Field Testing | 20% IPR / Legal / Incorporation | 15% Contingency & Certification."
        )

    return (
        f"### 1. Pre-Incubation Readiness Verdict\n"
        f"- **Overall Feasibility Score:** {feasibility['total_score']}/100 (**{feasibility['readiness_tier']}**)\n"
        f"- **Panel Guidance:** {feasibility['recommendation']}\n\n"
        f"### 2. Recommended 10-Slide SAKEC TBI Pre-Incubation Pitch Outline\n"
        f"1. Cover & One-Line Vision (`{title}`) | 2. Validated Problem & User Pain | 3. Proposed Solution & Live Demo/Prototype | 4. Market Size (India TAM/SAM/SOM) | 5. Competitive Matrix & Moat | 6. Technical Architecture & TRL Roadmap | 7. Business Model & INR Pricing | 8. Customer Discovery / Early Traction | 9. Team & Mentor Advisors | 10. 6-Month Pre-Incubation Milestones & Ask.\n\n"
        f"### 3. Immediate Next Actions for Induction\n"
        f"- Request 1 **College Faculty Mentor** (technical/lab validation) and 1 **Industry Mentor** (GTM/commercialization) from the Mentor Hub.\n"
        f"- Upload a 2-minute prototype/concept video link and submit your **Pre-Incubation Application** so the Faculty Incharge can induct `{title}` into the main SAKEC TBI portfolio."
    )


def run_ai_stage_analysis(idea: dict, stage_id: str, custom_question: str = "", ai_config: dict = None, prompt_override: str = "", client_live_text: str = "", client_live_mode: str = "") -> dict:
    """Execute a guided AI Market Research / Feasibility stage using user BYOK key, server key, or Built-in Engine."""
    prompt_info = build_stage_prompt(idea, stage_id)
    full_prompt = prompt_override.strip() if (prompt_override and prompt_override.strip()) else prompt_info["prompt"]
    if custom_question and custom_question.strip():
        full_prompt += f"\n\nAdditional Student Question:\n{custom_question.strip()}"

    feasibility = compute_feasibility_score(idea)
    if client_live_text and client_live_text.strip():
        live_text, live_mode, live_err = client_live_text.strip(), (client_live_mode or "Live Browser AI"), ""
    else:
        live_text, live_mode, live_err = call_live_llm(full_prompt, ai_config)

    api_warning = ""
    if live_text:
        mode = live_mode
        analysis_md = live_text
    else:
        mode = "SAKEC Built-in AI Feasibility & Research Engine"
        if live_err:
            api_warning = f"Live API Note ({live_err}) — showing Built-in SAKEC AI Engine analysis below."
        analysis_md = _generate_heuristic_stage_report(idea, stage_id, feasibility)
        if custom_question and custom_question.strip():
            analysis_md += (
                f"\n\n### Response to Your Specific Question\n"
                f"> *{custom_question.strip()}*\n\n"
                f"- **Actionable Guidance:** Break this question into a testable 14-day experiment with at least 5 target users or a domain mentor in `{idea.get('domain_theme', 'your domain')}`. "
                f"Document quantitative evidence (time saved, cost reduced, or willingness to pay in INR) and attach it to your Progress Log before Pre-Incubation evaluation."
            )

    return {
        "stage_id": prompt_info["stage_id"],
        "step_number": prompt_info["step_number"],
        "stage_title": prompt_info["title"],
        "framework": prompt_info["framework"],
        "deliverable": prompt_info["deliverable"],
        "prompt_used": full_prompt,
        "ai_mode": mode,
        "api_warning": api_warning,
        "analysis_markdown": analysis_md,
        "feasibility": feasibility,
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }
