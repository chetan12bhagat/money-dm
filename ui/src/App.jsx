import { useState, useEffect, useRef, useCallback } from "react";
import OutreachPanel from "./OutreachPanel.jsx";

// ─── Icons (inline SVG) ───────────────────────────────────────────────────────
const Icon = ({ name, size = 18, className = "" }) => {
  const icons = {
    linkedin: <path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-2-2 2 2 0 0 0-2 2v7h-4v-7a6 6 0 0 1 6-6z M2 9h4v12H2z M4 6a2 2 0 1 0 0-4 2 2 0 0 0 0 4z" />,
    user: <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8z" />,
    search: <><circle cx="11" cy="11" r="8" /><path d="m21 21-4.35-4.35" /></>,
    play: <polygon points="5 3 19 12 5 21 5 3" />,
    stop: <rect x="3" y="3" width="18" height="18" rx="2" />,
    plus: <><line x1="12" y1="5" x2="12" y2="19" /><line x1="5" y1="12" x2="19" y2="12" /></>,
    trash: <><polyline points="3 6 5 6 21 6" /><path d="M19 6l-1 14H6L5 6" /><path d="M10 11v6M14 11v6" /><path d="M9 6V4h6v2" /></>,
    edit: <><path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" /><path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" /></>,
    check: <><polyline points="20 6 9 17 4 12" /></>,
    x: <><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></>,
    upload: <><polyline points="16 16 12 12 8 16" /><line x1="12" y1="12" x2="12" y2="21" /><path d="M20.39 18.39A5 5 0 0 0 18 9h-1.26A8 8 0 1 0 3 16.3" /></>,
    briefcase: <><rect x="2" y="7" width="20" height="14" rx="2" ry="2" /><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16" /></>,
    activity: <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />,
    clock: <><circle cx="12" cy="12" r="10" /><polyline points="12 6 12 12 16 14" /></>,
    map: <><polygon points="1 6 1 22 8 18 16 22 23 18 23 2 16 6 8 2 1 6" /><line x1="8" y1="2" x2="8" y2="18" /><line x1="16" y1="6" x2="16" y2="22" /></>,
    chevron: <polyline points="6 9 12 15 18 9" />,
    file: <><path d="M13 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V9z" /><polyline points="13 2 13 9 20 9" /></>,
    info: <><circle cx="12" cy="12" r="10" /><line x1="12" y1="16" x2="12" y2="12" /><line x1="12" y1="8" x2="12.01" y2="8" /></>,
    zap: <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2" />,
    layers: <><polygon points="12 2 2 7 12 12 22 7 12 2" /><polyline points="2 17 12 22 22 17" /><polyline points="2 12 12 17 22 12" /></>,
    award: <><circle cx="12" cy="8" r="6" /><path d="M15.477 12.89L17 22l-5-3-5 3 1.523-9.11" /></>,
    "alert-triangle": <><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></>,
    lock: <><rect x="3" y="11" width="18" height="11" rx="2" ry="2" /><path d="M7 11V7a5 5 0 0 1 10 0v4" /></>,
    unlock: <><rect x="3" y="11" width="18" height="11" rx="2" ry="2" /><path d="M7 11V7a5 5 0 0 1 9.9-1" /></>,
    backspace: <><path d="M21 4H8l-7 8 7 8h13a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2z" /><line x1="18" y1="9" x2="12" y2="15" /><line x1="12" y1="9" x2="18" y2="15" /></>,
  };
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"
      className={className}>
      {icons[name]}
    </svg>
  );
};

// ─── API Client ───────────────────────────────────────────────────────────────
const RAW_API_URL = (import.meta.env?.VITE_API_URL || "").trim() || "http://localhost:5001";

// Normalize URL: ensure it points to /api without double slashes
const ROOT_BASE = RAW_API_URL.replace(/\/+$/, "").replace(/\/api$/, "");
const API_BASE = `${ROOT_BASE}/api`;

const getAuthToken = () => sessionStorage.getItem("auth_token") || "";
const setAuthToken = (token) => {
  if (token) sessionStorage.setItem("auth_token", token);
  else sessionStorage.removeItem("auth_token");
};

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const isNetworkError = (err) =>
  err?.name === "TypeError" || /fetch|network|load failed/i.test(err?.message || "");

const request = async (endpoint, options = {}) => {
  const url = `${API_BASE}${endpoint.startsWith("/") ? "" : "/"}${endpoint}`;
  const headers = { ...(options.headers || {}) };

  const token = getAuthToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const method = (options.method || "GET").toUpperCase();
  const canRetry = options.retry ?? (method === "GET" || endpoint === "/auth/login");
  const retryDelays = canRetry ? [1500, 3000] : [];

  for (let attempt = 0; attempt <= retryDelays.length; attempt++) {
    try {
      const res = await fetch(url, { ...options, headers });
      if (res.status === 401 && !endpoint.includes("/auth/login")) {
        setAuthToken(null);
        window.dispatchEvent(new CustomEvent("auth-unauthorized", {
          detail: {
            status: 401,
            message: "Unauthorized: Session expired or invalid. Please re-enter your PIN."
          }
        }));
        const err = new Error("Unauthorized: Session expired");
        err.status = 401;
        throw err;
      }
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        const msg = errData.error || `HTTP ${res.status}: ${res.statusText}`;
        const err = new Error(msg);
        err.status = res.status;
        err.data = errData;
        if (!endpoint.includes("/auth/login")) {
          window.dispatchEvent(new CustomEvent("api-error", { detail: { status: res.status, message: msg } }));
        }
        throw err;
      }
      window.dispatchEvent(new CustomEvent("api-recovered"));
      return await res.json();
    } catch (err) {
      if (isNetworkError(err)) {
        if (attempt < retryDelays.length) {
          await sleep(retryDelays[attempt]);
          continue;
        }
        if (!options.silent) {
          window.dispatchEvent(new CustomEvent("api-error", {
            detail: {
              status: 0,
              message: `Backend unreachable at ${RAW_API_URL}. Is the server or Tailscale Funnel running?`
            }
          }));
        }
      }
      throw err;
    }
  }
};

const checkHealthWithRetry = async () => {
  const retryDelays = [1500, 3000];
  for (let attempt = 0; attempt <= retryDelays.length; attempt++) {
    try {
      const res = await fetch(`${ROOT_BASE}/health`);
      if (res.ok) {
        window.dispatchEvent(new CustomEvent("api-recovered"));
        return await res.json();
      }
      throw new Error(`HTTP ${res.status}`);
    } catch (err) {
      if (attempt < retryDelays.length) {
        await sleep(retryDelays[attempt]);
        continue;
      }
      throw err;
    }
  }
};

const api = {
  checkHealth: checkHealthWithRetry,
  login: (pin) => request("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin })
  }),
  logout: () => request("/auth/logout", { method: "POST" }),
  checkAuth: () => request("/auth/check"),
  getProfiles: () => request("/profiles"),
  createProfile: (data) => request("/profiles", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data)
  }),
  updateProfile: (id, data) => request(`/profiles/${id}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data)
  }),
  deleteProfile: (id) => request(`/profiles/${id}`, { method: "DELETE" }),
  uploadResume: (id, file) => {
    const fd = new FormData();
    fd.append("resume", file);
    return request(`/profiles/${id}/upload-resume`, {
      method: "POST",
      body: fd
    });
  },
  startBot: (data) => request("/start-bot", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data)
  }),
  stopBot: () => request("/stop-bot", { method: "POST" }),
  getSession: (id) => request(`/sessions/${id}`),
  getSessions: () => request("/sessions"),
};

// ─── Components ───────────────────────────────────────────────────────────────

const Badge = ({ children, color = "burgundy" }) => {
  const colors = {
    blue: "bg-burgundy-50 text-burgundy-700 border-burgundy-200",
    burgundy: "bg-burgundy-50 text-burgundy-700 border-burgundy-200",
    green: "bg-emerald-50 text-emerald-700 border-emerald-200",
    yellow: "bg-amber-50 text-amber-700 border-amber-200",
    red: "bg-rose-50 text-rose-700 border-rose-200",
    purple: "bg-rose-soft text-burgundy-800 border-burgundy-200",
    gray: "bg-cream-200 text-charcoal-700 border-cream-300",
  };
  return (
    <span className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${colors[color] || colors.burgundy}`}>
      {children}
    </span>
  );
};

const Stat = ({ label, value, icon, color }) => (
  <div className="flex flex-col gap-1 p-4 rounded-2xl bg-white/90 border border-burgundy-200/60 shadow-sm hover:shadow-md transition-all">
    <div className={`w-8 h-8 rounded-xl flex items-center justify-center ${color}`}>
      <Icon name={icon} size={16} />
    </div>
    <div className="text-2xl font-bold text-charcoal-900 mt-1">{value}</div>
    <div className="text-xs text-charcoal-500 font-medium">{label}</div>
  </div>
);

// ─── Profile Form ─────────────────────────────────────────────────────────────

const ProfileForm = ({ profile, onSave, onCancel }) => {
  const [form, setForm] = useState(profile || {
    first_name: "", last_name: "", email: "", password: "",
    phone: "", city: "", country: "United States",
    linkedin_url: "", github: "", website: "",
    years_experience: "1", experience_level: "entry",
    education_level: "bachelor", expected_salary: "",
    gpa: "", headline: "", summary: "",
  });
  const [resumeFile, setResumeFile] = useState(null);
  const [saving, setSaving] = useState(false);

  const set = (key, val) => setForm(f => ({ ...f, [key]: val }));

  const handleSave = async () => {
    setSaving(true);
    try {
      let result;
      if (form.id) {
        result = await api.updateProfile(form.id, form);
      } else {
        result = await api.createProfile(form);
        form.id = result.id;
      }
      if (resumeFile && form.id) {
        await api.uploadResume(form.id, resumeFile);
      }
      onSave();
    } catch (e) {
      alert("Backend not running. Running in demo mode.");
      onSave();
    }
    setSaving(false);
  };

  const Field = ({ label, field, type = "text", placeholder = "", half = false, required = false }) => (
    <div className={half ? "col-span-1" : "col-span-2"}>
      <label className="block text-xs font-semibold text-charcoal-600 mb-1.5 uppercase tracking-wider">{label}{required && <span className="text-rose-500 ml-1">*</span>}</label>
      <input
        type={type}
        value={form[field] || ""}
        onChange={e => set(field, e.target.value)}
        placeholder={placeholder}
        className="w-full bg-white border border-cream-300 rounded-xl px-4 py-2.5 text-sm text-charcoal-900 placeholder-charcoal-400 focus:outline-none focus:border-burgundy-700 focus:ring-1 focus:ring-burgundy-700/30 transition-all shadow-xs"
      />
    </div>
  );

  const SelectField = ({ label, field, options, half = false }) => (
    <div className={half ? "col-span-1" : "col-span-2"}>
      <label className="block text-xs font-semibold text-charcoal-600 mb-1.5 uppercase tracking-wider">{label}</label>
      <select
        value={form[field] || ""}
        onChange={e => set(field, e.target.value)}
        className="w-full bg-white border border-cream-300 rounded-xl px-4 py-2.5 text-sm text-charcoal-900 focus:outline-none focus:border-burgundy-700 focus:ring-1 focus:ring-burgundy-700/30 transition-all appearance-none shadow-xs"
      >
        {options.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </div>
  );

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-charcoal-950/60 backdrop-blur-sm">
      <div className="bg-cream-50 border border-burgundy-200 rounded-3xl w-full max-w-2xl max-h-[90vh] overflow-y-auto shadow-2xl">
        <div className="sticky top-0 bg-cream-50/95 backdrop-blur-sm border-b border-cream-200 px-6 py-4 flex items-center justify-between rounded-t-3xl">
          <div>
            <h2 className="text-lg font-bold text-charcoal-900">{form.id ? "Edit Profile" : "Create Profile"}</h2>
            <p className="text-xs text-charcoal-500 mt-0.5">Your details will be used to auto-fill applications</p>
          </div>
          <button onClick={onCancel} className="text-charcoal-500 hover:text-burgundy-700 transition-colors p-1">
            <Icon name="x" size={20} />
          </button>
        </div>

        <div className="p-6 space-y-6">
          {/* LinkedIn Credentials */}
          <div>
            <div className="flex items-center gap-2 mb-4">
              <div className="w-6 h-6 bg-burgundy-700 text-white rounded-lg flex items-center justify-center"><Icon name="linkedin" size={12} /></div>
              <h3 className="text-sm font-bold text-charcoal-800 uppercase tracking-wider">LinkedIn Credentials</h3>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Email / LinkedIn Login" field="email" type="email" placeholder="you@email.com" required />
              <Field label="Password" field="password" type="password" placeholder="••••••••" required />
            </div>
          </div>

          <div className="border-t border-cream-200" />

          {/* Personal Info */}
          <div>
            <div className="flex items-center gap-2 mb-4">
              <div className="w-6 h-6 bg-burgundy-600 text-white rounded-lg flex items-center justify-center"><Icon name="user" size={12} /></div>
              <h3 className="text-sm font-bold text-charcoal-800 uppercase tracking-wider">Personal Information</h3>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Field label="First Name" field="first_name" placeholder="John" half required />
              <Field label="Last Name" field="last_name" placeholder="Doe" half required />
              <Field label="Phone" field="phone" placeholder="+1 555 000 0000" half />
              <Field label="City" field="city" placeholder="San Francisco" half />
              <SelectField label="Country" field="country" half options={[
                { value: "United States", label: "🇺🇸 United States" },
                { value: "United Kingdom", label: "🇬🇧 United Kingdom" },
                { value: "Canada", label: "🇨🇦 Canada" },
                { value: "India", label: "🇮🇳 India" },
                { value: "Germany", label: "🇩🇪 Germany" },
                { value: "Australia", label: "🇦🇺 Australia" },
                { value: "Other", label: "🌍 Other" },
              ]} />
            </div>
          </div>

          <div className="border-t border-cream-200" />

          {/* Professional Details */}
          <div>
            <div className="flex items-center gap-2 mb-4">
              <div className="w-6 h-6 bg-burgundy-700 text-white rounded-lg flex items-center justify-center"><Icon name="briefcase" size={12} /></div>
              <h3 className="text-sm font-bold text-charcoal-800 uppercase tracking-wider">Professional Details</h3>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <SelectField label="Experience Level" field="experience_level" half options={[
                { value: "internship", label: "Internship" },
                { value: "entry", label: "Entry Level (0-2 yrs)" },
                { value: "associate", label: "Associate (2-4 yrs)" },
                { value: "mid-senior", label: "Mid-Senior (4-8 yrs)" },
                { value: "director", label: "Director (8+ yrs)" },
              ]} />
              <Field label="Years of Experience" field="years_experience" placeholder="2" half />
              <SelectField label="Education Level" field="education_level" half options={[
                { value: "high school", label: "High School" },
                { value: "associate", label: "Associate's Degree" },
                { value: "bachelor", label: "Bachelor's Degree" },
                { value: "master", label: "Master's Degree" },
                { value: "phd", label: "PhD / Doctorate" },
              ]} />
              <Field label="Expected Salary (Annual)" field="expected_salary" placeholder="80000" half />
              <Field label="GPA (optional)" field="gpa" placeholder="3.8" half />
            </div>
          </div>

          <div className="border-t border-cream-200" />

          {/* Online Presence */}
          <div>
            <div className="flex items-center gap-2 mb-4">
              <div className="w-6 h-6 bg-burgundy-800 text-white rounded-lg flex items-center justify-center"><Icon name="layers" size={12} /></div>
              <h3 className="text-sm font-bold text-charcoal-800 uppercase tracking-wider">Online Presence</h3>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <Field label="LinkedIn URL" field="linkedin_url" placeholder="linkedin.com/in/johndoe" />
              <Field label="GitHub" field="github" placeholder="github.com/johndoe" half />
              <Field label="Portfolio / Website" field="website" placeholder="johndoe.dev" half />
            </div>
          </div>

          <div className="border-t border-cream-200" />

          {/* Resume Upload */}
          <div>
            <div className="flex items-center gap-2 mb-4">
              <div className="w-6 h-6 bg-burgundy-700 text-white rounded-lg flex items-center justify-center"><Icon name="file" size={12} /></div>
              <h3 className="text-sm font-bold text-charcoal-800 uppercase tracking-wider">Resume</h3>
            </div>
            <label className="flex flex-col items-center justify-center w-full h-28 border-2 border-dashed border-burgundy-200 bg-white/70 hover:bg-burgundy-50/50 hover:border-burgundy-700 rounded-2xl cursor-pointer transition-colors group">
              <Icon name="upload" size={24} className="text-charcoal-400 group-hover:text-burgundy-700 transition-colors mb-2" />
              <p className="text-sm text-charcoal-600 group-hover:text-charcoal-900">
                {resumeFile ? (
                  <span className="text-emerald-700 font-medium">✓ {resumeFile.name}</span>
                ) : form.resume_name ? (
                  <span className="text-burgundy-700 font-medium">{form.resume_name} (click to replace)</span>
                ) : (
                  <>Click to upload <span className="text-charcoal-400">PDF or DOCX</span></>
                )}
              </p>
              <input type="file" accept=".pdf,.doc,.docx" className="hidden" onChange={e => setResumeFile(e.target.files[0])} />
            </label>
          </div>
        </div>

        <div className="sticky bottom-0 bg-cream-50/95 backdrop-blur-sm border-t border-cream-200 px-6 py-4 flex gap-3 rounded-b-3xl">
          <button onClick={onCancel} className="flex-1 py-2.5 rounded-xl border border-cream-300 text-charcoal-600 hover:text-charcoal-900 hover:border-burgundy-300 bg-white text-sm font-medium transition-all">
            Cancel
          </button>
          <button onClick={handleSave} disabled={saving} className="flex-1 py-2.5 rounded-xl bg-burgundy-700 hover:bg-burgundy-800 disabled:opacity-50 text-white text-sm font-bold transition-all flex items-center justify-center gap-2 shadow-sm">
            {saving ? <>
              <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
              Saving...
            </> : <>
              <Icon name="check" size={16} />
              Save Profile
            </>}
          </button>
        </div>
      </div>
    </div>
  );
};

// ─── Bot Launcher ─────────────────────────────────────────────────────────────

const BotLauncher = ({ profiles, onLaunch }) => {
  const [profileId, setProfileId] = useState(profiles[0]?.id || "");
  const [jobTitle, setJobTitle] = useState("");
  const [location, setLocation] = useState("India");
  const [maxJobs, setMaxJobs] = useState(50);
  const [maxApplicants, setMaxApplicants] = useState(100);
  const [easyApplyOnly, setEasyApplyOnly] = useState(true);
  const [datePosted, setDatePosted] = useState("past_week");
  const [expLevel, setExpLevel] = useState("");
  const [jobType, setJobType] = useState("");
  const [launching, setLaunching] = useState(false);

  const launch = async () => {
    if (!profileId || !jobTitle) return;
    setLaunching(true);
    try {
      const result = await api.startBot({
        profile_id: profileId,
        job_title: jobTitle.trim(),
        location: location.trim(),
        target_applications: maxJobs,
        max_jobs: maxJobs,
        max_applicants: maxApplicants,
        filters: {
          easy_apply: easyApplyOnly,
          date_posted: datePosted,
          experience_level: expLevel,
          job_type: jobType,
          max_applicants: maxApplicants,
          target_applications: maxJobs,
          max_pages: 15
        }
      });
      onLaunch(result.session_id);
    } catch {
      // Demo mode
      onLaunch("demo-" + Date.now());
    }
    setLaunching(false);
  };

  return (
    <div className="space-y-5">
      <div>
        <label className="block text-xs font-semibold text-charcoal-600 mb-2 uppercase tracking-wider">Profile to Use</label>
        <select value={profileId} onChange={e => setProfileId(e.target.value)}
          className="w-full bg-white border border-cream-300 rounded-xl px-4 py-2.5 text-sm text-charcoal-900 focus:outline-none focus:border-burgundy-700 appearance-none shadow-xs">
          {profiles.map(p => <option key={p.id} value={p.id}>{p.first_name} {p.last_name} — {p.email}</option>)}
        </select>
      </div>

      <div className="grid grid-cols-2 gap-3">
        <div>
          <label className="block text-xs font-semibold text-charcoal-600 mb-2 uppercase tracking-wider">Job Role / Keyword <span className="text-rose-500">*</span></label>
          <input value={jobTitle} onChange={e => setJobTitle(e.target.value)}
            placeholder="e.g. web or react"
            className="w-full bg-white border border-cream-300 rounded-xl px-4 py-2.5 text-sm text-charcoal-900 placeholder-charcoal-400 focus:outline-none focus:border-burgundy-700 focus:ring-1 focus:ring-burgundy-700/30 transition-all shadow-xs" />
          <p className="text-[11px] text-charcoal-400 mt-1">Single keyword (e.g. web, react, python).</p>
        </div>
        <div>
          <label className="block text-xs font-semibold text-charcoal-600 mb-2 uppercase tracking-wider">Location</label>
          <input value={location} onChange={e => setLocation(e.target.value)}
            placeholder="India, Remote, etc."
            className="w-full bg-white border border-cream-300 rounded-xl px-4 py-2.5 text-sm text-charcoal-900 placeholder-charcoal-400 focus:outline-none focus:border-burgundy-700 focus:ring-1 focus:ring-burgundy-700/30 transition-all shadow-xs" />
          <p className="text-[11px] text-charcoal-400 mt-1">Defaults to India if blank.</p>
        </div>
      </div>

      {/* Filters Section */}
      <div className="p-4 bg-cream-100/60 border border-cream-300 rounded-xl space-y-3">
        <div className="flex items-center justify-between pb-2 border-b border-cream-200">
          <span className="text-xs font-bold text-charcoal-700 uppercase tracking-wider flex items-center gap-1.5">
            <Icon name="briefcase" size={13} className="text-burgundy-700" />
            Search Filters
          </span>
          <label className="flex items-center gap-2 cursor-pointer select-none">
            <input 
              type="checkbox" 
              checked={easyApplyOnly} 
              onChange={e => setEasyApplyOnly(e.target.checked)}
              className="w-4 h-4 rounded text-burgundy-700 accent-burgundy-700 focus:ring-0 cursor-pointer" 
            />
            <span className="text-xs font-semibold text-charcoal-800">Easy Apply Only</span>
          </label>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
          <div>
            <label className="block text-[11px] font-semibold text-charcoal-500 mb-1">Date Posted</label>
            <select value={datePosted} onChange={e => setDatePosted(e.target.value)}
              className="w-full bg-white border border-cream-300 rounded-lg px-2.5 py-1.5 text-xs text-charcoal-800 focus:outline-none focus:border-burgundy-700 shadow-2xs">
              <option value="">Any time</option>
              <option value="past_24h">Past 24 hours</option>
              <option value="past_week">Past week</option>
              <option value="past_month">Past month</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-charcoal-500 mb-1">Max Applicants</label>
            <select value={maxApplicants} onChange={e => setMaxApplicants(+e.target.value)}
              className="w-full bg-white border border-cream-300 rounded-lg px-2.5 py-1.5 text-xs text-charcoal-800 focus:outline-none focus:border-burgundy-700 shadow-2xs">
              <option value={100}>&lt; 100 Applicants</option>
              <option value={50}>&lt; 50 Applicants</option>
              <option value={25}>&lt; 25 Applicants</option>
              <option value={10}>&lt; 10 Applicants</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-charcoal-500 mb-1">Experience</label>
            <select value={expLevel} onChange={e => setExpLevel(e.target.value)}
              className="w-full bg-white border border-cream-300 rounded-lg px-2.5 py-1.5 text-xs text-charcoal-800 focus:outline-none focus:border-burgundy-700 shadow-2xs">
              <option value="">Any</option>
              <option value="internship">Internship</option>
              <option value="entry">Entry Level</option>
              <option value="associate">Associate</option>
              <option value="mid-senior">Mid-Senior</option>
              <option value="director">Director</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-semibold text-charcoal-500 mb-1">Employment Type</label>
            <select value={jobType} onChange={e => setJobType(e.target.value)}
              className="w-full bg-white border border-cream-300 rounded-lg px-2.5 py-1.5 text-xs text-charcoal-800 focus:outline-none focus:border-burgundy-700 shadow-2xs">
              <option value="">Any</option>
              <option value="full-time">Full-time</option>
              <option value="part-time">Part-time</option>
              <option value="contract">Contract</option>
              <option value="internship">Internship</option>
            </select>
          </div>
        </div>
      </div>

      <div>
        <label className="block text-xs font-semibold text-charcoal-600 mb-2 uppercase tracking-wider">Max Applications: <span className="text-burgundy-700 font-bold">{maxJobs}</span></label>
        <input type="range" min="1" max="100" value={maxJobs} onChange={e => setMaxJobs(+e.target.value)}
          className="w-full accent-burgundy-700" />
        <div className="flex justify-between text-xs text-charcoal-400 mt-1">
          <span>1</span><span>50</span><span>100</span>
        </div>
      </div>

      <button onClick={launch} disabled={launching || !profileId || !jobTitle}
        className="w-full py-3.5 rounded-xl bg-burgundy-700 hover:bg-burgundy-800 disabled:opacity-40 disabled:cursor-not-allowed text-white font-bold text-sm transition-all flex items-center justify-center gap-2 shadow-md hover:shadow-lg shadow-burgundy-700/20 active:scale-[0.99]">
        {launching ? <>
          <div className="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin" />
          Launching Bot...
        </> : <>
          <Icon name="zap" size={16} />
          Launch Automation
        </>}
      </button>
    </div>
  );
};

// ─── Live Session Monitor ─────────────────────────────────────────────────────

const SessionMonitor = ({ sessionId, onClose }) => {
  const [session, setSession] = useState(null);
  const [demoLogs, setDemoLogs] = useState([]);
  const logsEndRef = useRef(null);
  const isDemo = sessionId?.startsWith("demo-");

  // Demo mode simulation
  useEffect(() => {
    if (!isDemo) return;
    const msgs = [
      ["🚀 Starting Chrome browser...", "info"],
      ["✅ Chrome browser launched successfully", "success"],
      ["🔐 Navigating to LinkedIn login...", "info"],
      ["⏳ Waiting for login to complete...", "info"],
      ["✅ Successfully logged into LinkedIn!", "success"],
      ["🔍 Searching for jobs...", "info"],
      ["✅ Job search results loaded", "success"],
      ["📋 Collecting up to 20 job listings...", "info"],
      ["📌 Found 18 job listings", "info"],
      ["🚀 Starting to apply to 18 jobs...", "info"],
      ["📊 Processing job 1/18...", "info"],
      ["📌 Viewing: Frontend Developer at TechCorp", "info"],
      ["✨ Attempting Easy Apply: Frontend Developer at TechCorp", "info"],
      ["📝 Filling form step 1...", "info"],
      ["📎 Resume uploaded successfully", "success"],
      ["🎉 Application SUBMITTED for Frontend Developer at TechCorp!", "success"],
      ["📊 Processing job 2/18...", "info"],
      ["📌 Viewing: React Developer at StartupXYZ", "info"],
      ["✨ Attempting Easy Apply: React Developer at StartupXYZ", "info"],
      ["🎉 Application SUBMITTED for React Developer at StartupXYZ!", "success"],
      ["📊 Processing job 3/18...", "info"],
      ["⏭️ Skipping (no Easy Apply): Senior Dev at BigCorp", "warning"],
      ["📊 Processing job 4/18...", "info"],
      ["🎉 Application SUBMITTED for UI Engineer at DesignCo!", "success"],
      ["🏁 Automation complete!", "success"],
      ["📈 Results: 12 applied, 4 skipped, 2 failed", "success"],
    ];
    let i = 0;
    const timer = setInterval(() => {
      if (i < msgs.length) {
        setDemoLogs(prev => [...prev, { timestamp: new Date().toISOString(), message: msgs[i][0], level: msgs[i][1] }]);
        i++;
      } else {
        clearInterval(timer);
      }
    }, 800);
    return () => clearInterval(timer);
  }, [isDemo]);

  // Real mode polling
  useEffect(() => {
    if (isDemo) return;
    let cancelled = false;
    let timerId = null;

    const poll = async () => {
      if (cancelled) return;
      try {
        const s = await api.getSession(sessionId);
        if (cancelled) return;
        setSession(s);
        if (s.status === "running") {
          timerId = setTimeout(poll, 2000);
        }
      } catch (err) {
        if (cancelled || err?.status === 401) return;
        timerId = setTimeout(poll, 3000);
      }
    };

    poll();
    return () => {
      cancelled = true;
      if (timerId) clearTimeout(timerId);
    };
  }, [sessionId, isDemo]);

  const logs = isDemo ? demoLogs : (session?.logs || []);

  useEffect(() => {
    logsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  const levelColor = { info: "text-cream-200", success: "text-emerald-400", warning: "text-amber-300", error: "text-rose-300" };
  const levelBg = { info: "", success: "bg-emerald-500/10", warning: "bg-amber-500/10", error: "bg-rose-500/15" };

  const stats = isDemo
    ? { applied: demoLogs.filter(l => l.message.includes("SUBMITTED")).length, skipped: demoLogs.filter(l => l.message.includes("Skipping")).length, failed: 0 }
    : (session?.stats || { applied: 0, skipped: 0, failed: 0 });

  const status = isDemo
    ? (demoLogs.length > 0 && demoLogs[demoLogs.length - 1]?.message.includes("complete") ? "completed" : "running")
    : (session?.status || "running");

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-charcoal-950/70 backdrop-blur-sm">
      <div className="bg-charcoal-900 border border-charcoal-700 rounded-3xl w-full max-w-2xl h-[80vh] flex flex-col shadow-2xl text-cream-100">
        {/* Header */}
        <div className="flex items-center justify-between px-6 py-4 border-b border-charcoal-800">
          <div className="flex items-center gap-3">
            <div className={`w-2.5 h-2.5 rounded-full ${status === "running" ? "bg-emerald-400 animate-pulse" : status === "completed" ? "bg-rose-300" : "bg-rose-500"}`} />
            <h2 className="font-bold text-cream-50">Bot Running</h2>
            <Badge color={status === "running" ? "green" : status === "completed" ? "burgundy" : "red"}>
              {status}
            </Badge>
          </div>
          <button onClick={onClose} className="text-charcoal-400 hover:text-white transition-colors">
            <Icon name="x" size={20} />
          </button>
        </div>

        {/* Stats */}
        <div className="grid grid-cols-3 gap-3 px-6 py-4 border-b border-charcoal-800">
          <div className="text-center p-3 bg-emerald-500/10 border border-emerald-500/20 rounded-xl">
            <div className="text-xl font-bold text-emerald-400">
              {stats.applied} <span className="text-sm font-normal text-emerald-400/70">/ {session?.target_applications || session?.max_jobs || 50}</span>
            </div>
            <div className="text-xs text-charcoal-400 mt-0.5">Applied</div>
          </div>
          <div className="text-center p-3 bg-amber-500/10 border border-amber-500/20 rounded-xl">
            <div className="text-xl font-bold text-amber-400">{stats.skipped}</div>
            <div className="text-xs text-charcoal-400 mt-0.5">Skipped</div>
          </div>
          <div className="text-center p-3 bg-rose-500/10 border border-rose-500/20 rounded-xl">
            <div className="text-xl font-bold text-rose-300">{stats.failed}</div>
            <div className="text-xs text-charcoal-400 mt-0.5">Failed</div>
          </div>
        </div>

        {/* Logs */}
        <div className="flex-1 overflow-y-auto p-4 space-y-1 font-mono text-xs bg-charcoal-950/80">
          {logs.map((log, i) => (
            <div key={i} className={`flex gap-3 px-3 py-1.5 rounded-lg ${levelBg[log.level] || ""}`}>
              <span className="text-charcoal-500 shrink-0">{new Date(log.timestamp).toLocaleTimeString()}</span>
              <span className={levelColor[log.level] || "text-cream-200"}>{log.message}</span>
            </div>
          ))}
          <div ref={logsEndRef} />
        </div>

        <div className="border-t border-charcoal-800 px-6 py-4">
          <button onClick={onClose} className="w-full py-2.5 rounded-xl border border-charcoal-700 text-charcoal-300 hover:text-white hover:border-charcoal-600 bg-charcoal-800 text-sm font-medium transition-all">
            {status === "running" ? "Minimize (bot continues)" : "Close"}
          </button>
        </div>
      </div>
    </div>
  );
};

// ─── Lock Screen Component ────────────────────────────────────────────────────

const LockScreen = ({ onAuthenticated }) => {
  const [pin, setPin] = useState("");
  const [errorMsg, setErrorMsg] = useState("");
  const [isShaking, setIsShaking] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [lockoutSeconds, setLockoutSeconds] = useState(0);

  // Lockout countdown timer
  useEffect(() => {
    if (lockoutSeconds <= 0) return;
    const interval = setInterval(() => {
      setLockoutSeconds((prev) => {
        if (prev <= 1) {
          clearInterval(interval);
          setErrorMsg("");
          return 0;
        }
        return prev - 1;
      });
    }, 1000);
    return () => clearInterval(interval);
  }, [lockoutSeconds]);

  const handleSubmit = useCallback(async (pinToSubmit) => {
    if (isSubmitting || lockoutSeconds > 0) return;
    setIsSubmitting(true);
    setErrorMsg("");
    try {
      const res = await api.login(pinToSubmit);
      if (res.token) {
        setAuthToken(res.token);
        onAuthenticated();
      }
    } catch (err) {
      setIsShaking(true);
      setTimeout(() => setIsShaking(false), 450);
      setPin("");
      if (err.status === 429) {
        const retry = err.data?.retry_after || 900;
        setLockoutSeconds(retry);
        setErrorMsg(`Too many failed attempts. Locked out for ${retry}s.`);
      } else {
        const attemptsLeft = err.data?.attempts_left;
        if (attemptsLeft !== undefined) {
          setErrorMsg(`Incorrect PIN. ${attemptsLeft} ${attemptsLeft === 1 ? "attempt" : "attempts"} remaining.`);
        } else {
          setErrorMsg(err.message || "Incorrect PIN. Please try again.");
        }
      }
    } finally {
      setIsSubmitting(false);
    }
  }, [isSubmitting, lockoutSeconds, onAuthenticated]);

  const handleDigit = useCallback((digit) => {
    if (isSubmitting || lockoutSeconds > 0) return;
    setPin((prev) => {
      if (prev.length >= 5) return prev;
      const nextPin = prev + digit;
      if (nextPin.length === 5) {
        setTimeout(() => handleSubmit(nextPin), 50);
      }
      return nextPin;
    });
    setErrorMsg("");
  }, [isSubmitting, lockoutSeconds, handleSubmit]);

  const handleBackspace = useCallback(() => {
    if (isSubmitting || lockoutSeconds > 0) return;
    setPin((prev) => prev.slice(0, -1));
    setErrorMsg("");
  }, [isSubmitting, lockoutSeconds]);

  const handleClear = useCallback(() => {
    if (isSubmitting || lockoutSeconds > 0) return;
    setPin("");
    setErrorMsg("");
  }, [isSubmitting, lockoutSeconds]);

  // Physical keyboard support
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (lockoutSeconds > 0 || isSubmitting) return;
      if (e.key >= "0" && e.key <= "9") {
        e.preventDefault();
        handleDigit(e.key);
      } else if (e.key === "Backspace") {
        e.preventDefault();
        handleBackspace();
      } else if (e.key === "Escape") {
        e.preventDefault();
        handleClear();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [handleDigit, handleBackspace, handleClear, lockoutSeconds, isSubmitting]);

  return (
    <div className="min-h-screen bg-cream-100 text-charcoal-900 flex items-center justify-center p-4 relative overflow-hidden" style={{ fontFamily: "'DM Sans', 'Inter', sans-serif" }}>
      <style>{`
        @keyframes shake {
          0%, 100% { transform: translateX(0); }
          20%, 60% { transform: translateX(-8px); }
          40%, 80% { transform: translateX(8px); }
        }
        .animate-shake {
          animation: shake 0.4s ease-in-out;
        }
      `}</style>

      {/* Ambient background blur */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden">
        <div className="absolute top-1/4 left-1/3 w-[500px] h-[500px] bg-rose-soft/60 rounded-full blur-3xl pointer-events-none -z-10" />
        <div className="absolute bottom-1/4 right-1/4 w-[400px] h-[400px] bg-burgundy-100/70 rounded-full blur-3xl pointer-events-none -z-10" />
      </div>

      {/* Card */}
      <div className={`w-full max-w-sm bg-white/90 backdrop-blur-md border border-cream-300/80 rounded-3xl p-8 shadow-xl relative z-10 transition-transform ${isShaking ? "animate-shake" : ""}`}>
        {/* Top Header */}
        <div className="flex flex-col items-center text-center mb-6">
          <div className="w-14 h-14 rounded-2xl bg-burgundy-700 text-white flex items-center justify-center shadow-lg shadow-burgundy-700/25 mb-4">
            <Icon name="lock" size={26} />
          </div>
          <h2 className="text-xl font-bold tracking-tight text-charcoal-900">LinkedInAuto</h2>
          <p className="text-xs text-charcoal-500 mt-1">Enter your 5-digit PIN to unlock</p>
        </div>

        {/* 5-Dot Indicator */}
        <div className="flex justify-center items-center gap-3.5 my-6">
          {[0, 1, 2, 3, 4].map((idx) => {
            const filled = idx < pin.length;
            return (
              <div
                key={idx}
                className={`w-3.5 h-3.5 rounded-full transition-all duration-200 ${
                  filled
                    ? "bg-burgundy-700 scale-110 shadow-sm shadow-burgundy-700/40"
                    : "bg-cream-200 border border-cream-300"
                } ${isSubmitting ? "animate-pulse" : ""}`}
              />
            );
          })}
        </div>

        {/* Error or Lockout message */}
        <div className="min-h-[28px] mb-4 text-center flex items-center justify-center">
          {lockoutSeconds > 0 ? (
            <div className="text-xs font-semibold text-rose-700 bg-rose-50 border border-rose-200 py-1.5 px-3 rounded-xl flex items-center justify-center gap-1.5 shadow-xs">
              <Icon name="clock" size={13} />
              <span>Locked out. Retry in {lockoutSeconds}s</span>
            </div>
          ) : errorMsg ? (
            <div className="text-xs font-semibold text-rose-700 bg-rose-50 border border-rose-200 py-1.5 px-3 rounded-xl shadow-xs">
              {errorMsg}
            </div>
          ) : isSubmitting ? (
            <div className="text-xs font-medium text-charcoal-500 animate-pulse">Verifying PIN...</div>
          ) : null}
        </div>

        {/* Numeric Keypad */}
        <div className="grid grid-cols-3 gap-3">
          {["1", "2", "3", "4", "5", "6", "7", "8", "9", "clear", "0", "backspace"].map((key) => {
            if (key === "clear") {
              return (
                <button
                  key="clear"
                  type="button"
                  onClick={handleClear}
                  disabled={lockoutSeconds > 0 || isSubmitting || pin.length === 0}
                  className="h-14 rounded-2xl text-xs font-semibold text-charcoal-500 hover:text-charcoal-800 hover:bg-cream-200/60 active:scale-95 transition-all disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer flex items-center justify-center"
                >
                  Clear
                </button>
              );
            }
            if (key === "backspace") {
              return (
                <button
                  key="backspace"
                  type="button"
                  onClick={handleBackspace}
                  disabled={lockoutSeconds > 0 || isSubmitting || pin.length === 0}
                  className="h-14 rounded-2xl text-charcoal-700 hover:text-burgundy-700 hover:bg-cream-200/70 active:scale-95 transition-all disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer flex items-center justify-center"
                >
                  <Icon name="backspace" size={20} />
                </button>
              );
            }
            return (
              <button
                key={key}
                type="button"
                onClick={() => handleDigit(key)}
                disabled={lockoutSeconds > 0 || isSubmitting}
                className="h-14 rounded-2xl bg-cream-50/80 hover:bg-cream-200/80 border border-cream-300/60 text-xl font-semibold text-charcoal-800 active:scale-95 hover:border-burgundy-300 transition-all shadow-xs disabled:opacity-30 disabled:cursor-not-allowed cursor-pointer flex items-center justify-center"
              >
                {key}
              </button>
            );
          })}
        </div>

        <div className="mt-6 text-center">
          <span className="text-[11px] text-charcoal-400 font-mono">Keypad or Physical Keyboard</span>
        </div>
      </div>
    </div>
  );
};

// ─── Main App ─────────────────────────────────────────────────────────────────

export default function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [authChecking, setAuthChecking] = useState(true);

  const [tab, setTab] = useState("launch");
  const [profiles, setProfiles] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [showProfileForm, setShowProfileForm] = useState(false);
  const [editProfile, setEditProfile] = useState(null);
  const [activeSession, setActiveSession] = useState(null);
  const [backendOk, setBackendOk] = useState(null);
  const [apiError, setApiError] = useState(null);

  useEffect(() => {
    const handleApiError = (e) => {
      if (e.detail) {
        setApiError(e.detail);
        if (e.detail.status === 0) {
          setBackendOk(false);
        }
      }
    };
    const handleApiRecovered = () => {
      setApiError(null);
      setBackendOk(true);
    };
    window.addEventListener("api-error", handleApiError);
    window.addEventListener("api-recovered", handleApiRecovered);
    return () => {
      window.removeEventListener("api-error", handleApiError);
      window.removeEventListener("api-recovered", handleApiRecovered);
    };
  }, []);

  const loadProfiles = useCallback(async () => {
    try {
      const data = await api.getProfiles();
      setProfiles(data);
      setBackendOk(true);
    } catch {
      setBackendOk(false);
      // Demo profiles
      setProfiles([{
        id: "demo-1", first_name: "Alex", last_name: "Johnson",
        email: "alex@example.com", phone: "+1 555 123 4567",
        city: "San Francisco", country: "United States",
        experience_level: "entry", years_experience: "2",
        resume_name: "Alex_Johnson_Resume.pdf"
      }]);
    }
  }, []);

  const loadSessions = useCallback(async () => {
    try {
      const data = await api.getSessions();
      setSessions(data);
    } catch {
      setSessions([{
        id: "demo-s1", status: "completed", job_title: "Frontend Developer",
        location: "San Francisco", started_at: new Date().toISOString(),
        stats: { applied: 12, skipped: 4, failed: 2 }
      }]);
    }
  }, []);

  useEffect(() => {
    const token = getAuthToken();
    if (!token) {
      setAuthChecking(false);
      setIsAuthenticated(false);
      return;
    }

    api.checkAuth()
      .then(() => {
        setIsAuthenticated(true);
      })
      .catch(() => {
        setAuthToken(null);
        setIsAuthenticated(false);
      })
      .finally(() => {
        setAuthChecking(false);
      });
  }, []);

  useEffect(() => {
    const handleAuthUnauthorized = () => {
      setAuthToken(null);
      setApiError(null);
      setActiveSession(null);
      setIsAuthenticated(false);
    };
    window.addEventListener("auth-unauthorized", handleAuthUnauthorized);
    return () => window.removeEventListener("auth-unauthorized", handleAuthUnauthorized);
  }, []);

  useEffect(() => {
    if (!isAuthenticated) return;

    let timeoutId;
    const INACTIVITY_MS = 15 * 60 * 1000;

    const resetTimer = () => {
      if (timeoutId) clearTimeout(timeoutId);
      timeoutId = setTimeout(() => {
        setAuthToken(null);
        setApiError(null);
        setActiveSession(null);
        setIsAuthenticated(false);
      }, INACTIVITY_MS);
    };

    const events = ["mousemove", "keydown", "touchstart", "scroll", "click"];
    events.forEach((ev) => window.addEventListener(ev, resetTimer, { passive: true }));
    resetTimer();

    return () => {
      if (timeoutId) clearTimeout(timeoutId);
      events.forEach((ev) => window.removeEventListener(ev, resetTimer));
    };
  }, [isAuthenticated]);

  useEffect(() => {
    if (isAuthenticated) {
      setApiError(null);
      loadProfiles();
      loadSessions();
    }
  }, [isAuthenticated, loadProfiles, loadSessions]);

  // Re-verify backend health on laptop wake / tab focus / network reconnect
  useEffect(() => {
    if (!isAuthenticated) return;

    let checking = false;
    const verifyConnection = async () => {
      if (checking || document.visibilityState === "hidden") return;
      checking = true;
      try {
        await api.checkHealth();
        setApiError(null);
        setBackendOk((prev) => {
          if (prev === false) {
            loadProfiles();
            loadSessions();
          }
          return true;
        });
      } catch {
        setBackendOk(false);
      } finally {
        checking = false;
      }
    };

    const handleVisibility = () => {
      if (document.visibilityState === "visible") {
        verifyConnection();
      }
    };

    window.addEventListener("online", verifyConnection);
    window.addEventListener("focus", verifyConnection);
    document.addEventListener("visibilitychange", handleVisibility);

    return () => {
      window.removeEventListener("online", verifyConnection);
      window.removeEventListener("focus", verifyConnection);
      document.removeEventListener("visibilitychange", handleVisibility);
    };
  }, [isAuthenticated, loadProfiles, loadSessions]);

  const handleLock = async () => {
    try {
      await api.logout();
    } catch {}
    setAuthToken(null);
    setApiError(null);
    setActiveSession(null);
    setIsAuthenticated(false);
  };

  const tabs = [
    { id: "launch", label: "Launch Bot", icon: "zap" },
    { id: "profiles", label: "Profiles", icon: "user" },
    { id: "outreach", label: "Outreach", icon: "send" },
    { id: "history", label: "History", icon: "activity" },
  ];

  if (authChecking) {
    return (
      <div className="min-h-screen bg-cream-100 flex items-center justify-center">
        <div className="w-8 h-8 border-2 border-burgundy-700 border-t-transparent rounded-full animate-spin" />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <LockScreen onAuthenticated={() => setIsAuthenticated(true)} />;
  }

  return (
    <div className="min-h-screen bg-cream-100 text-charcoal-900 selection:bg-burgundy-700 selection:text-white" style={{ fontFamily: "'DM Sans', 'Inter', sans-serif" }}>
      <style>{`
        @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@300;400;500;600;700;800&family=DM+Mono:wght@400;500&display=swap');
        * { box-sizing: border-box; }
        ::-webkit-scrollbar { width: 5px; height: 5px; }
        ::-webkit-scrollbar-track { background: transparent; }
        ::-webkit-scrollbar-thumb { background: #d9a6a8; border-radius: 99px; }
        ::-webkit-scrollbar-thumb:hover { background: #762d42; }
        input[type=range] { height: 4px; border-radius: 99px; }
        select option { background: #fdfbf9; color: #252323; }
      `}</style>

      {/* Ambient glow matching Mingle's soft blush atmosphere */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden">
        <div className="absolute top-0 left-1/3 w-[500px] h-[500px] bg-rose-soft/50 rounded-full blur-3xl pointer-events-none -z-10" />
        <div className="absolute bottom-1/4 right-1/4 w-[400px] h-[400px] bg-burgundy-100/60 rounded-full blur-3xl pointer-events-none -z-10" />
      </div>

      <div className="relative max-w-4xl mx-auto px-4 py-8">
        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-2xl bg-burgundy-700 text-white flex items-center justify-center shadow-md shadow-burgundy-700/20">
              <Icon name="linkedin" size={20} />
            </div>
            <div>
              <h1 className="text-xl font-bold tracking-tight text-burgundy-700">LinkedInAuto</h1>
              <p className="text-xs text-charcoal-500">Easy Apply Automation</p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={handleLock}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold border border-cream-300 bg-white/80 hover:bg-cream-200/80 text-charcoal-700 hover:text-burgundy-700 transition-all cursor-pointer shadow-xs"
              title="Lock application"
            >
              <Icon name="lock" size={13} />
              <span>Lock</span>
            </button>
            <div className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold border ${backendOk === true ? "bg-emerald-50 border-emerald-200 text-emerald-800" : backendOk === false ? "bg-amber-50 border-amber-200 text-amber-800" : "bg-cream-200 border-cream-300 text-charcoal-600"}`}>
              <div className={`w-1.5 h-1.5 rounded-full ${backendOk === true ? "bg-emerald-600 animate-pulse" : backendOk === false ? "bg-amber-600" : "bg-charcoal-400"}`} />
              {backendOk === true ? "Backend Connected" : backendOk === false ? "Demo Mode" : "Checking..."}
            </div>
          </div>
        </div>

        {/* Connection / Auth Error Banner */}
        {apiError && (
          <div className="mb-6 p-4 rounded-2xl bg-rose-50 border border-rose-200 shadow-sm flex items-center justify-between text-rose-950">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 rounded-xl bg-rose-100 flex items-center justify-center text-rose-700 shrink-0">
                <Icon name="alert-triangle" size={16} />
              </div>
              <div>
                <div className="font-bold text-xs uppercase tracking-wider text-rose-800">
                  {apiError.status === 401 ? "Authentication Error (401)" : "Backend Communication Error"}
                </div>
                <div className="text-xs text-rose-800 mt-0.5">{apiError.message}</div>
              </div>
            </div>
            <button
              onClick={() => setApiError(null)}
              className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-rose-200/70 hover:bg-rose-200 text-rose-900 transition-colors ml-4 shrink-0"
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Backend warning */}
        {backendOk === false && (
          <div className="mb-6 p-4 bg-amber-50 border border-amber-200 rounded-2xl flex gap-3 text-amber-900">
            <Icon name="info" size={16} className="text-amber-700 mt-0.5 shrink-0" />
            <div>
              <p className="text-sm font-semibold">Running in Demo Mode</p>
              <p className="text-xs text-amber-800/80 mt-1">
                To use real automation, start the Python backend: <code className="bg-amber-100/70 px-1.5 py-0.5 rounded font-mono">cd backend && pip install -r requirements.txt && python server.py</code>
              </p>
            </div>
          </div>
        )}

        {/* Stats Row */}
        <div className="grid grid-cols-4 gap-3 mb-8">
          <Stat label="Profiles" value={profiles.length} icon="user" color="bg-burgundy-50 text-burgundy-700 border border-burgundy-200/50" />
          <Stat label="Total Applied" value={sessions.reduce((a, s) => a + (s.stats?.applied || 0), 0)} icon="check" color="bg-emerald-50 text-emerald-700 border border-emerald-200/60" />
          <Stat label="Sessions Run" value={sessions.length} icon="activity" color="bg-rose-soft text-burgundy-800 border border-burgundy-200/60" />
          <Stat label="Success Rate" value={sessions.length ? Math.round(sessions.reduce((a, s) => a + (s.stats?.applied || 0), 0) / Math.max(1, sessions.reduce((a, s) => a + (s.stats?.applied || 0) + (s.stats?.failed || 0), 0)) * 100) + "%" : "—"} icon="award" color="bg-amber-50 text-amber-700 border border-amber-200/60" />
        </div>

        {/* Tabs */}
        <div className="flex gap-1 p-1 bg-white/80 backdrop-blur border border-cream-300/80 rounded-2xl mb-6 w-fit shadow-xs">
          {tabs.map(t => (
            <button key={t.id} onClick={() => setTab(t.id)}
              className={`flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold transition-all ${tab === t.id ? "bg-burgundy-700 text-white shadow-sm" : "text-charcoal-600 hover:text-burgundy-700 hover:bg-cream-100"}`}>
              <Icon name={t.icon} size={15} />
              {t.label}
            </button>
          ))}
        </div>

        {/* ── Launch Tab ── */}
        {tab === "launch" && (
          <div className="grid grid-cols-5 gap-4">
            <div className="col-span-3 bg-white border border-burgundy-200/60 rounded-3xl p-6 shadow-sm">
              <h2 className="text-base font-bold text-charcoal-900 mb-5 flex items-center gap-2">
                <Icon name="search" size={18} className="text-burgundy-700" />
                Configure Job Search
              </h2>
              {profiles.length === 0 ? (
                <div className="text-center py-12">
                  <Icon name="user" size={32} className="text-charcoal-400 mx-auto mb-3" />
                  <p className="text-charcoal-500 text-sm">Create a profile first to start applying</p>
                  <button onClick={() => setTab("profiles")}
                    className="mt-4 px-4 py-2 bg-burgundy-700 hover:bg-burgundy-800 rounded-xl text-sm font-semibold text-white transition-colors shadow-sm">
                    Create Profile
                  </button>
                </div>
              ) : (
                <BotLauncher profiles={profiles} onLaunch={id => { setActiveSession(id); loadSessions(); }} />
              )}
            </div>

            <div className="col-span-2 space-y-4">
              <div className="bg-white border border-burgundy-200/60 rounded-3xl p-5 shadow-sm">
                <h3 className="text-sm font-bold text-charcoal-900 mb-3 flex items-center gap-2">
                  <Icon name="zap" size={15} className="text-burgundy-700" />
                  How it works
                </h3>
                <div className="space-y-3">
                  {[
                    ["Opens Chrome", "Launches a real browser instance"],
                    ["Logs into LinkedIn", "Using your saved credentials"],
                    ["Searches jobs", "Filters by your criteria"],
                    ["Finds Easy Apply", "Identifies one-click apply jobs"],
                    ["Auto-fills forms", "Uses your profile details"],
                    ["Submits applications", "Tracks success & failures"],
                  ].map(([title, desc], i) => (
                    <div key={i} className="flex gap-3">
                      <div className="w-5 h-5 rounded-full bg-burgundy-50 border border-burgundy-200 flex items-center justify-center text-xs font-bold text-burgundy-700 shrink-0 mt-0.5">{i + 1}</div>
                      <div>
                        <p className="text-xs font-semibold text-charcoal-900">{title}</p>
                        <p className="text-xs text-charcoal-500">{desc}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="bg-burgundy-50/70 border border-burgundy-200/80 rounded-3xl p-5">
                <div className="flex gap-2">
                  <Icon name="info" size={15} className="text-burgundy-700 shrink-0 mt-0.5" />
                  <div>
                    <p className="text-xs font-bold text-burgundy-900 mb-1">Important Notice</p>
                    <p className="text-xs text-charcoal-600 leading-relaxed">Use responsibly. LinkedIn may detect automation. Consider using a secondary account and applying in small batches.</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* ── Outreach Tab ── */}
        {activeTab === "outreach" && (
          <OutreachPanel apiRequest={request} selectedProfileId={selectedProfileId} />
        )}

        {/* ── Profiles Tab ── */}
        {tab === "profiles" && (
          <div>
            <div className="flex items-center justify-between mb-5">
              <h2 className="text-base font-bold text-charcoal-900">Saved Profiles</h2>
              <button onClick={() => { setEditProfile(null); setShowProfileForm(true); }}
                className="flex items-center gap-2 px-4 py-2 bg-burgundy-700 hover:bg-burgundy-800 rounded-xl text-sm font-semibold text-white transition-colors shadow-sm">
                <Icon name="plus" size={16} />
                Add Profile
              </button>
            </div>

            {profiles.length === 0 ? (
              <div className="text-center py-20 bg-white border border-burgundy-200/60 rounded-3xl shadow-sm">
                <Icon name="user" size={40} className="text-charcoal-400 mx-auto mb-4" />
                <p className="text-charcoal-600 font-medium">No profiles yet</p>
                <p className="text-charcoal-400 text-sm mt-1">Create one to start automating applications</p>
              </div>
            ) : (
              <div className="grid gap-3">
                {profiles.map(p => (
                  <div key={p.id} className="bg-white border border-burgundy-200/60 hover:border-burgundy-300 rounded-2xl p-5 flex items-center justify-between transition-all shadow-xs hover:shadow-md group">
                    <div className="flex items-center gap-4">
                      <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-burgundy-700 to-burgundy-900 text-white flex items-center justify-center text-lg font-bold shadow-xs">
                        {(p.first_name?.[0] || "?").toUpperCase()}
                      </div>
                      <div>
                        <p className="font-semibold text-charcoal-900">{p.first_name} {p.last_name}</p>
                        <p className="text-sm text-charcoal-500">{p.email}</p>
                        <div className="flex gap-2 mt-1.5">
                          {p.experience_level && <Badge color="burgundy">{p.experience_level}</Badge>}
                          {p.city && <Badge color="gray">{p.city}</Badge>}
                          {p.resume_name && <Badge color="green"><Icon name="file" size={10} />{p.resume_name}</Badge>}
                        </div>
                      </div>
                    </div>
                    <div className="flex gap-2 opacity-0 group-hover:opacity-100 transition-opacity">
                      <button onClick={() => { setEditProfile(p); setShowProfileForm(true); }}
                        className="p-2 rounded-xl hover:bg-burgundy-50 text-charcoal-500 hover:text-burgundy-700 transition-all">
                        <Icon name="edit" size={16} />
                      </button>
                      <button onClick={async () => {
                        if (confirm("Delete this profile?")) {
                          try { await api.deleteProfile(p.id); } catch { }
                          loadProfiles();
                        }
                      }} className="p-2 rounded-xl hover:bg-rose-50 text-charcoal-500 hover:text-rose-600 transition-all">
                        <Icon name="trash" size={16} />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* ── History Tab ── */}
        {tab === "history" && (
          <div>
            <div className="flex items-center justify-between mb-5">
              <h2 className="text-base font-bold text-charcoal-900">Application History</h2>
              <button onClick={loadSessions} className="flex items-center gap-2 px-3 py-1.5 text-xs font-semibold text-charcoal-600 hover:text-burgundy-700 bg-white border border-cream-300 hover:border-burgundy-300 rounded-xl transition-all shadow-xs">
                <Icon name="activity" size={13} />
                Refresh
              </button>
            </div>

            {sessions.length === 0 ? (
              <div className="text-center py-20 bg-white border border-burgundy-200/60 rounded-3xl shadow-sm">
                <Icon name="activity" size={40} className="text-charcoal-400 mx-auto mb-4" />
                <p className="text-charcoal-500 font-medium">No sessions yet</p>
              </div>
            ) : (
              <div className="space-y-3">
                {sessions.map(s => (
                  <div key={s.id} className="bg-white border border-burgundy-200/60 rounded-2xl p-5 shadow-xs">
                    <div className="flex items-center justify-between mb-3">
                      <div className="flex items-center gap-3">
                        <Badge color={s.status === "completed" ? "green" : s.status === "running" ? "burgundy" : "red"}>
                          <div className={`w-1.5 h-1.5 rounded-full ${s.status === "running" ? "bg-burgundy-700 animate-pulse" : "bg-current"}`} />
                          {s.status}
                        </Badge>
                        <span className="font-semibold text-charcoal-900">{s.job_title}</span>
                        {s.location && <span className="text-charcoal-500 text-sm flex items-center gap-1"><Icon name="map" size={12} />{s.location}</span>}
                      </div>
                      <span className="text-xs text-charcoal-400">
                        {s.started_at ? new Date(s.started_at).toLocaleDateString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }) : ""}
                      </span>
                    </div>
                    <div className="flex gap-4">
                      <div className="flex items-center gap-1.5 text-sm">
                        <div className="w-2 h-2 rounded-full bg-emerald-600" />
                        <span className="text-emerald-700 font-bold">{s.stats?.applied || 0}</span>
                        <span className="text-charcoal-500">applied</span>
                      </div>
                      <div className="flex items-center gap-1.5 text-sm">
                        <div className="w-2 h-2 rounded-full bg-amber-500" />
                        <span className="text-amber-700 font-bold">{s.stats?.skipped || 0}</span>
                        <span className="text-charcoal-500">skipped</span>
                      </div>
                      <div className="flex items-center gap-1.5 text-sm">
                        <div className="w-2 h-2 rounded-full bg-rose-500" />
                        <span className="text-rose-700 font-bold">{s.stats?.failed || 0}</span>
                        <span className="text-charcoal-500">failed</span>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Modals */}
      {showProfileForm && (
        <ProfileForm
          profile={editProfile}
          onSave={() => { setShowProfileForm(false); setEditProfile(null); loadProfiles(); }}
          onCancel={() => { setShowProfileForm(false); setEditProfile(null); }}
        />
      )}

      {activeSession && (
        <SessionMonitor sessionId={activeSession} onClose={() => { setActiveSession(null); loadSessions(); }} />
      )}
    </div>
  );
}
