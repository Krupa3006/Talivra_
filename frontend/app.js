javascript
const API = '';

function showSection(section) {
    hideModals();
    ['.hero','.stats-strip','.features','.steps','.testimonials','.cta','.footer']
        .forEach(s => document.querySelector(s)?.classList.add('hidden'));
    if (section === 'login') document.getElementById('login-modal').classList.remove('hidden');
    else if (section === 'register') document.getElementById('register-modal').classList.remove('hidden');
    else if (section === 'dashboard') {
        document.getElementById('dashboard').classList.remove('hidden');
        loadStats(); loadCVs();
    }
}

function hideModals() {
    document.getElementById('login-modal')?.classList.add('hidden');
    document.getElementById('register-modal')?.classList.add('hidden');
}

function hideDashboard() {
    document.getElementById('dashboard')?.classList.add('hidden');
    ['.hero','.stats-strip','.features','.steps','.testimonials','.cta','.footer']
        .forEach(s => document.querySelector(s)?.classList.remove('hidden'));
}

function switchTab(tab, btn) {
    document.querySelectorAll('.tab-panel').forEach(p => p.classList.remove('active'));
    document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
    document.getElementById(`tab-${tab}`)?.classList.add('active');
    if (btn) btn.classList.add('active');
    if (tab === 'overview') { loadStats(); loadCVs(); }
    if (tab === 'tracker') loadTracker();
    if (tab === 'tailor') loadCVSelect();
}

function handleLogin(e) { e.preventDefault(); showSection('dashboard'); }
function handleRegister(e) { e.preventDefault(); showSection('dashboard'); }

async function apiCall(url, opts = {}) {
    try {
        const r = await fetch(API + url, {
            headers: { 'Content-Type': 'application/json', ...opts.headers }, ...opts
        });
        return await r.json();
    } catch (e) { console.error(e); return { error: e.message }; }
}

async function loadStats() {
    const s = await apiCall('/api/stats');
    if (s.error) return;
    document.getElementById('stat-cvs').textContent = s.cvs_uploaded || 0;
    document.getElementById('stat-total').textContent = s.total_jobs || 0;
    document.getElementById('stat-applied').textContent = s.applied || 0;
    document.getElementById('stat-interviewing').textContent = s.interviewing || 0;
    document.getElementById('stat-offered').textContent = s.offered || 0;
}

const uploadZone = document.getElementById('upload-zone');
if (uploadZone) {
    uploadZone.addEventListener('click', () => document.getElementById('file-input').click());
    uploadZone.addEventListener('dragover', e => {
        e.preventDefault();
        uploadZone.style.borderColor = 'var(--accent)';
        uploadZone.style.background = 'var(--accent-g)';
    });
    uploadZone.addEventListener('dragleave', () => {
        uploadZone.style.borderColor = '';
        uploadZone.style.background = '';
    });
    uploadZone.addEventListener('drop', e => {
        e.preventDefault();
        uploadZone.style.borderColor = '';
        uploadZone.style.background = '';
        if (e.dataTransfer.files[0]) uploadFile(e.dataTransfer.files[0]);
    });
}

function handleUpload(input) { if (input.files[0]) uploadFile(input.files[0]); }

async function uploadFile(file) {
    const zone = document.getElementById('upload-zone');
    zone.innerHTML = '<div class="spinner"></div><p style="margin-top:10px">Uploading & parsing with AI...</p>';
    const fd = new FormData();
    fd.append('file', file);
    try {
        const r = await fetch(API + '/api/upload', { method: 'POST', body: fd });
        const d = await r.json();
        if (d.error) { zone.innerHTML = `<p style="color:var(--red)">${d.error}</p>`; return; }
        zone.innerHTML = `<div class="upload-big-icon">✅</div><p><strong>${d.filename}</strong> uploaded!</p><span class="upload-hint">Parsed data below</span>`;
        const p = d.parsed;
        let h = '';
        if (p.name) h += `<div class="parsed-item"><label>Name</label><p>${p.name}</p></div>`;
        if (p.email) h += `<div class="parsed-item"><label>Email</label><p>${p.email}</p></div>`;
        if (p.phone) h += `<div class="parsed-item"><label>Phone</label><p>${p.phone}</p></div>`;
        if (p.skills?.length) h += `<div class="parsed-item"><label>Skills</label><p>${p.skills.join(', ')}</p></div>`;
        if (p.summary) h += `<div class="parsed-item"><label>Summary</label><p>${p.summary}</p></div>`;
        if (p.experience?.length) {
            h += `<div class="parsed-item"><label>Experience</label>`;
            p.experience.forEach(e => h += `<p><strong>${e.title}</strong> at ${e.company} (${e.duration})</p>`);
            h += `</div>`;
        }
        if (p.education?.length) {
            h += `<div class="parsed-item"><label>Education</label>`;
            p.education.forEach(e => h += `<p><strong>${e.degree}</strong> — ${e.institution} (${e.year})</p>`);
            h += `</div>`;
        }
        document.getElementById('parsed-data').innerHTML = h;
        document.getElementById('upload-result').classList.remove('hidden');
        loadCVs();
    } catch (e) { zone.innerHTML = `<p style="color:var(--red)">${e.message}</p>`; }
}

async function loadCVs() {
    const cvs = await apiCall('/api/cvs');
    const el = document.getElementById('cv-list');
    if (!cvs?.length) { el.innerHTML = '<p class="empty">No CVs uploaded yet. <a href="#" onclick="switchTab(\'upload\',this)">Upload one →</a></p>'; return; }
    el.innerHTML = cvs.map(c => `<div class="cv-item"><div><span>📄 ${c.filename}</span><br><small>${new Date(c.created_at).toLocaleDateString()}</small></div></div>`).join('');
}

async function searchJobs() {
    const q = document.getElementById('search-query').value;
    const src = document.getElementById('search-source').value;
    const el = document.getElementById('search-results');
    el.innerHTML = '<div class="loading-text"><div class="spinner" style="margin:0 auto 10px"></div>Searching...</div>';
    const d = await apiCall(`/api/jobs/search?query=${encodeURIComponent(q)}&source=${src}`);
    if (d.error || !d.jobs?.length) { el.innerHTML = `<p class="empty">No jobs found for "${q}".</p>`; return; }
    el.innerHTML = `<p style="color:var(--text-3);margin-bottom:10px">${d.count} jobs found</p>` +
        d.jobs.map(j => `
            <div class="job-card">
                <div class="job-top">
                    <div><h4>${j.title}</h4><div class="job-company">${j.company}</div></div>
                    <span class="source-tag">${j.source}</span>
                </div>
                <div class="job-location">📍 ${j.location}</div>
                <p class="job-desc">${(j.description||'').substring(0,200)}...</p>
                <div class="job-actions">
                    <button class="btn-save-job" onclick='saveJob(${JSON.stringify(j).replace(/'/g,"&#39;")})'>💾 Save</button>
                    <a href="${j.url}" target="_blank" class="btn-view-job">🔗 View</a>
                </div>
            </div>
        `).join('');
}

async function saveJob(job) {
    const r = await apiCall('/api/jobs', { method: 'POST', body: JSON.stringify(job) });
    if (r.job_id) { alert('Job saved!'); loadStats(); }
}

async function loadTracker(status) {
    const url = status ? `/api/jobs?status=${status}` : '/api/jobs';
    const jobs = await apiCall(url);
    const el = document.getElementById('tracker-list');
    if (!jobs?.length) { el.innerHTML = '<p class="empty">No jobs tracked yet. <a href="#" onclick="switchTab(\'jobs\',this)">Search →</a></p>'; return; }
    el.innerHTML = jobs.map(j => `
        <div class="tracker-card">
            <div class="tracker-info">
                <h4>${j.title}</h4>
                <p>${j.company} · ${j.source} · ${new Date(j.created_at).toLocaleDateString()}</p>
            </div>
            <div class="tracker-right">
                <span class="badge badge-${j.status}">${j.status}</span>
                <select class="status-select" onchange="updateStatus(${j.id},this.value)">
                    ${['saved','applied','interviewing','offered','rejected']
                        .map(s => `<option value="${s}" ${j.status===s?'selected':''}>${s}</option>`).join('')}
                </select>
                <button class="btn-del" onclick="deleteJob(${j.id})">🗑</button>
            </div>
        </div>
    `).join('');
}

async function updateStatus(id, status) {
    await apiCall(`/api/jobs/${id}/status`, { method: 'PUT', body: JSON.stringify({ status }) });
    loadTracker(); loadStats();
}

async function deleteJob(id) {
    if (!confirm('Delete?')) return;
    await apiCall(`/api/jobs/${id}`, { method: 'DELETE' });
    loadTracker(); loadStats();
}

function filterJobs(status, btn) {
    document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    loadTracker(status);
}

async function loadCVSelect() {
    const cvs = await apiCall('/api/cvs');
    const sel = document.getElementById('tailor-cv-select');
    if (!cvs?.length) { sel.innerHTML = '<option value="">Upload a CV first</option>'; return; }
    sel.innerHTML = cvs.map(c => `<option value="${c.id}">${c.filename}</option>`).join('');
}

async function tailorResume() {
    const cvId = document.getElementById('tailor-cv-select').value;
    const jd = document.getElementById('tailor-jd').value;
    if (!cvId || !jd) { alert('Select a CV and paste a job description'); return; }
    const out = document.getElementById('tailor-output');
    document.getElementById('tailor-result').classList.remove('hidden');
    out.innerHTML = '<div class="spinner"></div> Tailoring...';
    const r = await apiCall('/api/tailor', { method: 'POST', body: JSON.stringify({ cv_id: +cvId, job_description: jd }) });
    out.textContent = r.tailored_resume || 'Error';
}

async function generateCoverLetter() {
    const cvId = document.getElementById('tailor-cv-select').value;
    const jd = document.getElementById('tailor-jd').value;
    const co = document.getElementById('tailor-company').value || 'the company';
    if (!cvId || !jd) { alert('Select a CV and paste a job description'); return; }
    const out = document.getElementById('tailor-output');
    document.getElementById('tailor-result').classList.remove('hidden');
    out.innerHTML = '<div class="spinner"></div> Writing...';
    const r = await apiCall('/api/cover-letter', { method: 'POST', body: JSON.stringify({ cv_id: +cvId, job_description: jd, company: co }) });
    out.textContent = r.cover_letter || 'Error';
}

function copyResult() {
    navigator.clipboard.writeText(document.getElementById('tailor-output').textContent)
        .then(() => alert('Copied!'));
}

console.log('Talivra loaded ✦');
