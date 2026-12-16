import React, { useState, useEffect, useCallback } from "react";

export default function OutreachPanel({ apiRequest, selectedProfileId }) {
  const [settings, setSettings] = useState({
    outreach_enabled: false,
    outreach_mode: "dry_run",
    portfolio_url: "",
    message_templates: { connection_notes: [], dms: [] },
  });
  const [caps, setCaps] = useState({
    max_connection_requests_per_day: 15,
    max_messages_per_day: 20,
    max_outreach_per_job: 2,
  });
  const [records, setRecords] = useState([]);
  const [stats, setStats] = useState({});
  const [saving, setSaving] = useState(false);
  const [statusMsg, setStatusMsg] = useState("");
  const [targetRoles, setTargetRoles] = useState("Software Engineer, Full Stack Developer");
  const [location, setLocation] = useState("India");
  const [running, setRunning] = useState(false);
  const [runMsg, setRunMsg] = useState("");

  const loadData = useCallback(async () => {
    try {
      const q = selectedProfileId ? `?profile_id=${encodeURIComponent(selectedProfileId)}` : "";
      const [s, list] = await Promise.all([
        apiRequest(`/outreach/settings${q}`),
        apiRequest(`/outreach${q}`),
      ]);
      if (s && !s.error) setSettings(s);
      if (list && list.records) {
        setRecords(list.records);
        setStats(list.stats || {});
      }
    } catch (err) {
      console.error("Failed to load outreach data:", err);
    }
  }, [apiRequest, selectedProfileId]);

  useEffect(() => {
    loadData();
    const timer = setInterval(loadData, 10000);
    return () => clearInterval(timer);
  }, [loadData]);

  const handleSave = async () => {
    setSaving(true);
    setStatusMsg("");
    try {
      await apiRequest("/outreach/settings", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...settings, profile_id: selectedProfileId }),
      });
      setStatusMsg("Outreach settings saved.");
    } catch (err) {
      setStatusMsg(`Save failed: ${err.message}`);
    } finally {
      setSaving(false);
    }
  };

  const handleAction = async (id, action) => {
    try {
      await apiRequest(`/outreach/${id}/${action}`, { method: "POST" });
      loadData();
    } catch (err) {
      console.error(`Outreach ${action} failed:`, err);
    }
  };

  const notesText = (settings.message_templates?.connection_notes || []).join("\n---\n");
  const dmsText = (settings.message_templates?.dms || []).join("\n---\n");

  const handleStartDM = async () => {
    setRunning(true);
    setRunMsg("Starting standalone DM / Recruiter Outreach...");
    try {
      const res = await apiRequest("/outreach/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          profile_id: selectedProfileId,
          job_titles: targetRoles,
          location,
          filters: caps,
        }),
      });
      if (res && res.error) {
        setRunMsg(res.error);
        setRunning(false);
      } else {
        setRunMsg(`DM Automation started (Session: ${res?.session_id || "active"})`);
      }
    } catch (err) {
      setRunMsg(`Failed to start: ${err.message}`);
      setRunning(false);
    }
  };

  const handleStopDM = async () => {
    try {
      await apiRequest("/outreach/stop", { method: "POST" });
      setRunMsg("Stopping DM Automation...");
    } catch (err) {
      setRunMsg(`Stop error: ${err.message}`);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-gray-900">DM Automation Runner</h2>
            <p className="text-xs text-gray-500">
              Run Recruiter Outreach &amp; DMs independently of Easy Apply.
            </p>
          </div>
          <div className="flex gap-2">
            {!running ? (
              <button
                onClick={handleStartDM}
                className="px-4 py-2 rounded-lg bg-blue-600 text-white text-sm font-semibold hover:bg-blue-700"
              >
                Start DM Automation
              </button>
            ) : (
              <button
                onClick={handleStopDM}
                className="px-4 py-2 rounded-lg bg-red-600 text-white text-sm font-semibold hover:bg-red-700"
              >
                Stop DM Automation
              </button>
            )}
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-gray-700 mb-1">Target Roles (comma-separated)</label>
            <input
              type="text"
              className="w-full border rounded-lg px-3 py-2 text-sm"
              value={targetRoles}
              onChange={(e) => setTargetRoles(e.target.value)}
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-gray-700 mb-1">Location</label>
            <input
              type="text"
              className="w-full border rounded-lg px-3 py-2 text-sm"
              value={location}
              onChange={(e) => setLocation(e.target.value)}
            />
          </div>
        </div>
        {runMsg && <p className="text-xs font-medium text-blue-700">{runMsg}</p>}
      </div>
      <div className="bg-white rounded-xl border border-gray-200 p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-base font-bold text-gray-900">Recruiter Outreach Settings</h2>
            <p className="text-xs text-gray-500">
              Placeholders: {"{first_name}"}, {"{company}"}, {"{role}"}, {"{my_name}"}, {"{portfolio_url}"}, {"{years_experience}"}, {"{skills}"}
            </p>
          </div>
          <label className="flex items-center gap-2 text-sm font-medium">
            <input
              type="checkbox"
              checked={!!settings.outreach_enabled}
              onChange={(e) => setSettings({ ...settings, outreach_enabled: e.target.checked })}
            />
            Enable Outreach
          </label>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-gray-700 mb-1">Outreach Mode</label>
            <select
              className="w-full border rounded-lg px-3 py-2 text-sm"
              value={settings.outreach_mode || "dry_run"}
              onChange={(e) => setSettings({ ...settings, outreach_mode: e.target.value })}
            >
              <option value="dry_run">Dry Run (Review before sending)</option>
              <option value="connect_only">Connect Only</option>
              <option value="connect_and_message">Connect &amp; Message (with Resume)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-gray-700 mb-1">Portfolio URL</label>
            <input
              type="url"
              className="w-full border rounded-lg px-3 py-2 text-sm"
              placeholder="https://yourportfolio.dev"
              value={settings.portfolio_url || ""}
              onChange={(e) => setSettings({ ...settings, portfolio_url: e.target.value })}
            />
          </div>
        </div>

        <div className="grid grid-cols-3 gap-4">
          <div>
            <label className="block text-xs font-semibold text-gray-700 mb-1">Max Requests / Day</label>
            <input
              type="number"
              className="w-full border rounded-lg px-3 py-2 text-sm"
              value={caps.max_connection_requests_per_day}
              onChange={(e) => setCaps({ ...caps, max_connection_requests_per_day: Number(e.target.value) })}
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-gray-700 mb-1">Max DMs / Day</label>
            <input
              type="number"
              className="w-full border rounded-lg px-3 py-2 text-sm"
              value={caps.max_messages_per_day}
              onChange={(e) => setCaps({ ...caps, max_messages_per_day: Number(e.target.value) })}
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-gray-700 mb-1">Max People / Job</label>
            <input
              type="number"
              className="w-full border rounded-lg px-3 py-2 text-sm"
              value={caps.max_outreach_per_job}
              onChange={(e) => setCaps({ ...caps, max_outreach_per_job: Number(e.target.value) })}
            />
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-gray-700 mb-1">
              Connection Note Variants (separate with ---)
            </label>
            <textarea
              rows={5}
              className="w-full border rounded-lg px-3 py-2 text-xs font-mono"
              value={notesText}
              onChange={(e) =>
                setSettings({
                  ...settings,
                  message_templates: {
                    ...(settings.message_templates || {}),
                    connection_notes: e.target.value.split("\n---\n").map((s) => s.trim()).filter(Boolean),
                  },
                })
              }
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-gray-700 mb-1">
              DM Variants (separate with ---)
            </label>
            <textarea
              rows={5}
              className="w-full border rounded-lg px-3 py-2 text-xs font-mono"
              value={dmsText}
              onChange={(e) =>
                setSettings({
                  ...settings,
                  message_templates: {
                    ...(settings.message_templates || {}),
                    dms: e.target.value.split("\n---\n").map((s) => s.trim()).filter(Boolean),
                  },
                })
              }
            />
          </div>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={handleSave}
            disabled={saving}
            className="px-4 py-2 rounded-lg bg-gray-900 text-white text-sm font-medium hover:bg-gray-800 disabled:opacity-50"
          >
            {saving ? "Saving..." : "Save Outreach Settings"}
          </button>
          {statusMsg && <span className="text-xs text-gray-600">{statusMsg}</span>}
        </div>
      </div>

      <div className="bg-white rounded-xl border border-gray-200 p-5">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-base font-bold text-gray-900">Live Outreach Log</h3>
          <div className="flex gap-3 text-xs text-gray-600">
            <span>Found: {stats.found || 0}</span>
            <span>Sent: {stats.requests_sent || 0}</span>
            <span>DMs: {stats.dm_sent || 0}</span>
            <span>Skipped: {stats.skipped || 0}</span>
          </div>
        </div>

        {records.length === 0 ? (
          <p className="text-sm text-gray-500">No outreach records yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b text-gray-500">
                  <th className="py-2 pr-3">Recruiter</th>
                  <th className="py-2 pr-3">Company / Role</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Preview</th>
                  <th className="py-2">Actions</th>
                </tr>
              </thead>
              <tbody>
                {records.map((r) => (
                  <tr key={r.id} className="border-b last:border-0">
                    <td className="py-2 pr-3 font-medium">
                      <a href={r.profile_url} target="_blank" rel="noreferrer" className="text-blue-600 hover:underline">
                        {r.name}
                      </a>
                      <div className="text-gray-400">{r.degree}</div>
                    </td>
                    <td className="py-2 pr-3">
                      <div className="font-medium">{r.company}</div>
                      <div className="text-gray-500">{r.role}</div>
                    </td>
                    <td className="py-2 pr-3">
                      <span className="px-2 py-0.5 rounded bg-gray-100 text-gray-800">{r.status}</span>
                    </td>
                    <td className="py-2 pr-3 max-w-xs truncate text-gray-600" title={r.dm_text || r.connection_note}>
                      {r.connection_note || r.dm_text}
                    </td>
                    <td className="py-2 flex gap-2">
                      {r.status === "found" && (
                        <>
                          <button
                            onClick={() => handleAction(r.id, "approve")}
                            className="px-2 py-1 rounded bg-green-600 text-white hover:bg-green-700"
                          >
                            Approve &amp; Send
                          </button>
                          <button
                            onClick={() => handleAction(r.id, "skip")}
                            className="px-2 py-1 rounded bg-gray-200 text-gray-700 hover:bg-gray-300"
                          >
                            Skip
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
