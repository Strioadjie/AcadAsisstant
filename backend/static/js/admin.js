/**
 * ACAD Assistant — Admin Control Console Module (static/js/admin.js)
 * Strictly decoupled from core app.js to preserve modularity & zero-regression bounds.
 */

let adminLecturersCache = [];
let adminClassesCache = [];
let adminQuizzesCache = [];
let adminActiveSubtab = "lecturers";

function adminEscapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function adminAuthHeaders(extra = {}) {
  if (typeof window.getPortalAuthHeaders === "function") {
    return window.getPortalAuthHeaders(extra);
  }
  const tok = localStorage.getItem("acad_lecturer_token") || "";
  const headers = { ...extra };
  if (tok) headers["Authorization"] = `Bearer ${tok}`;
  return headers;
}

async function adminFetchJson(url, options = {}) {
  const opts = {
    ...options,
    headers: adminAuthHeaders(options.headers || {}),
  };
  const res = await fetch(url, opts);
  let json = {};
  try {
    json = await res.json();
  } catch (e) {
    json = {};
  }
  if (res.status === 401) {
    if (typeof window.handleExpiredPortalSession === "function") {
      window.handleExpiredPortalSession();
    }
    throw new Error(json.detail || "Sesi admin berakhir.");
  }
  if (!res.ok || json.success === false) {
    throw new Error(json.detail || json.message || `HTTP ${res.status}`);
  }
  return json;
}

function initAdminConsole() {
  const actorEl = document.getElementById("adminSessionActorBadge");
  if (actorEl && typeof activeLecturer === "object" && activeLecturer) {
    actorEl.textContent = `Akun: ${activeLecturer.nidn || "admin"} (${activeLecturer.name || "Administrator"})`;
  }
  refreshAdminConsoleData();
}

function switchAdminSubtab(subtab) {
  adminActiveSubtab = subtab || "lecturers";
  document.querySelectorAll(".admin-subtab-btn").forEach((btn) => {
    btn.className = "admin-subtab-btn px-4 py-2.5 text-xs font-bold rounded-t-xl border-b-2 border-transparent text-slate-500 hover:text-slate-800 transition cursor-pointer";
  });
  const activeBtn = document.getElementById(`adminSubtabBtn-${adminActiveSubtab}`);
  if (activeBtn) {
    activeBtn.className = "admin-subtab-btn px-4 py-2.5 text-xs font-extrabold rounded-t-xl border-b-2 border-blue-600 text-blue-700 bg-blue-50/60 transition cursor-pointer";
  }

  document.querySelectorAll(".admin-subpanel").forEach((panel) => {
    panel.classList.add("hidden");
  });
  const activePanel = document.getElementById(`adminPanel-${adminActiveSubtab}`);
  if (activePanel) activePanel.classList.remove("hidden");

  if (adminActiveSubtab === "system") {
    loadAdminQuizzes();
    loadAdminLogs();
  }
  if (window.lucide) lucide.createIcons();
}

async function refreshAdminConsoleData() {
  await Promise.all([
    loadAdminOverview(),
    loadAdminLecturers(),
    loadAdminClasses(),
  ]);
  if (adminActiveSubtab === "system") {
    await Promise.all([loadAdminQuizzes(), loadAdminLogs()]);
  }
  if (window.lucide) lucide.createIcons();
}

async function loadAdminOverview() {
  try {
    const json = await adminFetchJson("/api/admin/overview");
    const ov = json.overview || {};
    const setText = (id, val) => {
      const el = document.getElementById(id);
      if (el) el.textContent = val;
    };
    setText("adminStatLecturers", String(ov.total_lecturers ?? 0));
    setText("adminStatAdmins", `${ov.total_admins ?? 1} Akun Administrator`);
    setText("adminStatClasses", String(ov.total_classes ?? 0));
    setText("adminStatMeetings", `${ov.total_meetings ?? 0} Total Sesi • QR Terbuka: ${ov.open_qr_meetings ?? 0}`);
    setText("adminStatStudents", String(ov.total_students ?? 0));
    setText("adminStatAttendance", `${ov.total_hadir ?? 0} Catatan Hadir Tercatat`);
    setText("adminStatBackend", ov.is_postgres ? "Supabase PG" : "SQLite Lokal");
    setText("adminStatQuizzes", `Kuis Aktif: ${ov.active_quizzes ?? 0} / ${ov.total_quizzes ?? 0} (${ov.total_submissions ?? 0} submit)`);
  } catch (err) {
    console.warn("Gagal memuat ringkasan admin:", err.message);
  }
}

async function loadAdminLecturers() {
  try {
    const json = await adminFetchJson("/api/admin/lecturers");
    adminLecturersCache = Array.isArray(json.lecturers) ? json.lecturers : [];
    renderAdminLecturersTable();
    syncAdminClassLecturerDropdown();
  } catch (err) {
    const tbody = document.getElementById("adminLecturersTableBody");
    if (tbody) {
      tbody.innerHTML = `<tr><td colspan="6" class="px-4 py-6 text-center text-rose-600 font-semibold">${adminEscapeHtml(err.message)}</td></tr>`;
    }
  }
}

function renderAdminLecturersTable() {
  const tbody = document.getElementById("adminLecturersTableBody");
  if (!tbody) return;
  const query = (document.getElementById("adminLecturerSearchInput")?.value || "").trim().toLowerCase();
  const roleFilter = document.getElementById("adminLecturerRoleFilter")?.value || "all";

  const filtered = adminLecturersCache.filter((l) => {
    const r = (l.role || "lecturer").toLowerCase();
    if (roleFilter !== "all" && r !== roleFilter) return false;
    if (!query) return true;
    return (
      String(l.nidn || "").toLowerCase().includes(query) ||
      String(l.name || "").toLowerCase().includes(query) ||
      String(l.email || "").toLowerCase().includes(query) ||
      String(l.title || "").toLowerCase().includes(query)
    );
  });

  if (filtered.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6" class="px-4 py-6 text-center text-slate-400">Tidak ada akun yang cocok dengan filter.</td></tr>`;
    return;
  }

  tbody.innerHTML = filtered.map((l) => {
    const isAdm = (l.role || "lecturer") === "admin";
    const isRootAdm = String(l.nidn || "").toLowerCase() === "admin";
    const roleBadge = isAdm
      ? `<span class="px-2 py-0.5 rounded-full bg-slate-900 text-white text-[10px] font-bold">ADMIN</span>`
      : `<span class="px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 border border-blue-200 text-[10px] font-bold">DOSEN</span>`;
    const clsSummary = isAdm
      ? `<span class="text-slate-500 italic">Semua Kelas (${(l.classes || []).length})</span>`
      : ((l.classes || []).length > 0
          ? l.classes.map((c) => `<span class="inline-block bg-slate-100 text-slate-700 border border-slate-200 px-1.5 py-0.5 rounded font-mono text-[10px] mr-1 mb-0.5">${adminEscapeHtml(c.class_code)}</span>`).join("")
          : `<span class="text-slate-400">-</span>`);

    return `
      <tr class="hover:bg-slate-50/80 transition">
        <td class="px-4 py-3 font-mono font-bold text-slate-800 whitespace-nowrap">${adminEscapeHtml(l.nidn)}</td>
        <td class="px-4 py-3 min-w-[200px]">
          <div class="font-bold text-slate-900">${adminEscapeHtml(l.name)}</div>
          <div class="text-[11px] text-slate-500">${adminEscapeHtml(l.title || "-")}</div>
        </td>
        <td class="px-4 py-3 min-w-[180px]">
          <div class="text-slate-700">${adminEscapeHtml(l.email || "-")}</div>
          <div class="text-[11px] text-slate-400">${adminEscapeHtml(l.prodi || "-")}</div>
        </td>
        <td class="px-4 py-3 whitespace-nowrap">${roleBadge}</td>
        <td class="px-4 py-3 max-w-[210px]">${clsSummary}</td>
        <td class="px-4 py-3 text-right whitespace-nowrap">
          <div class="inline-flex items-center gap-1.5">
            <button type="button" onclick="openAdminLecturerModal('${adminEscapeHtml(l.nidn)}')" class="px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-blue-600 hover:text-white text-slate-700 font-bold text-[11px] transition cursor-pointer">
              Edit
            </button>
            ${isRootAdm ? "" : `
              <button type="button" onclick="deleteAdminLecturer('${adminEscapeHtml(l.nidn)}', '${adminEscapeHtml(l.name)}')" class="px-2.5 py-1.5 rounded-lg bg-rose-50 hover:bg-rose-600 hover:text-white text-rose-700 border border-rose-200 font-bold text-[11px] transition cursor-pointer">
                Hapus
              </button>
            `}
          </div>
        </td>
      </tr>
    `;
  }).join("");
}

async function loadAdminClasses() {
  try {
    const json = await adminFetchJson("/api/admin/classes");
    adminClassesCache = Array.isArray(json.classes) ? json.classes : [];
    renderAdminClassesTable(json.active_class_code || "07TPLP003");
  } catch (err) {
    const tbody = document.getElementById("adminClassesTableBody");
    if (tbody) {
      tbody.innerHTML = `<tr><td colspan="7" class="px-4 py-6 text-center text-rose-600 font-semibold">${adminEscapeHtml(err.message)}</td></tr>`;
    }
  }
}

function renderAdminClassesTable(activeCode) {
  const tbody = document.getElementById("adminClassesTableBody");
  if (!tbody) return;
  if (adminClassesCache.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" class="px-4 py-6 text-center text-slate-400">Belum ada kelas terdaftar.</td></tr>`;
    return;
  }

  tbody.innerHTML = adminClassesCache.map((c) => {
    const sks = Number(c.sks || 2);
    const sessions = Number(c.meeting_count || sks * 7);
    const isCore = c.class_code === "07TPLP003" || c.class_code === activeCode;
    const dispCode = c.display_code || c.cohort_code || c.class_code;
    const subCode = (dispCode !== c.class_code) ? `<div class="text-[10px] font-mono text-slate-400">${adminEscapeHtml(c.class_code)}</div>` : "";
    return `
      <tr class="hover:bg-slate-50/80 transition">
        <td class="px-4 py-3 font-mono font-black text-slate-900 whitespace-nowrap">${adminEscapeHtml(dispCode)}${subCode}</td>
        <td class="px-4 py-3 min-w-[190px]">
          <div class="font-bold text-slate-900">${adminEscapeHtml(c.course_name || c.name)}</div>
          <div class="text-[11px] text-slate-400">${adminEscapeHtml(c.prodi || "-")} • Smt ${adminEscapeHtml(c.semester || 7)} • ${adminEscapeHtml(c.academic_year || "2026/2027 Ganjil")}</div>
        </td>
        <td class="px-4 py-3 min-w-[170px]">
          <div class="font-semibold text-slate-800">${adminEscapeHtml(c.lecturer_name || "Belum Ditugaskan")}</div>
          <div class="text-[10px] font-mono text-slate-400">NIDN: ${adminEscapeHtml(c.lecturer_nidn || "-")}</div>
        </td>
        <td class="px-4 py-3 whitespace-nowrap">
          <span class="px-2 py-0.5 rounded-lg bg-blue-50 text-blue-700 border border-blue-200 font-bold text-[11px]">${sks} SKS (${sessions} Sesi)</span>
        </td>
        <td class="px-4 py-3 min-w-[160px]">
          <div class="text-slate-700">${adminEscapeHtml(c.schedule || "-")}</div>
          <div class="text-[11px] text-slate-400">${adminEscapeHtml(c.room || "-")}</div>
        </td>
        <td class="px-4 py-3 text-center font-bold text-slate-800 whitespace-nowrap">${Number(c.student_count || 0)}</td>
        <td class="px-4 py-3 text-right whitespace-nowrap">
          <div class="inline-flex items-center gap-1.5">
            <button type="button" onclick="openAdminClassStudentsModal('${adminEscapeHtml(c.class_code)}')" class="px-2.5 py-1.5 rounded-lg bg-blue-50 hover:bg-blue-600 hover:text-white text-blue-700 border border-blue-200 font-bold text-[11px] transition cursor-pointer">
              Mhs
            </button>
            <button type="button" onclick="openAdminClassModal('${adminEscapeHtml(c.class_code)}')" class="px-2.5 py-1.5 rounded-lg bg-slate-100 hover:bg-blue-600 hover:text-white text-slate-700 font-bold text-[11px] transition cursor-pointer">
              Edit
            </button>
            ${isCore ? "" : `
              <button type="button" onclick="deleteAdminClass('${adminEscapeHtml(c.class_code)}')" class="px-2.5 py-1.5 rounded-lg bg-rose-50 hover:bg-rose-600 hover:text-white text-rose-700 border border-rose-200 font-bold text-[11px] transition cursor-pointer">
                Hapus
              </button>
            `}
          </div>
        </td>
      </tr>
    `;
  }).join("");
}

function syncAdminClassLecturerDropdown() {
  const selectEl = document.getElementById("adminClassLecturerNidn");
  if (!selectEl) return;
  const currentVal = selectEl.value;
  const lecturersOnly = adminLecturersCache.filter((l) => (l.role || "lecturer") !== "admin");
  selectEl.innerHTML = `<option value="">-- Belum Ditugaskan --</option>` + lecturersOnly.map((l) => (
    `<option value="${adminEscapeHtml(l.nidn)}">${adminEscapeHtml(l.nidn)} - ${adminEscapeHtml(l.name)}</option>`
  )).join("");
  if (currentVal) selectEl.value = currentVal;
}

function openAdminLecturerModal(nidn = null) {
  const modal = document.getElementById("adminLecturerModal");
  if (!modal) return;
  const modeEl = document.getElementById("adminLectMode");
  const titleEl = document.getElementById("adminLecturerModalTitle");
  const nidnInput = document.getElementById("adminLectNidn");
  const roleSelect = document.getElementById("adminLectRole");
  const nameInput = document.getElementById("adminLectName");
  const titleInput = document.getElementById("adminLectTitle");
  const emailInput = document.getElementById("adminLectEmail");
  const prodiInput = document.getElementById("adminLectProdi");
  const pwInput = document.getElementById("adminLectPassword");
  const pwLabel = document.getElementById("adminLectPasswordLabel");
  const initClsFields = document.getElementById("adminLectInitialClassFields");

  if (nidn) {
    const item = adminLecturersCache.find((x) => String(x.nidn) === String(nidn));
    if (!item) return;
    if (modeEl) modeEl.value = "edit";
    if (titleEl) titleEl.textContent = `Edit Akun: ${item.nidn}`;
    if (nidnInput) {
      nidnInput.value = item.nidn;
      nidnInput.readOnly = true;
      nidnInput.classList.add("bg-slate-100", "text-slate-500");
    }
    if (roleSelect) {
      roleSelect.value = item.role || "lecturer";
      roleSelect.disabled = String(item.nidn).toLowerCase() === "admin";
    }
    if (nameInput) nameInput.value = item.name || "";
    if (titleInput) titleInput.value = item.title || "";
    if (emailInput) emailInput.value = item.email || "";
    if (prodiInput) prodiInput.value = item.prodi || "Teknik Informatika S-1";
    if (pwInput) {
      pwInput.value = "";
      pwInput.required = false;
      pwInput.placeholder = "Kosongkan jika tidak ingin mereset kata sandi";
    }
    if (pwLabel) pwLabel.textContent = "Reset Kata Sandi Baru";
    if (initClsFields) initClsFields.classList.add("hidden");
  } else {
    if (modeEl) modeEl.value = "create";
    if (titleEl) titleEl.textContent = "Tambah Akun Portal Baru";
    if (nidnInput) {
      nidnInput.value = "";
      nidnInput.readOnly = false;
      nidnInput.classList.remove("bg-slate-100", "text-slate-500");
    }
    if (roleSelect) {
      roleSelect.value = "lecturer";
      roleSelect.disabled = false;
    }
    if (nameInput) nameInput.value = "";
    if (titleInput) titleInput.value = "";
    if (emailInput) emailInput.value = "";
    if (prodiInput) prodiInput.value = "Teknik Informatika S-1";
    if (pwInput) {
      pwInput.value = "";
      pwInput.required = true;
      pwInput.placeholder = "Minimal 4 karakter";
    }
    if (pwLabel) pwLabel.textContent = "Kata Sandi Awal (Wajib)";
    if (initClsFields) initClsFields.classList.remove("hidden");
  }

  renderAdminLecturerClassChecklist(nidn);
  modal.classList.remove("hidden");
  if (window.lucide) lucide.createIcons();
}

function renderAdminLecturerClassChecklist(targetNidn = null) {
  const container = document.getElementById("adminLectClassChecklist");
  const section = document.getElementById("adminLectClassAccessSection");
  const roleVal = document.getElementById("adminLectRole")?.value || "lecturer";
  if (!container) return;
  if (section) {
    section.classList.toggle("hidden", roleVal === "admin");
  }
  if (!Array.isArray(adminClassesCache) || adminClassesCache.length === 0) {
    container.innerHTML = `<div class="p-3 text-[11px] text-slate-400 text-center">Belum ada kelas terdaftar.</div>`;
    return;
  }
  container.innerHTML = adminClassesCache.map((c) => {
    const code = String(c.class_code || "");
    const dispCode = c.display_code || c.cohort_code || code;
    const isChecked = targetNidn ? String(c.lecturer_nidn || "") === String(targetNidn) : false;
    const otherOwner = (!isChecked && c.lecturer_name)
      ? `<span class="text-[10px] text-slate-400 shrink-0">(Saat ini: ${adminEscapeHtml(c.lecturer_name)})</span>`
      : "";
    return `
      <label class="flex items-center justify-between gap-2 px-2.5 py-1.5 hover:bg-white rounded-lg cursor-pointer transition">
        <span class="flex items-center gap-2 min-w-0">
          <input type="checkbox" class="admin-lect-class-checkbox w-3.5 h-3.5 accent-blue-600 rounded cursor-pointer shrink-0" value="${adminEscapeHtml(code)}" ${isChecked ? "checked" : ""}>
          <span class="font-mono font-bold text-[11px] text-slate-800 shrink-0">${adminEscapeHtml(dispCode)}</span>
          <span class="text-[11px] text-slate-600 truncate">${adminEscapeHtml(c.course_name || c.name || "")}</span>
        </span>
        ${otherOwner}
      </label>
    `;
  }).join("");
}

function closeAdminLecturerModal() {
  document.getElementById("adminLecturerModal")?.classList.add("hidden");
}

async function submitAdminLecturerForm(event) {
  if (event) event.preventDefault();
  const mode = document.getElementById("adminLectMode")?.value || "edit";
  const nidn = document.getElementById("adminLectNidn")?.value?.trim() || "";
  const role = document.getElementById("adminLectRole")?.value || "lecturer";
  const name = document.getElementById("adminLectName")?.value?.trim() || "";
  const title = document.getElementById("adminLectTitle")?.value?.trim() || "";
  const email = document.getElementById("adminLectEmail")?.value?.trim() || "";
  const prodi = document.getElementById("adminLectProdi")?.value?.trim() || "Teknik Informatika S-1";
  const newPassword = document.getElementById("adminLectPassword")?.value?.trim() || "";
  const btn = document.getElementById("btnAdminSaveLecturer");

  if (btn) {
    btn.disabled = true;
    btn.textContent = "Menyimpan...";
  }
  try {
    const selectedClassCodes = Array.from(document.querySelectorAll(".admin-lect-class-checkbox:checked"))
      .map((cb) => cb.value)
      .filter(Boolean);

    if (mode === "create") {
      const classCode = document.getElementById("adminLectClassCode")?.value?.trim() || "";
      const courseName = document.getElementById("adminLectCourseName")?.value?.trim() || "";
      await adminFetchJson("/api/admin/lecturers", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          nidn,
          name,
          title,
          email,
          prodi,
          role,
          password: newPassword,
          class_code: classCode,
          course_name: courseName,
          assigned_class_codes: role === "admin" ? null : selectedClassCodes,
        }),
      });
    } else {
      const payload = {
        name,
        title,
        email,
        prodi,
        role,
        assigned_class_codes: role === "admin" ? null : selectedClassCodes,
      };
      if (newPassword) payload.new_password = newPassword;
      await adminFetchJson(`/api/admin/lecturers/${encodeURIComponent(nidn)}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    }

    if (typeof LECTURER_UNPAM_MAP === "object" && LECTURER_UNPAM_MAP[nidn]) {
      LECTURER_UNPAM_MAP[nidn].name = name;
    }

    closeAdminLecturerModal();
    await refreshAdminConsoleData();
    if (typeof window.loadClassesList === "function") window.loadClassesList();
    showAppToast(`Akun ${name} berhasil disimpan.`);
  } catch (err) {
    showAppAlert(err.message || "Gagal menyimpan akun dosen.", "Kesalahan Admin", "error");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Simpan Akun";
    }
  }
}

async function deleteAdminLecturer(nidn, name) {
  const ok = await window.showAppConfirm(
    `Hapus akun ${name} (${nidn})? Kelas yang diampu tidak ikut terhapus dan hanya dilepas penugasannya.`,
    "Konfirmasi Hapus Akun",
    "Ya, Hapus",
    "Batal",
    "warning"
  );
  if (!ok) return;
  try {
    const json = await adminFetchJson(`/api/admin/lecturers/${encodeURIComponent(nidn)}`, {
      method: "DELETE",
    });
    await refreshAdminConsoleData();
    if (typeof window.loadClassesList === "function") window.loadClassesList();
    showAppToast(json.message || "Akun berhasil dihapus.");
  } catch (err) {
    showAppAlert(err.message || "Gagal menghapus akun.", "Kesalahan Admin", "error");
  }
}

function openAdminClassModal(classCode = null) {
  const modal = document.getElementById("adminClassModal");
  if (!modal) return;
  syncAdminClassLecturerDropdown();

  const modeEl = document.getElementById("adminClassMode");
  const titleEl = document.getElementById("adminClassModalTitle");
  const codeInput = document.getElementById("adminClassCode");
  const sksSelect = document.getElementById("adminClassSks");
  const courseInput = document.getElementById("adminClassCourseName");
  const lectSelect = document.getElementById("adminClassLecturerNidn");
  const schedInput = document.getElementById("adminClassSchedule");
  const roomInput = document.getElementById("adminClassRoom");
  const prodiInput = document.getElementById("adminClassProdi");
  const yearInput = document.getElementById("adminClassAcademicYear");

  if (classCode) {
    const cls = adminClassesCache.find((c) => c.class_code === classCode);
    if (!cls) return;
    if (modeEl) modeEl.value = "edit";
    if (titleEl) titleEl.textContent = `Edit Kelas ${cls.class_code}`;
    if (codeInput) {
      codeInput.value = cls.class_code;
      codeInput.readOnly = true;
      codeInput.classList.add("bg-slate-100", "text-slate-500");
    }
    if (sksSelect) sksSelect.value = String(cls.sks || 2);
    if (courseInput) courseInput.value = cls.course_name || "";
    if (lectSelect) lectSelect.value = cls.lecturer_nidn || "";
    if (schedInput) schedInput.value = cls.schedule || "";
    if (roomInput) roomInput.value = cls.room || "";
    if (prodiInput) prodiInput.value = cls.prodi || "Teknik Informatika S-1";
    if (yearInput) yearInput.value = cls.academic_year || "2026/2027 Ganjil";
  } else {
    if (modeEl) modeEl.value = "create";
    if (titleEl) titleEl.textContent = "Tambah Kelas Baru";
    if (codeInput) {
      codeInput.value = "";
      codeInput.readOnly = false;
      codeInput.classList.remove("bg-slate-100", "text-slate-500");
    }
    if (sksSelect) sksSelect.value = "2";
    if (courseInput) courseInput.value = "";
    if (lectSelect) lectSelect.value = "";
    if (schedInput) schedInput.value = "Kamis, 07:30 - 09:10 WIB";
    if (roomInput) roomInput.value = "Ruang 412 (Kampus Viktor)";
    if (prodiInput) prodiInput.value = "Teknik Informatika S-1";
    if (yearInput) yearInput.value = "2026/2027 Ganjil";
  }

  renderAdminLecturerClassChecklist(nidn);
  modal.classList.remove("hidden");
  if (window.lucide) lucide.createIcons();
}

function renderAdminLecturerClassChecklist(targetNidn = null) {
  const container = document.getElementById("adminLectClassChecklist");
  const section = document.getElementById("adminLectClassAccessSection");
  const roleVal = document.getElementById("adminLectRole")?.value || "lecturer";
  if (!container) return;
  if (section) {
    section.classList.toggle("hidden", roleVal === "admin");
  }
  if (!Array.isArray(adminClassesCache) || adminClassesCache.length === 0) {
    container.innerHTML = `<div class="p-3 text-[11px] text-slate-400 text-center">Belum ada kelas terdaftar.</div>`;
    return;
  }
  container.innerHTML = adminClassesCache.map((c) => {
    const code = String(c.class_code || "");
    const dispCode = c.display_code || c.cohort_code || code;
    const isChecked = targetNidn ? String(c.lecturer_nidn || "") === String(targetNidn) : false;
    const otherOwner = (!isChecked && c.lecturer_name)
      ? `<span class="text-[10px] text-slate-400 shrink-0">(Saat ini: ${adminEscapeHtml(c.lecturer_name)})</span>`
      : "";
    return `
      <label class="flex items-center justify-between gap-2 px-2.5 py-1.5 hover:bg-white rounded-lg cursor-pointer transition">
        <span class="flex items-center gap-2 min-w-0">
          <input type="checkbox" class="admin-lect-class-checkbox w-3.5 h-3.5 accent-blue-600 rounded cursor-pointer shrink-0" value="${adminEscapeHtml(code)}" ${isChecked ? "checked" : ""}>
          <span class="font-mono font-bold text-[11px] text-slate-800 shrink-0">${adminEscapeHtml(dispCode)}</span>
          <span class="text-[11px] text-slate-600 truncate">${adminEscapeHtml(c.course_name || c.name || "")}</span>
        </span>
        ${otherOwner}
      </label>
    `;
  }).join("");
}

function closeAdminClassModal() {
  document.getElementById("adminClassModal")?.classList.add("hidden");
}

async function submitAdminClassForm(event) {
  if (event) event.preventDefault();
  const mode = document.getElementById("adminClassMode")?.value || "edit";
  const classCode = (document.getElementById("adminClassCode")?.value || "").trim().toUpperCase();
  const sks = Number(document.getElementById("adminClassSks")?.value || 2);
  const courseName = (document.getElementById("adminClassCourseName")?.value || "").trim();
  const lecturerNidn = document.getElementById("adminClassLecturerNidn")?.value || "";
  const schedule = (document.getElementById("adminClassSchedule")?.value || "").trim();
  const room = (document.getElementById("adminClassRoom")?.value || "").trim();
  const prodi = (document.getElementById("adminClassProdi")?.value || "").trim() || "Teknik Informatika S-1";
  const academicYear = (document.getElementById("adminClassAcademicYear")?.value || "").trim() || "2026/2027 Ganjil";
  const btn = document.getElementById("btnAdminSaveClass");

  if (btn) {
    btn.disabled = true;
    btn.textContent = "Menyimpan...";
  }
  try {
    const endpoint = mode === "edit" ? `/api/admin/classes/${encodeURIComponent(classCode)}` : "/api/admin/classes";
    const method = mode === "edit" ? "PUT" : "POST";
    const json = await adminFetchJson(endpoint, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        class_code: classCode,
        course_name: courseName,
        lecturer_nidn: lecturerNidn,
        sks,
        schedule,
        room,
        prodi,
        academic_year: academicYear,
      }),
    });
    closeAdminClassModal();
    await refreshAdminConsoleData();
    if (typeof window.loadClassesList === "function") window.loadClassesList();
    showAppToast(json.message || `Kelas ${classCode} berhasil disimpan.`);
  } catch (err) {
    showAppAlert(err.message || "Gagal menyimpan data kelas.", "Kesalahan Admin", "error");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Simpan Kelas";
    }
  }
}

async function deleteAdminClass(classCode) {
  const ok = await window.showAppConfirm(
    `Hapus kelas ${classCode} beserta daftar pertemuannya?`,
    "Konfirmasi Hapus Kelas",
    "Ya, Hapus",
    "Batal",
    "warning"
  );
  if (!ok) return;
  try {
    const json = await adminFetchJson(`/api/admin/classes/${encodeURIComponent(classCode)}`, {
      method: "DELETE",
    });
    await refreshAdminConsoleData();
    if (typeof window.loadClassesList === "function") window.loadClassesList();
    showAppToast(json.message || "Kelas berhasil dihapus.");
  } catch (err) {
    showAppAlert(err.message || "Gagal menghapus kelas.", "Kesalahan Admin", "error");
  }
}

function openAdminBulkSemesterModal() {
  const modal = document.getElementById("adminBulkSemesterModal");
  const yearInput = document.getElementById("adminBulkAcademicYearInput");
  const semInput = document.getElementById("adminBulkSemesterNumberInput");
  if (!modal) return;
  if (yearInput) {
    const firstYear = (adminClassesCache[0] && adminClassesCache[0].academic_year) || "2026/2027 Ganjil";
    yearInput.value = firstYear;
  }
  if (semInput) semInput.value = "";
  modal.classList.remove("hidden");
  if (window.lucide) lucide.createIcons();
}

function closeAdminBulkSemesterModal() {
  document.getElementById("adminBulkSemesterModal")?.classList.add("hidden");
}

async function submitAdminBulkSemesterForm(event) {
  if (event) event.preventDefault();
  const academicYear = (document.getElementById("adminBulkAcademicYearInput")?.value || "").trim();
  const semRaw = (document.getElementById("adminBulkSemesterNumberInput")?.value || "").trim();
  const btn = document.getElementById("btnAdminSaveBulkSemester");
  if (!academicYear) return;

  if (btn) {
    btn.disabled = true;
    btn.textContent = "Menerapkan...";
  }
  try {
    const payload = { academic_year: academicYear };
    if (semRaw) payload.semester = Number(semRaw);
    const json = await adminFetchJson("/api/admin/classes/bulk-semester", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    closeAdminBulkSemesterModal();
    await refreshAdminConsoleData();
    if (typeof window.loadClassesList === "function") window.loadClassesList();
    showAppToast(json.message || "Semester berhasil diperbarui.");
  } catch (err) {
    showAppAlert(err.message || "Gagal mengganti semester.", "Kesalahan Admin", "error");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Terapkan ke Semua Kelas";
    }
  }
}

async function openAdminClassStudentsModal(classCode) {
  const modal = document.getElementById("adminClassStudentsModal");
  const codeInput = document.getElementById("adminClassStudentsCode");
  const titleEl = document.getElementById("adminClassStudentsTitle");
  const subEl = document.getElementById("adminClassStudentsSubtitle");
  const bulkInput = document.getElementById("adminClassStudentsBulkInput");
  if (!modal) return;

  if (codeInput) codeInput.value = classCode;
  if (titleEl) titleEl.textContent = `Mahasiswa Kelas ${classCode}`;
  if (subEl) subEl.textContent = "Memuat daftar mahasiswa...";
  if (bulkInput) bulkInput.value = "";
  modal.classList.remove("hidden");
  if (window.lucide) lucide.createIcons();

  await reloadAdminClassStudentsTable(classCode);
}

function closeAdminClassStudentsModal() {
  document.getElementById("adminClassStudentsModal")?.classList.add("hidden");
}

async function reloadAdminClassStudentsTable(classCode) {
  const tbody = document.getElementById("adminClassStudentsTableBody");
  const subEl = document.getElementById("adminClassStudentsSubtitle");
  if (!tbody) return;
  try {
    const json = await adminFetchJson(`/api/admin/classes/${encodeURIComponent(classCode)}/students`);
    const students = Array.isArray(json.students) ? json.students : [];
    if (subEl) {
      subEl.textContent = `${json.course_name || classCode} • Total: ${students.length} mahasiswa`;
    }
    if (students.length === 0) {
      tbody.innerHTML = `<tr><td colspan="3" class="px-3 py-5 text-center text-slate-400">Belum ada mahasiswa di kelas ini.</td></tr>`;
      return;
    }
    tbody.innerHTML = students.map((s) => `
      <tr class="hover:bg-slate-50">
        <td class="px-3 py-2 font-mono font-bold text-slate-800 whitespace-nowrap">${adminEscapeHtml(s.nim)}</td>
        <td class="px-3 py-2 font-semibold text-slate-800">${adminEscapeHtml(s.name)}</td>
        <td class="px-3 py-2 text-right">
          <button type="button" onclick="deleteAdminClassStudent('${adminEscapeHtml(classCode)}', '${adminEscapeHtml(s.nim)}')" class="px-2 py-1 rounded-lg bg-rose-50 hover:bg-rose-600 hover:text-white text-rose-700 border border-rose-200 font-bold text-[10px] transition cursor-pointer">
            Hapus
          </button>
        </td>
      </tr>
    `).join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="3" class="px-3 py-4 text-center text-rose-600">${adminEscapeHtml(err.message)}</td></tr>`;
  }
}

async function addAdminClassStudentsFromForm(event) {
  if (event) event.preventDefault();
  const classCode = document.getElementById("adminClassStudentsCode")?.value || "";
  const raw = document.getElementById("adminClassStudentsBulkInput")?.value || "";
  const btn = document.getElementById("btnAdminSaveClassStudents");
  const lines = raw.split(/\r?\n/).map((l) => l.trim()).filter(Boolean);
  const students = [];
  for (const line of lines) {
    const parts = line.split(/\s*[,\-|;]\s*/);
    if (parts.length >= 2) {
      const nim = parts[0].trim();
      const name = parts.slice(1).join(" ").trim();
      if (nim && name) students.push({ nim, name });
    }
  }
  if (students.length === 0) {
    showAppAlert("Format tidak valid. Gunakan format: NIM, Nama Mahasiswa (1 baris per mahasiswa).", "Format Input", "warning");
    return;
  }

  if (btn) {
    btn.disabled = true;
    btn.textContent = "Menyimpan...";
  }
  try {
    const json = await adminFetchJson(`/api/admin/classes/${encodeURIComponent(classCode)}/students`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ students }),
    });
    document.getElementById("adminClassStudentsBulkInput").value = "";
    await reloadAdminClassStudentsTable(classCode);
    await loadAdminClasses();
    showAppToast(json.message || "Mahasiswa berhasil ditambahkan.");
  } catch (err) {
    showAppAlert(err.message || "Gagal menyimpan mahasiswa.", "Kesalahan Admin", "error");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.textContent = "Simpan Mahasiswa";
    }
  }
}

async function deleteAdminClassStudent(classCode, nim) {
  try {
    const json = await adminFetchJson(`/api/admin/classes/${encodeURIComponent(classCode)}/students/${encodeURIComponent(nim)}`, {
      method: "DELETE",
    });
    await reloadAdminClassStudentsTable(classCode);
    await loadAdminClasses();
    showAppToast(json.message || "Mahasiswa dihapus.");
  } catch (err) {
    showAppAlert(err.message || "Gagal menghapus mahasiswa.", "Kesalahan Admin", "error");
  }
}

async function loadAdminQuizzes() {
  const tbody = document.getElementById("adminQuizzesTableBody");
  if (!tbody) return;
  try {
    const json = await adminFetchJson("/api/admin/quizzes");
    adminQuizzesCache = Array.isArray(json.quizzes) ? json.quizzes : [];
    if (adminQuizzesCache.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" class="px-4 py-5 text-center text-slate-400">Belum ada kuis terdaftar.</td></tr>`;
      return;
    }
    tbody.innerHTML = adminQuizzesCache.map((q) => {
      const active = Number(q.is_active) === 1;
      const badge = active
        ? `<span class="px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800 text-[10px] font-bold">Aktif</span>`
        : `<span class="px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 text-[10px] font-bold">Ditutup</span>`;
      return `
        <tr class="hover:bg-slate-50/80">
          <td class="px-4 py-2.5 font-mono font-bold text-slate-800">${adminEscapeHtml(q.quiz_code || "-")}</td>
          <td class="px-4 py-2.5 font-semibold text-slate-900">${adminEscapeHtml(q.title)}</td>
          <td class="px-4 py-2.5 text-slate-600">${adminEscapeHtml(q.display_code || q.class_code || "-")} • P${adminEscapeHtml(q.meeting_no || "-")}</td>
          <td class="px-4 py-2.5 font-bold text-slate-700">${Number(q.submission_count || 0)}</td>
          <td class="px-4 py-2.5">${badge}</td>
          <td class="px-4 py-2.5 text-right">
            <button type="button" onclick="toggleAdminQuizStatus(${Number(q.id)}, ${active ? "false" : "true"})" class="px-2.5 py-1 rounded-lg ${active ? "bg-rose-50 text-rose-700 hover:bg-rose-600 hover:text-white border border-rose-200" : "bg-blue-50 text-blue-700 hover:bg-blue-600 hover:text-white border border-blue-200"} font-bold text-[11px] transition cursor-pointer">
              ${active ? "Tutup Kuis" : "Aktifkan"}
            </button>
          </td>
        </tr>
      `;
    }).join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="6" class="px-4 py-5 text-center text-rose-600">${adminEscapeHtml(err.message)}</td></tr>`;
  }
}

async function toggleAdminQuizStatus(quizId, isActive) {
  try {
    await adminFetchJson(`/api/admin/quizzes/${quizId}/toggle`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ is_active: Boolean(isActive) }),
    });
    await Promise.all([loadAdminQuizzes(), loadAdminOverview()]);
    showAppToast(`Status kuis ID ${quizId} diperbarui.`);
  } catch (err) {
    showAppAlert(err.message || "Gagal memperbarui status kuis.", "Kesalahan Admin", "error");
  }
}

async function adminCloseAllQuizzes() {
  const ok = await window.showAppConfirm(
    "Tutup seluruh sesi kuis yang sedang aktif di semua kelas?",
    "Tutup Semua Kuis",
    "Ya, Tutup Semua",
    "Batal",
    "warning"
  );
  if (!ok) return;
  try {
    const json = await adminFetchJson("/api/admin/quizzes/close-all", { method: "POST" });
    await Promise.all([loadAdminQuizzes(), loadAdminOverview()]);
    showAppToast(json.message || "Seluruh kuis aktif telah ditutup.");
  } catch (err) {
    showAppAlert(err.message || "Gagal menutup kuis.", "Kesalahan Admin", "error");
  }
}

async function loadAdminLogs() {
  const tbody = document.getElementById("adminLogsTableBody");
  if (!tbody) return;
  try {
    const json = await adminFetchJson("/api/admin/logs?limit=25");
    const logs = Array.isArray(json.logs) ? json.logs : [];
    if (logs.length === 0) {
      tbody.innerHTML = `<tr><td colspan="4" class="px-3 py-4 text-center text-slate-400">Belum ada log tercatat.</td></tr>`;
      return;
    }
    tbody.innerHTML = logs.map((entry) => `
      <tr class="hover:bg-slate-50/70">
        <td class="px-3 py-2 text-slate-500 whitespace-nowrap">${adminEscapeHtml(entry.timestamp || "-")}</td>
        <td class="px-3 py-2 font-bold text-slate-700 whitespace-nowrap">${adminEscapeHtml(entry.component || "-")}</td>
        <td class="px-3 py-2 text-blue-700 font-bold whitespace-nowrap">${adminEscapeHtml(entry.event || "-")}</td>
        <td class="px-3 py-2 text-slate-800">${adminEscapeHtml(entry.message || "-")}</td>
      </tr>
    `).join("");
  } catch (err) {
    tbody.innerHTML = `<tr><td colspan="4" class="px-3 py-4 text-center text-rose-600">${adminEscapeHtml(err.message)}</td></tr>`;
  }
}

async function adminRefreshSystemCache() {
  try {
    const json = await adminFetchJson("/api/admin/system/refresh-cache", { method: "POST" });
    showAppToast(json.message || "Cache sistem berhasil disegarkan.");
    loadAdminOverview();
  } catch (err) {
    showAppAlert(err.message || "Gagal menyegarkan cache.", "Kesalahan Admin", "error");
  }
}

window.initAdminConsole = initAdminConsole;
window.refreshAdminConsoleData = refreshAdminConsoleData;
window.switchAdminSubtab = switchAdminSubtab;
window.renderAdminLecturersTable = renderAdminLecturersTable;
window.openAdminLecturerModal = openAdminLecturerModal;
window.closeAdminLecturerModal = closeAdminLecturerModal;
window.submitAdminLecturerForm = submitAdminLecturerForm;
window.deleteAdminLecturer = deleteAdminLecturer;
window.openAdminClassModal = openAdminClassModal;
window.closeAdminClassModal = closeAdminClassModal;
window.submitAdminClassForm = submitAdminClassForm;
window.deleteAdminClass = deleteAdminClass;
window.loadAdminQuizzes = loadAdminQuizzes;
window.toggleAdminQuizStatus = toggleAdminQuizStatus;
window.adminCloseAllQuizzes = adminCloseAllQuizzes;
window.loadAdminLogs = loadAdminLogs;
window.adminRefreshSystemCache = adminRefreshSystemCache;
