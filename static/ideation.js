/* SAKEC TBI & E&I Cell — AI Ideation & Pre-Incubation Hub Client Logic
   Zero external dependencies. Talks to `/api/ideation/*`.
   Developed by Dr. Rohan Appasaheb Borgalli */

const STATE = {
  token: localStorage.getItem("sakec_ideation_token") || "",
  user: null,
  meta: null,
  dashboard: null,
  ideas: [],
  mentors: [],
  mentorRequests: [],
  currentPrompts: [],
  selectedStageId: "stage_1_problem",
};

function esc(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => el.classList.add("hidden"), 3400);
}

async function api(path, opts = {}) {
  const headers = Object.assign({ "Content-Type": "application/json" }, opts.headers || {});
  if (STATE.token) headers["Authorization"] = "Bearer " + STATE.token;
  const res = await fetch(path, Object.assign({}, opts, { headers }));
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

function isAdmin() {
  return STATE.user && ["admin", "faculty_incharge", "authority"].includes(STATE.user.role);
}

function switchAuthTab(tab) {
  document.getElementById("tabLoginBtn").classList.toggle("active", tab === "login");
  document.getElementById("tabRegisterBtn").classList.toggle("active", tab === "register");
  document.getElementById("loginForm").classList.toggle("hidden", tab !== "login");
  document.getElementById("registerForm").classList.toggle("hidden", tab !== "register");
  document.getElementById("authError").textContent = "";
}

async function loadMeta() {
  STATE.meta = await api("/api/ideation/meta");
  const fillSelect = (id, list) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.innerHTML = list.map((x) => `<option value="${esc(x)}">${esc(x)}</option>`).join("");
  };
  fillSelect("regDept", STATE.meta.departments);
  fillSelect("ideaDept", STATE.meta.departments);
  fillSelect("ideaDomain", STATE.meta.domain_themes);
  fillSelect("ideaType", STATE.meta.innovation_types);

  const trlOpts = Object.entries(STATE.meta.trl_definitions)
    .map(([k, v]) => `<option value="${k}" ${k === "2" ? "selected" : ""}>${esc(v)}</option>`)
    .join("");
  document.getElementById("ideaTrl").innerHTML = trlOpts;
  document.getElementById("progTrl").innerHTML = trlOpts;

  loadSavedAiConfig();
}

async function handleLogin(ev) {
  ev.preventDefault();
  document.getElementById("authError").textContent = "";
  try {
    const res = await api("/api/ideation/login", {
      method: "POST",
      body: JSON.stringify({
        username: document.getElementById("loginUsername").value.trim(),
        password: document.getElementById("loginPassword").value,
      }),
    });
    STATE.token = res.token;
    STATE.user = res.user;
    localStorage.setItem("sakec_ideation_token", STATE.token);
    enterApp();
  } catch (err) {
    document.getElementById("authError").textContent = err.message;
  }
}

async function handleRegister(ev) {
  ev.preventDefault();
  document.getElementById("authError").textContent = "";
  try {
    const res = await api("/api/ideation/register", {
      method: "POST",
      body: JSON.stringify({
        full_name: document.getElementById("regName").value.trim(),
        email: document.getElementById("regEmail").value.trim(),
        department: document.getElementById("regDept").value,
        prn: document.getElementById("regPrn").value.trim(),
        academic_year_study: document.getElementById("regYear").value,
        phone: document.getElementById("regPhone").value.trim(),
        username: document.getElementById("regUsername").value.trim(),
        password: document.getElementById("regPassword").value,
      }),
    });
    STATE.token = res.token;
    STATE.user = res.user;
    localStorage.setItem("sakec_ideation_token", STATE.token);
    showToast("Student account created! Welcome to SAKEC AI Ideation Hub.");
    enterApp();
  } catch (err) {
    document.getElementById("authError").textContent = err.message;
  }
}

function logout() {
  STATE.token = "";
  STATE.user = null;
  localStorage.removeItem("sakec_ideation_token");
  document.getElementById("appShell").classList.add("hidden");
  document.getElementById("authScreen").classList.remove("hidden");
}

function switchTab(tabId) {
  document.querySelectorAll(".nav-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tabId);
  });
  ["overview", "ideas", "ai", "mentors", "preinc", "report"].forEach((id) => {
    document.getElementById("tab-" + id).classList.toggle("hidden", id !== tabId);
  });
  if (tabId === "ai") loadAiStudioForIdea();
  if (tabId === "preinc") loadProgressLogs();
}

async function enterApp() {
  document.getElementById("authScreen").classList.add("hidden");
  document.getElementById("appShell").classList.remove("hidden");
  const roleLabel = isAdmin() ? "Faculty Incharge / Admin" : "Student Innovator";
  document.getElementById("userPill").textContent = `${STATE.user.full_name} (${roleLabel})`;
  document.getElementById("adminMentorCard")?.classList.toggle("hidden", !isAdmin());
  document.getElementById("mentorAdminCol")?.classList.toggle("hidden", !isAdmin());
  await refreshAll();
}

async function refreshAll() {
  try {
    const [dash, ideasRes, mentorsRes, reqsRes] = await Promise.all([
      api("/api/ideation/dashboard"),
      api("/api/ideation/ideas"),
      api("/api/ideation/mentors"),
      api("/api/ideation/mentor-requests"),
    ]);
    STATE.dashboard = dash;
    STATE.ideas = ideasRes.ideas || [];
    STATE.mentors = mentorsRes.mentors || [];
    STATE.mentorRequests = reqsRes.requests || [];

    renderOverview();
    renderIdeasTables();
    populateIdeaDropdowns();
    renderMentorsTable();
    renderMentorRequests();
    renderPreIncQueue();
    renderReportSummary();
  } catch (err) {
    showToast("Error loading data: " + err.message);
  }
}

function statusBadge(idea) {
  if (idea.linked_startup_id) return `<span class="badge badge-green">Live in Main TBI (#${idea.linked_startup_id})</span>`;
  if (idea.status === "Pre-Incubation Applied") return `<span class="badge badge-gold">Pre-Incubation Applied</span>`;
  if (idea.status === "Mentor Assigned") return `<span class="badge badge-navy">Mentor Assigned</span>`;
  if (idea.status === "AI Evaluated") return `<span class="badge badge-navy">AI Evaluated</span>`;
  return `<span class="badge badge-warn">${esc(idea.status || "Draft")}</span>`;
}

function renderOverview() {
  const s = STATE.dashboard.summary;
  document.getElementById("overviewKpis").innerHTML = `
    <div class="kpi-card"><div class="kpi-val">${s.total_ideas}</div><div class="kpi-lbl">Structured Ideas</div></div>
    <div class="kpi-card"><div class="kpi-val">${s.avg_feasibility_score}/100</div><div class="kpi-lbl">Avg. AI Feasibility Score</div></div>
    <div class="kpi-card"><div class="kpi-val">${s.ai_research_runs}</div><div class="kpi-lbl">AI Research Runs</div></div>
    <div class="kpi-card"><div class="kpi-val">${s.active_mentors}</div><div class="kpi-lbl">College &amp; Industry Mentors</div></div>
    <div class="kpi-card"><div class="kpi-val">${s.synced_to_main_tbi}</div><div class="kpi-lbl">Inducted to Main SAKEC TBI</div></div>
  `;
  const syncBadge = document.getElementById("tbiSyncBadge");
  syncBadge.textContent = s.main_tbi_connected
    ? "Connected to Main SAKEC TBI DB"
    : "Standalone Mode (Set SAKEC_DB_PATH to sync)";

  const depts = Object.entries(STATE.dashboard.department_breakdown || {});
  document.getElementById("deptBreakdown").innerHTML = depts.length
    ? depts
        .map(
          ([d, cnt]) =>
            `<div class="score-bar-row">
              <div class="score-bar-top"><span>${esc(d)}</span><span>${cnt} idea(s)</span></div>
              <div class="score-track"><div class="score-fill" style="width:${Math.min(100, cnt * 25)}%"></div></div>
            </div>`
        )
        .join("")
    : `<p style="color:var(--muted);font-size:13px;">Submit your first idea to see department &amp; TRL analytics.</p>`;

  const rows = STATE.ideas.slice(0, 8);
  document.getElementById("overviewIdeasTable").innerHTML = rows.length
    ? rows
        .map(
          (i) => `<tr>
            <td><code>${esc(i.idea_code)}</code></td>
            <td><strong>${esc(i.title)}</strong><br><small style="color:var(--muted);">${esc(i.domain_theme)}</small></td>
            <td>${esc(i.student_name)}<br><small style="color:var(--muted);">${esc(i.department)}</small></td>
            <td>TRL ${i.trl_level}</td>
            <td><strong>${i.feasibility_score}/100</strong></td>
            <td>${statusBadge(i)}</td>
            <td><button class="btn btn-outline btn-sm" onclick="openAiForIdea(${i.id})">AI Studio</button></td>
          </tr>`
        )
        .join("")
    : `<tr><td colspan="7" style="color:var(--muted);">No ideas submitted yet.</td></tr>`;
}

function renderIdeasTables() {
  document.getElementById("allIdeasTable").innerHTML = STATE.ideas.length
    ? STATE.ideas
        .map(
          (i) => `<tr>
            <td><code>${esc(i.idea_code)}</code></td>
            <td><strong>${esc(i.title)}</strong><br><small style="color:var(--muted);">${esc(i.tagline || i.problem_statement.slice(0, 80))}</small></td>
            <td>${esc(i.domain_theme)}</td>
            <td>TRL ${i.trl_level}</td>
            <td><strong>${i.feasibility_score}/100</strong></td>
            <td>${esc(i.ip_potential)}</td>
            <td>${statusBadge(i)}</td>
            <td style="white-space:nowrap;">
              <button class="btn btn-primary btn-sm" onclick="openAiForIdea(${i.id})">AI Studio</button>
              ${isAdmin() ? `<button class="btn btn-outline btn-sm" style="color:#b91c1c;border-color:#fca5a5;margin-left:4px;" onclick="deleteIdea(${i.id}, '${esc(i.idea_code)}')">Delete</button>` : ""}
            </td>
          </tr>`
        )
        .join("")
    : `<tr><td colspan="8" style="color:var(--muted);">No ideas yet. Fill the form above to submit your first idea.</td></tr>`;
}

function populateIdeaDropdowns() {
  const opts = STATE.ideas
    .map((i) => `<option value="${i.id}">[${esc(i.idea_code)}] ${esc(i.title)}</option>`)
    .join("");
  ["aiIdeaSelect", "mrIdeaSelect", "preIncIdeaSelect", "progIdeaSelect"].forEach((id) => {
    const el = document.getElementById(id);
    if (!el) return;
    const prev = el.value;
    el.innerHTML = opts || `<option value="">No ideas submitted yet</option>`;
    if (prev && STATE.ideas.some((x) => String(x.id) === String(prev))) el.value = prev;
  });

  const mSel = document.getElementById("mrMentorSelect");
  if (mSel) {
    mSel.innerHTML = STATE.mentors
      .map((m) => `<option value="${m.id}">[${esc(m.mentor_type)}] ${esc(m.full_name)} — ${esc(m.department_or_sector)}</option>`)
      .join("");
  }
}

async function handleCreateIdea(ev) {
  ev.preventDefault();
  const teamRaw = document.getElementById("ideaTeam").value.trim();
  const teamArr = [{ name: STATE.user.full_name, role: "Team Lead", dept: STATE.user.department || "" }];
  if (teamRaw) {
    teamRaw.split(",").forEach((n) => {
      if (n.trim()) teamArr.push({ name: n.trim(), role: "Co-Founder / Member", dept: document.getElementById("ideaDept").value });
    });
  }
  try {
    const res = await api("/api/ideation/ideas", {
      method: "POST",
      body: JSON.stringify({
        title: document.getElementById("ideaTitle").value.trim(),
        tagline: document.getElementById("ideaTagline").value.trim(),
        department: document.getElementById("ideaDept").value,
        domain_theme: document.getElementById("ideaDomain").value,
        innovation_type: document.getElementById("ideaType").value,
        developed_as: document.getElementById("ideaDevAs").value,
        trl_level: Number(document.getElementById("ideaTrl").value),
        ip_potential: document.getElementById("ideaIp").value,
        problem_statement: document.getElementById("ideaProblem").value.trim(),
        proposed_solution: document.getElementById("ideaSolution").value.trim(),
        uniqueness: document.getElementById("ideaUniqueness").value.trim(),
        target_customers: document.getElementById("ideaCustomers").value.trim(),
        competitors: document.getElementById("ideaCompetitors").value.trim(),
        revenue_model: document.getElementById("ideaRevenue").value.trim(),
        video_prototype_url: document.getElementById("ideaVideo").value.trim(),
        team_members: teamArr,
      }),
    });
    document.getElementById("ideaForm").reset();
    showToast(`Idea saved (${res.idea.idea_code})! Initial Feasibility Score: ${res.feasibility.total_score}/100`);
    await refreshAll();
    openAiForIdea(res.idea.id);
  } catch (err) {
    showToast("Error: " + err.message);
  }
}

function openAiForIdea(ideaId) {
  document.getElementById("aiIdeaSelect").value = String(ideaId);
  switchTab("ai");
}

async function loadAiStudioForIdea() {
  const ideaId = document.getElementById("aiIdeaSelect").value;
  if (!ideaId) return;
  try {
    const data = await api(`/api/ideation/ideas/${ideaId}/prompts`);
    STATE.currentPrompts = data.prompts || [];
    renderStageCards();
    renderFeasibility(data.feasibility);
    renderAiHistory(data.sessions || []);
    selectStage(STATE.selectedStageId);
  } catch (err) {
    showToast("Error loading AI Studio: " + err.message);
  }
}

function renderStageCards() {
  document.getElementById("stageCards").innerHTML = STATE.currentPrompts
    .map(
      (s) => `<div class="stage-card ${s.stage_id === STATE.selectedStageId ? "active" : ""}" onclick="selectStage('${s.stage_id}')">
        <div class="stage-num">Stage ${s.step_number} • ${esc(s.framework)}</div>
        <div class="stage-title">${esc(s.title)}</div>
        <div class="stage-sub">${esc(s.subtitle)}</div>
      </div>`
    )
    .join("");
}

const AI_DEFAULT_MODELS = {
  gemini: "gemini-2.5-flash",
  openai: "gpt-4o-mini",
  groq: "llama-3.3-70b-versatile",
  openrouter: "google/gemini-2.0-flash-exp:free",
  custom: "gpt-4o-mini",
  builtin: "sakec-heuristic-v1",
};

function getAiConfig() {
  try {
    return JSON.parse(localStorage.getItem("sakec_ideation_ai_cfg") || "{}") || {};
  } catch (e) {
    return {};
  }
}

function loadSavedAiConfig() {
  const cfg = getAiConfig();
  const prov = cfg.provider || "gemini";
  const provEl = document.getElementById("aiProviderSelect");
  if (!provEl) return;
  provEl.value = prov;
  document.getElementById("aiModelInput").value = cfg.model || AI_DEFAULT_MODELS[prov] || "gemini-2.5-flash";
  document.getElementById("aiApiKeyInput").value = cfg.api_key || "";
  document.getElementById("aiBaseUrlInput").value = cfg.base_url || "";
  document.getElementById("aiBaseUrlField").classList.toggle("hidden", prov !== "custom");
  updateAiModeBadge();
}

function onAiProviderChange() {
  const prov = document.getElementById("aiProviderSelect").value;
  document.getElementById("aiModelInput").value = AI_DEFAULT_MODELS[prov] || "";
  document.getElementById("aiBaseUrlField").classList.toggle("hidden", prov !== "custom");
  document.getElementById("aiTestStatus").textContent = "";
}

function updateAiModeBadge() {
  const cfg = getAiConfig();
  const badge = document.getElementById("aiModeBadge");
  if (!badge) return;
  if (cfg.api_key && cfg.provider !== "builtin") {
    badge.textContent = `Live BYOK: ${(cfg.provider || "gemini").toUpperCase()} (${cfg.model || "default"})`;
    badge.className = "badge badge-green";
  } else if (STATE.meta && STATE.meta.gemini_live_enabled) {
    badge.textContent = "Server Gemini Live AI Connected";
    badge.className = "badge badge-green";
  } else {
    badge.textContent = "Built-in AI Engine (Add API Key for Live LLM)";
    badge.className = "badge badge-navy";
  }
}

function saveAiConfig() {
  const cfg = {
    provider: document.getElementById("aiProviderSelect").value,
    model: document.getElementById("aiModelInput").value.trim(),
    api_key: document.getElementById("aiApiKeyInput").value.trim(),
    base_url: document.getElementById("aiBaseUrlInput").value.trim(),
  };
  localStorage.setItem("sakec_ideation_ai_cfg", JSON.stringify(cfg));
  updateAiModeBadge();
  document.getElementById("aiTestStatus").textContent = "Saved in browser!";
  showToast("AI API configuration saved locally in your browser.");
}

function clearAiConfig() {
  localStorage.removeItem("sakec_ideation_ai_cfg");
  document.getElementById("aiApiKeyInput").value = "";
  document.getElementById("aiBaseUrlInput").value = "";
  document.getElementById("aiTestStatus").textContent = "API key cleared.";
  updateAiModeBadge();
  showToast("Cleared saved API key. Using Built-in SAKEC Engine.");
}

async function callBrowserDirectAI(promptText, cfg) {
  const prov = (cfg.provider || "gemini").toLowerCase();
  const key = (cfg.api_key || "").trim();
  if (!key || prov === "builtin") return null;

  if (prov === "gemini") {
    async function discoverGeminiModels() {
      try {
        const mr = await fetch(`https://generativelanguage.googleapis.com/v1beta/models?key=${encodeURIComponent(key)}`);
        if (!mr.ok) return [];
        const mdata = await mr.json().catch(() => ({}));
        const skip = /embed|imagen|veo|tts|audio|robotics|aqa|bisociat|vision/i;
        const ids = (mdata.models || [])
          .filter((m) => (m.supportedGenerationMethods || []).includes("generateContent"))
          .map((m) => (m.name || "").replace(/^models\//, ""))
          .filter((id) => id && /^gemini-/i.test(id) && !skip.test(id));
        // Prefer latest flash models first (highest version number)
        ids.sort((a, b) => {
          const isFlashA = /flash/i.test(a) ? 0 : 1;
          const isFlashB = /flash/i.test(b) ? 0 : 1;
          if (isFlashA !== isFlashB) return isFlashA - isFlashB;
          return b.localeCompare(a, undefined, { numeric: true });
        });
        return ids.slice(0, 6);
      } catch (e) {
        return [];
      }
    }

    let models = [cfg.model || "gemini-2.5-flash"].filter(Boolean);
    let discovered = false;
    let lastErr = "";

    for (let idx = 0; idx < models.length; idx++) {
      const mdl = models[idx].replace(/^models\//, "");
      const url = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(mdl)}:generateContent?key=${encodeURIComponent(key)}`;
      const r = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          contents: [{ parts: [{ text: promptText }] }],
          generationConfig: { temperature: 0.45, maxOutputTokens: 2048 },
        }),
      });
      const data = await r.json().catch(() => ({}));
      if (r.ok && data.candidates?.[0]?.content?.parts) {
        const txt = data.candidates[0].content.parts.map((p) => p.text || "").join("\n").trim();
        if (txt) {
          const modelInp = document.getElementById("aiModelInput");
          if (modelInp && modelInp.value.trim() !== mdl) {
            modelInp.value = mdl;
            const saved = getAiConfig();
            saved.model = mdl;
            localStorage.setItem("sakec_ideation_ai_cfg", JSON.stringify(saved));
            updateAiModeBadge();
          }
          return { text: txt, mode: `Google Gemini Direct (${mdl})` };
        }
      }
      lastErr = data.error?.message || `HTTP ${r.status}`;
      if (lastErr.includes("API_KEY_INVALID") || /free tier is not available/i.test(lastErr)) break;

      if (!discovered && (r.status === 404 || r.status === 400 || r.status === 429 || /no longer available|not found|not supported/i.test(lastErr))) {
        discovered = true;
        // If Google's error message explicitly suggests a newer model (e.g. models/gemini-3.8-flash), try it first!
        const sug = lastErr.match(/models\/(gemini-[a-z0-9.-]+)/i);
        if (sug && sug[1] && !models.includes(sug[1])) models.push(sug[1]);
        const liveIds = await discoverGeminiModels();
        for (const lid of liveIds) {
          if (!models.includes(lid)) models.push(lid);
        }
      }
    }
    throw new Error(`Gemini: ${lastErr}`);
  }

  const endpoints = {
    openai: "https://api.openai.com/v1/chat/completions",
    groq: "https://api.groq.com/openai/v1/chat/completions",
    openrouter: "https://openrouter.ai/api/v1/chat/completions",
    custom: (cfg.base_url || "").trim(),
  };
  let url = endpoints[prov];
  if (!url) throw new Error("Missing endpoint URL.");
  if (!url.endsWith("/chat/completions") && !url.endsWith("/completions")) {
    url = url.replace(/\/+$/, "") + "/chat/completions";
  }
  // Helper: discover live chat models enabled on this API key via GET /models
  async function discoverLiveModels() {
    try {
      const modelsUrl = url.replace(/\/chat\/completions$/i, "/models").replace(/\/completions$/i, "/models");
      const mr = await fetch(modelsUrl, { headers: { "Authorization": `Bearer ${key}` } });
      if (!mr.ok) return [];
      const mdata = await mr.json().catch(() => ({}));
      const skip = /whisper|tts|playai|guard|embed|moderation|audio|vision-preview|orpheus|safeguard/i;
      const ids = (mdata.data || [])
        .map((m) => m.id)
        .filter((id) => id && !skip.test(id));
      // Prefer strong general-purpose instruct/chat models first
      ids.sort((a, b) => {
        const score = (x) =>
          (/llama-3\.3|gpt-oss-120b|qwen|kimi|llama-4|deepseek/i.test(x) ? 0 :
           /llama|mixtral|gemma|gpt-oss/i.test(x) ? 1 : 2);
        return score(a) - score(b);
      });
      return ids.slice(0, 6);
    } catch (e) {
      return [];
    }
  }

  let models = [cfg.model || AI_DEFAULT_MODELS[prov] || "gpt-4o-mini"].filter(Boolean);
  let discovered = false;
  let lastErr = "";

  for (let idx = 0; idx < models.length; idx++) {
    const mdl = models[idx];
    const r = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${key}`,
      },
      body: JSON.stringify({
        model: mdl,
        messages: [
          { role: "system", content: "You are an expert Indian Startup Mentor and TBI Evaluator at SAKEC TBI. Give structured, actionable Markdown answers." },
          { role: "user", content: promptText },
        ],
        temperature: 0.45,
        max_tokens: 1800,
      }),
    });
    const data = await r.json().catch(() => ({}));
    if (r.ok && data.choices?.[0]?.message?.content) {
      // Save the discovered working model back into UI & localStorage so future calls are instant
      const modelInp = document.getElementById("aiModelInput");
      if (modelInp && modelInp.value.trim() !== mdl) {
        modelInp.value = mdl;
        const saved = getAiConfig();
        saved.model = mdl;
        localStorage.setItem("sakec_ideation_ai_cfg", JSON.stringify(saved));
        updateAiModeBadge();
      }
      return { text: data.choices[0].message.content.trim(), mode: `${prov.toUpperCase()} Direct (${mdl})` };
    }
    lastErr = data.error?.message || `HTTP ${r.status}`;
    if (r.status === 401 || /no credits|insufficient_quota|billing/i.test(lastErr)) break;

    // If model does not exist / decommissioned / access denied, auto-discover live models on this key once
    if (!discovered && (r.status === 404 || r.status === 400 || /does not exist|not found|decommissioned|not have access/i.test(lastErr))) {
      discovered = true;
      const liveIds = await discoverLiveModels();
      for (const lid of liveIds) {
        if (!models.includes(lid)) models.push(lid);
      }
    }
  }
  throw new Error(`${prov.toUpperCase()}: ${lastErr}`);
}

async function testAiConfig() {
  saveAiConfig();
  const cfg = getAiConfig();
  const statusEl = document.getElementById("aiTestStatus");
  const btn = document.getElementById("testAiBtn");
  btn.disabled = true;
  statusEl.textContent = "Testing live AI connection (direct from browser)...";
  statusEl.style.color = "var(--muted)";
  try {
    if (cfg.api_key && cfg.provider !== "builtin") {
      try {
        const direct = await callBrowserDirectAI("Reply in 5 words confirming SAKEC TBI AI connection.", cfg);
        if (direct && direct.text) {
          statusEl.textContent = `Connected! (${direct.mode})`;
          statusEl.style.color = "var(--success)";
          showToast(`Live AI connected: ${direct.mode}`);
          return;
        }
      } catch (directErr) {
        // Only fall back to server proxy on network/CORS error, otherwise surface exact provider message
        if (!String(directErr.message || "").includes("Failed to fetch")) {
          throw directErr;
        }
      }
    }
    const res = await api("/api/ideation/ai-test", {
      method: "POST",
      body: JSON.stringify({ ai_config: cfg }),
    });
    statusEl.textContent = `Connected! (${res.mode})`;
    statusEl.style.color = "var(--success)";
    showToast(`Live AI connected: ${res.mode}`);
  } catch (err) {
    statusEl.textContent = `Failed: ${err.message}`;
    statusEl.style.color = "var(--danger)";
    showToast("Connection test failed: " + err.message);
  } finally {
    btn.disabled = false;
  }
}

function renderSimpleMarkdown(md) {
  let out = esc(md || "");
  out = out.replace(/^###\s+(.+)$/gm, '<h4 style="color:var(--navy);margin:12px 0 4px;">$1</h4>');
  out = out.replace(/^##\s+(.+)$/gm, '<h3 style="color:var(--navy);margin:14px 0 6px;">$1</h3>');
  out = out.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
  out = out.replace(/`([^`]+)`/g, '<code style="background:#e2e8f0;padding:1px 4px;border-radius:4px;">$1</code>');
  return out;
}

function selectStage(stageId) {
  STATE.selectedStageId = stageId;
  renderStageCards();
  const st = STATE.currentPrompts.find((x) => x.stage_id === stageId) || STATE.currentPrompts[0];
  if (st) {
    document.getElementById("activePromptBox").value = st.prompt;
  }
}

function copyActivePrompt() {
  const txt = document.getElementById("activePromptBox").value;
  navigator.clipboard?.writeText(txt);
  showToast("Guided prompt copied to clipboard!");
}

function renderFeasibility(f) {
  if (!f) return;
  document.getElementById("feasTotalScore").textContent = f.total_score;
  document.getElementById("feasTierBadge").textContent = f.readiness_tier;
  document.getElementById("feasRecommendation").textContent = `${f.trl_label}. ${f.recommendation}`;
  document.getElementById("feasBars").innerHTML = (f.dimensions || [])
    .map((d) => {
      const pct = Math.round((d.score / d.max) * 100);
      return `<div class="score-bar-row">
        <div class="score-bar-top"><span>${esc(d.name)}</span><span>${d.score} / ${d.max}</span></div>
        <div class="score-track"><div class="score-fill" style="width:${pct}%"></div></div>
      </div>`;
    })
    .join("");
}

async function runSelectedAiStage() {
  const ideaId = document.getElementById("aiIdeaSelect").value;
  if (!ideaId) return showToast("Submit or select an idea first.");
  // Auto-save current inputs from the API key bar so users don't even have to click Save first
  const curKey = (document.getElementById("aiApiKeyInput")?.value || "").trim();
  const cfg = {
    provider: document.getElementById("aiProviderSelect")?.value || "gemini",
    model: (document.getElementById("aiModelInput")?.value || "").trim(),
    api_key: curKey,
    base_url: (document.getElementById("aiBaseUrlInput")?.value || "").trim(),
  };
  if (curKey || cfg.provider === "builtin") {
    localStorage.setItem("sakec_ideation_ai_cfg", JSON.stringify(cfg));
    updateAiModeBadge();
  }

  const btn = document.getElementById("runAiBtn");
  btn.disabled = true;
  btn.textContent = curKey ? "Calling Live AI..." : "Running AI Research...";
  try {
    const customQ = document.getElementById("aiCustomQuestion").value.trim();
    const promptTxt = document.getElementById("activePromptBox").value.trim();
    const fullPrompt = customQ ? `${promptTxt}\n\nAdditional Student Question:\n${customQ}` : promptTxt;
    let clientLiveText = "";
    let clientLiveMode = "";
    let directErrMsg = "";

    if (curKey && cfg.provider !== "builtin") {
      try {
        const direct = await callBrowserDirectAI(fullPrompt, cfg);
        if (direct && direct.text) {
          clientLiveText = direct.text;
          clientLiveMode = direct.mode;
        }
      } catch (de) {
        directErrMsg = de.message || String(de);
      }
    }

    const res = await api(`/api/ideation/ideas/${ideaId}/ai-evaluate`, {
      method: "POST",
      body: JSON.stringify({
        stage_id: STATE.selectedStageId,
        custom_question: customQ,
        prompt_override: promptTxt,
        ai_config: clientLiveText ? { provider: "builtin" } : cfg,
        client_live_text: clientLiveText,
        client_live_mode: clientLiveMode,
      }),
    });
    if (!clientLiveText && directErrMsg && !res.api_warning) {
      res.api_warning = directErrMsg;
    }
    document.getElementById("aiOutputMeta").textContent = `${res.stage_title} • ${res.ai_mode}`;
    const warnHtml = res.api_warning
      ? `<div style="background:#fef3c7;color:#92400e;padding:8px 10px;border-radius:6px;margin-bottom:10px;font-size:12.5px;"><strong>Note:</strong> ${esc(res.api_warning)}</div>`
      : "";
    document.getElementById("aiOutputBox").innerHTML = warnHtml + renderSimpleMarkdown(res.analysis_markdown);
    renderFeasibility(res.feasibility);
    showToast(`AI ${res.stage_title} complete (${res.ai_mode})!`);
    await refreshAll();
    await loadAiStudioForIdea();
  } catch (err) {
    showToast("AI Error: " + err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Run Prompt with AI";
  }
}

function renderAiHistory(sessions) {
  const box = document.getElementById("aiHistoryList");
  if (!sessions.length) {
    box.innerHTML = "No saved AI research sessions yet for this idea.";
    return;
  }
  box.innerHTML = sessions
    .map(
      (s) => `<details style="margin-bottom:8px;border:1px solid var(--border);border-radius:7px;padding:10px;background:#fff;">
        <summary style="cursor:pointer;font-weight:600;color:var(--navy);">
          ${esc(s.stage_title)} — Score: ${s.feasibility_score}/100 <small style="color:var(--muted);">(${esc(s.ai_mode)}, ${esc(s.created_at.slice(0, 10))})</small>
        </summary>
        <div class="ai-output" style="margin-top:8px;">${esc(s.analysis_markdown)}</div>
      </details>`
    )
    .join("");
}

function renderMentorsTable() {
  const f = document.getElementById("mentorTypeFilter").value;
  const list = STATE.mentors.filter((m) => f === "ALL" || m.mentor_type === f);
  document.getElementById("mentorsTable").innerHTML = list
    .map(
      (m) => `<tr>
        <td><strong>${esc(m.full_name)}</strong><br><small style="color:var(--muted);">${esc(m.designation)} • ${esc(m.organization)}</small><br><small style="color:var(--muted);">${esc(m.email)}</small></td>
        <td><span class="badge ${m.mentor_type === "Industry Mentor" ? "badge-gold" : "badge-navy"}">${esc(m.mentor_type)}</span></td>
        <td style="font-size:12px;">${esc(m.expertise_areas)}</td>
        <td style="font-size:12px;">${esc(m.availability)}</td>
        ${isAdmin() ? `<td style="white-space:nowrap;">
          <button class="btn btn-outline btn-sm" onclick="startEditMentor(${m.id})">Edit</button>
          <button class="btn btn-outline btn-sm" style="color:#b91c1c;border-color:#fca5a5;margin-left:4px;" onclick="deleteMentor(${m.id}, '${esc(m.full_name)}')">Delete</button>
        </td>` : ""}
      </tr>`
    )
    .join("");
}

function startEditMentor(mentorId) {
  const m = STATE.mentors.find((x) => x.id === mentorId);
  if (!m) return;
  document.getElementById("editMentorId").value = String(m.id);
  document.getElementById("mFullName").value = m.full_name || "";
  document.getElementById("mType").value = m.mentor_type || "College Faculty";
  document.getElementById("mOrg").value = m.organization || "";
  document.getElementById("mDesig").value = m.designation || "";
  document.getElementById("mSector").value = m.department_or_sector || "";
  document.getElementById("mEmail").value = m.email || "";
  document.getElementById("mAvail").value = m.availability || "";
  document.getElementById("mExpertise").value = m.expertise_areas || "";
  document.getElementById("mentorFormTitle").textContent = `Admin: Editing Mentor — ${m.full_name}`;
  document.getElementById("saveMentorBtn").textContent = "Save Mentor Changes";
  document.getElementById("cancelEditMentorBtn").classList.remove("hidden");
  document.getElementById("adminMentorCard").scrollIntoView({ behavior: "smooth" });
}

function resetMentorForm() {
  document.getElementById("adminMentorForm").reset();
  document.getElementById("editMentorId").value = "";
  document.getElementById("mentorFormTitle").textContent = "Admin: Add or Edit College / Industry Mentor";
  document.getElementById("saveMentorBtn").textContent = "+ Add Mentor to Directory";
  document.getElementById("cancelEditMentorBtn").classList.add("hidden");
}

async function handleSaveMentor(ev) {
  ev.preventDefault();
  const editId = document.getElementById("editMentorId").value.trim();
  const payload = {
    full_name: document.getElementById("mFullName").value.trim(),
    mentor_type: document.getElementById("mType").value,
    organization: document.getElementById("mOrg").value.trim(),
    designation: document.getElementById("mDesig").value.trim(),
    department_or_sector: document.getElementById("mSector").value.trim(),
    email: document.getElementById("mEmail").value.trim(),
    availability: document.getElementById("mAvail").value.trim() || "Open for Mentorship",
    expertise_areas: document.getElementById("mExpertise").value.trim(),
  };
  try {
    const endpoint = editId ? `/api/ideation/mentors/${editId}/update` : "/api/ideation/mentors";
    const res = await api(endpoint, { method: "POST", body: JSON.stringify(payload) });
    showToast(res.message || "Mentor saved!");
    resetMentorForm();
    await refreshAll();
  } catch (err) {
    showToast("Error: " + err.message);
  }
}

async function deleteMentor(mentorId, name) {
  if (!confirm(`Remove mentor "${name}" from the active SAKEC directory?`)) return;
  try {
    const res = await api(`/api/ideation/mentors/${mentorId}/delete`, { method: "POST", body: "{}" });
    showToast(res.message || "Mentor removed.");
    await refreshAll();
  } catch (err) {
    showToast("Error: " + err.message);
  }
}

async function deleteIdea(ideaId, code) {
  if (!confirm(`Permanently delete student idea ${code}? This cannot be undone.`)) return;
  try {
    const res = await api(`/api/ideation/ideas/${ideaId}/delete`, { method: "POST", body: "{}" });
    showToast(res.message || "Idea deleted.");
    await refreshAll();
  } catch (err) {
    showToast("Error: " + err.message);
  }
}

async function requestIdeaRevision(ideaId) {
  const remarks = prompt("Enter revision feedback for the student team:", "Please complete Stage 2 Market Research and refine your prototype demo before Pre-Incubation induction.");
  if (!remarks) return;
  try {
    const res = await api(`/api/ideation/ideas/${ideaId}/reject`, { method: "POST", body: JSON.stringify({ remarks }) });
    showToast(res.message || "Marked as Needs Revision.");
    await refreshAll();
  } catch (err) {
    showToast("Error: " + err.message);
  }
}

async function handleMentorRequest(ev) {
  ev.preventDefault();
  try {
    await api("/api/ideation/mentor-requests", {
      method: "POST",
      body: JSON.stringify({
        idea_id: Number(document.getElementById("mrIdeaSelect").value),
        mentor_id: Number(document.getElementById("mrMentorSelect").value),
        focus_area: document.getElementById("mrFocus").value,
        student_message: document.getElementById("mrMessage").value.trim(),
      }),
    });
    document.getElementById("mrMessage").value = "";
    showToast("Mentor guidance request submitted!");
    await refreshAll();
  } catch (err) {
    showToast("Error: " + err.message);
  }
}

function renderMentorRequests() {
  document.getElementById("mentorRequestsTable").innerHTML = STATE.mentorRequests.length
    ? STATE.mentorRequests
        .map(
          (r) => `<tr>
            <td><strong>${esc(r.idea_title)}</strong><br><small>${esc(r.idea_code)}</small></td>
            <td>${esc(r.mentor_name)}<br><small>${esc(r.mentor_type)}</small></td>
            <td>${esc(r.focus_area)}<br><small style="color:var(--muted);">${esc(r.student_message)}</small></td>
            <td><span class="badge ${r.status === "Session Completed" ? "badge-green" : "badge-warn"}">${esc(r.status)}</span></td>
            <td style="font-size:12px;">${esc(r.mentor_feedback || "Awaiting mentor review")}${r.action_items ? `<br><strong>Next:</strong> ${esc(r.action_items)}` : ""}</td>
            <td>${
              isAdmin()
                ? `<button class="btn btn-outline btn-sm" onclick="logMentorFeedback(${r.id})">Log Feedback</button>`
                : "—"
            }</td>
          </tr>`
        )
        .join("")
    : `<tr><td colspan="6" style="color:var(--muted);">No mentor requests yet.</td></tr>`;
}

async function logMentorFeedback(reqId) {
  const feedback = prompt("Enter Mentor Session Feedback / Evaluation:");
  if (!feedback) return;
  const actions = prompt("Enter Next Action Items for Student Team:", "Complete 15 user interviews and prepare Pre-Incubation pitch") || "";
  try {
    await api(`/api/ideation/mentor-requests/${reqId}`, {
      method: "PUT",
      body: JSON.stringify({
        status: "Session Completed",
        mentor_feedback: feedback,
        action_items: actions,
        readiness_rating: 4,
      }),
    });
    showToast("Mentor feedback recorded & synced!");
    await refreshAll();
  } catch (err) {
    showToast("Error: " + err.message);
  }
}

async function handleApplyPreInc(ev) {
  ev.preventDefault();
  const ideaId = document.getElementById("preIncIdeaSelect").value;
  if (!ideaId) return;
  try {
    const res = await api(`/api/ideation/ideas/${ideaId}/apply-preincubation`, {
      method: "POST",
      body: JSON.stringify({ statement_of_purpose: document.getElementById("preIncSop").value.trim() }),
    });
    document.getElementById("preIncSop").value = "";
    showToast(res.message);
    await refreshAll();
  } catch (err) {
    showToast("Error: " + err.message);
  }
}

async function promoteIdeaToTbi(ideaId) {
  if (!confirm("Approve this idea for SAKEC TBI Pre-Incubation and sync it directly into the main SAKEC TBI Platform?")) return;
  try {
    const res = await api(`/api/ideation/ideas/${ideaId}/promote`, { method: "POST", body: "{}" });
    showToast(res.message || res.reason || "Updated!");
    await refreshAll();
  } catch (err) {
    showToast("Error: " + err.message);
  }
}

function renderPreIncQueue() {
  document.getElementById("preIncQueueTable").innerHTML = STATE.ideas.length
    ? STATE.ideas
        .map(
          (i) => `<tr>
            <td><code>${esc(i.idea_code)}</code></td>
            <td><strong>${esc(i.title)}</strong></td>
            <td>${esc(i.student_name)}<br><small>${esc(i.department)}</small></td>
            <td><strong>${i.feasibility_score}/100</strong> (TRL ${i.trl_level})</td>
            <td>${statusBadge(i)}</td>
            <td>${i.linked_startup_id ? `<span class="badge badge-green">Synced TBI #${i.linked_startup_id}</span>` : "Not Yet Inducted"}</td>
            <td style="white-space:nowrap;">${
              isAdmin()
                ? `${!i.linked_startup_id ? `<button class="btn btn-success btn-sm" onclick="promoteIdeaToTbi(${i.id})">Approve &amp; Sync</button> <button class="btn btn-outline btn-sm" onclick="requestIdeaRevision(${i.id})">Revision</button> ` : `<span style="color:var(--success);font-size:12px;font-weight:600;margin-right:6px;">Active in Main TBI</span>`}<button class="btn btn-outline btn-sm" style="color:#b91c1c;border-color:#fca5a5;" onclick="deleteIdea(${i.id}, '${esc(i.idea_code)}')">Delete</button>`
                : i.linked_startup_id
                ? `<span style="color:var(--success);font-size:12px;font-weight:600;">Active in Main TBI</span>`
                : `<span style="color:var(--muted);font-size:12px;">Awaiting Incharge Review</span>`
            }</td>
          </tr>`
        )
        .join("")
    : `<tr><td colspan="7">No ideas in pipeline.</td></tr>`;
}

async function handleLogProgress(ev) {
  ev.preventDefault();
  const ideaId = document.getElementById("progIdeaSelect").value;
  if (!ideaId) return;
  try {
    const res = await api(`/api/ideation/ideas/${ideaId}/progress`, {
      method: "POST",
      body: JSON.stringify({
        milestone_title: document.getElementById("progTitle").value.trim(),
        trl_level: Number(document.getElementById("progTrl").value),
        stage_label: document.getElementById("progStage").value,
        active_users: Number(document.getElementById("progUsers").value || 0),
        evidence_url: document.getElementById("progEvidence").value.trim(),
        summary: document.getElementById("progSummary").value.trim(),
      }),
    });
    document.getElementById("progTitle").value = "";
    document.getElementById("progSummary").value = "";
    document.getElementById("progEvidence").value = "";
    showToast(res.message);
    await refreshAll();
    await loadProgressLogs();
  } catch (err) {
    showToast("Error: " + err.message);
  }
}

async function loadProgressLogs() {
  const ideaId = document.getElementById("progIdeaSelect").value;
  const box = document.getElementById("progressLogsBox");
  if (!ideaId) {
    box.textContent = "No idea selected.";
    return;
  }
  try {
    const res = await api(`/api/ideation/ideas/${ideaId}/progress`);
    const logs = res.progress_logs || [];
    box.innerHTML = logs.length
      ? logs
          .map(
            (l) => `<div style="border-left:3px solid var(--gold);padding:8px 12px;margin-bottom:10px;background:#f8fafc;border-radius:6px;">
              <strong>${esc(l.milestone_title)}</strong>
              <span class="badge badge-navy">TRL ${l.trl_level}</span>
              <span class="badge ${l.synced_to_tbi ? "badge-green" : "badge-warn"}">${l.synced_to_tbi ? "Synced to Main TBI" : "Ideation Hub"}</span>
              <div style="font-size:12.5px;color:#334155;margin-top:4px;">${esc(l.summary)}</div>
              <small style="color:var(--muted);">Logged by ${esc(l.logged_by)} on ${esc(l.created_at.slice(0, 10))} • Pilot Users: ${l.active_users}</small>
            </div>`
          )
          .join("")
      : "No progress milestones logged for this idea yet.";
  } catch (err) {
    box.textContent = "Could not load progress logs.";
  }
}

function renderReportSummary() {
  const s = STATE.dashboard.summary;
  document.getElementById("reportSummaryBox").innerHTML = `
    <div class="kpi-grid" style="margin-top:14px;">
      <div class="kpi-card"><div class="kpi-val">${s.total_ideas}</div><div class="kpi-lbl">Total Student Ideas</div></div>
      <div class="kpi-card"><div class="kpi-val">${s.avg_feasibility_score}/100</div><div class="kpi-lbl">Avg. Feasibility Score</div></div>
      <div class="kpi-card"><div class="kpi-val">${s.pre_incubation_pipeline}</div><div class="kpi-lbl">Pre-Incubation Applications</div></div>
      <div class="kpi-card"><div class="kpi-val">${s.synced_to_main_tbi}</div><div class="kpi-lbl">Synced to SAKEC TBI</div></div>
    </div>
  `;
}

function openOfficialReport() {
  window.open(`/api/ideation/report?token=${encodeURIComponent(STATE.token)}`, "_blank");
}

// Bootstrap
(async function init() {
  try {
    await loadMeta();
    if (STATE.token) {
      const me = await api("/api/ideation/me");
      STATE.user = me.user;
      enterApp();
    }
  } catch (e) {
    logout();
  }
})();