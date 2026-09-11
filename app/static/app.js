/* =========================================================================
   College AI Assistant - Frontend application logic
   ========================================================================= */
const API_BASE = '/api/v1';

/* ---------------- Token management ---------------- */
const TokenManager = {
    getToken() { return localStorage.getItem('access_token'); },
    setToken(t) { localStorage.setItem('access_token', t); },
    clear() { localStorage.removeItem('access_token'); },
    authed() { return !!this.getToken(); }
};

let CURRENT = {
    user: null,
    departments: [],
    courses: [],
    students: [],
    enrollments: [],
    requests: [],
    documents: [],
    users: [],
    student: null,
    stuRequests: [],
    activeRole: null
};

/* ---------------- Small utilities ---------------- */
function esc(v) {
// Escape HTML characters
function setChatInput(containerId, text) {
  var input = document.getElementById(containerId + '-input');
  if (input) input.value = text;
}

    if (v === null || v === undefined) return '';
    return String(v).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
function setChatInput(containerId, text) {
    var input = document.getElementById(containerId + '-input');
    if (input) input.value = text;
}

function toast(msg, type = 'info') {
    const wrap = document.getElementById('toastWrap');
    const el = document.createElement('div');
    el.className = `toast ${type}`;
    el.textContent = msg;
    wrap.appendChild(el);
    setTimeout(() => { el.style.opacity = '0'; setTimeout(() => el.remove(), 300); }, 3200);
}

function badge(status) {
    return `<span class="badge badge-${esc(status)}">${esc(status.replace('_', ' '))}</span>`;
}

function fmtDate(v) {
    if (!v) return '—';
    const d = new Date(v);
    if (isNaN(d)) return '—';
    return d.toLocaleString();
}

function statusButton(label, fn, cls = 'btn-secondary') {
    return `<button class="btn ${cls} btn-sm" onclick="${fn}">${esc(label)}</button>`;
}

/* ---------------- API layer ---------------- */
const API = {
    async request(endpoint, options = {}) {
        const headers = { ...(options.headers || {}) };
        const token = TokenManager.getToken();
        if (token) headers['Authorization'] = `Bearer ${token}`;
        const isForm = options.body instanceof FormData;
        if (!isForm && options.body && !headers['Content-Type']) headers['Content-Type'] = 'application/json';
        const response = await fetch(`${API_BASE}${endpoint}`, { ...options, headers });
        if (!response.ok) {
            const err = await response.json().catch(() => ({ detail: 'An error occurred' }));
            let msg = err.detail || err.message || 'An error occurred';
            if (Array.isArray(msg)) msg = msg.map(m => m.msg).join('; ');
            throw new Error(msg);
        }
        if (response.status === 204) return null;
        return response.json();
    },

    login(email, password) {
        const fd = new FormData();
        fd.append('username', email);
        fd.append('password', password);
        return fetch(`${API_BASE}/auth/login`, { method: 'POST', body: fd })
            .then(async (r) => {
                if (!r.ok) { const e = await r.json().catch(() => ({ detail: 'Login failed' })); throw new Error(e.detail || 'Login failed'); }
                return r.json();
            });
    },
    me() { return this.request('/auth/me'); },
    register(data) { return this.request('/auth/register', { method: 'POST', body: JSON.stringify(data) }); },

    departments() { return this.request('/departments'); },
    createDepartment(d) { return this.request('/departments', { method: 'POST', body: JSON.stringify(d) }); },
    updateDepartment(id, d) { return this.request(`/departments/${id}`, { method: 'PATCH', body: JSON.stringify(d) }); },
    deleteDepartment(id) { return this.request(`/departments/${id}`, { method: 'DELETE' }); },

    courses() { return this.request('/courses'); },
    createCourse(d) { return this.request('/courses', { method: 'POST', body: JSON.stringify(d) }); },
    updateCourse(id, d) { return this.request(`/courses/${id}`, { method: 'PATCH', body: JSON.stringify(d) }); },
    deleteCourse(id) { return this.request(`/courses/${id}`, { method: 'DELETE' }); },

    students() { return this.request('/students'); },
    createStudent(d) { return this.request('/students', { method: 'POST', body: JSON.stringify(d) }); },
    updateStudent(id, d) { return this.request(`/students/${id}`, { method: 'PATCH', body: JSON.stringify(d) }); },
    deleteStudent(id) { return this.request(`/students/${id}`, { method: 'DELETE' }); },

    enrollments() { return this.request('/enrollments'); },
    createEnrollment(d) { return this.request('/enrollments', { method: 'POST', body: JSON.stringify(d) }); },
    updateEnrollment(id, d) { return this.request(`/enrollments/${id}`, { method: 'PATCH', body: JSON.stringify(d) }); },
    deleteEnrollment(id) { return this.request(`/enrollments/${id}`, { method: 'DELETE' }); },

    serviceRequests() { return this.request('/service-requests'); },
    createServiceRequest(d) { return this.request('/service-requests', { method: 'POST', body: JSON.stringify(d) }); },
    updateServiceRequest(id, d) { return this.request(`/service-requests/${id}`, { method: 'PATCH', body: JSON.stringify(d) }); },
    deleteServiceRequest(id) { return this.request(`/service-requests/${id}`, { method: 'DELETE' }); },

    documents() { return this.request('/documents'); },
    reindexDocument(id) { return this.request(`/documents/${id}/reindex`, { method: 'POST' }); },
    indexPending() { return this.request('/documents/index', { method: 'POST' }); },
    deleteDocument(id) { return this.request(`/documents/${id}`, { method: 'DELETE' }); },
    uploadDocument(file) {
        const fd = new FormData();
        fd.append('file', file);
        return this.request('/documents', { method: 'POST', body: fd });
    },

    chatSessions() { return this.request('/chat/sessions'); },
    chatSession(id) { return this.request(`/chat/sessions/${id}`); },
    createChatSession(title) { return this.request('/chat/sessions', { method: 'POST', body: JSON.stringify({ title: title || 'New conversation' }) }); },
    deleteChatSession(id) { return this.request(`/chat/sessions/${id}`, { method: 'DELETE' }); },
    chat(message, sessionId) { return this.request('/chat', { method: 'POST', body: JSON.stringify({ message, session_id: sessionId || null }) }); },

    studentDashboard() { return this.request('/student/dashboard'); },

    users() { return this.request('/users'); },
    createUser(d) { return this.request('/users', { method: 'POST', body: JSON.stringify(d) }); },
    deleteUser(id) { return this.request(`/users/${id}`, { method: 'DELETE' }); }
};

/* =========================================================================
   AUTH
   ========================================================================= */
function showView(id) {
    closeMobileMenus();
    document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
    const el = document.getElementById(id);
    if (el) el.classList.add('active');
}

function setMobileMenu(viewId, open) {
    const view = document.getElementById(viewId);
    if (!view) return;
    view.classList.toggle('menu-open', open);
    document.body.classList.toggle('mobile-menu-open', open);
    view.querySelectorAll('[data-menu-toggle]').forEach(btn => {
        btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
}

function closeMobileMenus() {
    document.querySelectorAll('.view.menu-open').forEach(view => {
        view.classList.remove('menu-open');
        view.querySelectorAll('[data-menu-toggle]').forEach(btn => {
            btn.setAttribute('aria-expanded', 'false');
        });
    });
    document.body.classList.remove('mobile-menu-open');
}

function setupMobileMenus() {
    document.querySelectorAll('[data-menu-toggle]').forEach(btn => {
        btn.addEventListener('click', () => {
            const viewId = btn.dataset.menuToggle;
            const view = document.getElementById(viewId);
            setMobileMenu(viewId, !(view && view.classList.contains('menu-open')));
        });
    });

    document.querySelectorAll('[data-menu-close]').forEach(btn => {
        btn.addEventListener('click', () => setMobileMenu(btn.dataset.menuClose, false));
    });

    window.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') closeMobileMenus();
    });

    window.addEventListener('resize', () => {
        if (window.innerWidth > 800) closeMobileMenus();
    });
}

function logout() {
    TokenManager.clear();
    if (window._ws) { try { window._ws.close(); } catch (e) { } window._ws = null; }
    CURRENT = { ...CURRENT, user: null, activeRole: null };
    showView('authView');
}

async function checkAuth() {
    if (!TokenManager.authed()) return null;
    try { return await API.me(); }
    catch (e) { TokenManager.clear(); return null; }
}

function redirectByRole(user) {
    CURRENT.user = user;
    CURRENT.activeRole = user.role;
    const roleBadge = document.getElementById('mgmtRoleBadge');
    roleBadge.textContent = user.role;
    roleBadge.className = 'badge ' + (user.role === 'admin' ? 'badge-admin' : 'badge-staff');
    if (user.role === 'student') {
        showView('studentView');
        initStudentPortal();
    } else if (user.role === 'admin' || user.role === 'staff') {
        applyRoleUI('managementView', user.role);
        showView('managementView');
        initManagementPortal();
    } else {
        showView('authView');
    }
}

function applyRoleUI(containerId, role) {
    const container = document.getElementById(containerId);
    if (!container) return;
    if (role === 'staff') {
        container.querySelectorAll('[data-admin-only]').forEach(el => el.style.display = 'none');
    } else {
        container.querySelectorAll('[data-admin-only]').forEach(el => el.style.display = '');
    }
}

function initAuthPage() {
    document.querySelectorAll('.auth-tab').forEach(tab => {
        tab.addEventListener('click', () => {
            document.querySelectorAll('.auth-tab').forEach(t => t.classList.remove('active'));
            document.querySelectorAll('.auth-form').forEach(f => f.classList.remove('active'));
            tab.classList.add('active');
            const panel = document.querySelector(`.auth-form[data-auth-panel="${tab.dataset.authTab}"]`);
            if (panel) panel.classList.add('active');
        });
    });

    document.getElementById('loginForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const email = document.getElementById('loginEmail').value.trim();
        const password = document.getElementById('loginPassword').value;
        const err = document.getElementById('loginError');
        err.style.display = 'none';
        const btn = e.target.querySelector('button'); btn.disabled = true; btn.querySelector('.btn-text').style.display = 'none'; btn.querySelector('.spinner').style.display = 'inline-block';
        try {
            const res = await API.login(email, password);
            TokenManager.setToken(res.access_token);
            const user = await API.me();
            redirectByRole(user);
        } catch (ex) {
            err.textContent = ex.message; err.style.display = 'block';
            btn.disabled = false; btn.querySelector('.btn-text').style.display = 'inline'; btn.querySelector('.spinner').style.display = 'none';
        }
    });

    document.getElementById('registerForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const err = document.getElementById('registerError');
        err.style.display = 'none';
        const password = document.getElementById('registerPassword').value;
        if (password !== document.getElementById('registerConfirmPassword').value) {
            err.textContent = 'Passwords do not match'; err.style.display = 'block'; return;
        }
        const btn = e.target.querySelector('button'); btn.disabled = true; btn.querySelector('.btn-text').style.display = 'none'; btn.querySelector('.spinner').style.display = 'inline-block';
        try {
            await API.register({
                full_name: document.getElementById('registerFullName').value.trim(),
                email: document.getElementById('registerEmail').value.trim(),
                roll_number: document.getElementById('registerRollNumber').value.trim(),
                password
            });
            const res = await API.login(document.getElementById('registerEmail').value.trim(), password);
            TokenManager.setToken(res.access_token);
            const user = await API.me();
            redirectByRole(user);
        } catch (ex) {
            err.textContent = ex.message; err.style.display = 'block';
            btn.disabled = false; btn.querySelector('.btn-text').style.display = 'inline'; btn.querySelector('.spinner').style.display = 'none';
        }
    });
}

/* =========================================================================
   MANAGEMENT PORTAL (admin / staff)
   ========================================================================= */
async function initManagementPortal() {
    document.getElementById('mgmtUserName').textContent = CURRENT.user.full_name || CURRENT.user.email || 'User';
    setupNav('mgmtMenu', 'sec-', () => { });
    bindSearch('courseSearch', renderMgmtCourses);
    bindSearch('studentSearch', renderMgmtStudents);
    document.getElementById('requestFilter').addEventListener('change', renderMgmtRequests);
    document.getElementById('docFile').addEventListener('change', () => {
        const c = document.getElementById('uploadMsg'); if (c) c.textContent = '';
    });
    await loadMgmtData();
    renderChat('mgmtChatLayout', CURRENT.user);
}

function setupNav(menuId, prefix, onSwitch) {
    const buttons = document.querySelectorAll(`#${menuId} button[data-sec]`);
    buttons.forEach(b => {
        b.removeEventListener('click', b._handler);
        b._handler = () => {
            buttons.forEach(x => x.classList.remove('active'));
            b.classList.add('active');
            const section = b.dataset.sec;
            document.querySelectorAll(`[id^="${prefix}"]`).forEach(s => s.classList.remove('active'));
            const target = document.getElementById(prefix + section);
            if (target) target.classList.add('active');
            closeMobileMenus();
            if (typeof onSwitch === 'function') onSwitch(section);
        };
        b.addEventListener('click', b._handler);
    });
}

function bindSearch(id, renderFn) {
    const el = document.getElementById(id);
    if (!el) return;
    el.removeEventListener('input', el._handler);
    el._handler = () => renderFn();
    el.addEventListener('input', el._handler);
}

async function loadMgmtData() {
    try {
        const [departments, courses, students, enrollments, requests, documents] = await Promise.all([
            API.departments(), API.courses(), API.students(), API.enrollments(), API.serviceRequests(), API.documents()
        ]);
        CURRENT.departments = departments; CURRENT.courses = courses; CURRENT.students = students;
        CURRENT.enrollments = enrollments; CURRENT.requests = requests; CURRENT.documents = documents;

        document.getElementById('mgmtStatDepartments').textContent = departments.length;
        document.getElementById('mgmtStatCourses').textContent = courses.length;
        document.getElementById('mgmtStatStudents').textContent = students.length;
        document.getElementById('mgmtStatEnrollments').textContent = enrollments.length;
        document.getElementById('mgmtStatRequests').textContent = requests.length;
        document.getElementById('mgmtStatDocuments').textContent = documents.length;

        renderMgmtDepartments();
        renderMgmtCourses();
        renderMgmtStudents();
        renderMgmtEnrollments();
        renderMgmtRequests();
        renderMgmtDocuments();
        renderMgmtDashboardRequests();

        if (CURRENT.user.role === 'admin') {
            try {
                const users = await API.users();
                CURRENT.users = users;
                document.getElementById('mgmtStatUsers').textContent = users.length;
                renderMgmtUsers();
            } catch (e) {
                CURRENT.users = CURRENT.users || [];
                toast('Failed to load users: ' + e.message, 'error');
            }
        }
    } catch (ex) {
        toast('Failed to load data: ' + ex.message, 'error');
    }
}

function deptById(id) { return CURRENT.departments.find(d => d.id === id); }
function courseById(id) { return CURRENT.courses.find(c => c.id === id); }
function studentById(id) { return CURRENT.students.find(s => s.id === id); }

/* ---- Users (admin only) ---- */
function renderMgmtUsers() {
    const tbody = document.getElementById('mgmtUsersTable');
    if (!tbody) return;
    const users = CURRENT.users.filter(u => u.role === 'admin' || u.role === 'staff');
    if (!users.length) { tbody.innerHTML = '<tr><td colspan="5" class="empty-row">No users found.</td></tr>'; return; }
    tbody.innerHTML = users.map(u => {
        const delBtn = u.role !== 'admin'
            ? `<button class="btn btn-danger btn-sm" onclick="deleteUser(${u.id})"><i class="ri-delete-bin-line"></i> Delete</button>`
            : '';
        return `
        <tr>
            <td>${esc(u.id)}</td>
            <td>${esc(u.full_name)}</td>
            <td>${esc(u.email)}</td>
            <td><span class="status-pill">${esc(u.role)}</span></td>
            <td>
                <div class="table-actions">
                    ${delBtn}
                </div>
            </td>
        </tr>`;
    }).join('');
}

function openCreateUserModal() {
    document.getElementById('userModalTitle').textContent = 'Create Staff Account';
    document.getElementById('userForm').reset();
    document.getElementById('userId').value = '';
    document.getElementById('userPassword').required = true;
    document.getElementById('userPasswordGroup').style.display = '';
    openModal('userModal');
}

async function deleteUser(id) {
    const user = CURRENT.users.find(u => u.id === id);
    if (!user) return;
    if (!confirm(`Delete user ${user.full_name}? This cannot be undone.`)) return;
    try {
        await API.deleteUser(id);
        toast('User deleted', 'success');
        await loadMgmtData();
    } catch (ex) { toast(ex.message, 'error'); }
}

/* ---- Departments ---- */
function renderMgmtDepartments() {
    const tbody = document.getElementById('mgmtDepartmentsTable');
    if (!CURRENT.departments.length) { tbody.innerHTML = '<tr><td colspan="5" class="empty-row">No departments yet.</td></tr>'; return; }
    tbody.innerHTML = CURRENT.departments.map(d => `
        <tr>
            <td>${esc(d.id)}</td>
            <td>${esc(d.name)}</td>
            <td><span class="status-pill">${esc(d.code)}</span></td>
            <td>${esc(CURRENT.courses.filter(c => c.department_id === d.id).length)}</td>
            <td>
                <div class="table-actions">
                    <button class="btn btn-secondary btn-sm" onclick="editDept(${d.id})"><i class="ri-edit-line"></i> Edit</button>
                    <button class="btn btn-danger btn-sm" onclick="deleteDept(${d.id})"><i class="ri-delete-bin-line"></i> Delete</button>
                </div>
            </td>
        </tr>`).join('');
}

function editDept(id) {
    const dept = CURRENT.departments.find(d => d.id === Number(id));
    if (!dept) { toast('Department not found', 'error'); return; }
    deptForm(dept);
}

function deptForm(dept = {}, isNew = !(dept && dept.id != null)) {
    document.getElementById('deptModalTitle').textContent = isNew ? 'Add Department' : 'Edit Department';
    document.getElementById('deptId').value = dept.id || '';
    document.getElementById('deptName').value = dept.name || '';
    document.getElementById('deptCode').value = dept.code || '';
    openModal('deptModal');
}

async function deleteDept(id) {
    if (!confirm('Delete this department? This will fail if it still has courses.')) return;
    try { await API.deleteDepartment(id); toast('Department deleted', 'success'); await loadMgmtData(); }
    catch (ex) { toast(ex.message, 'error'); }
}

/* ---- Courses ---- */
function courseEligibility(course) {
    if (course.details && typeof course.details === 'object') {
        const d = course.details;
        const parts = [];
        if (d.eligibility) parts.push(String(d.eligibility));
        if (d.mode) parts.push(String(d.mode));
        if (d.seats) parts.push(String(d.seats) + ' seats');
        return parts.join(' · ') || JSON.stringify(d) || '—';
    }
    return course.details || '—';
}

function renderMgmtCourses() {
    const tbody = document.getElementById('mgmtCoursesTable');
    const q = (document.getElementById('courseSearch').value || '').toLowerCase();
    let rows = CURRENT.courses.filter(c => !q || c.title.toLowerCase().includes(q) || c.code.toLowerCase().includes(q));
    if (!rows.length) { tbody.innerHTML = '<tr><td colspan="6" class="empty-row">No courses found.</td></tr>'; return; }
    tbody.innerHTML = rows.map(c => {
        const dept = deptById(c.department_id);
        return `
        <tr>
            <td><span class="status-pill">${esc(c.code)}</span></td>
            <td>${esc(c.title)}</td>
            <td>${esc(c.duration)}</td>
            <td>${esc(dept ? dept.name : 'N/A')}</td>
            <td>${esc(courseEligibility(c))}</td>
            <td>
                <div class="table-actions">
                    <button class="btn btn-secondary btn-sm" onclick="viewCourse(${c.id})"><i class="ri-eye-line"></i> View</button>
                    <button class="btn btn-secondary btn-sm" onclick="editCourse(${c.id})"><i class="ri-edit-line"></i> Edit</button>
                    <button class="btn btn-danger btn-sm" onclick="deleteCourse(${c.id})"><i class="ri-delete-bin-line"></i> Delete</button>
                </div>
            </td>
        </tr>`;
    }).join('');
}

function editCourse(id) {
    const course = courseById(Number(id));
    if (!course) { toast('Course not found', 'error'); return; }
    courseForm(course);
}

function courseForm(course = {}, isNew = !(course && course.id != null)) {
    document.getElementById('courseModalTitle').textContent = isNew ? 'Add Course' : 'Edit Course';
    document.getElementById('courseId').value = course.id || '';
    document.getElementById('courseCode').value = course.code || '';
    document.getElementById('courseTitle').value = course.title || '';
    document.getElementById('courseDuration').value = course.duration || '';
    document.getElementById('courseDepartment').innerHTML = '<option value="">Select department</option>' +
        CURRENT.departments.map(d => `<option value="${d.id}">${esc(d.name)}</option>`).join('');

    const details = (course.details && typeof course.details === 'object' && !Array.isArray(course.details)) ? course.details : {};
    const eligibilityFallback = typeof course.details === 'string' ? course.details : '';
    document.getElementById('courseEligibility').value = details.eligibility || eligibilityFallback || '';
    document.getElementById('courseSeats').value = details.seats ?? '';
    document.getElementById('courseMode').value = details.mode || '';
    document.getElementById('courseObjective').value = details.objective || '';
    document.getElementById('courseSyllabus').value = details.syllabus || '';
    document.getElementById('courseCareerPaths').value = Array.isArray(details.career_paths) ? details.career_paths.join(', ') : (details.career_paths || '');
    document.getElementById('courseFees').value = course.fees ?? '';
    if (course.department_id) document.getElementById('courseDepartment').value = course.department_id;
    openModal('courseModal');
}

const DETAIL_LABELS = {
    eligibility: 'Eligibility',
    seats: 'Seats / Intake',
    mode: 'Mode',
    objective: 'Objective',
    syllabus: 'Syllabus / Highlights',
    career_paths: 'Career Paths'
};

function viewCourse(id) {
    const c = courseById(id);
    if (!c) return;
    const dept = deptById(c.department_id);
    const details = (c.details && typeof c.details === 'object') ? c.details : { raw: c.details };
    const rows = Object.entries(details || {}).map(([k, v]) => {
        const label = DETAIL_LABELS[k] || k;
        let val = v;
        if (typeof v === 'object') val = Array.isArray(v) ? v.join(', ') : JSON.stringify(v, null, 2);
        return `<div style="margin-bottom:.6rem;"><b>${esc(label)}</b>: <span style="white-space:pre-wrap;">${esc(val)}</span></div>`;
    }).join('') || '<div class="hint">No details recorded.</div>';

    const modal = document.createElement('div');
    modal.className = 'modal-overlay'; modal.style.display = 'flex';
    modal.innerHTML = `
        <div class="modal modal-sm">
            <div class="modal-header"><h3>${esc(c.title)}</h3><button class="modal-close" onclick="this.closest('.modal-overlay').remove()">&times;</button></div>
            <div><span class="status-pill">${esc(c.code)}</span> &middot; <span class="status-pill">${esc(c.duration)}</span> &middot; Dept: ${esc(dept ? dept.name : 'N/A')}</div>
            <hr style="border:none;border-top:1px solid var(--line);margin:1rem 0;">
            <h4 style="margin-bottom:.5rem;">Details</h4>
            ${rows}
            <button class="btn btn-secondary" style="margin-top:1rem;width:100%;" onclick="this.closest('.modal-overlay').remove()"><i class="ri-close-line"></i> Close</button>
        </div>`;
    document.body.appendChild(modal);
}

async function deleteCourse(id) {
    if (!confirm('Delete this course? This will fail if it has enrollments.')) return;
    try { await API.deleteCourse(id); toast('Course deleted', 'success'); await loadMgmtData(); }
    catch (ex) { toast(ex.message, 'error'); }
}

/* ---- Students ---- */
function renderMgmtStudents() {
    const tbody = document.getElementById('mgmtStudentsTable');
    const q = (document.getElementById('studentSearch').value || '').toLowerCase();
    let rows = CURRENT.students.filter(s => !q || s.name.toLowerCase().includes(q) || s.roll_number.toLowerCase().includes(q) || (s.email || '').toLowerCase().includes(q));
    if (!rows.length) { tbody.innerHTML = '<tr><td colspan="5" class="empty-row">No students found.</td></tr>'; return; }
    tbody.innerHTML = rows.map(s => `
        <tr>
            <td><span class="status-pill">${esc(s.roll_number)}</span></td>
            <td>${esc(s.name)}</td>
            <td>${esc(s.email)}</td>
            <td>${esc(s.semester || '—')}</td>
            <td>
                <div class="table-actions">
                    <button class="btn btn-secondary btn-sm" onclick="editStudent(${s.id})"><i class="ri-edit-line"></i> Edit</button>
                    <button class="btn btn-danger btn-sm" onclick="deleteStudent(${s.id})"><i class="ri-delete-bin-line"></i> Delete</button>
                </div>
            </td>
        </tr>`).join('');
}

function editStudent(id) {
    const student = studentById(Number(id));
    if (!student) { toast('Student not found', 'error'); return; }
    studentForm(student);
}

function studentForm(student = {}, isNew = !(student && student.id != null)) {
    document.getElementById('studentModalTitle').textContent = isNew ? 'Add Student' : 'Edit Student';
    document.getElementById('studentId').value = student.id || '';
    document.getElementById('studentRoll').value = student.roll_number || '';
    document.getElementById('studentName').value = student.name || '';
    document.getElementById('studentEmail').value = student.email || '';
    document.getElementById('studentSemester').value = student.semester || '';
    document.getElementById('studentProfile').value = student.profile || '';
    openModal('studentModal');
}

async function deleteStudent(id) {
    if (!confirm('Delete this student? This will fail if they have related records.')) return;
    try { await API.deleteStudent(id); toast('Student deleted', 'success'); await loadMgmtData(); }
    catch (ex) { toast(ex.message, 'error'); }
}

/* ---- Enrollments ---- */
function renderMgmtEnrollments() {
    const tbody = document.getElementById('mgmtEnrollmentsTable');
    if (!CURRENT.enrollments.length) { tbody.innerHTML = '<tr><td colspan="5" class="empty-row">No enrollments yet.</td></tr>'; return; }
    tbody.innerHTML = CURRENT.enrollments.map(en => {
        const s = studentById(en.student_id), c = courseById(en.course_id);
        const next = enrollmentActions(en);
        return `
        <tr>
            <td>${esc(en.id)}</td>
            <td>${esc(s ? s.name + ' (' + s.roll_number + ')' : en.student_id)}</td>
            <td>${esc(c ? c.title + ' (' + c.code + ')' : en.course_id)}</td>
            <td>${badge(en.status)}</td>
            <td><div class="table-actions">${next}
                <button class="btn btn-danger btn-sm" onclick="deleteEnrollment(${en.id})"><i class="ri-delete-bin-line"></i> Delete</button>
            </div></td>
        </tr>`;
    }).join('');
}

function enrollmentActions(en) {
    const map = { pending: ['active', 'dropped'], active: ['completed', 'dropped'] };
    const target = map[en.status];
    if (!target) return '';
    return target.map(s => statusButton(s, `updateEnrollment(${en.id}, '${s}')`)).join('');
}

async function updateEnrollment(id, status) {
    try { await API.updateEnrollment(id, { status }); toast('Enrollment updated', 'success'); await loadMgmtData(); }
    catch (ex) { toast(ex.message, 'error'); }
}

async function deleteEnrollment(id) {
    if (!confirm('Delete this enrollment?')) return;
    try { await API.deleteEnrollment(id); toast('Enrollment deleted', 'success'); await loadMgmtData(); }
    catch (ex) { toast(ex.message, 'error'); }
}

function enrollmentForm() {
    document.getElementById('enrollmentStudent').innerHTML = '<option value="">Select student</option>' +
        CURRENT.students.map(s => `<option value="${s.id}">${esc(s.name)} (${esc(s.roll_number)})</option>`).join('');
    document.getElementById('enrollmentCourse').innerHTML = '<option value="">Select course</option>' +
        CURRENT.courses.map(c => `<option value="${c.id}">${esc(c.code)} - ${esc(c.title)}</option>`).join('');
    openModal('enrollmentModal');
}

/* ---- Service Requests ---- */
function renderMgmtRequests() {
    const tbody = document.getElementById('mgmtRequestsTable');
    const filter = document.getElementById('requestFilter').value;
    let rows = CURRENT.requests;
    if (filter) rows = rows.filter(r => r.status === filter);
    if (!rows.length) { tbody.innerHTML = '<tr><td colspan="6" class="empty-row">No service requests found.</td></tr>'; return; }
    tbody.innerHTML = rows.map(r => {
        const s = studentById(r.student_id);
        const statuses = ['pending', 'in_progress', 'completed', 'rejected'];
        const statusDropdown = `<select class="form-input" style="padding: 4px 8px; font-size: 0.85rem;" onchange="updateRequest(${r.id}, this.value)">
            ${statuses.map(s => `<option value="${s}" ${r.status === s ? 'selected' : ''}>${s.replace('_', ' ').toUpperCase()}</option>`).join('')}
        </select>`;
        return `
        <tr>
            <td>${esc(r.id)}</td>
            <td>${esc(s ? s.name + ' (' + s.roll_number + ')' : r.student_id)}</td>
            <td>${esc(r.request_type)}</td>
            <td style="max-width:260px;">${esc(r.details || '')}</td>
            <td>${statusDropdown}</td>
            <td><div class="table-actions">
                <button class="btn btn-danger btn-sm" onclick="deleteRequest(${r.id})"><i class="ri-delete-bin-line"></i> Delete</button>
            </div></td>
        </tr>`;
    }).join('');
}

function requestActions(r) {
    return '';
}

async function updateRequest(id, status) {
    try { await API.updateServiceRequest(id, { status }); toast('Service request updated', 'success'); await loadMgmtData(); }
    catch (ex) { toast(ex.message, 'error'); }
}

async function deleteRequest(id) {
    if (!confirm('Delete this service request?')) return;
    try { await API.deleteServiceRequest(id); toast('Service request deleted', 'success'); await loadMgmtData(); }
    catch (ex) { toast(ex.message, 'error'); }
}

function renderMgmtDashboardRequests() {
    const tbody = document.getElementById('mgmtDashboardRequests');
    const open = CURRENT.requests.filter(r => r.status === 'pending' || r.status === 'in_progress').slice(0, 5);
    if (!open.length) { tbody.innerHTML = '<tr><td colspan="5" class="empty-row">No open requests.</td></tr>'; return; }
    tbody.innerHTML = open.map(r => {
        const s = studentById(r.student_id);
        const statuses = ['pending', 'in_progress', 'completed', 'rejected'];
        const statusDropdown = `<select class="form-input" style="padding: 4px 8px; font-size: 0.85rem;" onchange="updateRequest(${r.id}, this.value)">
            ${statuses.map(s => `<option value="${s}" ${r.status === s ? 'selected' : ''}>${s.replace('_', ' ').toUpperCase()}</option>`).join('')}
        </select>`;
        return `<tr><td>${esc(r.id)}</td><td>${esc(s ? s.name : r.student_id)}</td><td>${esc(r.request_type)}</td><td>${statusDropdown}</td><td><a href="#" style="color:var(--accent);" onclick="switchMgmtSection('requests');event.preventDefault();return false;">Open</a></td></tr>`;
    }).join('');
}

function switchMgmtSection(sec) {
    document.querySelector(`#mgmtMenu button[data-sec="${sec}"]`).click();
}

/* ---- Documents ---- */
function renderMgmtDocuments() {
    const tbody = document.getElementById('mgmtDocumentsTable');
    if (!CURRENT.documents.length) { tbody.innerHTML = '<tr><td colspan="6" class="empty-row">No documents uploaded yet.</td></tr>'; return; }
    tbody.innerHTML = CURRENT.documents.map(d => `
        <tr>
            <td>${esc(d.id)}</td>
            <td>${esc(d.title)}</td>
            <td><span class="status-pill">${esc((d.content_type || 'file').split('/').pop())}</span></td>
            <td>${esc(fmtSize(d.size_bytes))}</td>
            <td>${badge(d.status)}${d.status === 'failed' && d.error_message ? `<div class="hint">${esc(d.error_message)}</div>` : ''}</td>
            <td>
                <div class="table-actions">
                    <button class="btn btn-secondary btn-sm" onclick="reindexDoc(${d.id})"><i class="ri-refresh-line"></i> Re-index</button>
                    <button class="btn btn-danger btn-sm" onclick="deleteDoc(${d.id})"><i class="ri-delete-bin-line"></i> Delete</button>
                </div>
            </td>
        </tr>`).join('');
}

function fmtSize(bytes) {
    if (!bytes && bytes !== 0) return '—';
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(2) + ' MB';
}

async function uploadDocument() {
    const input = document.getElementById('docFile');
    const file = input.files[0];
    const bar = document.getElementById('uploadProgress');
    const fill = document.getElementById('uploadProgressFill');
    const msg = document.getElementById('uploadMsg');
    if (!file) { toast('Choose a file first', 'error'); return; }
    bar.style.display = 'block'; fill.style.width = '20%'; msg.textContent = '';
    try {
        const res = await API.uploadDocument(file);
        fill.style.width = '100%';
        msg.innerHTML = `<span style="color:var(--success);">Uploaded and ${res.status === 'failed' ? 'failed: ' + esc(res.error_message || '') : 'processed as ' + esc(res.status) + '.'}</span>`;
        toast('Document processed', 'success');
        await loadMgmtData();
    } catch (ex) {
        msg.innerHTML = `<span style="color:var(--error);">${esc(ex.message)}</span>`;
        toast(ex.message, 'error');
    } finally {
        setTimeout(() => { bar.style.display = 'none'; fill.style.width = '0'; input.value = ''; }, 1500);
    }
}

async function reindexDoc(id) {
    try { await API.reindexDocument(id); toast('Document re-indexed', 'success'); await loadMgmtData(); }
    catch (ex) { toast(ex.message, 'error'); }
}

async function deleteDoc(id) {
    if (!confirm('Delete this document and its indexed chunks?')) return;
    try { await API.deleteDocument(id); toast('Document deleted', 'success'); await loadMgmtData(); }
    catch (ex) { toast(ex.message, 'error'); }
}

/* =========================================================================
   CHAT (shared component)
   ========================================================================= */
function renderChat(containerId, user) {
    const container = document.getElementById(containerId);
    container.innerHTML = `
        <div class="chat-history-backdrop" onclick="toggleChatHistory('${containerId}', false)"></div>
        <aside class="chat-sessions">
            <button class="btn btn-primary session-new" onclick="newChat('${containerId}')"><i class="ri-add-line"></i> New conversation</button>
            <h4>History</h4>
            <div id="${containerId}-sessions"></div>
        </aside>
        <div class="chat-window">
            <div class="chat-mobile-actions">
                <button type="button" class="chat-history-toggle" aria-label="Show chat history" aria-expanded="false" onclick="toggleChatHistory('${containerId}')">
                    <i class="ri-more-2-fill"></i>
                </button>
            </div>
            <div class="chat-messages" id="${containerId}-messages">
                <div class="chat-message assistant"><i class="ri-robot-line"></i> Hello! I answer questions based only on the approved college knowledge base. Ask me anything about admission, courses, documents, and more.</div>
              </div>
              <div class="suggestion-chips" style="margin:8px 0; display:flex; gap:4px; flex-wrap:wrap;">
                <button class="btn btn-secondary btn-sm suggestion-btn" onclick="setChatInput('${containerId}', 'When will the first merit list be out?')">When will the first merit list be out?</button>
                <button class="btn btn-secondary btn-sm suggestion-btn" onclick="setChatInput('${containerId}', 'Can I apply without the original Class XII marksheet?')">Can I apply without the original Class XII marksheet?</button>
                <button class="btn btn-secondary btn-sm suggestion-btn" onclick="setChatInput('${containerId}', 'What is the passing criteria?')">What is the passing criteria?</button>
                <button class="btn btn-secondary btn-sm suggestion-btn" onclick="setChatInput('${containerId}', 'How do I check my internal assessment marks?')">How do I check my internal assessment marks?</button>
              </div>
              <div class="chat-status" id="${containerId}-status"></div>
              <div class="chat-input">
                <input type="text" id="${containerId}-input" class="form-input" placeholder="Type your message...">
                <button class="btn btn-primary" onclick="sendChat('${containerId}')"><i class="ri-send-plane-line"></i> Send</button>
              </div>
        </div>`;
    window['_chat_' + containerId] = { sessionId: null, ws: null, awaiting: false };
    const input = document.getElementById(containerId + '-input');
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') sendChat(containerId); });
    loadSessions(containerId);
    connectChat(containerId);
}

function toggleChatHistory(containerId, forceOpen) {
    const layout = document.getElementById(containerId);
    if (!layout) return;
    const open = typeof forceOpen === 'boolean' ? forceOpen : !layout.classList.contains('history-open');
    layout.classList.toggle('history-open', open);
    const toggle = layout.querySelector('.chat-history-toggle');
    if (toggle) toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
}

async function loadSessions(containerId) {
    const box = document.getElementById(containerId + '-sessions');
    try {
        const sessions = await API.chatSessions();
        if (!sessions || !sessions.length) { box.innerHTML = '<div class="hint" style="padding:.5rem;">No saved conversations yet.</div>'; return; }
        box.innerHTML = sessions.map(s => `
            <div class="session-row">
                <button class="session-item" onclick="openSession('${containerId}', ${s.id}, '${esc(s.title.replace(/'/g, '&#39;'))}')">${esc(s.title)}</button>
                <button class="session-del btn btn-danger btn-sm" title="Delete conversation" onclick="deleteSession('${containerId}', ${s.id})"><i class="ri-delete-bin-line"></i></button>
            </div>`).join('');
    } catch (e) { box.innerHTML = '<div class="hint" style="padding:.5rem;">Could not load history.</div>'; }
}

async function deleteSession(containerId, sessionId) {
    if (!confirm('Delete this conversation and its history?')) return;
    try {
        await API.deleteChatSession(sessionId);
        const state = window['_chat_' + containerId];
        if (state && state.sessionId === sessionId) {
            state.sessionId = null;
            document.getElementById(containerId + '-messages').innerHTML = '';
            addMsg(containerId, 'assistant', 'Conversation deleted. Ask me anything.');
        }
        loadSessions(containerId);
        toast('Conversation deleted', 'success');
    } catch (ex) { toast(ex.message, 'error'); }
}

async function openSession(containerId, sessionId, titleText) {
    const state = window['_chat_' + containerId];
    state.sessionId = sessionId;
    toggleChatHistory(containerId, false);
    const messages = document.getElementById(containerId + '-messages');
    messages.innerHTML = '';
    messages.innerHTML = `<div class="chat-message assistant"><b>${esc(titleText)}</b></div>`;
    try {
        const msgs = await API.chatSession(sessionId);
        msgs.forEach(m => {
            addMsg(containerId, 'user', m.question);
            const sources = (m.source_references || []).map(srcToText).join(', ');
            addMsg(containerId, 'assistant', m.answer, sources);
        });
    } catch (e) { toast('Could not load session', 'error'); }
}

function srcToText(src) {
    return `${src.filename || 'doc'}${src.page_number ? ' p' + src.page_number : ''}`;
}

function newChat(containerId) {
    const state = window['_chat_' + containerId];
    state.sessionId = null;
    document.getElementById(containerId + '-messages').innerHTML = '';
    addMsg(containerId, 'assistant', 'New conversation. Ask me anything.');
    toggleChatHistory(containerId, false);
    setChatStatus(containerId, '');
}

function setChatStatus(containerId, text) {
    document.getElementById(containerId + '-status').textContent = text;
}

function addMsg(containerId, type, content, sourcesText) {
    const messages = document.getElementById(containerId + '-messages');
    const div = document.createElement('div');
    div.className = 'chat-message ' + type + (type === 'assistant' && sourcesText ? ' source' : '');
    div.textContent = content;
    if (type === 'assistant' && sourcesText) {
        const s = document.createElement('div');
        s.className = 'chat-sources';
        s.innerHTML = '<b>Sources:</b> ' + esc(sourcesText);
        div.appendChild(s);
    }
    messages.appendChild(div);
    messages.scrollTop = messages.scrollHeight;
}

function connectChat(containerId) {
    const state = window['_chat_' + containerId];
    const token = TokenManager.getToken();
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    const ws = new WebSocket(`${proto}://${location.host}/ws/chat?token=${token}`);
    state.ws = ws;

    ws.onopen = () => { setChatStatus(containerId, ''); };
    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        if (data.event === 'processing') {
            state.awaiting = true;
            setChatStatus(containerId, 'Thinking...');
        } else if (data.event === 'answer') {
            state.awaiting = false;
            setChatStatus(containerId, '');
            if (data.session_id) state.sessionId = data.session_id;
            const sources = (data.sources || []).map(srcToText).join(', ');
            addMsg(containerId, 'assistant', data.answer, sources);
            loadSessions(containerId);
        } else if (data.event === 'error') {
            state.awaiting = false;
            setChatStatus(containerId, '');
            addMsg(containerId, 'assistant', data.detail || 'An error occurred.');
        } else if (data.event === 'ready') {
            setChatStatus(containerId, 'Ready.');
        }
    };
    ws.onclose = () => { state.ws = null; state.awaiting = false; setChatStatus(containerId, 'Disconnected. Reconnecting...'); };
    ws.onerror = () => { setChatStatus(containerId, 'Connection error.'); };
}

function sendChat(containerId) {
    const state = window['_chat_' + containerId];
    const input = document.getElementById(containerId + '-input');
    const text = input.value.trim();
    if (!text || state.awaiting) return;
    if (!state.ws || state.ws.readyState !== WebSocket.OPEN) {
        connectChat(containerId);
        addMsg(containerId, 'assistant', 'Connecting to the assistant...');
        setTimeout(() => sendChat(containerId), 600);
        input.value = text;
        return;
    }
    addMsg(containerId, 'user', text);
    input.value = '';
    state.awaiting = true;
    state.ws.send(JSON.stringify({ content: text, session_id: state.sessionId }));
}

/* =========================================================================
   STUDENT PORTAL
   ========================================================================= */
async function initStudentPortal() {
    document.getElementById('studentUserName').textContent = CURRENT.user.full_name || CURRENT.user.email || 'Student';
    setupNav('studentMenu', 'stu-', (sec) => { if (sec === 'chat') renderChat('stuChatLayout', CURRENT.user); });
    await loadStudentDashboard();
}

async function loadStudentDashboard() {
    try {
        const data = await API.studentDashboard();
        CURRENT.student = data;
        CURRENT.stuRequests = data.service_requests || [];

        document.getElementById('stuName').textContent = data.student.name || CURRENT.user.full_name || '';
        document.getElementById('stuStatCourses').textContent = data.enrollments.length;
        const pending = (data.service_requests || []).filter(r => r.status === 'pending' || r.status === 'in_progress').length;
        document.getElementById('stuStatPending').textContent = pending;
        document.getElementById('stuStatTotal').textContent = (data.service_requests || []).length;

        document.getElementById('stuProfileCard').innerHTML = `
            <div style="display:flex;justify-content:space-between;flex-wrap:wrap;gap:1rem;">
                <div>
                    <div style="color:var(--accent);font-weight:700;">${esc(data.student.name)}</div>
                    <div class="hint">Roll: <span class="status-pill">${esc(data.student.roll_number)}</span></div>
                    <div class="hint">Email: ${esc(data.student.email)}</div>
                </div>
                <div>
                    <div class="hint">Semester: ${esc(data.student.semester || '—')}</div>
                    <div class="hint">${esc(data.student.profile || '')}</div>
                </div>
            </div>`;

        renderStuCourses(data.enrollments);
        renderStuRequests(data.service_requests || []);
    } catch (ex) {
        toast('Failed to load your dashboard: ' + ex.message, 'error');
    }
}

function renderStuCourses(enrollments) {
    const tbody = document.getElementById('stuCoursesTable');
    if (!enrollments.length) { tbody.innerHTML = '<tr><td colspan="5" class="empty-row">You are not enrolled in any courses yet.</td></tr>'; return; }
    tbody.innerHTML = enrollments.map(en => {
        const c = en.course || {};
        return `
        <tr>
            <td><span class="status-pill">${esc(c.code)}</span></td>
            <td>${esc(c.title)}</td>
            <td>${esc(c.duration)}</td>
            <td>${esc(c.department_name || 'N/A')}</td>
            <td>${badge(en.status)}</td>
        </tr>`;
    }).join('');
}

function renderStuRequests(requests) {
    const tbody = document.getElementById('stuRequestsTable');
    if (!requests.length) { tbody.innerHTML = '<tr><td colspan="5" class="empty-row">No service requests yet.</td></tr>'; return; }
    tbody.innerHTML = requests.map(r => {
        const statuses = ['pending', 'in_progress', 'completed', 'rejected'];
        const statusDropdown = `<select class="form-input" style="padding: 4px 8px; font-size: 0.85rem;" disabled>
            ${statuses.map(s => `<option value="${s}" ${r.status === s ? 'selected' : ''}>${s.replace('_', ' ').toUpperCase()}</option>`).join('')}
        </select>`;
        return `
        <tr>
            <td>${esc(r.id)}</td>
            <td>${esc(r.request_type)}</td>
            <td style="max-width:280px;">${esc(r.details || '')}</td>
            <td>${statusDropdown}</td>
            <td>
                ${(r.status === 'pending' || r.status === 'rejected')
                ? `<button class="btn btn-danger btn-sm" onclick="delStudentRequest(${r.id})"><i class="ri-delete-bin-line"></i> Delete</button>`
                : '<span class="hint">Locked</span>'}
            </td>
        </tr>`;
    }).join('');
}

function openStudentRequestModal() {
    document.getElementById('studentRequestForm').reset();
    openModal('studentRequestModal');
}

async function delStudentRequest(id) {
    if (!confirm('Delete this service request?')) return;
    try { await API.deleteServiceRequest(id); toast('Request deleted', 'success'); await loadStudentDashboard(); }
    catch (ex) { toast(ex.message, 'error'); }
}

/* =========================================================================
   MODALS + form submission wiring
   ========================================================================= */
function openModal(id) { document.getElementById(id).style.display = 'flex'; }
function closeModal(id) { document.getElementById(id).style.display = 'none'; }

window.addEventListener('click', (e) => {
    if (e.target.classList && e.target.classList.contains('modal-overlay')) e.target.style.display = 'none';
});

function setupModals() {
    document.getElementById('addCourseBtn').addEventListener('click', () => courseForm({}));

    /* User (create staff/student account) */
    document.getElementById('userForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const data = {
            full_name: document.getElementById('userName').value.trim(),
            email: document.getElementById('userEmail').value.trim(),
            password: document.getElementById('userPassword').value,
            role: document.getElementById('userRole').value
        };
        try {
            await API.createUser(data);
            toast('Account created', 'success');
            closeModal('userModal');
            await loadMgmtData();
        } catch (ex) { toast(ex.message, 'error'); }
    });

    /* Department */
    document.getElementById('deptForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const id = document.getElementById('deptId').value;
        const data = { name: document.getElementById('deptName').value.trim(), code: document.getElementById('deptCode').value.trim() };
        try {
            if (id) { await API.updateDepartment(id, data); toast('Department updated', 'success'); }
            else { await API.createDepartment(data); toast('Department created', 'success'); }
            closeModal('deptModal'); await loadMgmtData();
        } catch (ex) { toast(ex.message, 'error'); }
    });

    /* Course */
    document.getElementById('courseForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const id = document.getElementById('courseId').value;
        const department_id = parseInt(document.getElementById('courseDepartment').value);
        const details = {};
        const elig = document.getElementById('courseEligibility').value.trim();
        if (elig) details.eligibility = elig;
        const seats = document.getElementById('courseSeats').value.trim();
        if (seats) details.seats = parseInt(seats);
        const mode = document.getElementById('courseMode').value.trim();
        if (mode) details.mode = mode;
        const objective = document.getElementById('courseObjective').value.trim();
        if (objective) details.objective = objective;
        const syllabus = document.getElementById('courseSyllabus').value.trim();
        if (syllabus) details.syllabus = syllabus;
        const careerPaths = document.getElementById('courseCareerPaths').value.split(',').map(s => s.trim()).filter(Boolean);
        if (careerPaths.length) details.career_paths = careerPaths;
        const fees = document.getElementById('courseFees').value.trim();
        const data = {
            code: document.getElementById('courseCode').value.trim(),
            title: document.getElementById('courseTitle').value.trim(),
            duration: document.getElementById('courseDuration').value.trim(),
            department_id,
            details: Object.keys(details).length ? details : null,
            fees: fees ? parseFloat(fees) : null
        };
        try {
            if (id) { await API.updateCourse(id, data); toast('Course updated', 'success'); }
            else { await API.createCourse(data); toast('Course created', 'success'); }
            closeModal('courseModal'); await loadMgmtData();
        } catch (ex) { toast(ex.message, 'error'); }
    });

    /* Student */
    document.getElementById('studentForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const id = document.getElementById('studentId').value;
        const data = {
            roll_number: document.getElementById('studentRoll').value.trim(),
            name: document.getElementById('studentName').value.trim(),
            email: document.getElementById('studentEmail').value.trim(),
            semester: document.getElementById('studentSemester').value ? parseInt(document.getElementById('studentSemester').value) : null,
            profile: document.getElementById('studentProfile').value.trim() || null
        };
        try {
            if (id) { await API.updateStudent(id, data); toast('Student updated', 'success'); }
            else { await API.createStudent(data); toast('Student created', 'success'); }
            closeModal('studentModal'); await loadMgmtData();
        } catch (ex) { toast(ex.message, 'error'); }
    });

    /* Enrollment */
    document.getElementById('enrollmentForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const data = {
            student_id: parseInt(document.getElementById('enrollmentStudent').value),
            course_id: parseInt(document.getElementById('enrollmentCourse').value)
        };
        try { await API.createEnrollment(data); toast('Enrolled', 'success'); closeModal('enrollmentModal'); await loadMgmtData(); }
        catch (ex) { toast(ex.message, 'error'); }
    });

    /* Student request */
    document.getElementById('studentRequestForm').addEventListener('submit', async (e) => {
        e.preventDefault();
        const data = {
            request_type: document.getElementById('stuReqType').value,
            details: document.getElementById('stuReqDetails').value.trim() || null,
            student_id: CURRENT.student.student.id
        };
        try { await API.createServiceRequest(data); toast('Request submitted', 'success'); closeModal('studentRequestModal'); await loadStudentDashboard(); }
        catch (ex) { toast(ex.message, 'error'); }
    });
}

/* =========================================================================
   INIT
   ========================================================================= */
document.addEventListener('DOMContentLoaded', async () => {
    initAuthPage();
    setupMobileMenus();
    setupModals();
    const user = await checkAuth();
    if (user) redirectByRole(user);
    else showView('authView');
});
