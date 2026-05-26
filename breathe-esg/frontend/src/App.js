import React, { useState, useEffect } from 'react';
import axios from 'axios';
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend } from 'recharts';

const API = process.env.REACT_APP_API_URL || 'http://localhost:8000/api';

const COLORS = { 1: '#e53e3e', 2: '#3182ce', 3: '#38a169' };
const STATUS_COLORS = { PENDING: '#d69e2e', APPROVED: '#38a169', REJECTED: '#e53e3e', FLAGGED: '#e53e3e' };
const SOURCE_ICONS = { SAP: '🏭', UTILITY: '⚡', TRAVEL: '✈️' };

function App() {
  const [view, setView] = useState('dashboard');
  const [tenants, setTenants] = useState([]);
  const [selectedTenant, setSelectedTenant] = useState(null);
  const [stats, setStats] = useState(null);
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(false);
  const [filterStatus, setFilterStatus] = useState('');
  const [filterSource, setFilterSource] = useState('');
  const [filterFlagged, setFilterFlagged] = useState(false);
  const [selectedRecord, setSelectedRecord] = useState(null);
  const [auditLog, setAuditLog] = useState([]);
  const [uploadForm, setUploadForm] = useState({ source_type: 'SAP', file: null });
  const [uploadMsg, setUploadMsg] = useState('');
  const [newTenantName, setNewTenantName] = useState('');

  useEffect(() => { fetchTenants(); }, []);
  useEffect(() => { if (selectedTenant) { fetchStats(); fetchRecords(); } }, [selectedTenant, filterStatus, filterSource, filterFlagged]);

  const fetchTenants = async () => {
    const res = await axios.get(`${API}/tenants/`);
    setTenants(res.data);
    if (res.data.length > 0 && !selectedTenant) setSelectedTenant(res.data[0]);
  };

  const fetchStats = async () => {
    const res = await axios.get(`${API}/dashboard/?tenant_id=${selectedTenant.id}`);
    setStats(res.data);
  };

  const fetchRecords = async () => {
    setLoading(true);
    let url = `${API}/records/?tenant_id=${selectedTenant.id}`;
    if (filterStatus) url += `&status=${filterStatus}`;
    if (filterSource) url += `&source_type=${filterSource}`;
    if (filterFlagged) url += `&flagged=true`;
    const res = await axios.get(url);
    setRecords(res.data);
    setLoading(false);
  };

  const doAction = async (recordId, action, note = '') => {
    await axios.patch(`${API}/records/${recordId}/`, { action, note, reviewed_by: 'analyst@company.com' });
    fetchRecords();
    fetchStats();
    if (selectedRecord?.id === recordId) {
      const res = await axios.get(`${API}/records/${recordId}/`);
      setSelectedRecord(res.data);
      const logs = await axios.get(`${API}/records/${recordId}/audit/`);
      setAuditLog(logs.data);
    }
  };

  const openRecord = async (rec) => {
    setSelectedRecord(rec);
    const logs = await axios.get(`${API}/records/${rec.id}/audit/`);
    setAuditLog(logs.data);
    setView('detail');
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!uploadForm.file || !selectedTenant) return;
    const fd = new FormData();
    fd.append('source_type', uploadForm.source_type);
    fd.append('tenant_id', selectedTenant.id);
    fd.append('file', uploadForm.file);
    try {
      const res = await axios.post(`${API}/upload/`, fd);
      setUploadMsg(`✅ ${res.data.message} ${res.data.errors.length > 0 ? `(${res.data.errors.length} errors)` : ''}`);
      fetchStats(); fetchRecords();
    } catch (err) {
      setUploadMsg(`❌ Upload failed: ${err.response?.data?.error || err.message}`);
    }
  };

  const createTenant = async () => {
    if (!newTenantName) return;
    const slug = newTenantName.toLowerCase().replace(/\s+/g, '-');
    const res = await axios.post(`${API}/tenants/`, { name: newTenantName, slug });
    setTenants([...tenants, res.data]);
    setSelectedTenant(res.data);
    setNewTenantName('');
  };

  // Prepare chart data
  const scopeChartData = stats ? [
    { name: 'Scope 1', co2e: Math.round(stats.scope_breakdown?.scope_1?.co2e_kg || 0), fill: '#e53e3e' },
    { name: 'Scope 2', co2e: Math.round(stats.scope_breakdown?.scope_2?.co2e_kg || 0), fill: '#3182ce' },
    { name: 'Scope 3', co2e: Math.round(stats.scope_breakdown?.scope_3?.co2e_kg || 0), fill: '#38a169' },
  ] : [];

  const sourceChartData = stats ? [
    { name: 'SAP', value: stats.by_source?.SAP || 0 },
    { name: 'Utility', value: stats.by_source?.UTILITY || 0 },
    { name: 'Travel', value: stats.by_source?.TRAVEL || 0 },
  ] : [];

  const PIE_COLORS = ['#744210', '#2b6cb0', '#276749'];

  return (
    <div style={{ display: 'flex', minHeight: '100vh' }}>
      {/* Sidebar */}
      <aside style={{ width: 220, background: '#1a365d', color: '#fff', padding: 24, flexShrink: 0 }}>
        <div style={{ fontSize: 20, fontWeight: 700, marginBottom: 8 }}>🌿 Breathe ESG</div>
        <div style={{ fontSize: 12, color: '#90cdf4', marginBottom: 24 }}>Emissions Data Platform</div>

        <div style={{ marginBottom: 16 }}>
          <div style={{ fontSize: 11, color: '#90cdf4', marginBottom: 6, textTransform: 'uppercase' }}>Client</div>
          <select value={selectedTenant?.id || ''} onChange={e => setSelectedTenant(tenants.find(t => t.id == e.target.value))}
            style={{ width: '100%', padding: '6px 8px', borderRadius: 6, border: 'none', fontSize: 13 }}>
            {tenants.map(t => <option key={t.id} value={t.id}>{t.name}</option>)}
          </select>
          <div style={{ display: 'flex', gap: 6, marginTop: 8 }}>
            <input value={newTenantName} onChange={e => setNewTenantName(e.target.value)}
              placeholder="New client..." style={{ flex: 1, padding: '4px 6px', borderRadius: 4, border: 'none', fontSize: 12 }} />
            <button onClick={createTenant} style={{ background: '#3182ce', color: '#fff', border: 'none', borderRadius: 4, padding: '4px 8px', cursor: 'pointer', fontSize: 12 }}>+</button>
          </div>
        </div>

        {[['dashboard', '📊 Dashboard'], ['records', '📋 Records'], ['upload', '⬆️ Upload'], ].map(([v, label]) => (
          <div key={v} onClick={() => setView(v)}
            style={{ padding: '10px 12px', borderRadius: 8, cursor: 'pointer', marginBottom: 4,
              background: view === v ? '#2a4a7f' : 'transparent', fontWeight: view === v ? 600 : 400, fontSize: 14 }}>
            {label}
          </div>
        ))}
      </aside>

      {/* Main */}
      <main style={{ flex: 1, padding: 32, overflowY: 'auto' }}>

        {/* DASHBOARD */}
        {view === 'dashboard' && stats && (
          <div>
            <h1 style={{ fontSize: 24, fontWeight: 700, marginBottom: 24 }}>Dashboard — {selectedTenant?.name}</h1>

            {/* KPI cards */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16, marginBottom: 32 }}>
              {[
                { label: 'Total CO₂e', value: `${(stats.total_co2e_kg / 1000).toFixed(1)} tCO₂e`, color: '#2d3748' },
                { label: 'Pending Review', value: stats.pending, color: '#d69e2e' },
                { label: 'Approved', value: stats.approved, color: '#38a169' },
                { label: 'Flagged', value: stats.flagged, color: '#e53e3e' },
              ].map(card => (
                <div key={card.label} style={{ background: '#fff', borderRadius: 12, padding: 20, boxShadow: '0 1px 4px rgba(0,0,0,0.1)' }}>
                  <div style={{ fontSize: 13, color: '#718096', marginBottom: 8 }}>{card.label}</div>
                  <div style={{ fontSize: 28, fontWeight: 700, color: card.color }}>{card.value}</div>
                </div>
              ))}
            </div>

            {/* Charts */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
              <div style={{ background: '#fff', borderRadius: 12, padding: 24, boxShadow: '0 1px 4px rgba(0,0,0,0.1)' }}>
                <h3 style={{ marginBottom: 16, fontSize: 16, fontWeight: 600 }}>Emissions by Scope (kg CO₂e)</h3>
                <ResponsiveContainer width="100%" height={220}>
                  <BarChart data={scopeChartData}>
                    <XAxis dataKey="name" />
                    <YAxis />
                    <Tooltip formatter={v => [`${v.toLocaleString()} kg`, 'CO₂e']} />
                    <Bar dataKey="co2e" fill="#3182ce" radius={[4,4,0,0]}>
                      {scopeChartData.map((e, i) => <Cell key={i} fill={e.fill} />)}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>

              <div style={{ background: '#fff', borderRadius: 12, padding: 24, boxShadow: '0 1px 4px rgba(0,0,0,0.1)' }}>
                <h3 style={{ marginBottom: 16, fontSize: 16, fontWeight: 600 }}>Records by Source</h3>
                <ResponsiveContainer width="100%" height={220}>
                  <PieChart>
                    <Pie data={sourceChartData} dataKey="value" nameKey="name" cx="50%" cy="50%" outerRadius={80} label={({name, value}) => `${name}: ${value}`}>
                      {sourceChartData.map((_, i) => <Cell key={i} fill={PIE_COLORS[i]} />)}
                    </Pie>
                    <Legend />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </div>

            {/* Scope breakdown table */}
            <div style={{ background: '#fff', borderRadius: 12, padding: 24, boxShadow: '0 1px 4px rgba(0,0,0,0.1)', marginTop: 24 }}>
              <h3 style={{ marginBottom: 16, fontSize: 16, fontWeight: 600 }}>Scope Breakdown</h3>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 14 }}>
                <thead>
                  <tr style={{ background: '#f7fafc' }}>
                    {['Scope', 'Description', 'Records', 'CO₂e (tonnes)'].map(h => (
                      <th key={h} style={{ padding: '10px 16px', textAlign: 'left', fontWeight: 600, color: '#4a5568' }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {[
                    [1, 'Direct emissions (fuel combustion)', 'scope_1'],
                    [2, 'Indirect — purchased electricity', 'scope_2'],
                    [3, 'Value chain — travel & procurement', 'scope_3'],
                  ].map(([scope, desc, key]) => (
                    <tr key={scope} style={{ borderTop: '1px solid #e2e8f0' }}>
                      <td style={{ padding: '12px 16px' }}>
                        <span style={{ background: COLORS[scope], color: '#fff', borderRadius: 4, padding: '2px 8px', fontSize: 12, fontWeight: 600 }}>
                          Scope {scope}
                        </span>
                      </td>
                      <td style={{ padding: '12px 16px', color: '#4a5568' }}>{desc}</td>
                      <td style={{ padding: '12px 16px', fontWeight: 600 }}>{stats.scope_breakdown?.[key]?.count || 0}</td>
                      <td style={{ padding: '12px 16px', fontWeight: 600 }}>{((stats.scope_breakdown?.[key]?.co2e_kg || 0) / 1000).toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* RECORDS */}
        {view === 'records' && (
          <div>
            <h1 style={{ fontSize: 24, fontWeight: 700, marginBottom: 24 }}>Records — {selectedTenant?.name}</h1>

            {/* Filters */}
            <div style={{ display: 'flex', gap: 12, marginBottom: 20, flexWrap: 'wrap', alignItems: 'center' }}>
              {[['', 'All Status'], ['PENDING', 'Pending'], ['APPROVED', 'Approved'], ['REJECTED', 'Rejected'], ['FLAGGED', 'Flagged']].map(([val, label]) => (
                <button key={val} onClick={() => setFilterStatus(val)}
                  style={{ padding: '6px 16px', borderRadius: 20, border: '2px solid', cursor: 'pointer', fontSize: 13,
                    borderColor: filterStatus === val ? '#3182ce' : '#e2e8f0',
                    background: filterStatus === val ? '#3182ce' : '#fff',
                    color: filterStatus === val ? '#fff' : '#4a5568', fontWeight: filterStatus === val ? 600 : 400 }}>
                  {label}
                </button>
              ))}
              <select value={filterSource} onChange={e => setFilterSource(e.target.value)}
                style={{ padding: '6px 12px', borderRadius: 8, border: '1px solid #e2e8f0', fontSize: 13 }}>
                <option value="">All Sources</option>
                <option value="SAP">SAP</option>
                <option value="UTILITY">Utility</option>
                <option value="TRAVEL">Travel</option>
              </select>
              <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 13, cursor: 'pointer' }}>
                <input type="checkbox" checked={filterFlagged} onChange={e => setFilterFlagged(e.target.checked)} />
                Flagged only
              </label>
              <span style={{ marginLeft: 'auto', fontSize: 13, color: '#718096' }}>{records.length} records</span>
            </div>

            {loading ? <div style={{ textAlign: 'center', padding: 40, color: '#718096' }}>Loading...</div> : (
              <div style={{ background: '#fff', borderRadius: 12, boxShadow: '0 1px 4px rgba(0,0,0,0.1)', overflow: 'hidden' }}>
                <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
                  <thead>
                    <tr style={{ background: '#f7fafc' }}>
                      {['Date', 'Source', 'Scope', 'Category', 'Description', 'CO₂e (kg)', 'Status', 'Actions'].map(h => (
                        <th key={h} style={{ padding: '12px 16px', textAlign: 'left', fontWeight: 600, color: '#4a5568', whiteSpace: 'nowrap' }}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {records.map(rec => (
                      <tr key={rec.id} style={{ borderTop: '1px solid #e2e8f0', background: rec.is_flagged ? '#fff5f5' : 'transparent' }}>
                        <td style={{ padding: '10px 16px', whiteSpace: 'nowrap' }}>{rec.activity_date}</td>
                        <td style={{ padding: '10px 16px' }}>{SOURCE_ICONS[rec.source_type]} {rec.source_type}</td>
                        <td style={{ padding: '10px 16px' }}>
                          <span style={{ background: COLORS[rec.scope], color: '#fff', borderRadius: 4, padding: '2px 8px', fontSize: 11, fontWeight: 600 }}>
                            S{rec.scope}
                          </span>
                        </td>
                        <td style={{ padding: '10px 16px', maxWidth: 120, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{rec.category.replace(/_/g, ' ')}</td>
                        <td style={{ padding: '10px 16px', maxWidth: 200, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }} title={rec.activity_description}>{rec.activity_description}</td>
                        <td style={{ padding: '10px 16px', fontWeight: 600 }}>
                          {rec.is_flagged && <span title={rec.flag_reason} style={{ marginRight: 4 }}>⚠️</span>}
                          {parseFloat(rec.co2e_kg || 0).toFixed(1)}
                        </td>
                        <td style={{ padding: '10px 16px' }}>
                          <span style={{ background: STATUS_COLORS[rec.status] + '22', color: STATUS_COLORS[rec.status], borderRadius: 4, padding: '2px 8px', fontSize: 11, fontWeight: 600 }}>
                            {rec.status}
                          </span>
                        </td>
                        <td style={{ padding: '10px 16px', whiteSpace: 'nowrap' }}>
                          <button onClick={() => openRecord(rec)} style={btnStyle('#3182ce')}>View</button>
                          {rec.status === 'PENDING' && <>
                            <button onClick={() => doAction(rec.id, 'APPROVE')} style={btnStyle('#38a169')}>✓</button>
                            <button onClick={() => doAction(rec.id, 'REJECT')} style={btnStyle('#e53e3e')}>✕</button>
                            <button onClick={() => doAction(rec.id, 'FLAG', 'Manual flag')} style={btnStyle('#d69e2e')}>⚑</button>
                          </>}
                        </td>
                      </tr>
                    ))}
                    {records.length === 0 && (
                      <tr><td colSpan={8} style={{ padding: 40, textAlign: 'center', color: '#718096' }}>No records found. Upload data first.</td></tr>
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}

        {/* UPLOAD */}
        {view === 'upload' && (
          <div>
            <h1 style={{ fontSize: 24, fontWeight: 700, marginBottom: 24 }}>Upload Data — {selectedTenant?.name}</h1>
            <div style={{ background: '#fff', borderRadius: 12, padding: 32, boxShadow: '0 1px 4px rgba(0,0,0,0.1)', maxWidth: 560 }}>
              <form onSubmit={handleUpload}>
                <div style={{ marginBottom: 20 }}>
                  <label style={{ display: 'block', fontWeight: 600, marginBottom: 8, fontSize: 14 }}>Source Type</label>
                  <div style={{ display: 'flex', gap: 12 }}>
                    {[['SAP', '🏭 SAP'], ['UTILITY', '⚡ Utility'], ['TRAVEL', '✈️ Travel']].map(([val, label]) => (
                      <label key={val} style={{ flex: 1, border: `2px solid ${uploadForm.source_type === val ? '#3182ce' : '#e2e8f0'}`,
                        borderRadius: 8, padding: '10px 0', textAlign: 'center', cursor: 'pointer', fontSize: 14,
                        background: uploadForm.source_type === val ? '#ebf4ff' : '#fff', fontWeight: uploadForm.source_type === val ? 600 : 400 }}>
                        <input type="radio" value={val} checked={uploadForm.source_type === val}
                          onChange={e => setUploadForm({...uploadForm, source_type: e.target.value})} style={{ display: 'none' }} />
                        {label}
                      </label>
                    ))}
                  </div>
                </div>

                <div style={{ marginBottom: 24 }}>
                  <label style={{ display: 'block', fontWeight: 600, marginBottom: 8, fontSize: 14 }}>CSV File</label>
                  <input type="file" accept=".csv" onChange={e => setUploadForm({...uploadForm, file: e.target.files[0]})}
                    style={{ width: '100%', padding: 12, border: '2px dashed #e2e8f0', borderRadius: 8, fontSize: 13 }} />
                  <div style={{ fontSize: 12, color: '#718096', marginTop: 8 }}>
                    {uploadForm.source_type === 'SAP' && 'Expected: BUDAT, MATNR, WERKS, MENGE, MEINS, BKTXT columns (semicolon or comma separated)'}
                    {uploadForm.source_type === 'UTILITY' && 'Expected: billing_period_start, meter_id, site_name, consumption_kwh, unit, tariff columns'}
                    {uploadForm.source_type === 'TRAVEL' && 'Expected: travel_date, employee_id, trip_type, origin, destination, distance_km, nights columns'}
                  </div>
                </div>

                <button type="submit" style={{ width: '100%', padding: '12px 0', background: '#3182ce', color: '#fff', border: 'none', borderRadius: 8, fontSize: 15, fontWeight: 600, cursor: 'pointer' }}>
                  Upload & Ingest
                </button>
              </form>

              {uploadMsg && (
                <div style={{ marginTop: 20, padding: 16, borderRadius: 8, background: uploadMsg.startsWith('✅') ? '#f0fff4' : '#fff5f5',
                  color: uploadMsg.startsWith('✅') ? '#276749' : '#c53030', fontSize: 14 }}>
                  {uploadMsg}
                </div>
              )}

              <div style={{ marginTop: 24, padding: 16, background: '#f7fafc', borderRadius: 8 }}>
                <div style={{ fontWeight: 600, marginBottom: 8, fontSize: 14 }}>📥 Sample Files</div>
                <div style={{ fontSize: 13, color: '#4a5568' }}>Download sample CSV files to test the upload:</div>
                <div style={{ marginTop: 8, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                  {[['sap_sample.csv', 'SAP Sample'], ['utility_sample.csv', 'Utility Sample'], ['travel_sample.csv', 'Travel Sample']].map(([file, label]) => (
                    <a key={file} href={`${process.env.PUBLIC_URL}/samples/${file}`} download
                      style={{ padding: '6px 12px', background: '#3182ce', color: '#fff', borderRadius: 6, fontSize: 12, textDecoration: 'none' }}>
                      {label}
                    </a>
                  ))}
                </div>
              </div>
            </div>
          </div>
        )}

        {/* RECORD DETAIL */}
        {view === 'detail' && selectedRecord && (
          <div>
            <button onClick={() => setView('records')} style={{ marginBottom: 20, padding: '8px 16px', background: '#fff', border: '1px solid #e2e8f0', borderRadius: 8, cursor: 'pointer', fontSize: 14 }}>
              ← Back to Records
            </button>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 24 }}>
              <div style={{ background: '#fff', borderRadius: 12, padding: 24, boxShadow: '0 1px 4px rgba(0,0,0,0.1)' }}>
                <h2 style={{ fontSize: 18, fontWeight: 700, marginBottom: 20 }}>Record #{selectedRecord.id}</h2>
                {[
                  ['Date', selectedRecord.activity_date],
                  ['Category', selectedRecord.category?.replace(/_/g, ' ')],
                  ['Scope', `Scope ${selectedRecord.scope}`],
                  ['Description', selectedRecord.activity_description],
                  ['Raw Quantity', `${selectedRecord.quantity_raw} ${selectedRecord.unit_raw}`],
                  ['Normalized', `${parseFloat(selectedRecord.quantity_normalized).toFixed(2)} ${selectedRecord.unit_normalized}`],
                  ['Emission Factor', `${selectedRecord.emission_factor} (${selectedRecord.emission_factor_source})`],
                  ['CO₂e', `${parseFloat(selectedRecord.co2e_kg || 0).toFixed(2)} kg`],
                  ['Status', selectedRecord.status],
                  ['Flagged', selectedRecord.is_flagged ? `Yes — ${selectedRecord.flag_reason}` : 'No'],
                ].map(([label, val]) => (
                  <div key={label} style={{ display: 'flex', padding: '8px 0', borderBottom: '1px solid #f0f4f8' }}>
                    <span style={{ width: 160, fontWeight: 600, color: '#4a5568', fontSize: 13, flexShrink: 0 }}>{label}</span>
                    <span style={{ fontSize: 13 }}>{val}</span>
                  </div>
                ))}

                {!selectedRecord.is_locked && selectedRecord.status === 'PENDING' && (
                  <div style={{ marginTop: 20, display: 'flex', gap: 10 }}>
                    <button onClick={() => doAction(selectedRecord.id, 'APPROVE')} style={{ ...btnStyle('#38a169'), padding: '8px 20px', fontSize: 14 }}>✓ Approve</button>
                    <button onClick={() => doAction(selectedRecord.id, 'REJECT')} style={{ ...btnStyle('#e53e3e'), padding: '8px 20px', fontSize: 14 }}>✕ Reject</button>
                    <button onClick={() => doAction(selectedRecord.id, 'FLAG', 'Requires further investigation')} style={{ ...btnStyle('#d69e2e'), padding: '8px 20px', fontSize: 14 }}>⚑ Flag</button>
                  </div>
                )}
                {selectedRecord.status === 'APPROVED' && !selectedRecord.is_locked && (
                  <button onClick={() => doAction(selectedRecord.id, 'LOCK')} style={{ ...btnStyle('#2d3748'), marginTop: 20, padding: '8px 20px', fontSize: 14 }}>🔒 Lock for Audit</button>
                )}
                {selectedRecord.is_locked && <div style={{ marginTop: 20, color: '#38a169', fontWeight: 600 }}>🔒 Locked for audit</div>}
              </div>

              <div>
                <div style={{ background: '#fff', borderRadius: 12, padding: 24, boxShadow: '0 1px 4px rgba(0,0,0,0.1)', marginBottom: 24 }}>
                  <h3 style={{ fontSize: 16, fontWeight: 700, marginBottom: 16 }}>Raw Source Data</h3>
                  <pre style={{ fontSize: 11, background: '#f7fafc', padding: 12, borderRadius: 8, overflow: 'auto', maxHeight: 200 }}>
                    {JSON.stringify(selectedRecord.raw_data, null, 2)}
                  </pre>
                </div>

                <div style={{ background: '#fff', borderRadius: 12, padding: 24, boxShadow: '0 1px 4px rgba(0,0,0,0.1)' }}>
                  <h3 style={{ fontSize: 16, fontWeight: 700, marginBottom: 16 }}>Audit Trail</h3>
                  {auditLog.length === 0 ? <div style={{ color: '#718096', fontSize: 13 }}>No actions taken yet.</div> : (
                    auditLog.map(log => (
                      <div key={log.id} style={{ padding: '10px 0', borderBottom: '1px solid #f0f4f8', fontSize: 13 }}>
                        <div style={{ fontWeight: 600 }}>{log.action} <span style={{ fontWeight: 400, color: '#718096' }}>by {log.performed_by}</span></div>
                        <div style={{ color: '#718096', fontSize: 12 }}>{new Date(log.performed_at).toLocaleString()}</div>
                        {log.note && <div style={{ color: '#4a5568', marginTop: 4 }}>{log.note}</div>}
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

const btnStyle = (bg) => ({
  padding: '4px 10px', background: bg, color: '#fff', border: 'none',
  borderRadius: 6, cursor: 'pointer', fontSize: 12, marginRight: 4,
  fontWeight: 600,
});

export default App;
