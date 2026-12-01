function safeCreateIcons() {
  if (window.lucide && typeof window.lucide.createIcons === "function") {
    window.lucide.createIcons();
  }
}
window.safeCreateIcons = safeCreateIcons;

function fillLecturerLogin(nidn, pass) {
  const nidnInput = document.getElementById("lecturerNidnInput");
  const passInput = document.getElementById("lecturerPasswordInput");
  if (nidnInput) nidnInput.value = nidn;
  if (passInput) passInput.value = pass;
}
window.fillLecturerLogin = fillLecturerLogin;

// Configure Chart.js for Dark Chocolate Theme with Crisp White/Ivory Text
if (typeof Chart !== 'undefined') {
  Chart.defaults.color = '#64748b';
  Chart.defaults.borderColor = 'rgba(226, 232, 240, 0.8)';
}
// ============================================================================
// UNIVERSAL CUSTOM POPUP & MODAL SYSTEM (REPLACES BROWSER LOCALHOST:8000 ALERTS)
// Theme: Clean White & Royal Blue UNPAM Theme (High Contrast, Accessible & Modern)
// ============================================================================
window.showCustomModal = function({
  title = "Pemberitahuan",
  message = "",
  type = "info", // "info" | "success" | "warning" | "error" | "confirm"
  confirmText = "OK",
  cancelText = "Batal",
  showCancel = false
}) {
  return new Promise((resolve) => {
    const modal = document.getElementById("globalAppModal");
    const modalBox = document.getElementById("globalAppModalBox");
    const modalTitle = document.getElementById("globalAppModalTitle");
    const modalMsg = document.getElementById("globalAppModalMessage");
    const iconContainer = document.getElementById("globalAppModalIconContainer");
    const iconEl = document.getElementById("globalAppModalIcon");
    const cancelBtn = document.getElementById("globalAppModalCancelBtn");
    const confirmBtn = document.getElementById("globalAppModalConfirmBtn");

    if (!modal) {
      console.warn("globalAppModal element not found on page, fallback message:", message);
      resolve(true);
      return;
    }

    modalTitle.textContent = title;
    modalMsg.textContent = message;

    // Palette-based icon & style tuning
    if (type === "success") {
      iconContainer.className = "w-11 h-11 rounded-2xl flex items-center justify-center bg-emerald-50 text-emerald-700 shrink-0 border border-emerald-200 shadow-2xs";
      iconEl.setAttribute("data-lucide", "check-circle");
      confirmBtn.className = "px-5 py-2 rounded-xl text-xs font-bold text-white bg-blue-600 hover:bg-blue-700 shadow-sm transition cursor-pointer";
    } else if (type === "error") {
      iconContainer.className = "w-11 h-11 rounded-2xl flex items-center justify-center bg-rose-50 text-[#993B2B] shrink-0 border border-rose-200 shadow-2xs";
      iconEl.setAttribute("data-lucide", "alert-circle");
      confirmBtn.className = "px-5 py-2 rounded-xl text-xs font-bold text-white bg-blue-600 hover:bg-blue-700 shadow-sm transition cursor-pointer";
    } else if (type === "warning" || type === "confirm") {
      iconContainer.className = "w-11 h-11 rounded-2xl flex items-center justify-center bg-blue-50 text-blue-600 shrink-0 border border-blue-200 shadow-2xs";
      iconEl.setAttribute("data-lucide", "help-circle");
      confirmBtn.className = "px-5 py-2 rounded-xl text-xs font-bold text-white bg-blue-600 hover:bg-blue-700 shadow-sm transition cursor-pointer";
    } else {
      iconContainer.className = "w-11 h-11 rounded-2xl flex items-center justify-center bg-blue-50 text-blue-600 shrink-0 border border-blue-200 shadow-2xs";
      iconEl.setAttribute("data-lucide", "info");
      confirmBtn.className = "px-5 py-2 rounded-xl text-xs font-bold text-white bg-blue-600 hover:bg-blue-700 shadow-sm transition cursor-pointer";
    }

    if (window.lucide && typeof lucide.createIcons === "function") {
      lucide.createIcons();
    }

    confirmBtn.textContent = confirmText;
    if (showCancel) {
      cancelBtn.classList.remove("hidden");
      cancelBtn.textContent = cancelText;
    } else {
      cancelBtn.classList.add("hidden");
    }

    modal.classList.remove("hidden");
    setTimeout(() => {
      if (modalBox) {
        modalBox.classList.remove("scale-95");
        modalBox.classList.add("scale-100");
      }
    }, 10);

    const cleanUp = () => {
      if (modalBox) {
        modalBox.classList.remove("scale-100");
        modalBox.classList.add("scale-95");
      }
      setTimeout(() => {
        modal.classList.add("hidden");
      }, 150);
    };

    confirmBtn.onclick = () => {
      cleanUp();
      resolve(true);
    };

    cancelBtn.onclick = () => {
      cleanUp();
      resolve(false);
    };
  });
};

window.showAppAlert = function(message, title = "Pemberitahuan", type = "info") {
  const lower = String(message || "").toLowerCase();
  if (type === "info") {
    if (lower.includes("gagal") || lower.includes("error") || lower.includes("salah") || lower.includes("tidak dapat")) {
      type = "error";
      if (title === "Pemberitahuan") title = "Kendala Operasi";
    } else if (lower.includes("berhasil") || lower.includes("sukses")) {
      type = "success";
      if (title === "Pemberitahuan") title = "Operasi Berhasil";
    }
  }
  return window.showCustomModal({
    title,
    message,
    type,
    confirmText: "Tutup",
    showCancel: false
  });
};

window.showAppConfirm = function(message, title = "Konfirmasi Aksi", confirmText = "Lanjutkan", cancelText = "Batal", type = "confirm") {
  return window.showCustomModal({
    title,
    message,
    type,
    confirmText,
    cancelText,
    showCancel: true
  });
};

// Universal override of native window.alert to completely eradicate browser localhost:8000 popups
window.alert = function(msg) {
  return window.showAppAlert(msg);
};

window.getPortalAuthToken = function() {
  try {
    return localStorage.getItem("acad_lecturer_token") || "";
  } catch (e) {
    return "";
  }
};

window.getPortalAuthHeaders = function(extra = {}) {
  const headers = { ...extra };
  const tok = window.getPortalAuthToken();
  if (tok) {
    headers["Authorization"] = `Bearer ${tok}`;
    headers["X-Portal-Token"] = tok;
  }
  return headers;
};

window.isPortalAdmin = function() {
  return Boolean(typeof activeLecturer === "object" && activeLecturer && String(activeLecturer.role || "").toLowerCase() === "admin");
};

function syncAdminRoleVisibility() {
  const isAdm = window.isPortalAdmin();
  const adminTabBtn = document.getElementById("tab-admin");
  if (adminTabBtn) {
    adminTabBtn.classList.toggle("hidden", !isAdm);
  }
  const lecturerOnlyIds = [
    "btnSelectClassSidebar",
    "tab-dashboard",
    "tab-attendance",
    "tab-autoquiz",
    "tab-chatbot",
    "tab-students"
  ];
  lecturerOnlyIds.forEach((id) => {
    const el = document.getElementById(id);
    if (el) el.classList.toggle("hidden", isAdm);
  });

  const classSel = document.getElementById("classSelector");
  if (classSel && classSel.parentElement) {
    classSel.parentElement.classList.toggle("hidden", isAdm);
  }
  const meetingSel = document.getElementById("meetingSelect");
  if (meetingSel && meetingSel.parentElement) {
    meetingSel.parentElement.classList.toggle("hidden", isAdm);
  }
  const rightRail = document.getElementById("rightRailPanel");
  if (rightRail) {
    rightRail.style.display = isAdm ? "none" : "";
  }

  const adminView = document.getElementById("view-admin");
  if (isAdm && adminView && adminView.classList.contains("hidden") && typeof switchTab === "function") {
    switchTab("admin");
  }
  const settingsAdminBtn = document.getElementById("btnSettingsOpenAdminConsole");
  if (settingsAdminBtn) {
    settingsAdminBtn.classList.toggle("hidden", !isAdm);
  }
}
window.syncAdminRoleVisibility = syncAdminRoleVisibility;

window.handleExpiredPortalSession = function() {
  try {
    localStorage.removeItem("acad_lecturer_token");
    localStorage.removeItem("acad_active_lecturer");
  } catch (e) {}
  if (typeof activeLecturer === "object" && activeLecturer) {
    activeLecturer.role = "lecturer";
  }
  syncAdminRoleVisibility();
  if (typeof showLandingGateView === "function") {
    showLandingGateView();
  }
  const alertBox = document.getElementById("gateLoginAlert");
  if (alertBox) alertBox.classList.add("hidden");
};


function formatCleanMeetingOption(m) {
  const hasTopic = m.topic && m.topic.trim();
  const act = m.status === 'active' ? ' (Aktif)' : '';
  if (hasTopic) {
    return `Pertemuan ${m.meeting_no}: ${m.topic}${act}`;
  }
  return `Pertemuan ${m.meeting_no}${act}`;
}

/**
 * ACAD Assistant - Frontend Client Application.
 * Coordinates all 5 Core PRD Features:
 * 1. Dashboard & Monitoring (Charts, KPIs, Early Alert)
 * 2. Scan KTM Attendance (Webcam HUD, EasyOCR, ZXing Barcode, Audio Cues)
 * 3. AutoQuiz & Data Mining (Difficulty P, Discrimination D, K-Means Clustering)
 * 4. Materi & OCR Dokumen Ajar (PDF & Gambar)
 * 5. Chat AI Bot (RAG via Gemini, Local Class Context)
 */

// Global State
let currentTab = "dashboard";
let activeMeetingId = 1;
let attendanceChartInstance = null;
let quizMasteryChartInstance = null;
let webcamStream = null;
let scanInterval = null;
let isScanning = false;
let allStudentsList = [];
let audioCtx = null;

// Single-Scan Card Lock & Anti-Spam State Machine (PRD Invariant: 1 Scan Per Presentation)
let lockedCardNim = null;             // NIM of currently locked card
let isCardLocked = false;             // True while card is actively presented in camera view
let emptyFrameCount = 0;              // Counter for continuous frames with NO barcode
let lastNotificationSoundTime = 0;    // Timestamp anti-spam guard
let isProcessingAttendance = false;   // Network lock to prevent overlapping calls
let isApiCallInProgress = false;      // Explicit API lock for manual/frame scans
let isAttendanceSyncInFlight = false; // Polling overlap guard for attendance table
let isQuizSyncInFlight = false;       // Polling overlap guard for live quiz sync
let lastDashboardFetchTime = 0;       // Throttle dashboard recomputation during active scanning
let currentHeldCardNim = null;        // Last locked NIM held inside camera view
let currentHeldCardStatus = null;     // State string of held card (SUCCESS, SPOOF_REJECTED, etc.)

// Native Hardware-Accelerated Barcode Detector (<5ms in Chrome / Edge)
let nativeBarcodeDetector = null;
if ('BarcodeDetector' in window) {
  try {
    nativeBarcodeDetector = new BarcodeDetector({ formats: ['qr_code', 'code_128', 'code_39', 'ean_13'] });
    console.log("[SCANNER] Native BarcodeDetector aktif (Hardware Accelerated)");
  } catch (e) {
    console.warn("[SCANNER] Native BarcodeDetector not available:", e);
  }
}

let chatHistory = [];
let latestGeneratedQuestions = [];
let activePublishedQuiz = null;       // Active published quiz object
let lastVerifiedStudent = null;       // Persistent verified student card data

let workspaceInitialized = false;       // Guard against duplicate polling initialization
let campusCarouselTimer = null;
let currentCampusSlideIdx = 0;
let campusImagesPreloaded = false;

const CAMPUS_SHOWCASE_SLIDES = [
  {
    subtitle: "Kampus 1",
    title: "UNPAM PUSAT",
    desc: "Jl. Surya Kencana No. 1, Pamulang Barat, Kec. Pamulang, Kota Tangerang Selatan, Banten 15417",
    image: "/static/images/campus_unpam_pusat.webp"
  },
  {
    subtitle: "Kampus 2",
    title: "UNPAM VIKTOR",
    desc: "Jl. Raya Puspitek, Buaran, Kec. Pamulang, Kota Tangerang Selatan, Banten 15310",
    image: "/static/images/campus_unpam_viktor.jpg"
  },
  {
    subtitle: "Kampus 3",
    title: "UNPAM WITANA HARJA",
    desc: "Jl. Witana Harja No. 18B, Pamulang Barat, Kec. Pamulang, Kota Tangerang Selatan, Banten 15417",
    image: "/static/images/campus_unpam_witana.jpg"
  },
  {
    subtitle: "Kampus 4",
    title: "UNPAM SERANG",
    desc: "Jl. Lintas Serang - Jakarta, Kampung Malandang, Kel. Kelodran, Kec. Walantaka, Kota Serang, Banten 42183",
    image: "/static/images/campus_unpam_serang.jpg"
  }
];

function preloadCampusImages() {
  if (campusImagesPreloaded) return;
  campusImagesPreloaded = true;
  CAMPUS_SHOWCASE_SLIDES.forEach((s) => {
    const img = new Image();
    img.src = s.image;
  });
}

function setFlexVisible(el, visible) {
  if (!el) return;
  if (visible) {
    el.classList.remove("hidden");
    el.classList.add("flex");
  } else {
    el.classList.add("hidden");
    el.classList.remove("flex");
  }
}

function setGridVisible(el, visible) {
  if (!el) return;
  if (visible) {
    el.classList.remove("hidden");
    el.classList.add("grid");
  } else {
    el.classList.add("hidden");
    el.classList.remove("grid");
  }
}

function updateCampusCardSlot(imgEl, subEl, titleEl, descEl, slide) {
  if (subEl) subEl.textContent = slide.subtitle;
  if (titleEl) titleEl.textContent = slide.title;
  if (descEl) descEl.textContent = slide.desc;
  if (!imgEl) return;
  imgEl.style.display = "";
  if (imgEl.getAttribute("src") !== slide.image) {
    imgEl.style.opacity = "0.25";
    imgEl.src = slide.image;
    requestAnimationFrame(() => {
      imgEl.style.opacity = "1";
    });
  }
}

function showLandingGateView() {
  preloadCampusImages();
  setFlexVisible(document.getElementById("landingGateWrapper"), true);
  setFlexVisible(document.getElementById("mainAppContainerCard"), false);
  setGridVisible(document.getElementById("portalLoginView"), true);
  const errBox = document.getElementById("gateLoginAlert");
  if (errBox) errBox.classList.add("hidden");
  setCampusSlide(currentCampusSlideIdx, false);
  startCampusCarouselTimer();
  setTimeout(() => {
    const targetInput = document.getElementById("gateLecturerNidnInput");
    if (targetInput) targetInput.focus();
  }, 80);
  if (window.lucide) lucide.createIcons();
}

function setCampusSlide(idx, resetTimer = true) {
  const slides = CAMPUS_SHOWCASE_SLIDES;
  currentCampusSlideIdx = ((idx % slides.length) + slides.length) % slides.length;
  const slide = slides[currentCampusSlideIdx];

  updateCampusCardSlot(
    document.getElementById("campusSlideImage"),
    document.getElementById("campusSlideSubtitle"),
    document.getElementById("campusSlideTitle"),
    document.getElementById("campusSlideDesc"),
    slide
  );

  document.querySelectorAll("#campusSlideDots .campus-dot").forEach((dot, i) => {
    if (i === currentCampusSlideIdx) {
      dot.className = "campus-dot w-7 h-2 rounded-full bg-blue-500 transition-all duration-300 cursor-pointer";
    } else {
      dot.className = "campus-dot w-2 h-2 rounded-full bg-white/55 hover:bg-white transition-all duration-300 cursor-pointer";
    }
  });

  if (resetTimer) startCampusCarouselTimer();
}

function startCampusCarouselTimer() {
  stopCampusCarouselTimer();
  campusCarouselTimer = setInterval(() => {
    setCampusSlide(currentCampusSlideIdx + 1, false);
  }, 5000);
}

function stopCampusCarouselTimer() {
  if (campusCarouselTimer) {
    clearInterval(campusCarouselTimer);
    campusCarouselTimer = null;
  }
}

function scheduleDashboardRefresh(minIntervalMs = 8000) {
  const now = Date.now();
  if (now - lastDashboardFetchTime < minIntervalMs) return;
  lastDashboardFetchTime = now;
  initDashboard();
}

function initAuthenticatedWorkspace(skipInitialDataLoad = false) {
  if (typeof syncAudioStatusPreferenceUI === "function") syncAudioStatusPreferenceUI();
  if (!workspaceInitialized) {
    workspaceInitialized = true;
    initRightPanelState();
  }
  loadClassesList();
  if (!skipInitialDataLoad) {
    lastDashboardFetchTime = Date.now();
    initDashboard();
    loadMeetingSessions();
    loadAttendanceTable();
    loadQuizzesList();
    loadAllStudents();
  } else {
    loadQuizzesList();
  }
  if (window.lucide) lucide.createIcons();
}

function enterAuthenticatedPortal(lecturer, { selectClassCode = null, promptClassSelection = false } = {}) {
  stopCampusCarouselTimer();
  setFlexVisible(document.getElementById("landingGateWrapper"), false);
  setFlexVisible(document.getElementById("mainAppContainerCard"), true);

  applyLecturerProfile(lecturer);
  initAuthenticatedWorkspace(Boolean(selectClassCode));

  const isAdm = String((lecturer && lecturer.role) || "").toLowerCase() === "admin";
  if (isAdm) {
    hasExplicitlySelectedClass = true;
    if (selectClassCode) {
      switchActiveClass(selectClassCode);
    }
    setTimeout(() => switchTab("admin"), 60);
    return;
  }

  if (selectClassCode) {
    hasExplicitlySelectedClass = true;
    switchActiveClass(selectClassCode);
  } else if (promptClassSelection) {
    hasExplicitlySelectedClass = false;
    setTimeout(() => {
      openClassSelectionModal(
        null,
        `Selamat datang, ${lecturer.name}! Silakan pilih ruang kelas yang akan Anda ajar saat ini untuk memulai absensi atau kuis.`
      );
    }, 350);
  }
}

// Initialize on DOM Ready: prioritize Landing Page & Login before opening Workspace
document.addEventListener("DOMContentLoaded", async () => {
  let validLecturer = null;
  let savedToken = "";
  try {
    savedToken = localStorage.getItem("acad_lecturer_token") || "";
    const savedLect = localStorage.getItem("acad_active_lecturer");
    if (savedToken && savedLect) {
      const parsed = JSON.parse(savedLect);
      if (parsed && parsed.name) {
        validLecturer = parsed;
      }
    }
  } catch (e) {
    validLecturer = null;
  }

  try {
    const savedClass = localStorage.getItem("acad_selected_class");
    if (savedClass) {
      hasExplicitlySelectedClass = true;
    }
  } catch (e) {}

  if (validLecturer) {
    if (String(validLecturer.role || "").toLowerCase() === "admin" || savedToken.startsWith("ADMIN-")) {
      try {
        const sRes = await fetch("/api/auth/session", {
          headers: { Authorization: `Bearer ${savedToken}` }
        });
        if (sRes.status === 401) {
          handleExpiredPortalSession();
          return;
        }
      } catch (e) {}
    }
    enterAuthenticatedPortal(validLecturer, { promptClassSelection: false });
  } else {
    showLandingGateView();
  }
});

function initDefaultLecturer() {
  applyLecturerProfile({
    nidn: "2310",
    username: "2310",
    name: "Satrio Adjie Wicaksono, S.Kom., M.Kom.",
    title: "Dosen Pengampu Manajemen Proyek Informatika",
    email: "dosen2310@unpam.ac.id",
    prodi: "Teknik Informatika S-1",
    avatar_url: "",
    classes: [{ class_code: "07TPLP003", course_name: "Manajemen Proyek Informatika", sks: 2 }]
  });
}

// Global safety alias
window.renderQuizPreview = renderQuizPreview;
window.renderGeneratedQuestionsPreview = renderQuizPreview;

// ==========================================
// 0. MULTI-CLASS MANAGEMENT
// ==========================================
function getClassDisplayCode(classObjOrCode) {
  if (classObjOrCode && typeof classObjOrCode === "object") {
    return classObjOrCode.display_code || classObjOrCode.cohort_code || getClassDisplayCode(classObjOrCode.class_code);
  }
  const raw = String(classObjOrCode || "").trim();
  if (!raw) return "-";
  if (raw.includes("-")) {
    const parts = raw.split("-");
    if (parts.length >= 2 && parts[1]) return parts.slice(1).join("-");
  }
  return raw;
}

function findClassMeta(classCode) {
  const target = String(classCode || "").trim();
  if (!target || !Array.isArray(availableClassesList)) return null;
  return availableClassesList.find((c) => c.class_code === target) || null;
}

function renderHomeClassCards(classesList, activeCode) {
  const container = document.getElementById("classesCardsContainer");
  if (!container || !Array.isArray(classesList) || classesList.length === 0) return;

  container.innerHTML = classesList.map((c) => {
    const isCurrent = c.class_code === activeCode;
    const dispCode = getClassDisplayCode(c);
    const mapEntry = typeof LECTURER_UNPAM_MAP !== "undefined" ? LECTURER_UNPAM_MAP[c.lecturer_nidn] : null;
    const lectName = c.lecturer_name || (mapEntry && mapEntry.name) || "Dosen Pengampu";
    const nidnStr = c.lecturer_nidn || (mapEntry && mapEntry.username) || "";
    const cardCls = isCurrent
      ? "class-selection-card bg-white rounded-2xl p-4 border-2 border-slate-800 shadow-sm transition cursor-pointer relative flex flex-col justify-between group"
      : "class-selection-card bg-white rounded-2xl p-4 border border-slate-200/90 shadow-2xs hover:border-slate-300 hover:shadow-sm transition cursor-pointer relative flex flex-col justify-between group";
    const footerHtml = isCurrent
      ? '<span class="class-card-action font-bold text-slate-900 flex items-center gap-1.5"><span class="w-2 h-2 rounded-full bg-emerald-500"></span>Kelas Aktif</span>'
      : '<span class="class-card-action font-semibold text-slate-500 group-hover:text-slate-800 transition">Buka Kelas &rarr;</span>';

    return `
      <div id="classCard-${c.class_code}" onclick="switchActiveClass('${c.class_code}')" class="${cardCls}">
        <div class="space-y-2.5">
          <div class="flex items-center justify-between gap-1.5">
            <span class="text-xs font-black font-mono text-slate-800 bg-slate-100 px-2.5 py-0.5 rounded-lg border border-slate-200">${dispCode}</span>
            <span class="text-[10px] font-semibold text-slate-500 font-mono">NIDN ${nidnStr}</span>
          </div>
          <div>
            <h4 class="text-xs font-black text-slate-900 leading-snug">${c.course_name || "Manajemen Proyek Informatika"}</h4>
            <div class="mt-2 space-y-1 text-[11px] text-slate-600">
              <div class="flex items-center space-x-1.5">
                <i data-lucide="user" class="w-3.5 h-3.5 text-slate-400 shrink-0"></i>
                <span class="truncate">${lectName}</span>
              </div>
              <div class="flex items-center space-x-1.5">
                <i data-lucide="map-pin" class="w-3.5 h-3.5 text-slate-400 shrink-0"></i>
                <span class="truncate">${c.room || "Kampus Viktor"}</span>
              </div>
              <div class="flex items-center space-x-1.5">
                <i data-lucide="clock" class="w-3.5 h-3.5 text-amber-500 shrink-0"></i>
                <span class="truncate">${c.schedule || "-"}</span>
              </div>
              <div class="flex items-center space-x-1.5">
                <i data-lucide="users" class="w-3.5 h-3.5 text-slate-400 shrink-0"></i>
                <span>${c.student_count || 30} Mahasiswa</span>
              </div>
            </div>
          </div>
        </div>
        <div class="pt-2.5 mt-3 border-t border-slate-100 flex items-center justify-between text-[11px]">
          ${footerHtml}
          <span class="text-[10px] font-bold text-slate-400">${c.sks || 2} SKS (${(c.sks || 2) * 7} Sesi)</span>
        </div>
      </div>
    `;
  }).join("");
  if (window.lucide && typeof lucide.createIcons === "function") lucide.createIcons();
}

async function loadClassesList() {
  try {
    const isAdm = window.isPortalAdmin && window.isPortalAdmin();
    const lectNidn = (!isAdm && typeof activeLecturer === "object" && activeLecturer) ? String(activeLecturer.nidn || activeLecturer.username || "").trim() : "";
    const url = lectNidn ? `/api/classes?lecturer_nidn=${encodeURIComponent(lectNidn)}` : "/api/classes";
    const token = (typeof window.getPortalAuthToken === "function") ? window.getPortalAuthToken() : "";
    const headers = token ? { Authorization: `Bearer ${token}` } : {};
    const res = await fetch(url, { headers });
    const json = await res.json();
    if (json.success && Array.isArray(json.classes)) {
      let clsList = json.classes;
      if (!isAdm && lectNidn) {
        const owned = clsList.filter((c) => String(c.lecturer_nidn || "").trim() === lectNidn);
        if (owned.length > 0) clsList = owned;
      }
      availableClassesList = clsList;
      clsList.forEach((cls) => {
        if (cls.lecturer_nidn) {
          if (!LECTURER_UNPAM_MAP[cls.lecturer_nidn]) {
            LECTURER_UNPAM_MAP[cls.lecturer_nidn] = {
              name: cls.lecturer_name || "Dosen Pengampu",
              username: cls.lecturer_nidn,
              course_name: cls.course_name || "Manajemen Proyek Informatika",
              avatar_url: cls.lecturer_avatar_url || ""
            };
          } else {
            if (cls.lecturer_name) LECTURER_UNPAM_MAP[cls.lecturer_nidn].name = cls.lecturer_name;
            if (cls.course_name) LECTURER_UNPAM_MAP[cls.lecturer_nidn].course_name = cls.course_name;
            if (typeof cls.lecturer_avatar_url === "string" && cls.lecturer_avatar_url.trim()) {
              LECTURER_UNPAM_MAP[cls.lecturer_nidn].avatar_url = cls.lecturer_avatar_url.trim();
              setLecturerAvatarCache(cls.lecturer_nidn, cls.lecturer_avatar_url.trim());
            }
          }
        }
      });
      const currentPreferred = (typeof activeLecturer === "object" && activeLecturer && activeLecturer.class_code) || json.active_class_code;
      const validActive = clsList.some((c) => c.class_code === currentPreferred)
        ? currentPreferred
        : (clsList.find((c) => c.class_code === json.active_class_code)?.class_code || (clsList[0] && clsList[0].class_code) || json.active_class_code);

      const select = document.getElementById("classSelector");
      if (select) {
        select.innerHTML = clsList.map(cls => `
          <option value="${cls.class_code}" ${cls.class_code === validActive ? "selected" : ""}>
            ${getClassDisplayCode(cls)} (${cls.student_count} Mhs)
          </option>
        `).join("");
      }
      renderHomeClassCards(clsList, validActive);
      const activeObj = clsList.find(cls => cls.class_code === validActive);
      if (activeObj) {
        applyOptimisticClassCardSelection(validActive, false);
        updateClassHeaderInfo(activeObj);
      }
    }
  } catch (err) {
    console.error("Gagal memuat daftar kelas:", err);
  }
}

let activeClassSwitchSeq = 0;
let switchingClassInFlight = null;

function applyOptimisticClassCardSelection(classCode, isLoading = false) {
  const clsMeta = findClassMeta(classCode);
  const dispCode = getClassDisplayCode(clsMeta || classCode);
  const sidebarBadge = document.getElementById("sidebarActiveClassBadge");
  if (sidebarBadge) sidebarBadge.textContent = `Kelas: ${dispCode}`;
  const clsSelect = document.getElementById("classSelector");
  if (clsSelect) clsSelect.value = classCode;

  document.querySelectorAll(".class-selection-card").forEach((card) => {
    card.className = "class-selection-card bg-white rounded-2xl p-4 border border-slate-200/90 shadow-2xs hover:border-slate-300 hover:shadow-sm transition cursor-pointer relative flex flex-col justify-between group";
    const action = card.querySelector(".class-card-action");
    if (action) {
      action.innerHTML = "Buka Kelas &rarr;";
      action.className = "class-card-action font-semibold text-slate-500 group-hover:text-slate-800 transition";
    }
  });

  const activeCard = document.getElementById(`classCard-${classCode}`);
  if (activeCard) {
    activeCard.className = "class-selection-card bg-white rounded-2xl p-4 border-2 border-slate-800 shadow-sm transition cursor-pointer relative flex flex-col justify-between group";
    const action = activeCard.querySelector(".class-card-action");
    if (action) {
      if (isLoading) {
        action.innerHTML = '<span class="w-2 h-2 rounded-full bg-blue-500 animate-ping"></span>Memuat kelas...';
        action.className = "class-card-action font-bold text-blue-700 flex items-center gap-1.5";
      } else {
        action.innerHTML = '<span class="w-2 h-2 rounded-full bg-emerald-500"></span>Kelas Aktif';
        action.className = "class-card-action font-bold text-slate-900 flex items-center gap-1.5";
      }
    }
  }

  const attSub = document.getElementById("attendanceClassSubtitle");
  if (attSub) attSub.textContent = `Status kehadiran mahasiswa Kelas ${dispCode} (Universitas Pamulang)`;
  const stuTitle = document.getElementById("studentsClassTitle");
  if (stuTitle) stuTitle.textContent = `Daftar Mahasiswa Terdaftar (Kelas ${dispCode})`;
}

async function switchActiveClass(classCode) {
  if (!classCode || switchingClassInFlight === classCode) return;
  const mySeq = ++activeClassSwitchSeq;
  switchingClassInFlight = classCode;

  // Instant optimistic feedback (<5ms) while backend executes
  hasExplicitlySelectedClass = true;
  if (typeof selectedStudentMeetingNo !== "undefined") {
    selectedStudentMeetingNo = "";
    const stuMtgSel = document.getElementById("studentMeetingFilterSelect");
    if (stuMtgSel) stuMtgSel.value = "";
  }
  if (typeof activeLecturer === "object" && activeLecturer) {
    activeLecturer.class_code = classCode;
  }
  try { localStorage.setItem("acad_selected_class", classCode); } catch(e){}
  applyOptimisticClassCardSelection(classCode, true);

  try {
    const res = await fetch("/api/classes/select", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ class_code: classCode })
    });
    const json = await res.json().catch(() => ({}));
    if (mySeq !== activeClassSwitchSeq) return;
    if (!res.ok || !json.success) {
      throw new Error(json.detail || json.message || `HTTP ${res.status}`);
    }

    updateClassHeaderInfo(json.class, json.student_count);
    if (Array.isArray(json.meetings)) {
      applyLoadedMeetingSessions(json.meetings, json.active_meeting || null, { skipQrRefresh: true });
    }

    lastDashboardFetchTime = Date.now();
    await Promise.all([
      loadAttendanceTable(),
      initDashboard({ includeStudents: true }),
      typeof refreshMeetingQrCode === "function" ? refreshMeetingQrCode(activeMeetingId) : Promise.resolve()
    ]);
    if (mySeq !== activeClassSwitchSeq) return;

    applyOptimisticClassCardSelection(classCode, false);
    isCardLocked = false;
    lockedCardNim = null;
    currentHeldCardNim = null;
    currentHeldCardStatus = null;
    emptyFrameCount = 0;
    resetAlertCardToStandby();
    if (typeof lucide !== 'undefined') lucide.createIcons();
  } catch (err) {
    if (mySeq === activeClassSwitchSeq) {
      applyOptimisticClassCardSelection(classCode, false);
      if (window.showAppAlert) {
        window.showAppAlert("Gagal beralih kelas: " + err.message, "Peringatan", "error");
      } else {
        alert("Gagal beralih kelas: " + err.message);
      }
    }
  } finally {
    if (mySeq === activeClassSwitchSeq) {
      switchingClassInFlight = null;
    }
  }
}

const LECTURER_UNPAM_MAP = {
  "2310": { name: "Satrio Adjie Wicaksono, S.Kom., M.Kom.", username: "2310", course_name: "Manajemen Proyek Informatika", sks: 2, avatar_url: "" },
  "2311": { name: "Dr. Safarudin, S.Pd., M.Kom.", username: "2311", course_name: "Keamanan Komputer", sks: 3, avatar_url: "" },
  "2312": { name: "Lala Septi, S.Pd., M.Kom.", username: "2312", course_name: "Etika Profesi", sks: 3, avatar_url: "" },
  "2313": { name: "Ahmad Fauzi, S.Kom., M.Kom.", username: "2313", course_name: "Testing dan QA Software", sks: 2, avatar_url: "" },
  "2314": { name: "Nurul Hidayah, S.Kom., M.Kom.", username: "2314", course_name: "Arsitektur Enterprise", sks: 2, avatar_url: "" },
  "2315": { name: "Rizky Pratama, S.Kom., M.Kom.", username: "2315", course_name: "Audit Sistem Informasi", sks: 2, avatar_url: "" }
};

function updateClassHeaderInfo(classObj, studentCount) {
  if (!classObj) return;
  const count = studentCount !== undefined ? studentCount : (classObj.student_count || 32);
  const courseName = classObj.course_name || "Manajemen Proyek Informatika";
  const sksVal = Number(classObj.sks || 2);
  const totalSessions = sksVal * 7;
  const dispCode = getClassDisplayCode(classObj);

  if (typeof activeLecturer === "object" && activeLecturer) {
    activeLecturer.sks = sksVal;
    activeLecturer.course = courseName;
  }

  const headerClass = document.getElementById("headerClassCode");
  if (headerClass) headerClass.textContent = dispCode;

  const headerStudent = document.getElementById("headerStudentCount");
  if (headerStudent) headerStudent.textContent = count;

  const headerCourse = document.getElementById("headerCourseName");
  if (headerCourse) headerCourse.textContent = courseName;

  const activeCourseLabel = document.getElementById("activeCourseSummaryLabel");
  if (activeCourseLabel) activeCourseLabel.textContent = courseName;

  const projCourseTitle = document.getElementById("modalProjectorCourseTitle");
  if (projCourseTitle) projCourseTitle.textContent = `${courseName} • Kuis Kelas`;

  const sksBadge = document.getElementById("sksBadge");
  if (sksBadge) sksBadge.textContent = `${sksVal} SKS (${totalSessions} Pertemuan)`;

  const rightSks = document.getElementById("rightLecturerSks");
  if (rightSks) rightSks.textContent = `${sksVal} SKS`;

  const rightClass = document.getElementById("rightLecturerClass");
  if (rightClass) rightClass.textContent = dispCode;

  const headerSubtitle = document.getElementById("headerSubtitle");
  if (headerSubtitle) {
    headerSubtitle.textContent = `Portal Akademik Dosen Universitas Pamulang • Kelas ${dispCode} (${count} Mahasiswa) • ${classObj.schedule || "Kamis, 07:30 - 09:10 WIB"}`;
  }

  // Keep logged-in lecturer identity locked on class switches; only Admin views other lecturers per class
  const isAdm = window.isPortalAdmin && window.isPortalAdmin();
  if (isAdm) {
    const nidnKey = classObj.lecturer_nidn || null;
    const lect = nidnKey ? (LECTURER_UNPAM_MAP[nidnKey] || { name: "Dosen Pengampu", username: nidnKey, avatar_url: "" }) : null;
    const lectName = (classObj.lecturer_name || (lect && lect.name) || "").trim();
    const rightName = document.getElementById("rightLecturerName");
    if (rightName && lectName) rightName.textContent = lectName;
    const rightNidn = document.getElementById("rightLecturerNidn");
    if (rightNidn && nidnKey) rightNidn.textContent = nidnKey;
    const headerLecturer = document.getElementById("headerLecturerName");
    if (headerLecturer) headerLecturer.textContent = activeLecturer.name || "Administrator Sistem";
    const heroLecturer = document.getElementById("heroLecturerName");
    if (heroLecturer && lectName) heroLecturer.textContent = lectName;
    syncLecturerAvatarElements(activeLecturer.nidn || "admin", activeLecturer.name || "Administrator Sistem", activeLecturer.avatar_url || "");
  } else if (typeof activeLecturer === "object" && activeLecturer) {
    const selfNidn = activeLecturer.username || activeLecturer.nidn || "2310";
    const selfName = activeLecturer.name || (LECTURER_UNPAM_MAP[selfNidn] && LECTURER_UNPAM_MAP[selfNidn].name) || "Dosen Pengampu";
    const rightName = document.getElementById("rightLecturerName");
    if (rightName) rightName.textContent = selfName;
    const rightNidn = document.getElementById("rightLecturerNidn");
    if (rightNidn) rightNidn.textContent = selfNidn;
    const headerLecturer = document.getElementById("headerLecturerName");
    if (headerLecturer) headerLecturer.textContent = selfName;
    const heroLecturer = document.getElementById("heroLecturerName");
    if (heroLecturer) heroLecturer.textContent = selfName;
  }
}

// ==========================================
// CLASS SELECTION MODAL & GATEKEEPER
// ==========================================
function openClassSelectionModal(targetTab = null, customNotice = null) {
  pendingTargetTab = targetTab;
  const modal = document.getElementById("classSelectionModal");
  if (!modal) return;
  
  const noticeTitle = document.getElementById("classModalNoticeTitle");
  const noticeText = document.getElementById("classModalNoticeText");
  if (customNotice) {
    if (noticeTitle) noticeTitle.textContent = "Konfirmasi Pemilihan Kelas Perkuliahan:";
    if (noticeText) noticeText.textContent = customNotice;
  } else {
    if (noticeTitle) noticeTitle.textContent = "Pilih kelas yang sedang Anda ajar saat ini.";
    if (noticeText) noticeText.textContent = "Data mahasiswa, presensi KTM, sesi pertemuan, dan kuis akan otomatis mengikuti kelas yang dipilih.";
  }
  
  renderClassModalCards();
  modal.classList.remove("hidden");
  if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
}

function closeClassSelectionModal() {
  const modal = document.getElementById("classSelectionModal");
  if (modal) modal.classList.add("hidden");
}

function renderClassModalCards() {
  const container = document.getElementById("classModalListGrid");
  if (!container) return;

  const isAdm = window.isPortalAdmin && window.isPortalAdmin();
  const selfNidn = (!isAdm && activeLecturer) ? String(activeLecturer.username || activeLecturer.nidn || "").trim() : "";
  const activeCode = document.getElementById("classSelector")?.value || (activeLecturer && activeLecturer.class_code) || "07TPLP003";

  let list = Array.isArray(availableClassesList) ? availableClassesList : [];
  if (!isAdm && selfNidn) {
    const owned = list.filter((c) => String(c.lecturer_nidn || "").trim() === selfNidn);
    if (owned.length > 0) list = owned;
  }
  if (list.length === 0) {
    const cohorts = ["07TPLP001", "07TPLP002", "07TPLP003", "07TPLP004", "07TPLP005"];
    const fallbackNidn = selfNidn || "2310";
    const mapInfo = (typeof LECTURER_UNPAM_MAP !== "undefined" && LECTURER_UNPAM_MAP[fallbackNidn]) || {};
    const cName = (activeLecturer && activeLecturer.course) || mapInfo.course_name || "Manajemen Proyek Informatika";
    const cSks = Number((activeLecturer && activeLecturer.sks) || mapInfo.sks || 2);
    list = cohorts.map((co, idx) => ({
      class_code: (fallbackNidn === "2310" && co === "07TPLP003") ? "07TPLP003" : `${fallbackNidn}-${co}`,
      display_code: co,
      cohort_code: co,
      course_name: cName,
      room: `Ruang ${410 + idx} (Kampus Viktor)`,
      schedule: "-",
      student_count: co === "07TPLP003" ? 32 : 30,
      sks: cSks,
      lecturer_nidn: fallbackNidn,
      lecturer_name: (activeLecturer && activeLecturer.name) || mapInfo.name || "Dosen Pengampu",
    }));
  }

  container.innerHTML = list.map(c => {
    const isCurrent = c.class_code === activeCode;
    const dispCode = getClassDisplayCode(c);
    const mapEntry = typeof LECTURER_UNPAM_MAP !== 'undefined' ? LECTURER_UNPAM_MAP[c.lecturer_nidn] : null;
    const lectName = c.lecturer_name || (mapEntry && mapEntry.name) || "Dosen Pengampu";
    const lectUser = (mapEntry && mapEntry.username) || c.lecturer_nidn || "";

    return `
      <div onclick="selectClassAndProceed('${c.class_code}')" 
           class="p-4 rounded-2xl border-2 transition cursor-pointer text-left flex flex-col justify-between space-y-3 relative group ${
             isCurrent 
               ? "bg-white border-2 border-slate-800 shadow-sm" 
               : "bg-white border-slate-200/90 hover:border-slate-300 hover:shadow-md"
           }">
        <div>
          <div class="flex items-center justify-between gap-2 mb-1.5">
            <span class="text-xs font-black font-mono px-2.5 py-0.5 rounded-lg ${
              isCurrent ? "bg-slate-900 text-white" : "bg-slate-100 text-slate-800"
            }">
              ${dispCode}
            </span>
            ${
              isCurrent 
                ? `<span class="text-[10px] font-bold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-md border border-emerald-200 flex items-center gap-1"><span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>Aktif</span>` 
                : ""
            }
          </div>
          <h4 class="text-sm font-extrabold text-slate-900 leading-snug group-hover:text-blue-700 transition">
            ${c.course_name || "Manajemen Proyek Informatika"}
          </h4>
          <p class="text-[11px] text-slate-500 mt-1 flex items-center gap-1.5">
            <i data-lucide="map-pin" class="w-3.5 h-3.5 text-slate-400 shrink-0"></i>
            <span>${c.room || "Kampus Viktor"}</span>
          </p>
          <p class="text-[11px] text-slate-500 flex items-center gap-1.5">
            <i data-lucide="clock" class="w-3.5 h-3.5 text-slate-400 shrink-0"></i>
            <span>${c.schedule || "-"}</span>
          </p>
          <p class="text-[11px] text-slate-700 font-semibold mt-1 flex items-center gap-1.5">
            <i data-lucide="user-check" class="w-3.5 h-3.5 text-slate-600 shrink-0"></i>
            <span>${lectName} (${lectUser})</span>
          </p>
        </div>

        <div class="pt-2 border-t border-slate-100 flex items-center justify-between text-xs">
          <span class="text-slate-500 font-medium text-[11px]">
            ${c.student_count || 30} Mahasiswa • ${c.sks || 2} SKS (${(c.sks || 2) * 7} Sesi)
          </span>
          <button type="button" class="px-3 py-1.5 rounded-xl font-bold text-xs transition ${
            isCurrent 
              ? "bg-slate-900 text-white shadow-xs" 
              : "bg-slate-100 text-slate-700 hover:bg-slate-900 hover:text-white"
          }">
            ${isCurrent ? "Kelas Aktif" : "Pilih Kelas"}
          </button>
        </div>
      </div>
    `;
  }).join("");

  if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
}

async function selectClassAndProceed(classCode) {
  hasExplicitlySelectedClass = true;
  try { localStorage.setItem("acad_selected_class", classCode); } catch(e){}
  const dispCode = getClassDisplayCode(findClassMeta(classCode) || classCode);

  closeClassSelectionModal();
  if (pendingTargetTab) {
    const target = pendingTargetTab;
    pendingTargetTab = null;
    switchTab(target);
  }
  showAppToast(`Membuka ruang kelas ${dispCode}...`);
  await switchActiveClass(classCode);
  showAppToast(`Ruang kelas ${dispCode} aktif. Data presensi dan kuis diselaraskan.`);
}

function showAppToast(msg, duration = 3000) {
  let toast = document.getElementById("acadGlobalToast");
  if (!toast) {
    toast = document.createElement("div");
    toast.id = "acadGlobalToast";
    toast.className = "fixed bottom-6 right-6 z-[9999] bg-slate-900 text-white text-xs font-bold px-4 py-3 rounded-2xl shadow-xl flex items-center gap-2.5 transition-all duration-300 transform translate-y-8 opacity-0 border border-slate-700 pointer-events-none";
    document.body.appendChild(toast);
  }
  toast.innerHTML = `
    <span class="w-2.5 h-2.5 rounded-full bg-blue-500 shrink-0"></span>
    <span>${msg}</span>
  `;
  toast.classList.remove("translate-y-8", "opacity-0", "pointer-events-none");
  setTimeout(() => {
    toast.classList.add("translate-y-8", "opacity-0", "pointer-events-none");
  }, duration);
}

// ==========================================
// RIGHT RAIL PANEL TOGGLE, MOBILE DRAWER & TOPBAR UTILITIES
// ==========================================
let latestDashboardSummary = null;

function toggleMobileSidebar(forceOpen) {
  const sidebar = document.getElementById("leftSidebarNav");
  const backdrop = document.getElementById("mobileSidebarBackdrop");
  if (!sidebar) return;
  const isClosed = sidebar.classList.contains("-translate-x-full");
  const shouldOpen = forceOpen !== undefined ? Boolean(forceOpen) : isClosed;
  if (shouldOpen) {
    sidebar.classList.remove("-translate-x-full");
    sidebar.classList.add("translate-x-0");
    if (backdrop) backdrop.classList.remove("hidden");
  } else {
    sidebar.classList.add("-translate-x-full");
    sidebar.classList.remove("translate-x-0");
    if (backdrop) backdrop.classList.add("hidden");
  }
}

function closeMobileSidebar() {
  toggleMobileSidebar(false);
}

function toggleRightPanel(forceState, silent = false) {
  const panel = document.getElementById("rightRailPanel");
  const profileBtn = document.getElementById("headerLecturerProfileBtn");
  const chevron = document.getElementById("headerLecturerChevron");
  const backdrop = document.getElementById("rightPanelBackdrop");
  if (!panel) return;

  const isDrawerViewport = window.innerWidth < 1280;
  const isCurrentlyHidden = panel.classList.contains("hidden");
  const shouldOpen = forceState !== undefined ? Boolean(forceState) : isCurrentlyHidden;

  if (shouldOpen) {
    panel.classList.remove("hidden", "lg:hidden", "xl:hidden");
    panel.classList.add("flex");
    if (!isDrawerViewport) {
      try { localStorage.setItem("acad_right_panel_hidden", "false"); } catch(e){}
      if (backdrop) backdrop.classList.add("hidden");
    } else if (backdrop) {
      backdrop.classList.remove("hidden");
    }
    if (profileBtn) {
      profileBtn.classList.add("bg-blue-50/80", "ring-1", "ring-blue-200/80");
      profileBtn.title = "Klik untuk menyembunyikan Profil Dosen & Info";
    }
    if (chevron) chevron.classList.add("text-blue-700");
    if (!silent) showAppToast("Panel Profil Dosen ditampilkan.");
  } else {
    panel.classList.add("hidden", "xl:hidden");
    panel.classList.remove("flex", "lg:hidden");
    if (backdrop) backdrop.classList.add("hidden");
    if (!isDrawerViewport) {
      try { localStorage.setItem("acad_right_panel_hidden", "true"); } catch(e){}
    }
    if (profileBtn) {
      profileBtn.classList.remove("bg-blue-50/80", "ring-1", "ring-blue-200/80");
      profileBtn.title = "Klik untuk menampilkan Profil Dosen & Info";
    }
    if (chevron) chevron.classList.remove("text-blue-700");
    if (!silent) showAppToast("Panel Profil Dosen disembunyikan. Area kerja diperluas.");
  }
  if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
}

function initRightPanelState() {
  try {
    if (window.innerWidth < 1280) {
      toggleRightPanel(false, true);
    } else {
      const isHidden = localStorage.getItem("acad_right_panel_hidden") === "true";
      toggleRightPanel(!isHidden, true);
    }
  } catch(e){}
}

window.addEventListener("resize", () => {
  const backdrop = document.getElementById("rightPanelBackdrop");
  const mobileBg = document.getElementById("mobileSidebarBackdrop");
  if (window.innerWidth >= 1024 && mobileBg) {
    mobileBg.classList.add("hidden");
  }
  if (window.innerWidth >= 1280 && backdrop) {
    backdrop.classList.add("hidden");
  }
});

function handleGlobalSearch(rawQuery) {
  const box = document.getElementById("globalSearchResults");
  if (!box) return;
  const q = String(rawQuery || "").trim().toLowerCase();
  if (!q) {
    box.classList.add("hidden");
    box.innerHTML = "";
    return;
  }

  const navItems = [
    { label: "Home (Ringkasan & Grafik Kelas)", tab: "dashboard", type: "Menu" },
    { label: "Presensi (Pemindai KTM & Daftar Hadir)", tab: "attendance", type: "Menu" },
    { label: "Quiz (Pembuatan Soal & Analisis)", tab: "autoquiz", type: "Menu" },
    { label: "Asisten Akademik", tab: "chatbot", type: "Menu" },
    { label: "Data Mahasiswa & Rekap Nilai", tab: "students", type: "Menu" }
  ].filter(n => n.label.toLowerCase().includes(q));

  const stuMatches = (allStudentsList || [])
    .filter(s => (s.name && s.name.toLowerCase().includes(q)) || (s.nim && s.nim.toLowerCase().includes(q)))
    .slice(0, 5);

  const meetMatches = (allMeetingsList || [])
    .filter(m => (`pertemuan ${m.meeting_no} ${m.topic || ""}`).toLowerCase().includes(q))
    .slice(0, 4);

  let html = "";
  if (navItems.length > 0) {
    html += `<div class="px-3 py-1.5 bg-slate-50 text-[10px] font-bold uppercase text-slate-400">Navigasi Cepat</div>`;
    html += navItems.map(n => `
      <button type="button" onclick="switchTab('${n.tab}'); document.getElementById('globalSearchResults').classList.add('hidden');" class="w-full text-left px-3.5 py-2 hover:bg-blue-50 flex items-center justify-between cursor-pointer">
        <span class="font-bold text-slate-800">${n.label}</span>
        <span class="text-[10px] text-blue-600 font-semibold">${n.type}</span>
      </button>
    `).join("");
  }
  if (stuMatches.length > 0) {
    html += `<div class="px-3 py-1.5 bg-slate-50 text-[10px] font-bold uppercase text-slate-400">Mahasiswa</div>`;
    html += stuMatches.map(s => `
      <button type="button" onclick="jumpToStudentSearch('${s.nim}')" class="w-full text-left px-3.5 py-2 hover:bg-blue-50 flex items-center justify-between cursor-pointer">
        <div>
          <span class="font-bold text-slate-900 block">${s.name}</span>
          <span class="font-mono text-[10px] text-slate-500">${s.nim}</span>
        </div>
        <span class="text-[10px] text-emerald-700 font-bold">${s.attendance_rate ?? 0}% Hadir</span>
      </button>
    `).join("");
  }
  if (meetMatches.length > 0) {
    html += `<div class="px-3 py-1.5 bg-slate-50 text-[10px] font-bold uppercase text-slate-400">Sesi Pertemuan</div>`;
    html += meetMatches.map(m => `
      <button type="button" onclick="changeActiveMeeting(${m.id}); document.getElementById('globalSearchResults').classList.add('hidden');" class="w-full text-left px-3.5 py-2 hover:bg-blue-50 flex items-center justify-between cursor-pointer">
        <span class="font-semibold text-slate-800 truncate">Pertemuan ${m.meeting_no}${m.topic && m.topic.trim() ? `: ${m.topic}` : ""}</span>
        <span class="text-[10px] text-blue-600 font-bold shrink-0 ml-2">Pilih Sesi</span>
      </button>
    `).join("");
  }

  if (!html) {
    html = `<div class="p-4 text-center text-slate-400">Tidak ditemukan hasil untuk "${rawQuery}"</div>`;
  }
  box.innerHTML = html;
  box.classList.remove("hidden");
}

function jumpToStudentSearch(nim) {
  const box = document.getElementById("globalSearchResults");
  if (box) box.classList.add("hidden");
  switchTab("students");
  const stuInput = document.getElementById("studentSearchInput");
  if (stuInput) {
    stuInput.value = nim;
    filterStudentsTable(nim);
  }
}

function toggleNotificationPopover(forceOpen) {
  const pop = document.getElementById("notificationPopover");
  const list = document.getElementById("notificationPopoverList");
  if (!pop) return;
  const shouldOpen = forceOpen !== undefined ? Boolean(forceOpen) : pop.classList.contains("hidden");
  if (!shouldOpen) {
    pop.classList.add("hidden");
    return;
  }

  if (list) {
    const kpi = (latestDashboardSummary && latestDashboardSummary.kpi) || {};
    const ea = (latestDashboardSummary && latestDashboardSummary.early_alert) || {};
    const cls = document.getElementById("classSelector")?.value || "07TPLP003";
    const items = [
      {
        title: `Kelas Aktif: ${cls}`,
        desc: `Sesi aktif Pertemuan ${kpi.active_meeting_no || activeMeetingId} • Kehadiran ${kpi.hadir_count ?? 0}/${kpi.total_students ?? 32} Mhs`,
        tone: "bg-blue-50 border-blue-200 text-blue-900"
      }
    ];
    if (ea.triggered) {
      items.push({
        title: "Peringatan Ketuntasan Kelas",
        desc: ea.message || "Ada materi dengan rerata nilai kuis di bawah 50%.",
        tone: "bg-amber-50 border-amber-200 text-amber-900"
      });
    }
    if ((kpi.at_risk_students_count || 0) > 0) {
      items.push({
        title: `${kpi.at_risk_students_count} Mahasiswa Perlu Pendampingan`,
        desc: "Klik menu Data Mahasiswa untuk memantau risiko nilai.",
        tone: "bg-rose-50 border-rose-200 text-rose-900"
      });
    }
    list.innerHTML = items.map(it => `
      <div class="p-3 rounded-xl border ${it.tone} space-y-0.5">
        <div class="font-bold text-xs">${it.title}</div>
        <p class="text-[11px] opacity-85 leading-snug">${it.desc}</p>
      </div>
    `).join("");
  }

  pop.classList.remove("hidden");
  if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
}

document.addEventListener("click", (ev) => {
  const searchBox = document.getElementById("globalSearchResults");
  const searchInput = document.getElementById("globalSearchInput");
  if (searchBox && !searchBox.contains(ev.target) && ev.target !== searchInput) {
    searchBox.classList.add("hidden");
  }
  const notifPop = document.getElementById("notificationPopover");
  const notifBtn = document.getElementById("btnNotificationBell");
  if (notifPop && !notifPop.contains(ev.target) && notifBtn && !notifBtn.contains(ev.target)) {
    notifPop.classList.add("hidden");
  }
});

// ==========================================
// 1. TAB SWITCHING & ROUTING
// ==========================================
function switchTab(tabId) {
  closeMobileSidebar();
  if (tabId === "admin" && !window.isPortalAdmin()) {
    if (typeof showAppAlert === "function") {
      showAppAlert("Akses ditolak: Konsol Kontrol Admin hanya tersedia untuk akun role Admin.", "Akses Dibatasi", "error");
    }
    return;
  }
  // Gatekeeper: Require class selection before attendance, quiz, or student directory
  if ((tabId === "attendance" || tabId === "autoquiz" || tabId === "students") && !hasExplicitlySelectedClass) {
    const tabName = tabId === "attendance" ? "presensi" : tabId === "autoquiz" ? "kuis" : "data mahasiswa";
    openClassSelectionModal(tabId, `Silakan tentukan ruang kelas perkuliahan terlebih dahulu sebelum memulai sesi ${tabName}.`);
    return;
  }
  currentTab = tabId;
  if (tabId !== "attendance") {
    if (typeof webcamStream !== "undefined" && webcamStream) {
      shouldResumeWebcamOnAttendanceTab = true;
    }
    if (typeof stopWebcamIfActive === "function") {
      stopWebcamIfActive();
    }
  } else if (shouldResumeWebcamOnAttendanceTab && !webcamStream && typeof toggleWebcam === "function") {
    shouldResumeWebcamOnAttendanceTab = false;
    setTimeout(() => {
      if (currentTab === "attendance" && !webcamStream) {
        toggleWebcam();
      }
    }, 60);
  }

  // Update nav buttons (Acad Assistant sidebar styling)
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.className = "tab-btn w-full flex items-center gap-3 px-4 py-3 rounded-2xl font-semibold text-slate-500 hover:text-blue-600 hover:bg-blue-50/70 transition cursor-pointer";
  });
  syncAdminRoleVisibility();
  const activeBtn = document.getElementById(`tab-${tabId}`);
  if (activeBtn && !activeBtn.classList.contains("hidden")) {
    activeBtn.className = "tab-btn w-full flex items-center gap-3 px-4 py-3 rounded-2xl font-bold text-white bg-blue-600 shadow-md shadow-blue-500/20 transition cursor-pointer";
  }

  // Hide all sections, show active
  document.querySelectorAll(".tab-content").forEach((sec) => {
    sec.classList.add("hidden");
  });
  const activeSec = document.getElementById(`view-${tabId}`);
  if (activeSec) {
    activeSec.classList.remove("hidden");
  }

  // Refresh tab-specific views
  if (tabId === "dashboard") {
    stopQuizRealtimeSync();
    stopAttendanceRealtimeSync();
    initDashboard();
  } else if (tabId === "attendance") {
    stopQuizRealtimeSync();
    startAttendanceRealtimeSync();
    loadAttendanceTable();
    refreshMeetingQrCode(activeMeetingId);
  } else if (tabId === "autoquiz") {
    stopAttendanceRealtimeSync();
    loadQuizzesList();
    startQuizRealtimeSync();
  } else if (tabId === "students") {
    stopQuizRealtimeSync();
    stopAttendanceRealtimeSync();
    syncStudentMeetingFilterOptions();
    loadAllStudents();
  } else if (tabId === "admin") {
    stopQuizRealtimeSync();
    stopAttendanceRealtimeSync();
    if (typeof window.initAdminConsole === "function") {
      window.initAdminConsole();
    }
  } else {
    stopQuizRealtimeSync();
    stopAttendanceRealtimeSync();
  }

  if (window.lucide) lucide.createIcons();
}

async function changeActiveMeeting(meetingId) {
  if (!meetingId) return;
  activeMeetingId = parseInt(meetingId);
  isCardLocked = false;
  lockedCardNim = null;
  currentHeldCardNim = null;
  currentHeldCardStatus = null;
  scannerLoopEpoch++;
  emptyFrameCount = 0;
  try {
    const res = await fetch(`/api/meetings/${activeMeetingId}/set-active`, { method: "POST" });
    const json = await res.json();
    if (json && json.active_meeting) {
      currentActiveMeetingObj = json.active_meeting;
      const mSel = document.getElementById("meetingSelect");
      if (mSel) mSel.value = String(activeMeetingId);
      const dSel = document.getElementById("dosenMeetingSelect");
      if (dSel) dSel.value = String(activeMeetingId);
    }
    await loadMeetingSessions();
    await initDashboard();
    await loadAttendanceTable();
    await loadMeetingSpecificStats(activeMeetingId);
    refreshMeetingQrCode(activeMeetingId);
    loadQuizzesList();
    const chosenM = (allMeetingsList || []).find(m => m.id == activeMeetingId);
    const label = chosenM ? `Pertemuan ${chosenM.meeting_no}` : `Sesi #${activeMeetingId}`;
    showAppToast(`Berhasil beralih ke ${label}. Data presensi dan metrik disinkronkan.`);
  } catch (err) {
    console.error("Gagal mengganti sesi aktif:", err);
  }
}

function updateAttendanceDonutsFromStats(specData) {
  if (!specData || !specData.attendance) return;
  const att = specData.attendance;
  const total = att.total_students || 32;
  const hadir = att.hadir || 0;
  const sakit = att.sakit || 0;
  const izin = att.izin || 0;
  const alpa = att.alpa || 0;
  const circum = 238.76;

  const setRing = (countId, ratioId, circleId, val) => {
    const cEl = document.getElementById(countId);
    if (cEl) cEl.textContent = val;
    const rEl = document.getElementById(ratioId);
    if (rEl) rEl.textContent = `${val}/${total}`;
    const circEl = document.getElementById(circleId);
    if (circEl) {
      const pct = total > 0 ? Math.min(1, val / total) : 0;
      const offset = Math.max(0, circum * (1 - pct));
      circEl.setAttribute("stroke-dashoffset", offset.toFixed(2));
    }
  };

  setRing("specHadirCount", "specRatioHadir", "specCircleHadir", hadir);
  setRing("specSakitCount", "specRatioSakit", "specCircleSakit", sakit);
  setRing("specIzinCount", "specRatioIzin", "specCircleIzin", izin);
  setRing("specAlpaCount", "specRatioAlpa", "specCircleAlpa", alpa);

  const badge = document.getElementById("specAttendanceSessionBadge");
  if (badge && specData.meeting) {
    const m = specData.meeting;
    badge.textContent = `Pertemuan ${m.meeting_no}: ${m.topic || "Sesi Aktif"}`;
  }
}

// ==========================================
// 2. DASHBOARD & MONITORING (FITUR 1)
// ==========================================
async function initDashboard(options = {}) {
  try {
    const includeStudents = Boolean(options && options.includeStudents);
    const url = includeStudents ? "/api/dashboard?include_students=1" : "/api/dashboard";
    const res = await fetch(url);
    const json = await res.json();
    if (!json.success) return;
    const data = json.data;
    latestDashboardSummary = data;

    if (includeStudents && data.clusters_data) {
      applyStudentClusterStats(data.clusters_data);
    }

    // 1. Update KPI Cards safely
    const kpi = data.kpi || {};
    const elRate = document.getElementById("kpi-attendance-rate");
    if (elRate) elRate.textContent = `${kpi.weekly_attendance_rate ?? 0}%`;
    const elCnt = document.getElementById("kpi-attendance-count");
    if (elCnt) elCnt.textContent = `(${kpi.hadir_count ?? 0}/${kpi.total_students ?? 32} Mhs)`;
    const elMeet = document.getElementById("kpi-active-meeting");
    if (elMeet) elMeet.textContent = `P${kpi.active_meeting_no ?? 1}`;
    const elQuiz = document.getElementById("kpi-quizzes-count");
    if (elQuiz) elQuiz.textContent = kpi.active_quiz_count ?? 0;
    const elRev = document.getElementById("kpi-need-review");
    if (elRev) elRev.textContent = kpi.need_review_topics_count ?? 0;
    const elRisk = document.getElementById("kpi-at-risk");
    if (elRisk) elRisk.textContent = kpi.at_risk_students_count ?? 0;

    // 2. Early Alert Banner
    const alertBox = document.getElementById("earlyAlertBanner");
    const alertText = document.getElementById("earlyAlertText");
    if (alertBox && alertText) {
      if (data.early_alert && data.early_alert.triggered) {
        alertBox.classList.remove("hidden");
        alertText.textContent = data.early_alert.message;
      } else {
        alertBox.classList.add("hidden");
      }
    }

    // 3. Update Attendance Donut Gauges
    if (data.specific_meeting) {
      updateAttendanceDonutsFromStats(data.specific_meeting);
    }

    // 4. Render Attendance Trend Chart
    const attTrends = data.attendance_trend || [];
    renderAttendanceChart(attTrends);

    // 5. Render Quiz Mastery Chart (aligned P1..PN with attendance trend)
    renderQuizMasteryChart(data.quiz_performance || [], attTrends);

    // 6. Render Critical Subtopics Table (if present)
    renderCriticalSubtopics(data.critical_subtopics || []);

  } catch (err) {
    console.error("Error loading dashboard:", err);
  }
}

function renderAttendanceChart(trends) {
  const ctx = document.getElementById("attendanceTrendChart");
  if (!ctx) return;

  const badgeEl = document.getElementById("attendanceTrendBadge");
  if (badgeEl) {
    badgeEl.textContent = `${trends.length || 0} Pertemuan`;
  }

  const labels = trends.map((t) => `P${t.meeting_no}`);
  const dataPoints = trends.map((t) => t.rate);

  if (attendanceChartInstance) {
    attendanceChartInstance.destroy();
  }

  attendanceChartInstance = new Chart(ctx, {
    type: "line",
    data: {
      labels: labels,
      datasets: [
        {
          label: "Persentase Kehadiran (%)",
          data: dataPoints,
          borderColor: "#2563eb",
          backgroundColor: "rgba(37, 99, 235, 0.12)",
          borderWidth: 2.5,
          tension: 0.35,
          fill: true,
          pointBackgroundColor: "#2563eb",
          pointRadius: 4.5,
          pointHoverRadius: 6
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            label: (ctx) => `Kehadiran: ${ctx.parsed.y}%`
          }
        }
      },
      scales: {
        y: {
          min: 0,
          max: 100,
          grid: { color: "rgba(0, 0, 0, 0.06)" },
          ticks: { color: "#64748b", callback: (val) => `${val}%` }
        },
        x: {
          grid: { color: "rgba(0, 0, 0, 0.06)" },
          ticks: { color: "#64748b" }
        }
      }
    }
  });
}

function renderQuizMasteryChart(quizPerf, trends = []) {
  const ctx = document.getElementById("quizMasteryChart");
  if (!ctx) return;

  const byMeeting = {};
  (quizPerf || []).forEach((q) => {
    const mNo = Number(q.meeting_no || 0);
    if (!mNo) return;
    if (!byMeeting[mNo]) byMeeting[mNo] = [];
    byMeeting[mNo].push(Number(q.class_average || 0));
  });

  const meetingNos = Array.isArray(trends) && trends.length > 0
    ? trends.map((t) => Number(t.meeting_no))
    : Object.keys(byMeeting).map(Number).sort((a, b) => a - b);

  const labels = meetingNos.map((mNo) => `P${mNo}`);
  const scores = meetingNos.map((mNo) => {
    const arr = byMeeting[mNo];
    if (!arr || arr.length === 0) return null;
    const avg = arr.reduce((a, b) => a + b, 0) / arr.length;
    return Math.round(avg * 10) / 10;
  });
  const bgColors = scores.map((s) => (s !== null && s < 50.0) ? "rgba(244, 63, 94, 0.78)" : "rgba(99, 102, 241, 0.80)");

  if (quizMasteryChartInstance) {
    quizMasteryChartInstance.destroy();
  }

  quizMasteryChartInstance = new Chart(ctx, {
    type: "bar",
    data: {
      labels: labels,
      datasets: [
        {
          label: "Rerata Skor Kuis",
          data: scores,
          backgroundColor: bgColors,
          borderRadius: 6,
          maxBarThickness: 28
        }
      ]
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
        tooltip: {
          callbacks: {
            title: (items) => (items && items[0] ? `Kuis ${items[0].label}` : "Kuis"),
            label: (ctx) => ctx.parsed.y === null ? "Belum ada kuis" : `Rata-rata: ${ctx.parsed.y}%`
          }
        }
      },
      scales: {
        y: {
          min: 0,
          max: 100,
          grid: { color: "rgba(0, 0, 0, 0.06)" },
          ticks: { color: "#64748b", callback: (val) => `${val}%` }
        },
        x: {
          grid: { display: false },
          ticks: { color: "#64748b" }
        }
      }
    }
  });
}

function renderCriticalSubtopics(critList) {
  const tbody = document.getElementById("criticalSubtopicsTableBody");
  if (!tbody) return;

  if (critList.length === 0) {
    tbody.innerHTML = `<tr><td colspan="5" class="py-4 text-center text-slate-500 italic">Tidak ada sub-topik berstatus kritis pada kuis aktif.</td></tr>`;
    return;
  }

  tbody.innerHTML = critList.map((c) => `
    <tr class="hover:bg-blue-50/50 transition border-b border-slate-100">
      <td class="py-2.5 px-3 font-semibold text-slate-800">${c.subtopic}</td>
      <td class="py-2.5 px-3 font-mono font-bold text-amber-700">${c.difficulty_p}</td>
      <td class="py-2.5 px-3 font-mono ${c.discrimination_d >= 0.3 ? "text-emerald-700 font-semibold" : "text-slate-500"}">${c.discrimination_d}</td>
      <td class="py-2.5 px-3">
        <span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-50 text-amber-700 border border-amber-200">
          Kritis (Need Review)
        </span>
      </td>
      <td class="py-2.5 px-3 text-slate-600">Sediakan penjelasan ulang 10 menit & remedial</td>
    </tr>
  `).join("");
}

// ==========================================
// 3. FITUR SCAN KTM – PRESENSI (FITUR 5)
// ==========================================
function computeVisibleVideoCrop(vid, fracW = 0.82, fracH = 0.72) {
  const vw = vid.videoWidth || 1280;
  const vh = vid.videoHeight || 720;
  const rect = vid.getBoundingClientRect ? vid.getBoundingClientRect() : null;
  const dispW = (rect && rect.width > 0) ? rect.width : 16;
  const dispH = (rect && rect.height > 0) ? rect.height : 9;
  const vidRatio = vw / vh;
  const dispRatio = dispW / dispH;

  let visX = 0, visY = 0, visW = vw, visH = vh;
  if (vidRatio > dispRatio) {
    visW = vh * dispRatio;
    visX = (vw - visW) / 2;
  } else if (vidRatio < dispRatio) {
    visH = vw / dispRatio;
    visY = (vh - visH) / 2;
  }

  const cw = Math.max(64, Math.round(visW * fracW));
  const ch = Math.max(64, Math.round(visH * fracH));
  const cx = Math.max(0, Math.round(visX + (visW - cw) / 2));
  const cy = Math.max(0, Math.round(visY + (visH - ch) / 2));
  return {
    sx: cx,
    sy: cy,
    sw: Math.min(cw, vw - cx),
    sh: Math.min(ch, vh - cy),
    visX: Math.round(visX),
    visY: Math.round(visY),
    visW: Math.round(visW),
    visH: Math.round(visH),
    vw,
    vh
  };
}

let shouldResumeWebcamOnAttendanceTab = false;

function stopWebcamIfActive() {
  if (!webcamStream) return;
  const video = document.getElementById("webcamVideo");
  const placeholder = document.getElementById("cameraPlaceholder");
  const hudOverlay = document.getElementById("scannerHudOverlay");
  const btn = document.getElementById("cameraBtnText");

  webcamStream.getTracks().forEach((track) => track.stop());
  webcamStream = null;
  if (video) video.classList.add("hidden");
  if (hudOverlay) hudOverlay.classList.add("hidden");
  if (placeholder) placeholder.classList.remove("hidden");
  if (btn) btn.textContent = "Aktifkan Kamera";
  isCardLocked = false;
  lockedCardNim = null;
  currentHeldCardNim = null;
  currentHeldCardStatus = null;
  emptyFrameCount = 0;
  resetCameraReticleOnly();
}

async function toggleWebcam() {
  ensureAudioUnlocked();
  const video = document.getElementById("webcamVideo");
  const placeholder = document.getElementById("cameraPlaceholder");
  const hudOverlay = document.getElementById("scannerHudOverlay");
  const btn = document.getElementById("cameraBtnText");

  if (webcamStream) {
    shouldResumeWebcamOnAttendanceTab = false;
    stopWebcamIfActive();
    return;
  }

  try {
    let stream = null;
    const isMobileDevice = /Android|webOS|iPhone|iPad|iPod|BlackBerry|IEMobile|Opera Mini/i.test(navigator.userAgent);
    const candidateConstraints = isMobileDevice
      ? [
          { width: { ideal: 1280 }, height: { ideal: 720 }, facingMode: "environment" },
          { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "environment" },
          true
        ]
      : [
          // Desktop/laptop webcam: avoid strict min and avoid forcing environment back-camera
          { width: { ideal: 1280 }, height: { ideal: 720 } },
          { width: { ideal: 640 }, height: { ideal: 480 } },
          true
        ];

    let lastCameraError = null;
    for (const c of candidateConstraints) {
      try {
        const req = typeof c === "boolean" ? { video: true } : { video: c };
        stream = await Promise.race([
          navigator.mediaDevices.getUserMedia(req),
          new Promise((_, reject) => setTimeout(() => reject(new Error("Timeout starting video source")), 6000))
        ]);
        if (stream) break;
      } catch (err) {
        lastCameraError = err;
      }
    }
    if (!stream) {
      throw lastCameraError || new Error("Kamera tidak dapat diinisialisasi");
    }
    webcamStream = stream;
    video.srcObject = webcamStream;
    video.classList.remove("hidden");
    hudOverlay.classList.remove("hidden");
    placeholder.classList.add("hidden");
    btn.textContent = "Matikan Kamera";

function computeReticleVideoCrop(vid) {
  const base = computeVisibleVideoCrop(vid, 0.72, 0.80);
  const frameEl = document.getElementById("scannerCardFrame");
  const vidRect = vid.getBoundingClientRect ? vid.getBoundingClientRect() : null;
  const frameRect = frameEl && frameEl.getBoundingClientRect ? frameEl.getBoundingClientRect() : null;
  if (
    vidRect && frameRect &&
    vidRect.width > 40 && vidRect.height > 40 &&
    frameRect.width > 40 && frameRect.height > 40
  ) {
    const rx = Math.max(0, (frameRect.left - vidRect.left) / vidRect.width);
    const ry = Math.max(0, (frameRect.top - vidRect.top) / vidRect.height);
    const rw = Math.min(1.0 - rx, frameRect.width / vidRect.width);
    const rh = Math.min(1.0 - ry, frameRect.height / vidRect.height);
    const sx = Math.max(0, Math.round(base.visX + rx * base.visW));
    const sy = Math.max(0, Math.round(base.visY + ry * base.visH));
    const sw = Math.max(64, Math.min(base.vw - sx, Math.round(rw * base.visW)));
    const sh = Math.max(64, Math.min(base.vh - sy, Math.round(rh * base.visH)));
    return { ...base, sx, sy, sw, sh };
  }
  return base;
}

    // MULTI-RESOLUTION HYBRID SCANNER PIPELINE (1:1 aspect-ratio locked for crisp QR modules)
    // 1. scanCanvas (768xH): Crisp full visible scene QR pass (wide/distant cards anywhere in frame)
    // 2. roiCanvas (880xH): Undistorted 1:1 green-reticle crop matching visible scannerCardFrame
    // 3. qrFocusCanvas (440x440): True 1:1 square zoomed crops for close lower-left & distant center QR
    // 4. sceneCanvas (960xH): Wide camera frame fallback for distant KTM auto-deskew & Gemini Vision
    const scanCanvas = document.createElement("canvas");
    scanCanvas.width = 768;
    scanCanvas.height = 432;
    const scanCtx = scanCanvas.getContext("2d", { willReadFrequently: true });

    const roiCanvas = document.createElement("canvas");
    roiCanvas.width = 880;
    roiCanvas.height = 554;
    const roiCtx = roiCanvas.getContext("2d", { willReadFrequently: true });

    const qrFocusCanvas = document.createElement("canvas");
    qrFocusCanvas.width = 440;
    qrFocusCanvas.height = 440;
    const qrFocusCtx = qrFocusCanvas.getContext("2d", { willReadFrequently: true });

    const sceneCanvas = document.createElement("canvas");
    sceneCanvas.width = 960;
    sceneCanvas.height = 540;
    const sceneCtx = sceneCanvas.getContext("2d", { willReadFrequently: true });

    let scanTickCount = 0;
    let consecutiveNoCardTicks = 0;
    let backendAttemptCount = 0;
    let lastBackendAttemptMs = 0;
    let isBackendCheckInFlight = false;
    let lastLoopEpoch = scannerLoopEpoch;

    const runClientScanLoop = async () => {
      if (!webcamStream) return;
      const vid = document.getElementById("webcamVideo");
      if (vid && !vid.paused && !vid.ended && vid.readyState >= 2) {
        let detectedNim = null;
        const crop = computeReticleVideoCrop(vid);
        const roiTargetH = Math.max(120, Math.round(roiCanvas.width * (crop.sh / Math.max(1, crop.sw))));
        if (roiCanvas.height !== roiTargetH) roiCanvas.height = roiTargetH;
        const scanTargetH = Math.max(120, Math.round(scanCanvas.width * (crop.visH / Math.max(1, crop.visW))));
        if (scanCanvas.height !== scanTargetH) scanCanvas.height = scanTargetH;
        let roiDrawnThisTick = false;

        // -----------------------------------------------------------------
        // TIER 1: HARDWARE BARCODEDETECTOR (Video + Undistorted 1:1 Reticle ROI)
        // -----------------------------------------------------------------
        if (nativeBarcodeDetector) {
          try {
            let barcodes = null;
            if (scanTickCount % 2 === 0) {
              barcodes = await nativeBarcodeDetector.detect(vid);
            } else {
              roiCtx.drawImage(vid, crop.sx, crop.sy, crop.sw, crop.sh, 0, 0, roiCanvas.width, roiCanvas.height);
              roiDrawnThisTick = true;
              barcodes = await nativeBarcodeDetector.detect(roiCanvas);
            }
            if (barcodes && barcodes.length > 0) {
              const raw = barcodes[0].rawValue || "";
              const digits = raw.match(/\d{6,14}/);
              detectedNim = digits ? digits[0] : raw.trim();
            }
          } catch (e) {}
        }

        // -----------------------------------------------------------------
        // TIER 2: MULTI-ZONE JSQR CLIENT DECODER (Fast 2-Tick Cycle: ROI + Lower-Left QR / Distant + Scene)
        // -----------------------------------------------------------------
        if (!detectedNim && typeof jsQR !== "undefined") {
          try {
            let qrCode = null;
            if (scanTickCount % 2 === 0) {
              if (!roiDrawnThisTick) {
                roiCtx.drawImage(vid, crop.sx, crop.sy, crop.sw, crop.sh, 0, 0, roiCanvas.width, roiCanvas.height);
                roiDrawnThisTick = true;
              }
              const roiImgData = roiCtx.getImageData(0, 0, roiCanvas.width, roiCanvas.height);
              qrCode = jsQR(roiImgData.data, roiCanvas.width, roiCanvas.height, { inversionAttempts: "dontInvert" });

              if (!qrCode || !qrCode.data) {
                const qrSide = Math.max(64, Math.min(Math.round(crop.sh * 0.62), crop.sw));
                const qx = Math.max(0, Math.min(crop.vw - qrSide, crop.sx + Math.round(crop.sw * 0.02)));
                const qy = Math.max(0, Math.min(crop.vh - qrSide, crop.sy + crop.sh - qrSide));
                qrFocusCtx.drawImage(vid, qx, qy, qrSide, qrSide, 0, 0, qrFocusCanvas.width, qrFocusCanvas.height);
                const imgData = qrFocusCtx.getImageData(0, 0, qrFocusCanvas.width, qrFocusCanvas.height);
                qrCode = jsQR(imgData.data, qrFocusCanvas.width, qrFocusCanvas.height, { inversionAttempts: "dontInvert" });
              }
            } else {
              const dSide = Math.max(64, Math.min(Math.round(crop.visH * 0.50), crop.visW));
              const dx = Math.max(0, Math.min(crop.vw - dSide, crop.visX + Math.round((crop.visW - dSide) * 0.42)));
              const dy = Math.max(0, Math.min(crop.vh - dSide, crop.visY + Math.round((crop.visH - dSide) * 0.58)));
              qrFocusCtx.drawImage(vid, dx, dy, dSide, dSide, 0, 0, qrFocusCanvas.width, qrFocusCanvas.height);
              const dImgData = qrFocusCtx.getImageData(0, 0, qrFocusCanvas.width, qrFocusCanvas.height);
              qrCode = jsQR(dImgData.data, qrFocusCanvas.width, qrFocusCanvas.height, { inversionAttempts: "dontInvert" });

              if (!qrCode || !qrCode.data) {
                scanCtx.drawImage(vid, crop.visX, crop.visY, crop.visW, crop.visH, 0, 0, scanCanvas.width, scanCanvas.height);
                const sImgData = scanCtx.getImageData(0, 0, scanCanvas.width, scanCanvas.height);
                qrCode = jsQR(sImgData.data, scanCanvas.width, scanCanvas.height, { inversionAttempts: "dontInvert" });
              }
            }

            if (qrCode && qrCode.data) {
              const raw = qrCode.data.trim();
              const digits = raw.match(/\d{6,14}/);
              detectedNim = digits ? digits[0] : raw;
            }
          } catch (e) {}
        }

        // -----------------------------------------------------------------
        // TIER 3: ULTRA-FAST BACKEND ZXING BARCODE (~5-15ms), OCR RESCUE ONLY ON EVERY 12TH MISS
        // -----------------------------------------------------------------
        if (lastLoopEpoch !== scannerLoopEpoch || isCardLocked) {
          lastLoopEpoch = scannerLoopEpoch;
          consecutiveNoCardTicks = 0;
          backendAttemptCount = 0;
        }
        if (!detectedNim && !isCardLocked) {
          consecutiveNoCardTicks++;
          const nowMs = Date.now();
          const nextAttemptNo = backendAttemptCount + 1;
          const nextUsesOcr = (nextAttemptNo % 6 === 0);
          const minGapMs = nextUsesOcr ? 750 : 220;
          if (
            consecutiveNoCardTicks >= 5 &&
            !isBackendCheckInFlight &&
            (nowMs - lastBackendAttemptMs) >= minGapMs
          ) {
            isBackendCheckInFlight = true;
            lastBackendAttemptMs = nowMs;
            backendAttemptCount = nextAttemptNo;
            const useOcrNow = nextUsesOcr;
            const useSceneCrop = (backendAttemptCount % 3 === 0);
            const jpegQuality = useOcrNow ? 0.90 : 0.82;

            let frameBase64 = "";
            if (useSceneCrop) {
              const sw = Math.min(960, Math.max(640, crop.visW));
              const sh = Math.max(1, Math.round(sw * (crop.visH / Math.max(1, crop.visW))));
              if (sceneCanvas.width !== sw || sceneCanvas.height !== sh) {
                sceneCanvas.width = sw;
                sceneCanvas.height = sh;
              }
              sceneCtx.drawImage(vid, crop.visX, crop.visY, crop.visW, crop.visH, 0, 0, sceneCanvas.width, sceneCanvas.height);
              frameBase64 = sceneCanvas.toDataURL("image/jpeg", jpegQuality);
            } else {
              if (!roiDrawnThisTick) {
                roiCtx.drawImage(vid, crop.sx, crop.sy, crop.sw, crop.sh, 0, 0, roiCanvas.width, roiCanvas.height);
                roiDrawnThisTick = true;
              }
              frameBase64 = roiCanvas.toDataURL("image/jpeg", jpegQuality);
            }

            const liveBadge = document.getElementById("scanStatusBadge");
            if (liveBadge && !isCardLocked && useOcrNow) {
              liveBadge.textContent = useSceneCrop ? "Memindai Area Luas..." : "Membaca KTM...";
              liveBadge.className = "text-xs bg-blue-50 text-blue-700 px-3 py-1 rounded-full font-bold border border-blue-200 animate-pulse";
            }
            const liveLatency = document.getElementById("ocrLatency");
            if (liveLatency && !isCardLocked && !lastVerifiedStudent && useOcrNow) {
              liveLatency.textContent = "Memproses teks KTM...";
            }

            fetch("/api/attendance/scan-frame", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ frame_base64: frameBase64, meeting_id: activeMeetingId, allow_ocr: useOcrNow, is_auto: true })
            })
            .then(res => res.json())
            .then(json => {
              const res = json && json.result;
              if (!res) return;

              const ocrLatency = document.getElementById("ocrLatency");
              if (ocrLatency && res.elapsed_ms !== undefined) {
                ocrLatency.textContent = `Waktu proses: ${res.elapsed_ms} ms`;
              }
              const rawTokens = document.getElementById("rawOcrTokens");
              if (rawTokens && Array.isArray(res.raw_texts) && res.raw_texts.length > 0) {
                const escapeTok = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
                rawTokens.innerHTML = res.raw_texts
                  .map((t) => `<span class="bg-slate-100 text-slate-800 px-2 py-0.5 rounded border border-slate-200 font-mono text-[11px]">${escapeTok(t)}</span>`)
                  .join(" ");
              }

              if (res.detected && res.student) {
                emptyFrameCount = 0;
                const nim = res.student.nim;
                if (!isCardLocked || lockedCardNim !== nim) {
                  isCardLocked = true;
                  lockedCardNim = nim;
                  handleScanResult(res, false, nim);
                }
              } else if (res.spoof_rejected || res.wrong_class) {
                emptyFrameCount = 0;
                if (!isCardLocked) {
                  isCardLocked = true;
                  lockedCardNim = res.wrong_class ? (res.student?.nim || "WRONG_CLASS") : "SPOOF";
                  handleScanResult(res, false, res.student?.nim || null);
                }
              } else if (res.session_open === false) {
                if (currentHeldCardStatus !== "SESSION_CLOSED") {
                  handleScanResult(res, false, null);
                }
              } else if (!isCardLocked) {
                const badgeIdle = document.getElementById("scanStatusBadge");
                if (badgeIdle) {
                  if (lastVerifiedStudent || currentScannedStudentNim) {
                    badgeIdle.textContent = "Siap Pindai Berikutnya";
                    badgeIdle.className = "text-xs bg-blue-50 text-blue-700 px-3 py-1 rounded-full font-bold border border-blue-200";
                  } else {
                    badgeIdle.textContent = res.ocr_throttled ? "Menunggu Jeda Scan..." : "Siap Pindai";
                    badgeIdle.className = "text-xs bg-slate-100 text-slate-700 px-3 py-1 rounded-full font-bold border border-slate-300";
                  }
                }
              }
            })
            .catch(() => {
              if (!isCardLocked) resetCameraReticleOnly();
            })
            .finally(() => {
              isBackendCheckInFlight = false;
            });
          }
        } else {
          consecutiveNoCardTicks = 0;
          backendAttemptCount = 0;
        }

        scanTickCount++;

        // --- SINGLE-SCAN CARD LOCK STATE MACHINE ---
        if (detectedNim) {
          emptyFrameCount = 0;

          if (isCardLocked && lockedCardNim === detectedNim) {
            // Card still held in view; maintain current verified state
          } else {
            isCardLocked = true;
            lockedCardNim = detectedNim;
            await triggerAttendanceByNim(detectedNim, "Barcode (QR Code)");
          }
        } else {
          emptyFrameCount++;

          // Card truly removed from view (~1.4s of non-detection) -> unlock reticle only
          if (emptyFrameCount >= 35) {
            if (isCardLocked) {
              isCardLocked = false;
              lockedCardNim = null;
              currentHeldCardNim = null;
              currentHeldCardStatus = null;
              backendAttemptCount = 0;
              resetCameraReticleOnly();
            }
          }
        }
      }

      if (webcamStream) {
        setTimeout(runClientScanLoop, 40);
      }
    };
    runClientScanLoop();

  } catch (err) {
    let msg = err.message || "";
    if (msg.includes("Timeout starting video source") || msg.includes("NotReadableError") || msg.includes("TrackStartError")) {
      alert("Kendala Akses Kamera:\nKamera laptop sedang dikunci oleh aplikasi lain (Zoom, Teams, Google Meet, OBS, Discord, WhatsApp) atau driver webcam memerlukan penyegaran.\n\nSolusi:\nTutup aplikasi yang menggunakan webcam lalu klik tombol 'Aktifkan Kamera' kembali.");
    } else if (msg.includes("NotAllowedError") || msg.includes("PermissionDeniedError")) {
      alert("Izin Kamera Ditolak:\nSilakan klik ikon kamera/gembok pada bilah alamat peramban (address bar) dan pilih 'Izinkan (Allow)' untuk situs ini.");
    } else {
      alert("Tidak dapat mengakses kamera: " + msg);
    }
  }
}

async function captureCurrentFrame(isAuto = false, allowOcr = null) {
  if (!isAuto) ensureAudioUnlocked();
  const video = document.getElementById("webcamVideo");
  if (!webcamStream || video.paused || video.ended) {
    if (!isAuto) alert("Silakan aktifkan kamera terlebih dahulu.");
    return;
  }

  const shouldUseOcr = (allowOcr === null) ? !isAuto : Boolean(allowOcr);
  const crop = computeVisibleVideoCrop(video, 0.86, 0.78);
  const targetW = Math.min(960, Math.max(720, crop.sw));
  const targetH = Math.max(1, Math.round(targetW * (crop.sh / Math.max(1, crop.sw))));

  const canvas = document.getElementById("captureCanvas");
  canvas.width = targetW;
  canvas.height = targetH;

  const ctx = canvas.getContext("2d");
  ctx.drawImage(video, crop.sx, crop.sy, crop.sw, crop.sh, 0, 0, targetW, targetH);
  const base64Data = canvas.toDataURL("image/jpeg", 0.90);

  if (!isAuto) {
    const badge = document.getElementById("scanStatusBadge");
    if (badge) {
      badge.textContent = "Memindai Bingkai...";
      badge.className = "text-xs bg-blue-50 text-blue-700 px-3 py-1 rounded-full font-bold border border-blue-200";
    }
    // Reset lock on manual scan trigger so fresh verification is shown immediately
    currentHeldCardNim = null;
    currentHeldCardStatus = null;
  }

  await processScanPayload({ frame_base64: base64Data, meeting_id: activeMeetingId, allow_ocr: shouldUseOcr, is_auto: Boolean(isAuto) }, !isAuto);
}

let currentScannedStudentNim = null;
let activeRosterByNim = {};
let scannerLoopEpoch = 0;

async function resetStudentByNim(nim, name = "Mahasiswa") {
  if (!nim) return;
  try {
    const res = await fetch("/api/attendance/reset-student", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ meeting_id: activeMeetingId, student_nim: nim })
    });
    const json = await res.json();

    // Reset alert card back to standby (White card with high-contrast text)
    const card = document.getElementById("attendanceAlertCard");
    card.className = "bg-white border border-slate-200 rounded-xl p-5 text-center min-h-[220px] flex flex-col items-center justify-center transition shadow-xs";
    document.getElementById("alertHeadline").textContent = `Presensi ${name} Siap Diuji Ulang`;
    document.getElementById("alertHeadline").className = "text-base font-bold text-amber-700";
    document.getElementById("alertSubtext").textContent = `Status ${name} (${nim}) telah diubah menjadi 'Belum Hadir'. Silakan arahkan KTM fisik ke kamera untuk uji coba scan!`;
    document.getElementById("alertSubtext").className = "text-xs text-slate-600 mt-1";
    document.getElementById("alertStudentDetails").classList.add("hidden");
    const rawTokensReset = document.getElementById("rawOcrTokens");
    if (rawTokensReset) rawTokensReset.innerHTML = "";
    const ocrLatencyReset = document.getElementById("ocrLatency");
    if (ocrLatencyReset) ocrLatencyReset.textContent = "Waktu proses: -- ms";
    document.getElementById("scanStatusBadge").textContent = "Siap Pindai";
    document.getElementById("scanStatusBadge").className = "text-xs bg-slate-100 text-slate-700 px-2.5 py-0.5 rounded font-medium border border-slate-300";

    isCardLocked = false;
    lockedCardNim = null;
    currentHeldCardNim = null;
    currentHeldCardStatus = null;
    if (lastVerifiedStudent && lastVerifiedStudent.nim === nim) {
      lastVerifiedStudent = null;
    }
    if (currentScannedStudentNim === nim) {
      currentScannedStudentNim = null;
    }
    if (activeRosterByNim[String(nim).trim()]) {
      activeRosterByNim[String(nim).trim()].status = "Belum Hadir";
      activeRosterByNim[String(nim).trim()].timestamp = "";
    }
    scannerLoopEpoch++;
    emptyFrameCount = 0;

    loadAttendanceTable();
    initDashboard();
  } catch (err) {
    alert("Gagal reset presensi mahasiswa: " + err.message);
  }
}

async function resetSelectedStudent() {
  const selector = document.getElementById("resetStudentSelector");
  const nim = selector.value;
  const name = selector.options[selector.selectedIndex]?.text?.split("(")[0]?.trim() || "Mahasiswa";
  resetStudentByNim(nim, name);
}

async function resetCurrentlyScannedStudent() {
  if (!currentScannedStudentNim) {
    alert("Belum ada mahasiswa yang dipindai saat ini.");
    return;
  }
  const name = document.getElementById("resStudentName")?.textContent || "Mahasiswa";
  resetStudentByNim(currentScannedStudentNim, name);
}

async function resetAllAttendance() {
  const ok = await window.showAppConfirm("Reset status kehadiran SELURUH 32 mahasiswa sesi ini ke 'Belum Hadir'?", "Konfirmasi Reset Presensi", "Ya, Reset", "Batal");
  if (!ok) return;
  try {
    await fetch(`/api/attendance/reset-meeting?meeting_id=${activeMeetingId}`, { method: "POST" });
    
    // Reset alert card (Dark chocolate luxury card)
    const card = document.getElementById("attendanceAlertCard");
    card.className = "bg-white border-2 border-slate-200 rounded-2xl p-5 text-center min-h-[220px] flex flex-col items-center justify-center transition shadow-xs";
    document.getElementById("alertHeadline").textContent = "Semua Mahasiswa Siap Diuji Ulang";
    document.getElementById("alertHeadline").className = "text-base font-bold text-emerald-700";
    document.getElementById("alertSubtext").textContent = "Seluruh 32 mahasiswa kini berstatus 'Belum Hadir'. Silakan pindai KTM kartu mana pun!";
    document.getElementById("alertSubtext").className = "text-xs text-slate-600 mt-1";
    document.getElementById("alertStudentDetails").classList.add("hidden");
    const rawTokensReset = document.getElementById("rawOcrTokens");
    if (rawTokensReset) rawTokensReset.innerHTML = `<span class="text-slate-400 italic">Menunggu kartu KTM...</span>`;
    const latReset = document.getElementById("ocrLatency");
    if (latReset) latReset.textContent = "Waktu proses: -- ms";

    isCardLocked = false;
    lockedCardNim = null;
    currentHeldCardNim = null;
    currentHeldCardStatus = null;
    currentScannedStudentNim = null;
    lastVerifiedStudent = null;
    Object.values(activeRosterByNim).forEach((entry) => {
      entry.status = "Belum Hadir";
      entry.timestamp = "";
      entry.method = "";
    });
    scannerLoopEpoch++;
    emptyFrameCount = 0;
    resetCameraReticleOnly();

    loadAttendanceTable();
    scheduleDashboardRefresh(0);
    alert("Seluruh 32 mahasiswa sesi ini berhasil direset ke 'Belum Hadir'.");
  } catch (err) {
    alert("Gagal reset: " + err.message);
  }
}

async function testSampleCard(sampleFilename) {
  ensureAudioUnlocked();
  document.getElementById("alertHeadline").textContent = "Memindai Sampel KTM...";
  document.getElementById("alertSubtext").textContent = "Sedang mengekstrak kode QR & teks fisik KTM terhadap basis data kelas aktif...";

  try {
    const res = await fetch(`/api/attendance/sample-scan/${sampleFilename}?meeting_id=${activeMeetingId}`);
    const json = await res.json();
    if (!res.ok || !json || !json.result) {
      throw new Error((json && json.detail) || "Gagal memindai sampel KTM");
    }
    handleScanResult(json.result, true);
  } catch (err) {
    console.error("Error sample scan:", err);
    document.getElementById("alertHeadline").textContent = "Gagal Memindai Sampel KTM";
    document.getElementById("alertSubtext").textContent = err.message || "Terjadi kesalahan saat membaca sampel.";
  }
}

async function uploadCardImage(input) {
  if (!input.files || input.files.length === 0) return;
  ensureAudioUnlocked();
  const file = input.files[0];
  const formData = new FormData();
  formData.append("file", file);
  formData.append("meeting_id", activeMeetingId);

  document.getElementById("alertHeadline").textContent = "Memindai Foto Diunggah...";
  document.getElementById("alertSubtext").textContent = "Sedang membaca kode QR & teks fisik KTM dari foto yang diunggah...";
  try {
    const res = await fetch("/api/attendance/upload-image", { method: "POST", body: formData });
    const json = await res.json();
    if (!res.ok || !json || !json.result) {
      throw new Error((json && json.detail) || "Gagal memindai foto KTM");
    }
    handleScanResult(json.result, true);
  } catch (err) {
    console.error("Error upload card:", err);
    document.getElementById("alertHeadline").textContent = "Gagal Memindai Foto KTM";
    document.getElementById("alertSubtext").textContent = err.message || "Citra tidak dapat diproses.";
  } finally {
    input.value = "";
  }
}


async function triggerAttendanceByNim(nim, method = "Barcode (QR Code)") {
  if (!nim || isProcessingAttendance) return;
  isProcessingAttendance = true;

  const cleanNim = String(nim).trim();
  const rosterEntry = activeRosterByNim[cleanNim];
  const sessionOpen = !currentActiveMeetingObj || currentActiveMeetingObj.status === "active";
  let optimisticOutcome = null;

  if (rosterEntry && sessionOpen) {
    const isDup = rosterEntry.status === "Hadir";
    const nowTime = new Date().toTimeString().slice(0, 8);
    optimisticOutcome = isDup ? "warning" : "success";
    handleScanResult({
      success: !isDup,
      session_open: true,
      already_attended: isDup,
      detected: true,
      elapsed_ms: 18,
      raw_texts: [`[BARCODE] ${cleanNim}`],
      student: {
        nim: cleanNim,
        name: rosterEntry.name,
        status: "Hadir",
        timestamp: isDup && rosterEntry.timestamp ? rosterEntry.timestamp : nowTime,
        method: isDup && rosterEntry.method ? rosterEntry.method : method,
        confidence: 100
      }
    }, false, cleanNim, false);
  } else {
    const badge = document.getElementById("scanStatusBadge");
    if (badge) {
      badge.textContent = "Memverifikasi...";
      badge.className = "text-xs bg-blue-50 text-blue-700 px-2.5 py-0.5 rounded font-medium border border-blue-200";
    }
  }

  try {
    const res = await fetch("/api/attendance/mark-nim", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nim: cleanNim, meeting_id: activeMeetingId, method: method })
    });
    const json = await res.json();
    const serverOutcome = json && json.session_open === false
      ? "closed"
      : (json && json.wrong_class ? "warning" : (json && json.already_attended ? "warning" : (json && json.detected ? "success" : null)));
    const skipSound = Boolean(optimisticOutcome && serverOutcome === optimisticOutcome);
    handleScanResult(json, false, cleanNim, skipSound);
  } catch (err) {
    console.error("Direct barcode mark error:", err);
  } finally {
    isProcessingAttendance = false;
  }
}

async function processScanPayload(payload, isManualAction = false) {
  if (isScanning || isApiCallInProgress) return;
  isScanning = true;
  isApiCallInProgress = true;
  try {
    const res = await fetch("/api/attendance/scan-frame", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const json = await res.json();
    const result = json.result;

    // Filter through Card State Machine latch for auto scans
    if (!isManualAction && result && result.detected && result.student) {
      const nim = result.student.nim;
      if (currentHeldCardNim === nim && currentHeldCardStatus === 'SUCCESS') {
        return;
      }
      currentHeldCardNim = nim;
    }

    handleScanResult(result, isManualAction);
  } catch (err) {
    console.error("Scan error:", err);
  } finally {
    isScanning = false;
    isApiCallInProgress = false;
  }
}


function resetCameraReticleOnly() {
  const frame = document.getElementById("scannerCardFrame");
  const frameLabel = document.getElementById("scannerCardLabel");
  if (frame) {
    frame.className = "w-4/5 sm:w-3/4 max-w-lg aspect-[85.6/53.98] border-2 border-emerald-500/80 rounded-2xl relative flex flex-col justify-end p-3 shadow-[0_0_20px_rgba(34,197,94,0.3),0_0_0_9999px_rgba(15,23,42,0.42)] transition-all duration-300";
  }
  if (frameLabel) {
    frameLabel.textContent = "POSISIKAN KTM DI DALAM KOTAK";
    frameLabel.className = "self-center bg-slate-900/90 px-3 py-1 rounded-md text-[10px] text-emerald-300 font-mono tracking-wider border border-emerald-500/30 text-center transition-all duration-300";
  }
  const badge = document.getElementById("scanStatusBadge");
  if (badge) {
    if (lastVerifiedStudent || currentScannedStudentNim) {
      badge.textContent = "Siap Pindai Berikutnya";
      badge.className = "text-xs bg-blue-50 text-blue-700 px-3 py-1 rounded-full font-bold border border-blue-200";
    } else {
      badge.textContent = "Siap Pindai";
      badge.className = "text-xs bg-slate-100 text-slate-700 px-3 py-1 rounded-full font-bold border border-slate-300";
    }
  }
}

function resetAlertCardToStandby() {
  currentScannedStudentNim = null;
  const card = document.getElementById("attendanceAlertCard");
  const iconBox = document.getElementById("alertIconBox");
  const headline = document.getElementById("alertHeadline");
  const subtext = document.getElementById("alertSubtext");
  const details = document.getElementById("alertStudentDetails");
  const badge = document.getElementById("scanStatusBadge");

  if (!card || !headline) return;
  details.classList.add("hidden");
  const rawTokensDisp = document.getElementById("rawOcrTokens");
  if (rawTokensDisp) rawTokensDisp.innerHTML = "";
  const ocrLatencyDisp = document.getElementById("ocrLatency");
  if (ocrLatencyDisp) ocrLatencyDisp.textContent = "Waktu proses: -- ms";
  card.className = "bg-white border-2 border-slate-200 rounded-2xl p-5 text-center min-h-[220px] flex flex-col items-center justify-center transition shadow-xs";
  iconBox.className = "w-12 h-12 rounded-full bg-blue-50 text-blue-600 flex items-center justify-center mb-3 border border-blue-200";
  iconBox.innerHTML = `<i data-lucide="scan" class="w-6 h-6"></i>`;
  headline.textContent = "Menunggu Pemindaian Kartu";
  headline.className = "text-sm font-bold text-slate-800";
  subtext.textContent = "Posisikan Barcode atau QR Code KTM di depan kamera untuk verifikasi otomatis.";
  subtext.className = "text-xs text-slate-600 mt-1";
  if (badge) {
    badge.textContent = "Siap Pindai";
    badge.className = "text-xs bg-slate-100 text-slate-700 px-3 py-1 rounded-full font-bold border border-slate-300";
  }
  const rawTokensEl = document.getElementById("rawOcrTokens");
  if (rawTokensEl) rawTokensEl.innerHTML = `<span class="text-slate-400 italic">Menunggu kartu KTM...</span>`;
  const ocrLatencyEl = document.getElementById("ocrLatency");
  if (ocrLatencyEl) ocrLatencyEl.textContent = "Waktu proses: -- ms";

  resetCameraReticleOnly();
  safeCreateIcons();
}

function handleScanResult(res, isManualAction = false, scannedNim = null, skipSound = false) {
  if (!res) return;
  if (res.result) res = res.result;

  const card = document.getElementById("attendanceAlertCard");
  const iconBox = document.getElementById("alertIconBox");
  const headline = document.getElementById("alertHeadline");
  const subtext = document.getElementById("alertSubtext");
  const details = document.getElementById("alertStudentDetails");
  const badge = document.getElementById("scanStatusBadge");
  const ocrLatency = document.getElementById("ocrLatency");
  const rawTokens = document.getElementById("rawOcrTokens");

  if (ocrLatency) {
    ocrLatency.textContent = `Waktu proses: ${res.elapsed_ms ?? "--"} ms`;
  }

  // Render raw tokens preview or clear stale tokens when frame is empty
  if (rawTokens) {
    if (res.raw_texts && res.raw_texts.length > 0) {
      const escapeTok = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
      rawTokens.innerHTML = res.raw_texts.map((t) => `<span class="bg-slate-100 text-slate-800 px-2 py-0.5 rounded border border-slate-200 font-mono text-[11px]">${escapeTok(t)}</span>`).join(" ");
    } else if (!res.detected && !res.wrong_class && !res.spoof_rejected) {
      rawTokens.innerHTML = `<span class="text-slate-400 italic">Menunggu kartu KTM...</span>`;
    }
  }

  // -1. Physical Card Spoofing Rejected (Paper note / Non-KTM object)
  if (res.spoof_rejected) {
    currentHeldCardStatus = 'SPOOF_REJECTED';
    if (details) details.classList.add("hidden");
    if (card) card.className = "bg-rose-50 border-2 border-rose-400 rounded-2xl p-5 text-center min-h-[220px] shadow-xs flex flex-col items-center justify-center transition";
    if (iconBox) {
      iconBox.className = "w-12 h-12 rounded-full bg-rose-100 text-rose-700 flex items-center justify-center mb-3 border border-rose-300";
      iconBox.innerHTML = `<i data-lucide="shield-alert" class="w-6 h-6"></i>`;
    }
    if (headline) {
      headline.textContent = "PEMALSUAN KARTU DITOLAK";
      headline.className = "text-base font-bold text-rose-800";
    }
    if (subtext) subtext.textContent = res.message || "Objek terdeteksi sebagai kertas catatan atau bukan kartu KTM fisik resmi Universitas Pamulang. Sistem hanya menerima kartu fisik KTM asli!";
    if (badge) {
      badge.textContent = "Bukan KTM Sah";
      badge.className = "text-xs bg-rose-100 text-rose-800 px-2.5 py-0.5 rounded-full font-bold border border-rose-300";
    }

    const frame = document.getElementById("scannerCardFrame");
    const frameLabel = document.getElementById("scannerCardLabel");
    if (frame) {
      frame.className = "w-4/5 sm:w-3/4 max-w-lg aspect-[85.6/53.98] border-2 border-red-500 bg-red-500/20 rounded-2xl relative flex flex-col justify-end p-3 shadow-[0_0_25px_rgba(239,68,68,0.4),0_0_0_9999px_rgba(15,23,42,0.42)] transition-all duration-300";
    }
    if (frameLabel) {
      frameLabel.textContent = "Ditolak: Kertas Catatan / Bukan KTM Fisik";
      frameLabel.className = "self-center bg-red-800 text-white px-3 py-1 rounded-md text-[11px] font-bold tracking-wide border border-red-600 shadow-xs text-center transition-all duration-300";
    }

    if (!skipSound) playNotificationSound("warning");
    safeCreateIcons();
    return;
  }

  // 0. Wrong Class Warning (NIM belongs to another class)
  if (res.wrong_class) {
    currentHeldCardStatus = 'WRONG_CLASS';
    if (details) details.classList.remove("hidden");
    if (card) card.className = "bg-amber-50 border-2 border-amber-400 rounded-2xl p-5 text-center min-h-[220px] shadow-xs flex flex-col items-center justify-center transition";
    if (iconBox) {
      iconBox.className = "w-12 h-12 rounded-full bg-amber-100 text-amber-800 flex items-center justify-center mb-3 border border-amber-300";
      iconBox.innerHTML = `<i data-lucide="alert-triangle" class="w-6 h-6"></i>`;
    }
    if (headline) {
      headline.textContent = "MAHASISWA DARI KELAS LAIN";
      headline.className = "text-base font-bold text-amber-900";
    }
    if (subtext) subtext.textContent = res.message || "Mahasiswa tidak terdaftar pada sesi kelas aktif ini.";
    if (badge) {
      badge.textContent = "Kelas Lain";
      badge.className = "text-xs bg-amber-100 text-amber-800 px-2.5 py-0.5 rounded-full font-bold border border-amber-300";
    }

    const st = res.student || {};
    const elN = document.getElementById("resStudentName"); if (elN) elN.textContent = st.name || "--";
    const elNim = document.getElementById("resStudentNim"); if (elNim) elNim.textContent = st.nim || "--";
    const elT = document.getElementById("resTimestamp"); if (elT) elT.textContent = "--:--:--";
    const elM = document.getElementById("resMethod"); if (elM) elM.textContent = `Terdaftar di Kelas: ${st.registered_class || "--"}`;

    if (!skipSound) playNotificationSound("warning");
    safeCreateIcons();
    return;
  }

  // 1. Session Closed by Lecturer
  if (res.session_open === false) {
    currentHeldCardStatus = 'SESSION_CLOSED';
    if (details) details.classList.add("hidden");
    if (card) card.className = "bg-amber-50 border-2 border-amber-400 rounded-2xl p-5 text-center min-h-[220px] flex flex-col items-center justify-center transition shadow-xs";
    if (iconBox) {
      iconBox.className = "w-12 h-12 rounded-full bg-amber-100 text-amber-800 flex items-center justify-center mb-3 border border-amber-300";
      iconBox.innerHTML = `<i data-lucide="lock" class="w-6 h-6"></i>`;
    }
    if (headline) {
      headline.textContent = "SESI PRESENSI BELUM DIBUKA";
      headline.className = "text-sm font-bold text-amber-900";
    }
    if (subtext) subtext.textContent = "Dosen harus membuka sesi pertemuan terlebih dahulu sebelum kartu dapat dipindai.";
    if (badge) {
      badge.textContent = "Sesi Ditutup";
      badge.className = "text-xs bg-amber-100 text-amber-800 px-2.5 py-0.5 rounded-full font-bold border border-amber-300";
    }
    safeCreateIcons();
    return;
  }

  // 2. Student Recognized
  if (res.detected && res.student) {
    const st = res.student;

    // Save to persistent verified student state
    lastVerifiedStudent = {
      nim: st.nim,
      name: st.name,
      timestamp: st.timestamp,
      method: st.method,
      confidence: st.confidence,
      already_attended: res.already_attended
    };
    isCardLocked = true;
    lockedCardNim = st.nim;
    emptyFrameCount = 0;
    currentHeldCardNim = st.nim;
    currentScannedStudentNim = st.nim;

    // Instant Visual HUD Glow: Highlight Card Frame in Camera Viewport
    const frame = document.getElementById("scannerCardFrame");
    const frameLabel = document.getElementById("scannerCardLabel");
    if (frame) {
      frame.className = "w-4/5 sm:w-3/4 max-w-lg aspect-[85.6/53.98] border-2 border-emerald-400 bg-emerald-500/15 rounded-2xl relative flex flex-col justify-end p-3 shadow-[0_0_25px_rgba(16,185,129,0.35),0_0_0_9999px_rgba(15,23,42,0.42)] transition-all duration-300";
    }
    if (frameLabel) {
      frameLabel.textContent = `Kartu Terverifikasi: ${st.name} (${st.nim})`;
      frameLabel.className = "self-center bg-emerald-700 text-white px-3 py-1 rounded-md text-[11px] font-bold tracking-wide border border-emerald-500 shadow-xs text-center transition-all duration-300";
    }
    
    if (details) details.classList.remove("hidden");
    const elN = document.getElementById("resStudentName"); if (elN) elN.textContent = st.name;
    const elNim = document.getElementById("resStudentNim"); if (elNim) elNim.textContent = st.nim;
    const elT = document.getElementById("resTimestamp"); if (elT) elT.textContent = st.timestamp;
    const elM = document.getElementById("resMethod"); if (elM) elM.textContent = st.method || "--";

    if (activeRosterByNim[String(st.nim).trim()]) {
      activeRosterByNim[String(st.nim).trim()].status = "Hadir";
      activeRosterByNim[String(st.nim).trim()].timestamp = st.timestamp;
      activeRosterByNim[String(st.nim).trim()].method = st.method;
    }

    if (res.already_attended) {
      // Amber Alert: Sudah Melakukan Presensi di Pertemuan Ini
      currentHeldCardStatus = 'ALREADY_ATTENDED';
      if (card) card.className = "bg-amber-50 border-2 border-amber-400 rounded-2xl p-5 text-center min-h-[220px] shadow-xs flex flex-col items-center justify-center transition";
      if (iconBox) {
        iconBox.className = "w-12 h-12 rounded-full bg-amber-100 text-amber-800 flex items-center justify-center mb-3 border border-amber-300";
        iconBox.innerHTML = `<i data-lucide="info" class="w-6 h-6"></i>`;
      }
      if (headline) {
        headline.textContent = "SUDAH MELAKUKAN PRESENSI";
        headline.className = "text-base font-bold text-amber-900";
      }
      if (subtext) subtext.textContent = `Mahasiswa ${st.name} telah tercatat hadir pada pukul ${st.timestamp}. Duplikasi ditolak.`;
      if (badge) {
        badge.textContent = "Duplikasi Ditolak";
        badge.className = "text-xs bg-amber-100 text-amber-800 px-2.5 py-0.5 rounded-full font-bold border border-amber-300";
      }

      if (!skipSound) playNotificationSound("warning");
    } else {
      // Green Alert: Presensi Berhasil Pertama Kali
      currentHeldCardStatus = 'SUCCESS';
      if (card) card.className = "bg-emerald-50 border-2 border-emerald-400 rounded-2xl p-5 text-center min-h-[220px] shadow-xs flex flex-col items-center justify-center transition";
      if (iconBox) {
        iconBox.className = "w-12 h-12 rounded-full bg-emerald-100 text-emerald-800 flex items-center justify-center mb-3 border border-emerald-300";
        iconBox.innerHTML = `<i data-lucide="check-circle" class="w-6 h-6"></i>`;
      }
      if (headline) {
        headline.textContent = "PRESENSI BERHASIL";
        headline.className = "text-base font-bold text-emerald-800";
      }
      if (subtext) subtext.textContent = `Kehadiran ${st.name} (${st.nim}) berhasil diverifikasi dan dicatat ke database.`;
      if (badge) {
        badge.textContent = "Terverifikasi";
        badge.className = "text-xs bg-emerald-100 text-emerald-800 px-2.5 py-0.5 rounded-full font-bold border border-emerald-300";
      }

      if (!skipSound) playNotificationSound("success");

      loadAttendanceTable();
      scheduleDashboardRefresh(8000);
    }
  } else {
    if (lastVerifiedStudent) {
      if (badge) {
        badge.textContent = "Siap Pindai Berikutnya";
        badge.className = "text-xs bg-blue-50 text-blue-700 px-2.5 py-0.5 rounded font-medium border border-blue-200";
      }
    } else if (isManualAction) {
      currentHeldCardStatus = 'FAILED';
      if (details) details.classList.add("hidden");
      if (card) card.className = "bg-rose-50 border border-rose-300 rounded-2xl p-5 text-center min-h-[220px] flex flex-col items-center justify-center transition";
      if (iconBox) {
        iconBox.className = "w-12 h-12 rounded-full bg-rose-100 text-rose-700 flex items-center justify-center mb-3 border border-rose-200";
        iconBox.innerHTML = `<i data-lucide="x-circle" class="w-6 h-6"></i>`;
      }
      if (headline) {
        headline.textContent = "KARTU TIDAK DIKENALI";
        headline.className = "text-sm font-semibold tracking-wide text-rose-800";
      }
      if (subtext) subtext.textContent = "Pastikan KTM berada tepat di depan kamera dan QR Code terlihat jelas.";
      if (badge) {
        badge.textContent = "Gagal Verifikasi";
        badge.className = "text-xs bg-rose-100 text-rose-700 px-2.5 py-0.5 rounded font-medium border border-rose-300";
      }
    } else if (badge) {
      badge.textContent = "Siap Pindai";
      badge.className = "text-xs bg-slate-100 text-slate-700 px-2.5 py-0.5 rounded font-medium border border-slate-300";
    }
  }

  safeCreateIcons();
}

function populateVerifiedAttendanceCard(latest) {
  if (!latest) return;
  lastVerifiedStudent = {
    nim: latest.nim,
    name: latest.name,
    timestamp: latest.timestamp,
    method: latest.method || "Tercatat di Sesi Ini",
    confidence: 100.0,
    already_attended: true
  };
  currentScannedStudentNim = latest.nim;
  const details = document.getElementById("alertStudentDetails");
  if (!details) return;
  details.classList.remove("hidden");
  const elName = document.getElementById("resStudentName");
  const elNim = document.getElementById("resStudentNim");
  const elTime = document.getElementById("resTimestamp");
  const elMethod = document.getElementById("resMethod");
  if (elName) elName.textContent = latest.name;
  if (elNim) elNim.textContent = latest.nim;
  if (elTime) elTime.textContent = latest.timestamp;
  if (elMethod) elMethod.textContent = latest.method || "Tercatat di Sesi Ini";
  const card = document.getElementById("attendanceAlertCard");
  if (card) {
    card.className = "bg-emerald-50 border-2 border-emerald-400 rounded-2xl p-5 text-center min-h-[220px] shadow-xs flex flex-col items-center justify-center transition";
    const hl = document.getElementById("alertHeadline");
    if (hl) {
      hl.textContent = "PRESENSI BERHASIL";
      hl.className = "text-base font-bold text-emerald-800";
    }
    const sub = document.getElementById("alertSubtext");
    if (sub) sub.textContent = `Kehadiran ${latest.name} (${latest.nim}) berhasil diverifikasi dan dicatat ke database.`;
    const sBadge = document.getElementById("scanStatusBadge");
    if (sBadge) {
      sBadge.textContent = "Siap Pindai Berikutnya";
      sBadge.className = "text-xs bg-blue-50 text-blue-700 px-2.5 py-0.5 rounded font-medium border border-blue-200";
    }
  }
}

function refreshAttendanceTable() {
  loadAttendanceTable();
  loadMeetingSpecificStats(activeMeetingId);
  showAppToast("Daftar presensi diperbarui.");
}

function downloadExcelRekap() {
  const cc = document.getElementById("classSelector")?.value || "07TPLP003";
  showAppToast(`Menyiapkan unduhan Rekap Excel Kelas ${cc}...`);
  window.location.href = `/api/export/attendance-excel?class_code=${encodeURIComponent(cc)}`;
}

let attendanceRealtimeTimer = null;

function startAttendanceRealtimeSync() {
  if (attendanceRealtimeTimer) clearInterval(attendanceRealtimeTimer);
  attendanceRealtimeTimer = setInterval(() => {
    if (typeof document !== "undefined" && document.hidden) return;
    if (typeof currentTab !== "undefined" && currentTab === "attendance") {
      if (isAttendanceSyncInFlight || isProcessingAttendance || isScanning) return;
      isAttendanceSyncInFlight = true;
      loadAttendanceTable().finally(() => {
        isAttendanceSyncInFlight = false;
      });
    }
  }, 4500);
}

function stopAttendanceRealtimeSync() {
  if (attendanceRealtimeTimer) {
    clearInterval(attendanceRealtimeTimer);
    attendanceRealtimeTimer = null;
  }
}

async function toggleAttendanceManual(nim, newStatus) {
  try {
    await fetch("/api/attendance/toggle", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ meeting_id: activeMeetingId, student_nim: nim, status: newStatus })
    });
    loadAttendanceTable();
    initDashboard();
  } catch (err) {
    console.error("Error toggle attendance:", err);
  }
}

// ==========================================
// AUDIO NOTIFICATION ENGINE (NON-INTRUSIVE CHIMES, ZERO VOICE TTS, STRICT ANTI-SPAM)
// ==========================================
function ensureAudioUnlocked() {
  try {
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    if (!AudioContext) return;
    if (!audioCtx) audioCtx = new AudioContext();
    if (audioCtx.state === "suspended") {
      audioCtx.resume().catch(() => {});
    }
  } catch (e) {}
}

function playNotificationSound(type = "success", ignoreMute = false) {
  try {
    if (!ignoreMute && localStorage.getItem("acad_sound_enabled") === "false") {
      return;
    }
  } catch (e) {}
  const now = Date.now();
  // Anti-spam debounce: minimum 1.5 seconds between any sounds
  if (now - lastNotificationSoundTime < 1500) return;
  lastNotificationSoundTime = now;

  try {
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    if (!audioCtx) audioCtx = new AudioContext();
    if (audioCtx.state === "suspended") audioCtx.resume();

    const t = audioCtx.currentTime;

    if (type === "success") {
      // Pleasant two-tone ascending confirmation chime (1046 Hz C6 -> 1318 Hz E6, 0.18s)
      const osc1 = audioCtx.createOscillator();
      const gain1 = audioCtx.createGain();
      osc1.type = "sine";
      osc1.frequency.setValueAtTime(1046, t);
      gain1.gain.setValueAtTime(0.18, t);
      gain1.gain.exponentialRampToValueAtTime(0.001, t + 0.12);
      osc1.connect(gain1);
      gain1.connect(audioCtx.destination);
      osc1.start(t);
      osc1.stop(t + 0.12);

      const osc2 = audioCtx.createOscillator();
      const gain2 = audioCtx.createGain();
      osc2.type = "sine";
      osc2.frequency.setValueAtTime(1318, t + 0.08);
      gain2.gain.setValueAtTime(0.2, t + 0.08);
      gain2.gain.exponentialRampToValueAtTime(0.001, t + 0.22);
      osc2.connect(gain2);
      gain2.connect(audioCtx.destination);
      osc2.start(t + 0.08);
      osc2.stop(t + 0.22);
    } else if (type === "warning") {
      // Gentle, subtle warning notification (440 Hz, 0.15s)
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = "sine";
      osc.frequency.setValueAtTime(440, t);
      gain.gain.setValueAtTime(0.15, t);
      gain.gain.exponentialRampToValueAtTime(0.001, t + 0.15);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start(t);
      osc.stop(t + 0.15);
    }
  } catch (e) {
    console.warn("Audio Context playback error:", e);
  }
}

function playBeep(freq = 1400) {
  playNotificationSound("success", true);
}

function speakVoice(text) {
  // Retained only for Accessibility Document OCR if explicitly called
  if (!("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
    const utter = new SpeechSynthesisUtterance(text);
    utter.lang = "id-ID";
    utter.rate = 1.0;
    window.speechSynthesis.speak(utter);
  } catch (e) {}
}

// ==========================================
// 4. AUTOQUIZ & DATA MINING (FITUR 3)
// ==========================================
let selectedQuizModuleFiles = [];

function clampQuizCountInput(el) {
  if (!el) return 5;
  const raw = String(el.value || "").trim();
  if (raw === "") return 5;
  let num = parseInt(raw, 10);
  if (Number.isNaN(num)) {
    el.value = "5";
    return 5;
  }
  if (num > 50) {
    num = 50;
    el.value = "50";
  } else if (num < 1) {
    num = 1;
    el.value = "1";
  }
  return num;
}

function setQuizCountPreset(val) {
  const el = document.getElementById("quizCountSelect");
  const num = Math.min(50, Math.max(1, parseInt(val, 10) || 5));
  if (el) el.value = String(num);
  return num;
}

function syncQuizCountsDisplay(changedEl) {
  const pgEl = document.getElementById("quizPgCountInput");
  const esEl = document.getElementById("quizEssayCountInput");
  const totalBadge = document.getElementById("quizTotalCountDisplay");
  if (!pgEl && !esEl) return;

  let pg = parseInt(String(pgEl?.value ?? "10").trim(), 10);
  let es = parseInt(String(esEl?.value ?? "0").trim(), 10);
  if (Number.isNaN(pg) || pg < 0) pg = 0;
  if (Number.isNaN(es) || es < 0) es = 0;

  if (pg + es > 50) {
    if (changedEl === esEl) {
      es = Math.max(0, 50 - pg);
      if (esEl) esEl.value = String(es);
    } else {
      pg = Math.max(0, 50 - es);
      if (pgEl) pgEl.value = String(pg);
    }
  } else {
    if (pgEl && String(pgEl.value).trim() !== "" && Number(pgEl.value) !== pg) pgEl.value = String(pg);
    if (esEl && String(esEl.value).trim() !== "" && Number(esEl.value) !== es) esEl.value = String(es);
  }

  const total = pg + es;
  if (totalBadge) {
    totalBadge.textContent = `Total: ${total} Soal`;
    totalBadge.className = total > 0
      ? "text-[11px] font-mono font-bold px-2 py-0.5 rounded-md bg-blue-50 text-blue-700 border border-blue-200"
      : "text-[11px] font-mono font-bold px-2 py-0.5 rounded-md bg-rose-50 text-rose-700 border border-rose-200";
  }
}
window.syncQuizCountsDisplay = syncQuizCountsDisplay;

function getQuizConfigInputs() {
  const totalSel = document.getElementById("quizCountSelect");
  const typeSel = document.getElementById("quizTypeSelect");
  const pgEl = document.getElementById("quizPgCountInput");
  const esEl = document.getElementById("quizEssayCountInput");
  if (pgEl || esEl) {
    const rawPg = parseInt(String(pgEl?.value ?? "10").trim(), 10);
    const rawEs = parseInt(String(esEl?.value ?? "0").trim(), 10);
    let pg = Number.isNaN(rawPg) ? 0 : Math.max(0, rawPg);
    let es = Number.isNaN(rawEs) ? 0 : Math.max(0, rawEs);
    if (pg === 0 && es === 0) {
      pg = 10;
      if (pgEl) pgEl.value = "10";
      syncQuizCountsDisplay();
    }
    const tot = Math.min(50, pg + es);
    const qt = (pg > 0 && es > 0) ? "mixed" : (es > 0 ? "essay" : "pg");
    return { pgCount: pg, essayCount: es, count: tot, quizType: qt };
  }
  let count = parseInt(totalSel?.value || "5", 10);
  if (Number.isNaN(count) || count < 1) count = 1;
  if (count > 50) count = 50;
  if (totalSel && String(totalSel.value || "").trim() !== String(count)) {
    totalSel.value = String(count);
  }
  const quizType = typeSel?.value || "pg";
  let pgCount = count;
  let essayCount = 0;
  if (quizType === "essay") {
    pgCount = 0;
    essayCount = count;
  } else if (quizType === "mixed") {
    if (count === 1) {
      pgCount = 1;
      essayCount = 0;
    } else {
      essayCount = Math.max(1, Math.floor(count / 3));
      pgCount = Math.max(1, count - essayCount);
    }
  }
  return { pgCount, essayCount, count: pgCount + essayCount, quizType };
}

async function generateAutoQuiz() {
  const topic = document.getElementById("quizTopicInput").value.trim();
  const material = document.getElementById("quizMaterialInput").value.trim();
  const { pgCount, essayCount, count, quizType } = getQuizConfigInputs();
  const btn = document.getElementById("btnGenerateQuiz");

  if (!topic) {
    alert("Silakan masukkan topik perkuliahan terlebih dahulu.");
    return;
  }

  btn.innerHTML = `<span class="animate-spin mr-1">◌</span> Membuat ${count} Soal...`;
  btn.disabled = true;

  try {
    const res = await fetch("/api/quizzes/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        topic,
        material_text: material,
        count: count,
        quiz_type: quizType,
        pg_count: pgCount,
        essay_count: essayCount,
        meeting_id: activeMeetingId
      })
    });
    const json = await res.json();
    if (!json.success) throw new Error(json.detail || "Gagal menghasilkan soal");

    latestGeneratedQuestions = json.questions;
    renderQuizPreview(latestGeneratedQuestions);
    showAppToast(`${latestGeneratedQuestions.length} soal siap ditinjau.`);
  } catch (err) {
    alert("Terjadi kesalahan: " + err.message);
  } finally {
    btn.innerHTML = `<i data-lucide="file-plus-2" class="w-4 h-4"></i><span>Buat Soal</span>`;
    btn.disabled = false;
    safeCreateIcons();
  }
}

function renderQuizModuleQueue() {
  const previewEl = document.getElementById("quizModuleFilesPreview");
  const countLabel = document.getElementById("quizModuleFilesCountLabel");
  const chipsEl = document.getElementById("quizModuleFilesChips");
  const btnText = document.getElementById("btnUploadPdfQuizText");

  if (btnText) {
    btnText.textContent = selectedQuizModuleFiles.length > 0
      ? `Tambah File (${selectedQuizModuleFiles.length}/7)`
      : "Pilih File";
  }

  if (!previewEl || !chipsEl) return;
  if (selectedQuizModuleFiles.length === 0) {
    previewEl.classList.add("hidden");
    chipsEl.innerHTML = "";
    if (countLabel) countLabel.textContent = "0 / 7 File Terpilih";
    return;
  }

  previewEl.classList.remove("hidden");
  if (countLabel) {
    countLabel.textContent = `${selectedQuizModuleFiles.length} / 7 File Terpilih`;
  }

  chipsEl.innerHTML = selectedQuizModuleFiles.map((f, idx) => {
    const sizeKb = Math.max(1, Math.round((f.size || 0) / 1024));
    const safeName = String(f.name || `Modul-${idx + 1}`)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
    return `
      <span class="inline-flex items-center gap-1.5 bg-white border border-blue-200 text-slate-800 px-2.5 py-1 rounded-lg text-[11px] font-semibold shadow-2xs max-w-full">
        <span class="truncate max-w-[180px]" title="${safeName}">${idx + 1}. ${safeName}</span>
        <span class="text-[10px] text-slate-400 font-mono shrink-0">${sizeKb}KB</span>
        <button type="button" onclick="removeQuizModuleFile(${idx})" class="text-rose-500 hover:text-rose-700 font-bold ml-0.5 px-1 cursor-pointer" title="Hapus berkas">x</button>
      </span>
    `;
  }).join("");
}

function removeQuizModuleFile(index) {
  if (index >= 0 && index < selectedQuizModuleFiles.length) {
    selectedQuizModuleFiles.splice(index, 1);
    renderQuizModuleQueue();
  }
}

function clearQuizModuleQueue() {
  selectedQuizModuleFiles = [];
  const inp = document.getElementById("quizPdfFileInput");
  if (inp) inp.value = "";
  renderQuizModuleQueue();
  const statusText = document.getElementById("pdfUploadStatusText");
  if (statusText) {
    statusText.textContent = "";
    statusText.classList.add("hidden");
  }
}

async function handleQuizDocumentUpload(input) {
  if (!input || !input.files || input.files.length === 0) return;
  const incoming = Array.from(input.files);
  let skippedDup = 0;
  let reachedLimit = false;

  for (const f of incoming) {
    const exists = selectedQuizModuleFiles.some((cur) => cur.name === f.name && cur.size === f.size);
    if (exists) {
      skippedDup += 1;
      continue;
    }
    if (selectedQuizModuleFiles.length >= 7) {
      reachedLimit = true;
      break;
    }
    selectedQuizModuleFiles.push(f);
  }
  input.value = "";
  renderQuizModuleQueue();

  const statusText = document.getElementById("pdfUploadStatusText");
  if (reachedLimit) {
    const warnMsg = "Maksimal 7 file materi dalam satu unggahan.";
    if (window.showAppAlert) {
      window.showAppAlert(warnMsg, "Batas Maksimal (7 File)", "warning");
    } else {
      alert(warnMsg);
    }
  } else if (statusText && selectedQuizModuleFiles.length > 0) {
    statusText.classList.remove("hidden");
    statusText.className = "text-[11px] text-blue-700 font-semibold";
    statusText.textContent = `${selectedQuizModuleFiles.length}/7 file dipilih${skippedDup ? ` (${skippedDup} duplikat)` : ""}. Klik "Buat Soal dari File" untuk memproses.`;
  }
}

async function submitMultiModuleQuizUpload() {
  if (!selectedQuizModuleFiles || selectedQuizModuleFiles.length === 0) {
    alert("Pilih minimal 1 berkas modul kuliah terlebih dahulu.");
    return;
  }
  if (selectedQuizModuleFiles.length > 7) {
    alert("Maksimal 7 berkas modul yang diperbolehkan dalam satu pembuatan soal.");
    return;
  }

  const { pgCount, essayCount, count, quizType } = getQuizConfigInputs();
  const formData = new FormData();
  for (const f of selectedQuizModuleFiles) {
    formData.append("files", f);
  }
  formData.append("meeting_id", activeMeetingId);
  formData.append("count", count);
  formData.append("quiz_type", quizType);
  formData.append("pg_count", pgCount);
  formData.append("essay_count", essayCount);
  const rawTopic = document.getElementById("quizTopicInput")?.value?.trim() || "";
  if (rawTopic) {
    formData.append("topic", rawTopic);
  }

  const btnAdd = document.getElementById("btnUploadPdfQuiz");
  const btnGen = document.getElementById("btnGenerateFromModules");
  const btnGenOrigHtml = btnGen ? btnGen.innerHTML : "";
  const statusText = document.getElementById("pdfUploadStatusText");

  if (btnAdd) btnAdd.disabled = true;
  if (btnGen) {
    btnGen.disabled = true;
    btnGen.innerHTML = `<span class="animate-spin mr-1">◌</span> Membuat ${count} Soal...`;
  }
  if (statusText) {
    statusText.classList.remove("hidden");
    statusText.className = "text-[11px] text-blue-700 font-semibold";
    statusText.textContent = `Memproses ${selectedQuizModuleFiles.length} file untuk ${count} soal...`;
  }

  try {
    const res = await fetch("/api/quizzes/generate-from-document", {
      method: "POST",
      body: formData
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || !json.success) {
      if (res.status === 404) {
        throw new Error("Rute unggah multi-modul (404) belum aktif di server lama. Muat ulang server backend terlebih dahulu.");
      }
      throw new Error(json.detail || json.message || "Gagal membuat kuis dari dokumen modul");
    }

    latestGeneratedQuestions = json.questions || [];
    renderQuizPreview(latestGeneratedQuestions);
    if (json.topic && document.getElementById("quizTopicInput")) {
      document.getElementById("quizTopicInput").value = json.topic;
    }
    const countFiles = json.file_count || selectedQuizModuleFiles.length;
    if (statusText) {
      statusText.className = "text-[11px] text-emerald-700 font-semibold";
      statusText.textContent = `Sukses menyusun ${latestGeneratedQuestions.length} butir soal (${(json.quiz_type || quizType).toUpperCase()}) dari ${countFiles} modul (${json.source_type || "Dokumen"}, ${json.word_count || 0} kata).`;
    }
    if (typeof showAppToast === "function") {
      showAppToast(`Berhasil menyusun ${latestGeneratedQuestions.length} soal dari ${countFiles} berkas modul.`);
    }
    const container = document.getElementById("quizPreviewContainer");
    if (container) container.scrollIntoView({ behavior: "smooth" });
  } catch (err) {
    alert("Terjadi kesalahan saat memproses dokumen materi: " + err.message);
    if (statusText) {
      statusText.className = "text-[11px] text-rose-600 font-semibold";
      statusText.textContent = "Gagal memproses berkas modul: " + err.message;
    }
  } finally {
    if (btnAdd) btnAdd.disabled = false;
    if (btnGen) {
      btnGen.disabled = false;
      btnGen.innerHTML = btnGenOrigHtml || `<i data-lucide="layers" class="w-3.5 h-3.5"></i><span>Susun Soal dari Modul Terpilih</span>`;
    }
    if (window.lucide) lucide.createIcons();
  }
}

async function handleQuizPdfUpload(input) {
  return handleQuizDocumentUpload(input);
}
function setQuizQuestionsVisible(visible) {
  const list = document.getElementById("questionsPreviewList");
  const btnText = document.getElementById("toggleQuizBtnText");
  const btnIcon = document.getElementById("toggleQuizBtnIcon");
  if (!list) return;
  if (visible) {
    list.classList.remove("hidden");
    if (btnText) btnText.textContent = "Sembunyikan Soal";
    if (btnIcon) btnIcon.setAttribute("data-lucide", "chevron-up");
  } else {
    list.classList.add("hidden");
    if (btnText) btnText.textContent = "Lihat Soal";
    if (btnIcon) btnIcon.setAttribute("data-lucide", "chevron-down");
  }
  if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
}

function toggleQuizQuestionsVisibility() {
  const list = document.getElementById("questionsPreviewList");
  if (!list) return;
  setQuizQuestionsVisible(list.classList.contains("hidden"));
}

function renderQuizPreview(questions, { collapsed = false } = {}) {
  const container = document.getElementById("quizPreviewContainer");
  const list = document.getElementById("questionsPreviewList");
  if (!container || !list) return;

  container.classList.remove("hidden");
  setQuizQuestionsVisible(!collapsed);

  // Update badge count
  const badge = document.getElementById("quizGeneratedCountBadge");
  if (badge) {
    badge.textContent = `${questions.length} Butir Soal`;
  }

  list.innerHTML = questions.map((q, idx) => {
    const isEssay = (q.type === "essay");
    return `
      <div class="bg-white border border-slate-200 rounded-2xl p-4 text-xs space-y-3 shadow-2xs hover:shadow-sm transition">
        <div class="flex items-start justify-between gap-2">
          <div class="flex items-start space-x-2.5">
            <span class="w-6 h-6 rounded-lg bg-slate-900 text-white font-bold text-xs flex items-center justify-center shrink-0 mt-0.5">${idx + 1}</span>
            <span class="font-bold text-slate-900 text-sm leading-snug">${q.question}</span>
          </div>
          <span class="text-[10px] font-bold uppercase tracking-wider px-2.5 py-1 rounded-lg ${isEssay ? 'bg-amber-50 text-amber-800 border border-amber-200' : 'bg-blue-50 text-blue-700 border border-blue-200'} shrink-0">
            ${isEssay ? 'Uraian / Essay' : 'Pilihan Ganda'}
          </span>
        </div>
        ${!isEssay && q.options ? `
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-1">
            ${q.options.map((opt) => {
              const isCorrect = q.correct && opt.trim().startsWith(q.correct.trim());
              return `
                <div class="p-2.5 rounded-xl border text-xs flex items-start gap-2 ${
                  isCorrect
                    ? "border-emerald-500 bg-emerald-50 text-emerald-900 font-bold ring-1 ring-emerald-500/30"
                    : "border-slate-200 bg-slate-50/70 text-slate-700"
                }">
                  <span class="font-mono font-bold shrink-0 ${isCorrect ? 'text-emerald-700' : 'text-slate-500'}">
                    ${isCorrect ? '✓' : '•'}
                  </span>
                  <span class="flex-1">${opt}</span>
                  ${isCorrect ? '<span class="text-[9px] font-black uppercase tracking-wider bg-emerald-200/80 text-emerald-900 px-1.5 py-0.5 rounded shrink-0">Kunci Jawaban</span>' : ''}
                </div>
              `;
            }).join("")}
          </div>
        ` : `
          <div class="p-3 rounded-xl bg-amber-50/60 border border-amber-200 text-slate-800 space-y-1">
            <div class="font-bold text-amber-900 text-xs">Kriteria Penilaian / Rubrik:</div>
            <p class="text-slate-600 text-xs leading-relaxed">${q.rubric || q.correct || 'Evaluasi pemahaman konsep mahasiswa.'}</p>
          </div>
        `}
        ${q.explanation ? `
          <div class="p-2.5 rounded-xl bg-slate-50 border border-slate-200 text-[11px] text-slate-600">
            <strong class="text-slate-800 font-bold">Pembahasan:</strong> ${q.explanation}
          </div>
        ` : ''}
      </div>
    `;
  }).join("");

  if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
}

window.renderQuizPreview = renderQuizPreview;
window.renderGeneratedQuestionsPreview = renderQuizPreview;

// ==========================================
// MANUAL QUIZ BUILDER (CARA 2: BUAT SOAL SENDIRI)
// ==========================================
let manualQuizItems = [
  { type: "pg", question: "", options: ["", "", "", ""], correct: "A", rubric: "" }
];

function switchQuizBuilderMode(mode) {
  const aiSec = document.getElementById("quizBuilderAiSection");
  const manSec = document.getElementById("quizBuilderManualSection");
  const btnAi = document.getElementById("btnQuizModeAi");
  const btnMan = document.getElementById("btnQuizModeManual");
  if (!aiSec || !manSec) return;

  if (mode === "manual") {
    aiSec.classList.add("hidden");
    manSec.classList.remove("hidden");
    if (btnMan) btnMan.className = "px-3 py-1.5 rounded-lg text-xs font-bold bg-blue-600 text-white shadow-2xs transition cursor-pointer";
    if (btnAi) btnAi.className = "px-3 py-1.5 rounded-lg text-xs font-bold text-slate-600 hover:text-slate-900 transition cursor-pointer";
    const aiTopic = document.getElementById("quizTopicInput")?.value?.trim();
    const manTopic = document.getElementById("manualQuizTopicInput");
    if (manTopic && !manTopic.value.trim() && aiTopic) manTopic.value = aiTopic;
    renderManualQuizItems();
  } else {
    manSec.classList.add("hidden");
    aiSec.classList.remove("hidden");
    if (btnAi) btnAi.className = "px-3 py-1.5 rounded-lg text-xs font-bold bg-blue-600 text-white shadow-2xs transition cursor-pointer";
    if (btnMan) btnMan.className = "px-3 py-1.5 rounded-lg text-xs font-bold text-slate-600 hover:text-slate-900 transition cursor-pointer";
  }
  safeCreateIcons();
}
window.switchQuizBuilderMode = switchQuizBuilderMode;

function addManualQuizItem(type = "pg") {
  if (manualQuizItems.length >= 50) {
    window.showAppAlert("Maksimal 50 butir soal per kuis.", "Batas Soal", "warning");
    return;
  }
  manualQuizItems.push({
    type: type === "essay" ? "essay" : "pg",
    question: "",
    options: ["", "", "", ""],
    correct: "A",
    rubric: ""
  });
  renderManualQuizItems();
}
window.addManualQuizItem = addManualQuizItem;

function removeManualQuizItem(idx) {
  if (manualQuizItems.length <= 1) {
    window.showAppAlert("Minimal harus ada 1 butir soal.", "Buat Soal Manual", "info");
    return;
  }
  manualQuizItems.splice(idx, 1);
  renderManualQuizItems();
}
window.removeManualQuizItem = removeManualQuizItem;

function updateManualQuizItemField(idx, field, val) {
  if (!manualQuizItems[idx]) return;
  manualQuizItems[idx][field] = val;
  if (field === "correct") renderManualQuizItems();
}
window.updateManualQuizItemField = updateManualQuizItemField;

function updateManualQuizOption(idx, optIdx, val) {
  if (!manualQuizItems[idx]) return;
  if (!Array.isArray(manualQuizItems[idx].options)) manualQuizItems[idx].options = ["", "", "", ""];
  manualQuizItems[idx].options[optIdx] = val;
}
window.updateManualQuizOption = updateManualQuizOption;

function escapeAttr(val) {
  return String(val || "").replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function renderManualQuizItems() {
  const container = document.getElementById("manualQuizItemsContainer");
  const countBadge = document.getElementById("manualQuizCountBadge");
  if (countBadge) countBadge.textContent = `${manualQuizItems.length} Butir Soal`;
  if (!container) return;

  const letters = ["A", "B", "C", "D"];
  container.innerHTML = manualQuizItems.map((item, idx) => {
    const isEssay = item.type === "essay";
    const bodyHtml = isEssay
      ? `
        <div class="p-3 rounded-xl bg-amber-50/70 border border-amber-200 text-[11px] text-amber-900 space-y-2">
          <p class="font-semibold">Mode Essay Kertas: Mahasiswa menulis jawaban di kertas dan mengunggah fotonya untuk Anda koreksi manual.</p>
          <input type="text" value="${escapeAttr(item.rubric)}" oninput="updateManualQuizItemField(${idx}, 'rubric', this.value)"
            placeholder="Catatan pedoman koreksi dosen (tidak tampil ke mahasiswa)..."
            class="w-full bg-white border border-amber-200 rounded-lg px-2.5 py-1.5 text-xs text-slate-800 focus:outline-none focus:border-amber-400">
        </div>
      `
      : `
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
          ${letters.map((ltr, oIdx) => {
            const isKey = (item.correct || "A") === ltr;
            return `
              <div class="flex items-center gap-2 p-2 rounded-xl border ${isKey ? 'border-emerald-400 bg-emerald-50/70' : 'border-slate-200 bg-white'}">
                <label class="flex items-center gap-1 cursor-pointer shrink-0" title="Tandai ${ltr} sebagai kunci jawaban benar">
                  <input type="radio" name="manualCorrect_${idx}" value="${ltr}" ${isKey ? "checked" : ""} onchange="updateManualQuizItemField(${idx}, 'correct', '${ltr}')" class="text-emerald-600 focus:ring-emerald-500">
                  <span class="text-xs font-mono font-black ${isKey ? 'text-emerald-700' : 'text-slate-600'}">${ltr}</span>
                </label>
                <input type="text" value="${escapeAttr(item.options?.[oIdx] || "")}" oninput="updateManualQuizOption(${idx}, ${oIdx}, this.value)"
                  placeholder="Isi pilihan jawaban ${ltr}..."
                  class="w-full bg-transparent text-xs text-slate-900 focus:outline-none">
              </div>
            `;
          }).join("")}
        </div>
        <p class="text-[10px] text-emerald-700 font-semibold">Kunci Jawaban Benar: <span class="font-mono font-black">${item.correct || "A"}</span> (klik lingkaran huruf A/B/C/D untuk memilih jawaban benar)</p>
      `;

    return `
      <div class="p-4 rounded-2xl border border-slate-200 bg-white space-y-3 shadow-2xs">
        <div class="flex items-center justify-between gap-2">
          <div class="flex items-center gap-2">
            <span class="w-6 h-6 rounded-lg bg-slate-900 text-white font-bold text-xs flex items-center justify-center">${idx + 1}</span>
            <span class="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-md ${isEssay ? 'bg-amber-50 text-amber-800 border border-amber-200' : 'bg-blue-50 text-blue-700 border border-blue-200'}">
              ${isEssay ? 'Essay (Kertas)' : 'Pilihan Ganda'}
            </span>
          </div>
          <button type="button" onclick="removeManualQuizItem(${idx})" class="text-[11px] font-bold text-rose-600 hover:underline cursor-pointer">Hapus</button>
        </div>
        <textarea rows="2" oninput="updateManualQuizItemField(${idx}, 'question', this.value)"
          placeholder="Ketik pertanyaan soal nomor ${idx + 1} di sini..."
          class="w-full bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 text-xs text-slate-900 focus:outline-none focus:bg-white focus:border-blue-500">${escapeAttr(item.question)}</textarea>
        ${bodyHtml}
      </div>
    `;
  }).join("");
  safeCreateIcons();
}
window.renderManualQuizItems = renderManualQuizItems;

function applyManualQuizToPreview() {
  const manTopic = (document.getElementById("manualQuizTopicInput")?.value || "").trim();
  const aiTopicEl = document.getElementById("quizTopicInput");
  const topic = manTopic || (aiTopicEl?.value || "").trim();
  if (!topic) {
    window.showAppAlert("Silakan isi Judul / Topik Kuis Manual terlebih dahulu.", "Buat Soal Manual", "warning");
    return;
  }
  if (aiTopicEl) aiTopicEl.value = topic;

  const built = [];
  const letters = ["A", "B", "C", "D"];
  for (let i = 0; i < manualQuizItems.length; i++) {
    const item = manualQuizItems[i];
    const qText = String(item.question || "").trim();
    if (!qText) {
      window.showAppAlert(`Pertanyaan soal nomor ${i + 1} masih kosong.`, "Validasi Soal Manual", "warning");
      return;
    }
    if (item.type === "essay") {
      built.push({
        id: i + 1,
        question: qText,
        type: "essay",
        subtopic: topic,
        rubric: String(item.rubric || "Koreksi manual oleh dosen").trim()
      });
    } else {
      const rawOpts = item.options || [];
      const formattedOpts = [];
      for (let k = 0; k < 4; k++) {
        const optTxt = String(rawOpts[k] || "").trim();
        if (!optTxt) {
          window.showAppAlert(`Opsi ${letters[k]} pada soal PG nomor ${i + 1} masih kosong.`, "Validasi Soal Manual", "warning");
          return;
        }
        const prefix = `${letters[k]}. `;
        formattedOpts.push(optTxt.startsWith(prefix) ? optTxt : `${prefix}${optTxt}`);
      }
      const key = letters.includes(item.correct) ? item.correct : "A";
      built.push({
        id: i + 1,
        question: qText,
        type: "pg",
        options: formattedOpts,
        correct: key,
        correct_answer: key,
        subtopic: topic
      });
    }
  }

  latestGeneratedQuestions = built;
  renderQuizPreview(latestGeneratedQuestions);
  if (typeof showAppToast === "function") {
    showAppToast(`${built.length} soal manual siap ditinjau dan diterbitkan.`);
  }
  const container = document.getElementById("quizPreviewContainer");
  if (container) container.scrollIntoView({ behavior: "smooth" });
}
window.applyManualQuizToPreview = applyManualQuizToPreview;

async function approveAndPublishQuiz() {
  if (!latestGeneratedQuestions || latestGeneratedQuestions.length === 0) {
    alert("Belum ada butir soal kuis yang digenerate untuk disetujui.");
    return;
  }
  const topic = document.getElementById("quizTopicInput").value.trim();
  const hasPgQ = latestGeneratedQuestions.some((q) => (q.type || "pg") !== "essay");
  const hasEsQ = latestGeneratedQuestions.some((q) => q.type === "essay");
  const quizType = (hasPgQ && hasEsQ) ? "mixed" : (hasEsQ ? "essay" : "pg");
  const btn = document.getElementById("btnApproveQuiz");

  if (btn) {
    btn.disabled = true;
    btn.innerHTML = `<span class="inline-block animate-spin mr-1">◌</span> Menerbitkan Kuis...`;
  }

  try {
    const res = await fetch("/api/quizzes/create", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        meeting_id: activeMeetingId,
        title: `Kuis Pertemuan ${activeMeetingId}: ${topic}`,
        topic: topic,
        quiz_type: quizType,
        question_count: latestGeneratedQuestions.length,
        questions: latestGeneratedQuestions,
        duration_minutes: parseInt(document.getElementById("quizDurationMinutesInput")?.value || localStorage.getItem("acad_default_quiz_duration") || "30"),
        access_close_time: document.getElementById("quizAccessCloseTimeInput")?.value || null
      })
    });
    const json = await res.json();
    if (!json.success) throw new Error(json.message || "Gagal menerbitkan kuis");

    activePublishedQuiz = json.quiz || { id: json.quiz_id, quiz_code: json.quiz_code, shareable_url: json.shareable_url, title: topic };
    displayPublishedQuizShareCard(activePublishedQuiz);

    showAppToast(`Kuis berhasil diterbitkan! Kode Kuis: ${activePublishedQuiz.quiz_code}`);
    loadQuizzesList();
    initDashboard();
  } catch (err) {
    alert("Gagal menyimpan kuis: " + err.message);
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = `<i data-lucide="check-check" class="w-4 h-4 mr-1"></i><span>Kuis Diterbitkan</span>`;
    }
    if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
  }
}

function displayPublishedQuizShareCard(quiz) {
  const card = document.getElementById("publishedQuizCard");
  if (!card) return;
  card.classList.remove("hidden");

  activePublishedQuiz = quiz;
  if (quiz.quiz_code) {
    try {
      localStorage.setItem("acad_active_published_quiz_code", quiz.quiz_code);
    } catch (e) {}
  }

  const baseUrl = window.location.origin;
  const fullUrl = `${baseUrl}/quiz/${quiz.quiz_code}`;
  const pubTitle = document.getElementById("pubQuizTitle");
  if (pubTitle) pubTitle.textContent = quiz.title || "Kuis Sesi Perkuliahan";
  const pubCode = document.getElementById("pubQuizCodeBadge");
  if (pubCode) pubCode.textContent = `KODE: ${quiz.quiz_code}`;
  const pubUrl = document.getElementById("pubQuizUrlText");
  if (pubUrl) pubUrl.textContent = fullUrl;
  const openTabBtn = document.getElementById("btnOpenStudentQuizTab");
  if (openTabBtn) openTabBtn.href = fullUrl;
  const lbBtn = document.getElementById("btnOpenPublishedLeaderboard");
  if (lbBtn && quiz.quiz_code) {
    lbBtn.href = `/quiz/${encodeURIComponent(quiz.quiz_code)}/leaderboard-page`;
  }

  const pinVal = document.getElementById("pubQuizPinValue");
  if (pinVal) {
    pinVal.textContent = quiz.session_pin || "8421";
  }

  // Update projector modal data
  if (document.getElementById("modalProjectorQuizTitle")) {
    document.getElementById("modalProjectorQuizTitle").textContent = quiz.title || "Kuis Sesi Perkuliahan";
  }
  if (document.getElementById("modalProjectorPinNumber")) {
    document.getElementById("modalProjectorPinNumber").textContent = quiz.session_pin || "8421";
  }
  if (document.getElementById("modalProjectorPinHint")) {
    document.getElementById("modalProjectorPinHint").textContent = quiz.session_pin || "8421";
  }
  if (document.getElementById("modalProjectorQuizCode")) {
    document.getElementById("modalProjectorQuizCode").textContent = "KODE: " + quiz.quiz_code;
  }
  if (document.getElementById("modalProjectorQrImg")) {
    document.getElementById("modalProjectorQrImg").src = `https://api.qrserver.com/v1/create-qr-code/?size=160x160&data=${encodeURIComponent(fullUrl)}`;
  }

  // Populate questions preview safely (defensive against string or array)
  let qList = quiz.questions;
  if (typeof qList === "string") {
    try {
      qList = JSON.parse(qList);
    } catch (e) {
      qList = [];
    }
  }
  if (Array.isArray(qList) && qList.length > 0) {
    latestGeneratedQuestions = qList;
    renderQuizPreview(qList, { collapsed: true });
    const previewCont = document.getElementById("quizPreviewContainer");
    if (previewCont) {
      previewCont.classList.remove("hidden");
      const badge = document.getElementById("quizGeneratedCountBadge");
      if (badge) badge.textContent = `${qList.length} Soal (Aktif)`;
      const approveBtn = document.getElementById("btnApproveQuiz");
      if (approveBtn) {
        approveBtn.innerHTML = `<i data-lucide="check-check" class="w-4 h-4 mr-1"></i><span>Tautan Aktif &amp; Siap Dikerjakan</span>`;
      }
    }
  }

  // Update Kill-Switch button visual
  const killBtn = document.getElementById("btnToggleQuizOpenClose");
  const killText = document.getElementById("btnToggleQuizOpenCloseText");
  const isAct = (quiz.is_active !== undefined && quiz.is_active !== null) ? Boolean(quiz.is_active) : true;
  const editBtn = document.getElementById("btnEditPublishedQuiz");
  const delBtn = document.getElementById("btnDeletePublishedQuiz");
  if (editBtn) {
    editBtn.classList.toggle("opacity-60", isAct);
    editBtn.title = isAct ? "Tutup kuis terlebih dahulu sebelum mengedit" : "Edit informasi kuis";
  }
  if (delBtn) {
    delBtn.classList.toggle("opacity-60", isAct);
    delBtn.title = isAct ? "Tutup kuis terlebih dahulu sebelum menghapus" : "Hapus kuis ini";
  }
  if (killBtn && killText) {
    if (isAct) {
      killBtn.className = "text-xs bg-rose-600 hover:bg-rose-700 text-white font-bold px-3 py-1.5 rounded-xl transition shadow-2xs flex items-center space-x-1 cursor-pointer";
      killText.textContent = "Tutup Kuis";
      killBtn.title = "Tutup sesi kuis agar mahasiswa baru tidak bisa login";
    } else {
      killBtn.className = "text-xs bg-emerald-600 hover:bg-emerald-700 text-white font-bold px-3 py-1.5 rounded-xl transition shadow-2xs flex items-center space-x-1 cursor-pointer";
      killText.textContent = "Buka Kembali Kuis";
      killBtn.title = "Buka kembali sesi pengerjaan kuis untuk kelas ini";
    }
  }

  // Scroll smoothly to published card when viewing AutoQuiz tab
  if (currentTab === "autoquiz") {
    card.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  refreshLiveQuizSubmissions(quiz.quiz_code);
  if (typeof startQuizRealtimeSync === "function") {
    startQuizRealtimeSync();
  }
  if (window.lucide && typeof lucide.createIcons === 'function') lucide.createIcons();
}

function copyPublishedQuizUrl() {
  const urlEl = document.getElementById("pubQuizUrlText");
  const btn = document.getElementById("btnCopyQuizUrl");
  const btnText = document.getElementById("btnCopyQuizUrlText");
  if (!urlEl) return;
  const url = urlEl.textContent.trim();
  navigator.clipboard.writeText(url).then(() => {
    if (btnText) btnText.textContent = "Tersalin!";
    if (btn) btn.classList.add("bg-emerald-600");
    showAppToast("Tautan kuis berhasil disalin ke clipboard!");
    setTimeout(() => {
      if (btnText) btnText.textContent = "Salin Tautan";
      if (btn) btn.classList.remove("bg-emerald-600");
    }, 2000);
  }).catch(() => {
    prompt("Salin tautan kuis berikut:", url);
  });
}

async function toggleActiveQuizOpenClose() {
  if (!activePublishedQuiz || !activePublishedQuiz.id) return;
  await toggleQuizActiveStatus(activePublishedQuiz.id);
}

async function toggleQuizActiveStatus(quizId) {
  const isCurrentlyActive = activePublishedQuiz && activePublishedQuiz.is_active;
  const actionName = isCurrentlyActive ? "Tutup" : "Buka";
  const ok = await window.showAppConfirm(
    `${actionName} sesi kuis ini? ${isCurrentlyActive ? "Mahasiswa tidak akan dapat mengakses soal lagi." : "Mahasiswa dapat mulai mengakses kuis."}`,
    `Konfirmasi ${actionName} Kuis`,
    `Ya, ${actionName} Kuis`,
    "Batal"
  );
  if (!ok) return;

  try {
    const res = await fetch(`/api/quizzes/${quizId}/toggle-status`, { method: "POST" });
    const json = await res.json();
    if (!json.success) throw new Error(json.message || "Gagal mengubah status kuis");

    await window.showAppAlert(json.message, "Status Kuis Diperbarui", "success");
    if (activePublishedQuiz && activePublishedQuiz.id === quizId) {
      activePublishedQuiz.is_active = json.is_active ? 1 : 0;
      if (json.quiz) {
        activePublishedQuiz = Object.assign({}, activePublishedQuiz, json.quiz);
      }
      displayPublishedQuizShareCard(activePublishedQuiz);
    }
    loadQuizHistory();
    loadQuizzesList();
  } catch (err) {
    window.showAppAlert("Kendala Status: " + err.message, "Kendala Operasi", "error");
  }
}

function copyQuizShareLink() {
  const url = document.getElementById("pubQuizUrlText")?.textContent;
  if (!url) return;
  navigator.clipboard.writeText(url).then(() => {
    const btnText = document.getElementById("btnCopyLinkText");
    if (btnText) {
      btnText.textContent = "Tersalin!";
      setTimeout(() => { btnText.textContent = "Salin Link"; }, 2500);
    }
  });
}

function shareQuizWhatsApp() {
  const url = document.getElementById("pubQuizUrlText")?.textContent;
  const title = document.getElementById("pubQuizTitle")?.textContent || "Kuis Perkuliahan";
  const code = document.getElementById("pubQuizCodeBadge")?.textContent || "";
  const msg = `Halo rekan-rekan mahasiswa,\nSilakan kerjakan ${title} (${code}) melalui portal berikut:\n${url}\n\nCatatan: Login menggunakan NIM masing-masing (1x pengerjaan).`;
  const waUrl = `https://api.whatsapp.com/send?text=${encodeURIComponent(msg)}`;
  window.open(waUrl, "_blank");
}

async function refreshLiveQuizSubmissions(code = null) {
  const targetCode = code || activePublishedQuiz?.quiz_code;
  if (!targetCode) return;

  try {
    const res = await fetch(`/api/quizzes/code/${targetCode}/submissions`);
    const json = await res.json();
    if (json.success && json.submissions) {
      renderQuizSubmissionsTable(json.submissions);
    }
  } catch (err) {
    console.error("Gagal memuat submission live kuis:", err);
  }
}

function renderQuizSubmissionsTable(subs) {
  const tbody = document.getElementById("quizSubmissionsTableBody");
  const countBadge = document.getElementById("liveSubmissionsCount");
  if (!tbody) return;

  if (countBadge) {
    countBadge.textContent = `${subs.length} Mahasiswa Selesai`;
  }

  if (subs.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7" class="py-4 text-center text-slate-400 italic">Belum ada mahasiswa yang mengumpulkan kuis ini.</td></tr>`;
    return;
  }

  tbody.innerHTML = subs.map((s, idx) => {
    const isEven = idx % 2 === 0;
    const rowBg = isEven ? "bg-white" : "bg-slate-50/60";
    const badgeStyle = s.score >= 70
      ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
      : 'bg-amber-50 text-amber-700 border border-amber-200';
    return `
    <tr class="${rowBg} hover:bg-blue-50/50 transition border-b border-slate-100">
      <td class="py-2.5 px-3 font-mono text-slate-400 font-bold">${idx + 1}</td>
      <td class="py-2.5 px-3 font-mono font-bold text-slate-900">${s.student_nim}</td>
      <td class="py-2.5 px-3 font-semibold text-slate-800">${s.student_name}</td>
      <td class="py-2.5 px-3"><span class="px-2.5 py-0.5 rounded-full font-bold text-xs ${badgeStyle}">${s.score}</span></td>
      <td class="py-2.5 px-3 text-slate-600 font-mono">${s.score_pg || 0}%</td>
      <td class="py-2.5 px-3 text-slate-600 font-mono">${s.score_essay || 0}%</td>
      <td class="py-2.5 px-3 text-slate-400 font-mono text-[11px]">${s.submitted_at || '--'}</td>
    </tr>
  `;
  }).join("");
}

function openSelectedQuizLeaderboardPage() {
  const selector = document.getElementById("activeQuizSelector");
  const opt = selector && selector.selectedIndex >= 0 ? selector.options[selector.selectedIndex] : null;
  const code = (opt && opt.dataset && opt.dataset.code) || activePublishedQuiz?.quiz_code || selector?.value;
  if (!code) {
    if (window.showAppAlert) {
      window.showAppAlert("Pilih atau terbitkan kuis terlebih dahulu sebelum membuka halaman Leaderboard.", "Leaderboard Kuis", "info");
    } else {
      alert("Pilih atau terbitkan kuis terlebih dahulu.");
    }
    return;
  }
  window.open(`/quiz/${encodeURIComponent(code)}/leaderboard-page`, "_blank", "noopener");
}

async function loadQuizzesList() {
  try {
    const res = await fetch("/api/quizzes");
    const json = await res.json();
    if (!json.success || !json.quizzes) return;

    const selector = document.getElementById("activeQuizSelector");
    if (selector) {
      selector.innerHTML = json.quizzes.map((q) => `
        <option value="${q.id}" data-code="${q.quiz_code || ''}">Kuis P${q.meeting_no}: ${q.title} (${q.submission_count} Jawaban)</option>
      `).join("");
    }

    if (json.quizzes.length > 0) {
      let targetQuiz = null;
      if (typeof activeMeetingId !== "undefined" && activeMeetingId !== null) {
        targetQuiz = json.quizzes.find(q => Number(q.meeting_id) === Number(activeMeetingId)) || null;
      }

      if (targetQuiz) {
        displayPublishedQuizShareCard(targetQuiz);
        if (selector) selector.value = targetQuiz.id;
        loadQuizAnalytics(targetQuiz.id);
        loadQuizLeaderboard(targetQuiz.id);
      } else {
        try { localStorage.removeItem("acad_active_published_quiz_code"); } catch (e) {}
        activePublishedQuiz = null;
        if (typeof stopQuizRealtimeSync === "function") stopQuizRealtimeSync();
        const pubCard = document.getElementById("publishedQuizCard");
        if (pubCard) pubCard.classList.add("hidden");
        const previewCont = document.getElementById("quizPreviewContainer");
        if (previewCont) previewCont.classList.add("hidden");
        if (selector) selector.value = json.quizzes[0].id;
        loadQuizAnalytics(json.quizzes[0].id);
        loadQuizLeaderboard(json.quizzes[0].id);
      }
    } else {
      try { localStorage.removeItem("acad_active_published_quiz_code"); } catch (e) {}
      activePublishedQuiz = null;
      latestGeneratedQuestions = [];
      if (typeof stopQuizRealtimeSync === "function") stopQuizRealtimeSync();
      const pubCard = document.getElementById("publishedQuizCard");
      if (pubCard) pubCard.classList.add("hidden");
      const previewCont = document.getElementById("quizPreviewContainer");
      if (previewCont) previewCont.classList.add("hidden");
      const qListEl = document.getElementById("questionsPreviewList");
      if (qListEl) qListEl.innerHTML = "";
      if (selector) {
        selector.innerHTML = `<option value="">Belum ada kuis tersimpan</option>`;
      }
      const avgBadge = document.getElementById("quizClassAvgBadge");
      if (avgBadge) avgBadge.textContent = "Rerata Nilai: --% (0 Mahasiswa)";
      const pBody = document.getElementById("psychometricsTableBody");
      if (pBody) pBody.innerHTML = `<tr><td colspan="5" class="py-6 text-center text-slate-400">Belum ada data respons kuis.</td></tr>`;
    }
  } catch (err) {
    console.error("Error load quizzes:", err);
  }
}

async function onQuizSelectorChanged(quizId) {
  loadQuizLeaderboard(quizId);
  loadQuizAnalytics(quizId);

  try {
    const res = await fetch(`/api/quizzes/${quizId}`);
    const json = await res.json();
    if (json.success && json.quiz) {
      displayPublishedQuizShareCard(json.quiz);
    }
  } catch (e) {
    console.error("Gagal mengganti kuis aktif:", e);
  }
}

function openEditQuizModal() {
  if (!activePublishedQuiz || !activePublishedQuiz.id) {
    window.showAppAlert("Pilih kuis terlebih dahulu.", "Edit Kuis", "info");
    return;
  }
  const isAct = (activePublishedQuiz.is_active !== undefined && activePublishedQuiz.is_active !== null)
    ? Boolean(activePublishedQuiz.is_active)
    : true;
  if (isAct) {
    window.showAppAlert("Tutup atau matikan kuis terlebih dahulu sebelum mengedit kuis.", "Kuis Masih Aktif", "warning");
    return;
  }
  document.getElementById("editQuizTitleInput").value = activePublishedQuiz.title || "";
  document.getElementById("editQuizTopicInput").value = activePublishedQuiz.topic || "";
  document.getElementById("editQuizDurationInput").value = activePublishedQuiz.duration_minutes || 30;
  const modal = document.getElementById("editQuizModal");
  if (modal) {
    modal.classList.remove("hidden");
    safeCreateIcons();
  }
}
window.openEditQuizModal = openEditQuizModal;

function closeEditQuizModal() {
  const modal = document.getElementById("editQuizModal");
  if (modal) modal.classList.add("hidden");
}
window.closeEditQuizModal = closeEditQuizModal;

async function saveEditedQuiz(e) {
  if (e) e.preventDefault();
  if (!activePublishedQuiz || !activePublishedQuiz.id) return;
  const title = (document.getElementById("editQuizTitleInput")?.value || "").trim();
  const topic = (document.getElementById("editQuizTopicInput")?.value || "").trim();
  const duration = parseInt(document.getElementById("editQuizDurationInput")?.value || "30", 10) || 30;
  const btn = document.getElementById("btnSaveEditedQuiz");
  if (btn) btn.disabled = true;
  try {
    const res = await fetch(`/api/quizzes/${activePublishedQuiz.id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title, topic, duration_minutes: duration })
    });
    const json = await res.json();
    if (!res.ok || !json.success) {
      window.showAppAlert(json.detail || json.message || "Gagal memperbarui kuis.", "Edit Kuis", "error");
      return;
    }
    closeEditQuizModal();
    if (typeof showAppToast === "function") showAppToast("Kuis berhasil diperbarui.");
    await loadQuizzesList();
  } catch (err) {
    window.showAppAlert("Gagal menyimpan perubahan kuis: " + err.message, "Edit Kuis", "error");
  } finally {
    if (btn) btn.disabled = false;
  }
}
window.saveEditedQuiz = saveEditedQuiz;

async function deletePublishedQuiz() {
  if (!activePublishedQuiz || !activePublishedQuiz.id) {
    window.showAppAlert("Pilih kuis terlebih dahulu.", "Hapus Kuis", "info");
    return;
  }
  const isAct = (activePublishedQuiz.is_active !== undefined && activePublishedQuiz.is_active !== null)
    ? Boolean(activePublishedQuiz.is_active)
    : true;
  if (isAct) {
    window.showAppAlert("Tutup atau matikan kuis terlebih dahulu sebelum menghapus kuis.", "Kuis Masih Aktif", "warning");
    return;
  }
  const ok = await window.showAppConfirm(
    `Hapus kuis "${activePublishedQuiz.title}" (${activePublishedQuiz.quiz_code}) beserta seluruh data pengumpulannya?`,
    "Konfirmasi Hapus Kuis",
    "Ya, Hapus Kuis",
    "Batal"
  );
  if (!ok) return;
  try {
    const res = await fetch(`/api/quizzes/${activePublishedQuiz.id}`, { method: "DELETE" });
    const json = await res.json();
    if (!res.ok || !json.success) {
      window.showAppAlert(json.detail || json.message || "Gagal menghapus kuis.", "Hapus Kuis", "error");
      return;
    }
    if (typeof showAppToast === "function") showAppToast("Kuis berhasil dihapus.");
    await loadQuizzesList();
  } catch (err) {
    window.showAppAlert("Gagal menghubungi server: " + err.message, "Hapus Kuis", "error");
  }
}
window.deletePublishedQuiz = deletePublishedQuiz;

async function loadQuizAnalytics(quizId) {
  try {
    const res = await fetch(`/api/quizzes/${quizId}`);
    const json = await res.json();
    if (!json.success) return;

    const an = json.analytics || {};
    const avgBadge = document.getElementById("quizClassAvgBadge");
    if (avgBadge) avgBadge.textContent = `Rerata Nilai: ${an.class_average ?? 0}% (${an.total_respondents ?? 0} Mahasiswa)`;

    const tbody = document.getElementById("psychometricsTableBody");
    if (tbody) {
      const items = an.items || [];
      tbody.innerHTML = items.length === 0
        ? `<tr><td colspan="5" class="py-5 text-center text-slate-400 italic">Belum ada data evaluasi soal pada kuis ini.</td></tr>`
        : items.map((it, idx) => `
      <tr class="hover:bg-blue-50/40 transition border-b border-slate-100">
        <td class="py-2.5 px-3 font-mono text-slate-500 font-semibold">${idx + 1}</td>
        <td class="py-2.5 px-3 font-bold text-slate-900">${it.subtopic}</td>
        <td class="py-2.5 px-3 font-mono font-bold ${it.difficulty_p < 0.4 ? "text-rose-700" : "text-emerald-700"}">
          ${it.difficulty_p} (${it.difficulty_label})
        </td>
        <td class="py-2.5 px-3 font-mono ${it.discrimination_d >= 0.3 ? "text-emerald-700 font-bold" : "text-slate-600"}">
          ${it.discrimination_d} (${it.discrimination_label})
        </td>
        <td class="py-2.5 px-3">
          ${
            it.is_critical
              ? `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200 whitespace-nowrap">Kritis (Review)</span>`
              : `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200 whitespace-nowrap">Tercapai</span>`
          }
        </td>
      </tr>
    `).join("");
    }

  } catch (err) {
    console.error("Error quiz analytics:", err);
  }
}

async function simulateClassQuiz() {
  const quizId = document.getElementById("activeQuizSelector").value;
  if (!quizId) return;

  try {
    const res = await fetch(`/api/quizzes/${quizId}/simulate-class?pass_rate=0.72`, { method: "POST" });
    const json = await res.json();
    alert("Sukses! 32 respons mahasiswa kelas 07TPLP003 telah disimulasikan.");
    loadQuizAnalytics(quizId);
    initDashboard();
  } catch (err) {
    alert("Gagal mensimulasikan kuis: " + err.message);
  }
}

// ==========================================
// 6. CHAT AI BOT (RAG VIA GEMINI + SAVED HISTORY)
// ==========================================
let activeChatSessionId = null;

function getChatStorageKey() {
  const nidn = (typeof activeLecturer === "object" && activeLecturer && (activeLecturer.username || activeLecturer.nidn)) || "2310";
  return `acad_ai_chat_sessions_${String(nidn).trim()}`;
}

function loadSavedChatSessions() {
  try {
    const raw = localStorage.getItem(getChatStorageKey());
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed : [];
  } catch (e) {
    return [];
  }
}

function persistSavedChatSessions(sessions) {
  try {
    localStorage.setItem(getChatStorageKey(), JSON.stringify((sessions || []).slice(0, 30)));
  } catch (e) {}
}

function saveActiveChatSession() {
  if (!Array.isArray(chatHistory) || chatHistory.length === 0) return;
  const sessions = loadSavedChatSessions();
  const firstUserMsg = chatHistory.find((m) => m.role === "user");
  const rawTitle = firstUserMsg ? String(firstUserMsg.content || "").trim() : "Percakapan Baru";
  const title = rawTitle.length > 42 ? rawTitle.slice(0, 42) + "..." : rawTitle;
  const cls = (typeof activeLecturer === "object" && activeLecturer && activeLecturer.class_code) || localStorage.getItem("acad_selected_class") || "-";

  if (!activeChatSessionId) {
    activeChatSessionId = "chat_" + Date.now() + "_" + Math.random().toString(36).slice(2, 6);
  }

  const nextSession = {
    id: activeChatSessionId,
    title,
    class_code: cls,
    updated_at: new Date().toISOString(),
    messages: chatHistory.map((m) => ({
      role: m.role,
      content: m.content,
      speech_text: m.speech_text || ""
    }))
  };

  const filtered = sessions.filter((s) => s.id !== activeChatSessionId);
  filtered.unshift(nextSession);
  persistSavedChatSessions(filtered);
  renderChatHistorySidebar();
}

function formatChatTimeLabel(isoStr) {
  try {
    const d = new Date(isoStr);
    if (Number.isNaN(d.getTime())) return "";
    return d.toLocaleDateString("id-ID", { day: "2-digit", month: "short" }) + " " +
      d.toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" });
  } catch (e) {
    return "";
  }
}

function renderChatHistorySidebar() {
  const listEl = document.getElementById("chatHistorySessionsList");
  const badgeEl = document.getElementById("chatHistoryCountBadge");
  if (!listEl) return;

  const sessions = loadSavedChatSessions();
  if (badgeEl) badgeEl.textContent = String(sessions.length);

  if (sessions.length === 0) {
    listEl.innerHTML = `<p class="text-[11px] text-slate-400 text-center py-6 px-2">Belum ada riwayat chat tersimpan.</p>`;
    return;
  }

  const esc = (s) => String(s || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  listEl.innerHTML = sessions.map((s) => {
    const isActive = s.id === activeChatSessionId;
    const activeCls = isActive
      ? "bg-blue-50 text-blue-800 border-blue-200 shadow-2xs"
      : "bg-transparent hover:bg-white text-slate-700 border-transparent hover:border-slate-200";
    const timeLabel = formatChatTimeLabel(s.updated_at);
    return `
      <div onclick="loadSavedChatSession('${esc(s.id)}')" class="group flex items-start justify-between gap-1.5 px-2.5 py-2 rounded-xl border cursor-pointer transition ${activeCls}">
        <div class="min-w-0 flex-1">
          <div class="font-bold text-[11px] truncate">${esc(s.title || "Percakapan")}</div>
          <div class="text-[10px] text-slate-400 truncate">${esc(s.class_code || "-")} • ${esc(timeLabel)}</div>
        </div>
        <button type="button" onclick="deleteSavedChatSession('${esc(s.id)}', event)" title="Hapus riwayat ini" class="opacity-60 group-hover:opacity-100 text-slate-400 hover:text-rose-600 p-1 rounded-lg transition cursor-pointer shrink-0">
          <i data-lucide="trash-2" class="w-3 h-3"></i>
        </button>
      </div>
    `;
  }).join("");
  safeCreateIcons();
}

function renderChatWelcomeBox() {
  const box = document.getElementById("chatMessagesBox");
  if (!box) return;
  box.innerHTML = `
    <div class="flex items-start space-x-3 max-w-2xl">
      <div class="w-8 h-8 rounded-full bg-blue-600 flex items-center justify-center flex-shrink-0 text-white shadow-2xs">
        <i data-lucide="bot" class="w-4 h-4"></i>
      </div>
      <div class="bg-white border border-slate-200 rounded-2xl p-4 text-slate-800 space-y-2 shadow-xs">
        <p class="font-bold text-blue-700 text-xs">Panduan Tanya Data Kelas (Mode Baca)</p>
        <p>Contoh pertanyaan yang bisa langsung Anda ajukan:</p>
        <ul class="list-disc list-inside space-y-1 text-slate-600">
          <li>Topik materi RPS &amp; kuis per pertemuan (mis. Pertemuan 7 kuisnya tentang apa?)</li>
          <li>Rekap kehadiran tatap muka dan daftar mahasiswa di bawah 75%</li>
          <li>Nilai kuis mahasiswa, leaderboard, serta siapa yang belum mengerjakan</li>
          <li>Pencarian data mahasiswa berdasarkan nama atau NIM (tanpa mengubah data)</li>
        </ul>
      </div>
    </div>
  `;
  safeCreateIcons();
}

function startNewChatSession() {
  activeChatSessionId = null;
  chatHistory = [];
  renderChatWelcomeBox();
  renderChatHistorySidebar();
  toggleChatHistorySidebar(false);
  const input = document.getElementById("chatInput");
  if (input) input.focus();
}

function loadSavedChatSession(sessionId) {
  const sessions = loadSavedChatSessions();
  const target = sessions.find((s) => s.id === sessionId);
  if (!target) return;

  activeChatSessionId = target.id;
  chatHistory = Array.isArray(target.messages) ? target.messages.map((m) => ({ ...m })) : [];
  const box = document.getElementById("chatMessagesBox");
  if (box) {
    box.innerHTML = "";
    chatHistory.forEach((m) => appendChatBubble(m.role, m.content, m.speech_text || ""));
  }
  renderChatHistorySidebar();
  toggleChatHistorySidebar(false);
}

function deleteSavedChatSession(sessionId, event) {
  if (event) event.stopPropagation();
  const sessions = loadSavedChatSessions().filter((s) => s.id !== sessionId);
  persistSavedChatSessions(sessions);
  if (activeChatSessionId === sessionId) {
    startNewChatSession();
  } else {
    renderChatHistorySidebar();
  }
}

function toggleChatHistorySidebar(forceState) {
  const sidebar = document.getElementById("chatHistorySidebar");
  if (!sidebar) return;
  const shouldShow = typeof forceState === "boolean" ? forceState : sidebar.classList.contains("hidden");
  if (shouldShow) {
    sidebar.classList.remove("hidden");
    sidebar.classList.add("flex", "absolute", "inset-y-0", "left-0", "shadow-xl", "bg-white");
  } else {
    sidebar.classList.add("hidden");
    sidebar.classList.remove("absolute", "inset-y-0", "left-0", "shadow-xl", "bg-white");
  }
}

if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", renderChatHistorySidebar);
} else {
  renderChatHistorySidebar();
}

async function sendChatMessage() {
  const input = document.getElementById("chatInput");
  const msg = input.value.trim();
  if (!msg) return;

  input.value = "";
  appendChatBubble("user", msg);

  const sendBtn = document.getElementById("btnSendChat");
  sendBtn.disabled = true;

  // Assistant typing bubble
  const typingId = "typing-" + Date.now();
  appendTypingIndicator(typingId);

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: msg, history: chatHistory })
    });
    const json = await res.json();
    removeTypingIndicator(typingId);

    if (json.success) {
      appendChatBubble("assistant", json.reply, json.speech_text);
      chatHistory.push({ role: "user", content: msg });
      chatHistory.push({ role: "assistant", content: json.reply, speech_text: json.speech_text || "" });
      saveActiveChatSession();
    } else {
      appendChatBubble("assistant", "Maaf, terjadi kendala: " + json.detail);
    }
  } catch (err) {
    removeTypingIndicator(typingId);
    appendChatBubble("assistant", "Koneksi terputus: " + err.message);
  } finally {
    sendBtn.disabled = false;
    safeCreateIcons();
  }
}

function sendQuickPrompt(promptText) {
  document.getElementById("chatInput").value = promptText;
  sendChatMessage();
}

function askChatbotTopicRemedial() {
  switchTab("chatbot");
  sendQuickPrompt("Rangkum materi WBS dan Critical Path yang sulit dipahami mahasiswa, dan buatkan panduan review 10 menit.");
}

function appendChatBubble(role, content, speechText = "") {
  const box = document.getElementById("chatMessagesBox");
  const div = document.createElement("div");
  const isUser = role === "user";

  div.className = isUser ? "flex items-start justify-end space-x-2" : "flex items-start space-x-3 max-w-2xl";

  const escapeHtml = (s) => String(s || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");

  let formattedHtml = escapeHtml(content)
    .replace(/^###\s+(.+)$/gm, "<strong class='block text-slate-900 mt-1'>$1</strong>")
    .replace(/^##\s+(.+)$/gm, "<strong class='block text-slate-900 text-xs mt-1'>$1</strong>")
    .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.*?)\*/g, "<em>$1</em>")
    .replace(/`([^`]+)`/g, isUser
      ? "<code class='bg-blue-700/80 px-1.5 py-0.5 rounded font-mono text-[11px]'>$1</code>"
      : "<code class='bg-slate-100 text-slate-800 px-1.5 py-0.5 rounded font-mono border border-slate-200 text-[11px]'>$1</code>")
    .replace(/\[([^\]]+)\]\((\/[a-zA-Z0-9_/?=&.-]+)\)/g, "<a href='$2' target='_blank' class='text-blue-600 underline font-semibold'>$1</a>")
    .replace(/\n/g, "<br>");

  div.innerHTML = isUser
    ? `
      <div class="bg-blue-600 text-white rounded-xl px-4 py-2.5 max-w-md shadow-xs text-xs leading-relaxed">
        ${formattedHtml}
      </div>
    `
    : `
      <div class="w-7 h-7 rounded-full bg-blue-600 flex items-center justify-center flex-shrink-0 text-white shadow-xs">
        <i data-lucide="graduation-cap" class="w-3.5 h-3.5 text-white"></i>
      </div>
      <div class="bg-white border border-slate-200 rounded-xl p-4 text-slate-800 space-y-2 shadow-xs text-xs leading-relaxed">
        <div>${formattedHtml}</div>
        <div class="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
          <span>Asisten Dosen • Mode Baca</span>
          <button onclick="speakVoice('${encodeURIComponent(speechText || content)}')" class="text-blue-600 hover:underline cursor-pointer">
            Dengarkan Suara
          </button>
        </div>
      </div>
    `;

  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
  safeCreateIcons();
}

function appendTypingIndicator(id) {
  const box = document.getElementById("chatMessagesBox");
  const div = document.createElement("div");
  div.id = id;
  div.className = "flex items-start space-x-3";
  div.innerHTML = `
    <div class="w-7 h-7 rounded-full bg-blue-600 flex items-center justify-center flex-shrink-0 text-white shadow-xs">
      <i data-lucide="graduation-cap" class="w-3.5 h-3.5 text-white"></i>
    </div>
    <div class="bg-white border border-slate-200 rounded-xl p-3 text-slate-700 flex items-center space-x-1.5 text-xs shadow-xs">
      <span class="font-medium">Memproses analisis data kelas</span>
      <span class="text-slate-400 tracking-widest animate-pulse">...</span>
    </div>
  `;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
  if (window.lucide) lucide.createIcons();
}

function removeTypingIndicator(id) {
  const el = document.getElementById(id);
  if (el) el.remove();
}

function clearChatHistory() {
  if (activeChatSessionId) {
    const sessions = loadSavedChatSessions().filter((s) => s.id !== activeChatSessionId);
    persistSavedChatSessions(sessions);
  }
  activeChatSessionId = null;
  chatHistory = [];
  renderChatWelcomeBox();
  renderChatHistorySidebar();
  showAppToast("Percakapan saat ini telah dibersihkan.");
}

// ==========================================
// 7. DATA MAHASISWA PER KELAS & PERTEMUAN (FITUR 6)
// ==========================================
let tab6ActiveRiskFilter = "all";
let tab6QuizzesHeldCount = 0;
let selectedStudentMeetingNo = "";
let currentStudentMeetingFilter = null;

function syncStudentMeetingFilterOptions() {
  const sel = document.getElementById("studentMeetingFilterSelect");
  if (!sel) return;
  const prevVal = selectedStudentMeetingNo || sel.value || "";
  const opts = ['<option value="">Semua Pertemuan (Kumulatif)</option>'];
  const srcList = Array.isArray(allMeetingsList) && allMeetingsList.length > 0
    ? allMeetingsList
    : Array.from({ length: Number((activeLecturer && activeLecturer.sks) || 2) * 7 }, (_, i) => ({ meeting_no: i + 1, topic: "", status: i === 0 ? "active" : "upcoming" }));
  srcList.forEach((m) => {
    const mNo = String(m.meeting_no || "");
    if (!mNo) return;
    const topicClean = (m.topic || "").trim();
    const statusTag = m.status === "active" ? " (Aktif)" : "";
    const label = topicClean
      ? `Pertemuan ${mNo}${statusTag} — ${topicClean.slice(0, 32)}`
      : `Pertemuan ${mNo}${statusTag}`;
    opts.push(`<option value="${mNo}" ${mNo === String(prevVal) ? "selected" : ""}>${label}</option>`);
  });
  sel.innerHTML = opts.join("");
}

function onStudentMeetingFilterChange(meetingNoVal) {
  selectedStudentMeetingNo = String(meetingNoVal || "").trim();
  tab6ActiveRiskFilter = "all";
  setStudentRiskFilter("all");
  loadAllStudents();
}

function applyStudentClusterStats(d, fromMeetingFetch = false) {
  if (!d) return;
  if (selectedStudentMeetingNo && !fromMeetingFetch && !d.meeting_filter) {
    loadAllStudents();
    return;
  }

  allStudentsList = d.students || [];
  tab6QuizzesHeldCount = d.total_quizzes_held || 0;
  currentStudentMeetingFilter = d.meeting_filter || null;

  const elTot = document.getElementById("tab6TotalStudents");
  const elAman = document.getElementById("tab6AmanCount");
  const elRawan = document.getElementById("tab6RawanDCount");
  const elNilaiE = document.getElementById("tab6NilaiECount");
  const elQz = document.getElementById("tab6QuizzesHeld");
  const subEl = document.getElementById("studentsMeetingFilterSubtitle");
  const metaBadgeEl = document.getElementById("studentsQuizMetaBadge");

  const lAll = document.getElementById("filterLabelAll");
  const lAman = document.getElementById("filterLabelAman");
  const lRawan = document.getElementById("filterLabelRawanD");
  const lNilaiE = document.getElementById("filterLabelNilaiE");
  const barLabel = document.getElementById("studentsFilterBarLabel");

  const h4 = document.getElementById("stuCol4Header");
  const h5 = document.getElementById("stuCol5Header");
  const h6 = document.getElementById("stuCol6Header");

  if (currentStudentMeetingFilter) {
    const mf = currentStudentMeetingFilter;
    const mc = mf.counts || {};
    const mNo = mf.meeting_no;
    if (elTot) elTot.textContent = d.total_students || allStudentsList.length || 0;
    if (elAman) elAman.textContent = mc.hadir || 0;
    if (elRawan) elRawan.textContent = (mc.izin || 0) + (mc.sakit || 0);
    if (elNilaiE) elNilaiE.textContent = mc.belum_hadir || 0;

    if (barLabel) barLabel.textContent = "Filter Kehadiran:";
    if (lAll) lAll.textContent = "Semua";
    if (lAman) lAman.textContent = "Hadir";
    if (lRawan) lRawan.textContent = "Izin / Sakit";
    if (lNilaiE) lNilaiE.textContent = "Belum Hadir";

    if (h4) h4.textContent = `Absensi (P${mNo})`;
    if (h5) h5.textContent = "Waktu & Metode";
    if (h6) h6.textContent = `Nilai Kuis (P${mNo})`;

    const qzCount = Array.isArray(mf.quizzes) ? mf.quizzes.length : 0;
    const topicTxt = mf.topic ? ` • ${mf.topic}` : "";
    const quizInfo = qzCount > 0
      ? `Kuis: ${mf.quizzes[0].quiz_code} (${mc.quiz_submitted || 0}/${d.total_students || allStudentsList.length} selesai)`
      : "Belum ada kuis pada sesi ini";
    if (subEl) subEl.textContent = `Detail Absensi & Nilai Kuis Pertemuan ${mNo}${topicTxt} — ${quizInfo}`;
    if (metaBadgeEl) metaBadgeEl.innerHTML = `Kuis P${mNo}: <strong id="tab6QuizzesHeld" class="text-slate-800">${qzCount > 0 ? `${mc.quiz_submitted || 0} Selesai` : "Belum Ada"}</strong>`;
  } else {
    const counts = d.counts || {};
    const clusters = d.clusters || {};
    if (elTot) elTot.textContent = d.total_students || 32;
    if (elAman) elAman.textContent = counts.mastered ?? (clusters.Mastered ? clusters.Mastered.length : 0);
    if (elRawan) elRawan.textContent = counts.borderline ?? (clusters.Borderline ? clusters.Borderline.length : 0);
    if (elNilaiE) elNilaiE.textContent = counts.at_risk ?? (clusters["At-Risk"] ? clusters["At-Risk"].length : 0);

    if (barLabel) barLabel.textContent = "Filter Capaian:";
    if (lAll) lAll.textContent = "Semua";
    if (lAman) lAman.textContent = "Menguasai";
    if (lRawan) lRawan.textContent = "Cukup";
    if (lNilaiE) lNilaiE.textContent = "Perlu Bimbingan";

    if (h4) h4.textContent = "Tingkat Kehadiran";
    if (h5) h5.textContent = "Rerata Kuis";
    if (h6) h6.textContent = "Kategori Capaian";

    if (subEl) subEl.textContent = "Rekap presensi, rerata kuis, dan kategori capaian mahasiswa";
    if (metaBadgeEl) metaBadgeEl.innerHTML = `Total Kuis Terlaksana: <strong id="tab6QuizzesHeld" class="text-slate-800">${tab6QuizzesHeldCount}</strong>`;
    else if (elQz) elQz.textContent = tab6QuizzesHeldCount;
  }

  applyStudentFilter();
}

async function loadAllStudents() {
  try {
    const url = selectedStudentMeetingNo
      ? `/api/students?meeting_no=${encodeURIComponent(selectedStudentMeetingNo)}`
      : "/api/students";
    const res = await fetch(url);
    const json = await res.json();
    if (!json.success || !json.data) return;
    applyStudentClusterStats(json.data, true);
  } catch (err) {
    console.error("Error loading students list:", err);
  }
}

function setStudentRiskFilter(category) {
  tab6ActiveRiskFilter = category;
  
  // Update button highlights
  const btns = {
    all: document.getElementById("filterBtnAll"),
    aman: document.getElementById("filterBtnAman"),
    rawan_d: document.getElementById("filterBtnRawanD"),
    nilai_e: document.getElementById("filterBtnNilaiE")
  };
  
  Object.keys(btns).forEach(k => {
    if (btns[k]) {
      if (k === category) {
        btns[k].className = "px-3 py-1.5 rounded-lg font-bold bg-blue-600 text-white shadow-xs cursor-pointer";
      } else {
        btns[k].className = "px-3 py-1.5 rounded-lg font-bold bg-white text-slate-600 hover:text-blue-600 hover:bg-blue-50/50 border border-slate-200 transition cursor-pointer";
      }
    }
  });

  applyStudentFilter();
}

function applyStudentFilter() {
  let list = allStudentsList;
  if (currentStudentMeetingFilter) {
    if (tab6ActiveRiskFilter === "aman") {
      list = allStudentsList.filter(s => s.meeting_attendance_status === "Hadir");
    } else if (tab6ActiveRiskFilter === "rawan_d") {
      list = allStudentsList.filter(s => s.meeting_attendance_status === "Izin" || s.meeting_attendance_status === "Sakit");
    } else if (tab6ActiveRiskFilter === "nilai_e") {
      list = allStudentsList.filter(s => !["Hadir", "Izin", "Sakit"].includes(s.meeting_attendance_status || ""));
    }
  } else {
    if (tab6ActiveRiskFilter === "aman") {
      list = allStudentsList.filter(s => s.cluster === "Mastered");
    } else if (tab6ActiveRiskFilter === "rawan_d") {
      list = allStudentsList.filter(s => s.cluster === "Borderline");
    } else if (tab6ActiveRiskFilter === "nilai_e") {
      list = allStudentsList.filter(s => s.cluster === "At-Risk");
    }
  }

  const queryInput = document.getElementById("studentSearchInput");
  const q = queryInput ? queryInput.value.toLowerCase().trim() : "";
  if (q) {
    list = list.filter(st => st.name.toLowerCase().includes(q) || st.nim.includes(q));
  }

  renderStudentsTable(list);
}

function renderStudentsTable(students) {
  const tbody = document.getElementById("allStudentsTableBody");
  if (!tbody) return;

  if (students.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6" class="py-8 text-center text-slate-400">Tidak ada mahasiswa yang sesuai dengan filter.</td></tr>`;
    return;
  }

  tbody.innerHTML = students.map((st, idx) => {
    let clusterBadge = "";
    if (st.cluster === "Mastered") {
      clusterBadge = `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">Menguasai</span>`;
    } else if (st.cluster === "Borderline") {
      clusterBadge = `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-50 text-amber-700 border border-amber-200">Cukup</span>`;
    } else {
      clusterBadge = `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200">Perlu Bimbingan</span>`;
    }

    const isEven = idx % 2 === 0;
    const rowBg = isEven ? "bg-white" : "bg-slate-50/60";

    if (currentStudentMeetingFilter) {
      const mAtt = st.meeting_attendance_status || "Belum Hadir";
      let attBadge = `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-slate-100 text-slate-600 border border-slate-200">${mAtt}</span>`;
      if (mAtt === "Hadir") {
        attBadge = `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-50 text-emerald-700 border border-emerald-200">Hadir</span>`;
      } else if (mAtt === "Sakit") {
        attBadge = `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-50 text-amber-700 border border-amber-200">Sakit</span>`;
      } else if (mAtt === "Izin") {
        attBadge = `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-sky-50 text-sky-700 border border-sky-200">Izin</span>`;
      } else {
        attBadge = `<span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-rose-50 text-rose-700 border border-rose-200">Belum Hadir</span>`;
      }

      const ts = st.meeting_attendance_timestamp || "-";
      const mtd = st.meeting_attendance_method || "Belum tercatat";
      const qStatus = st.meeting_quiz_status || "Belum Ada Kuis";
      const qScore = st.meeting_quiz_score;
      let quizCellHtml = `<span class="text-slate-400 text-[11px] font-medium">Belum ada kuis</span>`;
      if (qStatus === "Sudah Mengerjakan" && qScore !== null && qScore !== undefined) {
        quizCellHtml = `
          <span class="font-bold text-sm ${qScore < 60 ? "text-rose-600 font-extrabold" : "text-emerald-700 font-extrabold"}">${qScore}</span>
          <span class="text-slate-500 text-[10px] block">${st.meeting_quiz_code || ""}</span>
        `;
      } else if (qStatus === "Belum Mengerjakan") {
        quizCellHtml = `
          <span class="px-2 py-0.5 rounded-md text-[10px] font-bold bg-amber-50 text-amber-800 border border-amber-200">Belum Mengerjakan</span>
          <span class="text-slate-400 text-[10px] block mt-0.5">${st.meeting_quiz_code || ""}</span>
        `;
      }

      return `
        <tr class="${rowBg} hover:bg-blue-50/60 transition border-b border-slate-100">
          <td class="py-2.5 px-3.5 font-mono text-slate-500 font-semibold text-xs whitespace-nowrap">${idx + 1}</td>
          <td class="py-2.5 px-3.5 font-mono font-bold text-slate-900 text-xs whitespace-nowrap">${st.nim}</td>
          <td class="py-2.5 px-3.5 font-bold text-slate-800 text-xs whitespace-nowrap">${st.name}</td>
          <td class="py-2.5 px-3.5 whitespace-nowrap">${attBadge}</td>
          <td class="py-2.5 px-3.5 text-xs whitespace-nowrap">
            <span class="font-mono font-semibold text-slate-700 block">${ts}</span>
            <span class="text-slate-400 text-[10px] block">${mtd}</span>
          </td>
          <td class="py-2.5 px-3.5 font-mono whitespace-nowrap">${quizCellHtml}</td>
        </tr>
      `;
    }

    return `
      <tr class="${rowBg} hover:bg-blue-50/60 transition border-b border-slate-100">
        <td class="py-2.5 px-3.5 font-mono text-slate-500 font-semibold text-xs whitespace-nowrap">${idx + 1}</td>
        <td class="py-2.5 px-3.5 font-mono font-bold text-slate-900 text-xs whitespace-nowrap">${st.nim}</td>
        <td class="py-2.5 px-3.5 font-bold text-slate-800 text-xs whitespace-nowrap">${st.name}</td>
        <td class="py-2.5 px-3.5 font-mono whitespace-nowrap">
          <span class="font-bold ${st.attendance_rate < 75 ? "text-rose-600 font-extrabold" : "text-emerald-600 font-bold"}">${st.attendance_rate}%</span>
          <span class="text-slate-400 font-medium text-[11px] block">(${st.hadir_count}/${st.total_meetings} sesi)</span>
        </td>
        <td class="py-2.5 px-3.5 font-mono whitespace-nowrap">
          <span class="font-bold text-sm ${st.quiz_avg < 60 ? "text-rose-600 font-extrabold" : "text-slate-800 font-bold"}">${st.quiz_avg}</span>
          <span class="text-slate-400 text-[10px] block">Total ${tab6QuizzesHeldCount} Kuis</span>
        </td>
        <td class="py-2.5 px-3.5 whitespace-nowrap">${clusterBadge}</td>
      </tr>
    `;
  }).join("");
}

function filterStudentsTable(query) {
  applyStudentFilter();
}


// ==========================================
// SISTEM SESI PERTEMUAN DOSEN (PER-MEETING)
// ==========================================
let allMeetingsList = [];
let currentActiveMeetingObj = null;

function applyLoadedMeetingSessions(meetings, activeMeeting, options = {}) {
  allMeetingsList = Array.isArray(meetings) ? meetings : [];
  currentActiveMeetingObj = activeMeeting || null;
  if (currentActiveMeetingObj) {
    activeMeetingId = currentActiveMeetingObj.id;
    if (!options.skipQrRefresh && typeof refreshMeetingQrCode === "function") {
      refreshMeetingQrCode(activeMeetingId);
    }
  } else if (allMeetingsList.length > 0) {
    activeMeetingId = allMeetingsList[0].id;
  }

  const select = document.getElementById("dosenMeetingSelect");
  if (select) {
    select.innerHTML = allMeetingsList.map((m) => {
      const isAct = (currentActiveMeetingObj && currentActiveMeetingObj.id === m.id);
      return `<option value="${m.id}" ${isAct ? "selected" : ""}>${formatCleanMeetingOption(m)}</option>`;
    }).join("");
  }

  const headerSelect = document.getElementById("meetingSelect");
  if (headerSelect) {
    headerSelect.innerHTML = allMeetingsList.map((m) => {
      const isAct = (currentActiveMeetingObj && currentActiveMeetingObj.id === m.id);
      return `<option value="${m.id}" ${isAct ? "selected" : ""}>${formatCleanMeetingOption(m)}</option>`;
    }).join("");
  }

  syncStudentMeetingFilterOptions();
  renderSessionBar();
}

async function loadMeetingSessions() {
  try {
    const res = await fetch("/api/course");
    const json = await res.json();
    if (!json.success) return;
    applyLoadedMeetingSessions(json.meetings || [], json.active_meeting || null);
  } catch (err) {
    console.error("Error loading meeting sessions:", err);
  }
}

function renderSessionBar() {
  const headline = document.getElementById("sessionMeetingHeadline");
  const badge = document.getElementById("sessionMeetingBadge");
  const dot = document.getElementById("sessionIndicatorDot");
  const btn = document.getElementById("btnSessionToggle");
  const btnText = document.getElementById("sessionToggleBtnText");
  const icon = document.getElementById("sessionToggleIcon");

  if (!headline || !badge || !btn) return;

  if (currentActiveMeetingObj && currentActiveMeetingObj.status === "active") {
    // Sesi Sedang DIBUKA / AKTIF
    activeMeetingId = currentActiveMeetingObj.id;
    const activeTopic = currentActiveMeetingObj.topic && currentActiveMeetingObj.topic.trim();
    headline.textContent = `Sesi Pertemuan ${currentActiveMeetingObj.meeting_no}${activeTopic ? `: ${activeTopic}` : ""}`;
    badge.textContent = "Sesi Aktif (Berjalan)";
    badge.className = "text-[11px] bg-emerald-500/10 text-emerald-400 px-2.5 py-0.5 rounded font-medium border border-emerald-500/20";
    dot.className = "w-2.5 h-2.5 rounded-full bg-emerald-500 shrink-0";
    
    btn.className = "text-xs font-bold px-3.5 py-2 rounded-lg transition shadow flex items-center space-x-1.5 bg-rose-600 hover:bg-rose-500 text-white";
    btnText.textContent = "Tutup Sesi Presensi";
    icon.setAttribute("data-lucide", "lock");
  } else {
    // Sesi DITUTUP
    const select = document.getElementById("dosenMeetingSelect");
    const chosenId = select ? select.value : 1;
    const chosenMeeting = allMeetingsList.find((m) => m.id == chosenId) || { meeting_no: chosenId, topic: "" };
    const chosenTopic = chosenMeeting.topic && chosenMeeting.topic.trim();
    
    headline.textContent = `Pertemuan ${chosenMeeting.meeting_no}${chosenTopic ? `: ${chosenTopic}` : ""}`;
    badge.textContent = "Sesi Ditutup";
    badge.className = "text-xs bg-amber-500/20 text-amber-400 px-2.5 py-0.5 rounded-full font-bold border border-amber-500/30";
    dot.className = "w-4 h-4 rounded-full bg-slate-500 shrink-0";

    btn.className = "text-xs font-bold px-3.5 py-2 rounded-lg transition shadow flex items-center space-x-1.5 bg-emerald-600 hover:bg-emerald-500 text-white";
    btnText.textContent = `Buka Sesi Presensi P${chosenMeeting.meeting_no}`;
    icon.setAttribute("data-lucide", "unlock");
  }

  safeCreateIcons();
}

async function handleToggleDosenSession() {
  if (currentActiveMeetingObj && currentActiveMeetingObj.status === "active") {
    // Tutup Sesi Aktif
    const ok = await window.showAppConfirm(`Tutup sesi presensi Pertemuan ${currentActiveMeetingObj.meeting_no}? Mahasiswa tidak akan dapat presensi lagi sampai sesi dibuka kembali.`, "Konfirmasi Tutup Presensi", "Ya, Tutup Sesi", "Batal");
    if (!ok) return;
    try {
      const res = await fetch("/api/meetings/close-session", { method: "POST" });
      const json = await res.json();
      currentActiveMeetingObj = null;
      renderSessionBar();
      loadAttendanceTable();
      initDashboard();
      alert("Sesi presensi berhasil ditutup oleh Dosen.");
    } catch (err) {
      alert("Gagal menutup sesi: " + err.message);
    }
  } else {
    // Buka Sesi Yang Dipilih
    const select = document.getElementById("dosenMeetingSelect");
    const targetId = select ? select.value : 5;
    const targetMeeting = allMeetingsList.find((m) => m.id == targetId) || { meeting_no: targetId };
    
    const ok = await window.showAppConfirm(`Buka sesi presensi untuk Pertemuan ${targetMeeting.meeting_no}? Mahasiswa dapat mulai memindai KTM pada sesi ini.`, "Konfirmasi Buka Presensi", "Ya, Buka Sesi", "Batal");
    if (!ok) return;
    try {
      const res = await fetch(`/api/meetings/${targetId}/open`, { method: "POST" });
      const json = await res.json();
      currentActiveMeetingObj = json.active_meeting;
      activeMeetingId = targetId;
      renderSessionBar();
      loadAttendanceTable();
      initDashboard();
      if (typeof refreshMeetingQrCode === "function") refreshMeetingQrCode(activeMeetingId);
      alert(`Sesi Pertemuan ${targetMeeting.meeting_no} berhasil dibuka! Mahasiswa siap dipindai.`);
    } catch (err) {
      alert("Gagal membuka sesi: " + err.message);
    }
  }
}

function onDosenSelectMeeting(meetingId) {
  activeMeetingId = parseInt(meetingId);
  renderSessionBar();
  loadAttendanceTable();
  if (typeof refreshMeetingQrCode === "function") refreshMeetingQrCode(activeMeetingId);
}

// ==========================================
// 6. MULTI-DOSEN & DYNAMIC SKS PERTEMUAN (1-14 & 1-21)
// ==========================================

let activeLecturer = {
  nidn: "2310",
  name: "Satrio Adjie Wicaksono, S.Kom., M.Kom.",
  course: "Manajemen Proyek TI",
  class_code: "07TPLP003",
  sks: 2,
  role: "lecturer",
  avatar_url: ""
};

function isSettingSoundEnabled() {
  try {
    return localStorage.getItem("acad_sound_enabled") !== "false";
  } catch (e) {
    return true;
  }
}

function syncAudioStatusPreferenceUI() {
  const enabled = isSettingSoundEnabled();
  const labelEl = document.getElementById("attendanceAudioStatusLabel");
  const iconEl = document.getElementById("attendanceAudioIcon");
  if (labelEl) {
    labelEl.textContent = enabled ? "Notifikasi Suara Pemindaian Aktif" : "Notifikasi Suara Pemindaian Dimatikan";
  }
  if (iconEl) {
    iconEl.setAttribute("data-lucide", enabled ? "volume-2" : "volume-x");
    iconEl.className = enabled ? "w-4 h-4 text-emerald-600" : "w-4 h-4 text-slate-400";
  }
  if (window.lucide && typeof lucide.createIcons === "function") lucide.createIcons();
}

function openPortalSettingsModal() {
  const modal = document.getElementById("portalSettingsModal");
  const box = document.getElementById("portalSettingsModalBox");
  if (!modal) return;

  const isAdm = window.isPortalAdmin();
  const nidn = isAdm ? (activeLecturer.nidn || "admin") : ((activeLecturer && (activeLecturer.username || activeLecturer.nidn)) || currentDisplayedProfileNidn || "2310");
  const name = isAdm ? (activeLecturer.name || "Administrator Sistem") : ((activeLecturer && activeLecturer.name) || currentDisplayedProfileName || "Dosen Pengampu");
  const prodi = (activeLecturer && activeLecturer.prodi) || "Teknik Informatika S-1";
  const rawCls = (activeLecturer && activeLecturer.class_code) || localStorage.getItem("acad_selected_class") || "-";
  const cls = getClassDisplayCode(findClassMeta(rawCls) || rawCls);

  const avatarEl = document.getElementById("settingsLecturerAvatar");
  if (avatarEl) avatarEl.src = resolveLecturerAvatar(nidn, name);
  const nameEl = document.getElementById("settingsLecturerName");
  if (nameEl) nameEl.textContent = name;
  const metaEl = document.getElementById("settingsLecturerMeta");
  if (metaEl) metaEl.textContent = isAdm ? `Username: ${nidn} • Role: Administrator` : `NIDN: ${nidn} • ${prodi}`;
  const clsEl = document.getElementById("settingsLecturerClass");
  if (clsEl) clsEl.textContent = isAdm ? `Akses Penuh Seluruh Kelas (Aktif: ${cls})` : `Kelas Aktif: ${cls}`;
  const pwHeading = document.getElementById("settingsPasswordHeading");
  if (pwHeading) pwHeading.textContent = isAdm ? "Keamanan Akun Administrator" : "Keamanan Akun Dosen";
  syncAdminRoleVisibility();

  const soundCheck = document.getElementById("settingSoundEnabled");
  if (soundCheck) soundCheck.checked = isSettingSoundEnabled();

  const rightPanelCheck = document.getElementById("settingShowRightPanel");
  const rightPanel = document.getElementById("rightRailPanel");
  if (rightPanelCheck && rightPanel) {
    rightPanelCheck.checked = !rightPanel.classList.contains("hidden");
  }

  const passForm = document.getElementById("settingsChangePasswordForm");
  if (passForm) passForm.reset();
  const feedbackEl = document.getElementById("settingsPasswordFeedback");
  if (feedbackEl) feedbackEl.classList.add("hidden");

  modal.classList.remove("hidden");
  requestAnimationFrame(() => {
    if (box) {
      box.classList.remove("scale-95");
      box.classList.add("scale-100");
    }
  });
  if (!modal.dataset.backdropBound) {
    modal.dataset.backdropBound = "1";
    modal.addEventListener("click", (e) => {
      if (e.target === modal) closePortalSettingsModal();
    });
  }
  if (window.lucide && typeof lucide.createIcons === "function") lucide.createIcons();
}

function closePortalSettingsModal() {
  const modal = document.getElementById("portalSettingsModal");
  const box = document.getElementById("portalSettingsModalBox");
  if (!modal) return;
  if (box) {
    box.classList.add("scale-95");
    box.classList.remove("scale-100");
  }
  setTimeout(() => modal.classList.add("hidden"), 150);
}

function toggleSettingSound(enabled) {
  try {
    localStorage.setItem("acad_sound_enabled", enabled ? "true" : "false");
  } catch (e) {}
  syncAudioStatusPreferenceUI();
  if (enabled) playNotificationSound("success", true);
  showAppToast(enabled ? "Suara notifikasi pemindaian diaktifkan." : "Suara notifikasi pemindaian dimatikan.");
}

function toggleSettingRightPanel(visible) {
  toggleRightPanel(Boolean(visible), true);
  showAppToast(visible ? "Panel Profil & Agenda Kanan ditampilkan." : "Panel Profil & Agenda Kanan disembunyikan.");
}

function updateSettingQuizDuration(minutes) {
  const val = String(minutes || "30");
  try {
    localStorage.setItem("acad_default_quiz_duration", val);
  } catch (e) {}
  const quizDurEl = document.getElementById("quizDurationMinutesInput");
  if (quizDurEl && quizDurEl.value !== val) quizDurEl.value = val;
  showAppToast(`Durasi kuis disetel ke ${val} menit.`);
}

async function submitSettingsPasswordChange(event) {
  if (event) event.preventDefault();
  const oldPass = document.getElementById("settingsOldPassword")?.value?.trim() || "";
  const newPass = document.getElementById("settingsNewPassword")?.value?.trim() || "";
  const confirmPass = document.getElementById("settingsConfirmPassword")?.value?.trim() || "";
  const feedbackEl = document.getElementById("settingsPasswordFeedback");
  const submitBtn = document.getElementById("btnSettingsSavePassword");
  const nidn = (activeLecturer && (activeLecturer.username || activeLecturer.nidn)) || currentDisplayedProfileNidn || "2310";

  const showFeedback = (msg, isError = false) => {
    if (!feedbackEl) return;
    feedbackEl.textContent = msg;
    feedbackEl.className = isError
      ? "rounded-xl p-2.5 text-[11px] font-semibold border bg-rose-50 border-rose-200 text-rose-700"
      : "rounded-xl p-2.5 text-[11px] font-semibold border bg-emerald-50 border-emerald-200 text-emerald-800";
    feedbackEl.classList.remove("hidden");
  };

  if (newPass.length < 6) {
    showFeedback("Kata sandi baru minimal harus terdiri dari 6 karakter.", true);
    return;
  }
  if (newPass !== confirmPass) {
    showFeedback("Konfirmasi kata sandi baru tidak cocok.", true);
    return;
  }

  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.textContent = "Menyimpan...";
  }
  try {
    const res = await fetch("/api/auth/lecturer/change-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nidn, old_password: oldPass, new_password: newPass })
    });
    const json = await res.json();
    if (!res.ok || !json.success) {
      throw new Error(json.detail || json.message || "Gagal memperbarui kata sandi.");
    }
    document.getElementById("settingsChangePasswordForm")?.reset();
    showFeedback(json.message || "Kata sandi berhasil diperbarui.", false);
    showAppToast("Kata sandi akun dosen berhasil diperbarui.");
  } catch (err) {
    showFeedback(err.message || "Gagal memperbarui kata sandi.", true);
  } finally {
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.textContent = "Simpan Kata Sandi";
    }
  }
}

function syncQuizDurationInputFromStorage() {
  const quizDurEl = document.getElementById("quizDurationMinutesInput");
  if (!quizDurEl) return;
  try {
    const saved = localStorage.getItem("acad_default_quiz_duration");
    if (saved) quizDurEl.value = saved;
  } catch (e) {}
}
if (document.readyState === "loading") {
  document.addEventListener("DOMContentLoaded", syncQuizDurationInputFromStorage);
} else {
  syncQuizDurationInputFromStorage();
}

function showGateLoginError(msg) {
  const alertBox = document.getElementById("gateLoginAlert");
  const alertText = document.getElementById("gateLoginAlertText");
  if (alertBox && alertText) {
    alertText.textContent = msg;
    alertBox.classList.remove("hidden");
    if (window.lucide) lucide.createIcons();
  }
}

function toggleGatePasswordVisibility() {
  const input = document.getElementById("gateLecturerPasswordInput");
  const icon = document.getElementById("toggleGatePasswordIcon");
  if (!input) return;
  if (input.type === "password") {
    input.type = "text";
    if (icon) icon.setAttribute("data-lucide", "eye-off");
  } else {
    input.type = "password";
    if (icon) icon.setAttribute("data-lucide", "eye");
  }
  if (window.lucide) lucide.createIcons();
}

function handleGateLoginSubmit(event) {
  if (event) event.preventDefault();
  const nidn = document.getElementById("gateLecturerNidnInput")?.value?.trim();
  const pass = document.getElementById("gateLecturerPasswordInput")?.value?.trim();
  if (!nidn || !pass) {
    showGateLoginError("Mohon masukkan akun NIDN/Email dan kata sandi dosen.");
    return;
  }
  submitGateLoginCredentials(nidn, pass);
}

function showForgotPasswordInfo() {
  const message =
    "Untuk pemulihan atau reset kata sandi akun dosen Universitas Pamulang, silakan hubungi administrator LPTI atau operator Program Studi Anda.";
  if (typeof window.showAppModal === "function") {
    window.showAppModal({
      title: "Pemulihan Kata Sandi",
      subtitle: "Acad Assistant — Universitas Pamulang",
      message,
      icon: "key-round"
    });
  }
}

function showPortalHelpInfo() {
  const message =
    "Masuk menggunakan NIDN / No. Pegawai / Email Dosen terdaftar Universitas Pamulang beserta kata sandi akun Anda.\n\n" +
    "Apabila mengalami kendala akses akun atau penugasan kelas, silakan hubungi administrator LPTI atau operator Program Studi.";
  if (typeof window.showAppModal === "function") {
    window.showAppModal({
      title: "Bantuan Akses Portal",
      subtitle: "Portal Dosen Universitas Pamulang",
      message,
      icon: "help-circle"
    });
  }
}

async function performLecturerLoginRequest(nidnOrEmail, password) {
  const res = await fetch("/api/auth/lecturer/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ nidn_or_email: nidnOrEmail, password: password })
  });
  const json = await res.json();
  if (!res.ok || !json.success || !json.lecturer) {
    throw new Error(json.detail || "NIDN/Email atau Kata sandi dosen salah. Silakan periksa kembali.");
  }
  try {
    localStorage.setItem("acad_lecturer_token", json.token || `LECT-${Date.now()}`);
    localStorage.setItem("acad_active_lecturer", JSON.stringify(json.lecturer));
  } catch (e) {}
  return json.lecturer;
}

async function submitGateLoginCredentials(nidnOrEmail, password) {
  const btn = document.getElementById("gateLoginSubmitBtn");
  const origContent = btn ? btn.innerHTML : "";
  if (btn) {
    btn.disabled = true;
    btn.innerHTML = `<span>Memverifikasi Akun...</span>`;
  }
  const alertBox = document.getElementById("gateLoginAlert");
  if (alertBox) alertBox.classList.add("hidden");
  try {
    const lecturer = await performLecturerLoginRequest(nidnOrEmail, password);
    enterAuthenticatedPortal(lecturer, { promptClassSelection: true });
  } catch (err) {
    showGateLoginError(err.message || "Gagal menghubungi server.");
  } finally {
    if (btn) {
      btn.disabled = false;
      btn.innerHTML = origContent;
      if (window.lucide) lucide.createIcons();
    }
  }
}
function applyLecturerProfile(l) {
  if (!l) return;
  const username = l.username || l.nidn || "2310";
  const role = String(l.role || "lecturer").toLowerCase() === "admin" ? "admin" : "lecturer";
  const canonicalEntry = typeof LECTURER_UNPAM_MAP !== "undefined" ? LECTURER_UNPAM_MAP[username] : null;
  const displayName = l.name || (canonicalEntry && canonicalEntry.name) || "Dosen Pengampu";
  const ownedClasses = Array.isArray(l.classes) ? l.classes : [];
  if (ownedClasses.length > 0) {
    availableClassesList = ownedClasses;
  }

  let savedCls = "";
  try { savedCls = localStorage.getItem("acad_selected_class") || ""; } catch (e) {}
  let preferredClass = ownedClasses[0] ? ownedClasses[0].class_code : "07TPLP003";
  if (ownedClasses.length > 0) {
    const savedMatch = savedCls ? ownedClasses.find(c => c.class_code === savedCls) : null;
    if (savedMatch) {
      preferredClass = savedMatch.class_code;
    } else {
      const primaryMatch = ownedClasses.find(c => !String(c.class_code || "").includes("-")) || ownedClasses.find(c => c.class_code === "07TPLP003");
      if (primaryMatch) preferredClass = primaryMatch.class_code;
      try { localStorage.setItem("acad_selected_class", preferredClass); } catch (e) {}
    }
  }
  const preferredClassObj = ownedClasses.find(c => c.class_code === preferredClass) || ownedClasses[0] || null;

  activeLecturer = {
    nidn: username,
    username: username,
    name: displayName,
    prodi: l.prodi || "Teknik Informatika S-1",
    role: role,
    course: preferredClassObj ? preferredClassObj.course_name : (canonicalEntry && canonicalEntry.course_name ? canonicalEntry.course_name : "Manajemen Proyek Informatika"),
    class_code: preferredClass,
    sks: preferredClassObj ? preferredClassObj.sks : (canonicalEntry && canonicalEntry.sks ? canonicalEntry.sks : 2),
    avatar_url: typeof l.avatar_url === "string" ? l.avatar_url : ""
  };
  syncAdminRoleVisibility();
  if (typeof l.avatar_url === "string") {
    setLecturerAvatarCache(username, l.avatar_url);
    if (canonicalEntry) {
      canonicalEntry.avatar_url = l.avatar_url;
    }
  }
  // Update Header & Siakad Hero Info
  const dispClass = getClassDisplayCode(preferredClassObj || preferredClass);
  const headerName = document.getElementById("headerLecturerName");
  if (headerName) headerName.textContent = displayName;
  const heroName = document.getElementById("heroLecturerName");
  if (heroName) heroName.textContent = displayName;
  const rightName = document.getElementById("rightLecturerName");
  if (rightName) rightName.textContent = displayName;
  const rightNidn = document.getElementById("rightLecturerNidn");
  if (rightNidn) rightNidn.textContent = role === "admin" ? `${username} (Admin)` : username;
  syncLecturerAvatarElements(username, displayName, l.avatar_url);
  const rightSks = document.getElementById("rightLecturerSks");
  if (rightSks) rightSks.textContent = `${activeLecturer.sks} SKS`;
  const rightClass = document.getElementById("rightLecturerClass");
  if (rightClass) rightClass.textContent = dispClass;
  const headerCourse = document.getElementById("headerCourseName");
  if (headerCourse) headerCourse.textContent = activeLecturer.course;
  const headerClass = document.getElementById("headerClassCode");
  if (headerClass) headerClass.textContent = dispClass;
  const sksBadge = document.getElementById("sksBadge");
  if (sksBadge) sksBadge.textContent = `${activeLecturer.sks} SKS (${Number(activeLecturer.sks || 2) * 7} Pertemuan)`;
  // Populate Class Selector and Home Cards with this Lecturer's classes
  const clsSelect = document.getElementById("classSelector");
  if (clsSelect && ownedClasses.length > 0) {
    clsSelect.innerHTML = ownedClasses.map(c => `
      <option value="${c.class_code}" ${c.class_code === preferredClass ? "selected" : ""}>${getClassDisplayCode(c)} (${c.student_count || 30} Mhs)</option>
    `).join("");
  }
  if (ownedClasses.length > 0) {
    renderHomeClassCards(ownedClasses, preferredClass);
  }
  // Populate Meetings based on SKS
  populateDynamicMeetings(activeLecturer.sks);
  if (activeLecturer.class_code) {
    switchActiveClass(activeLecturer.class_code);
  } else {
    initDashboard();
    loadAttendanceTable();
    refreshMeetingQrCode();
  }
}
async function logoutLecturer() {
  const ok = await window.showAppConfirm("Keluar dari sesi portal akademik?", "Konfirmasi Keluar", "Ya, Keluar", "Batal");
  if (!ok) return;
  try {
    const tok = window.getPortalAuthToken();
    if (tok) {
      fetch("/api/auth/logout", {
        method: "POST",
        headers: window.getPortalAuthHeaders()
      }).catch(() => {});
    }
    if (typeof stopAttendanceRealtimeSync === "function") stopAttendanceRealtimeSync();
    if (typeof stopQuizRealtimeSync === "function") stopQuizRealtimeSync();
    if (typeof webcamStream !== "undefined" && webcamStream && typeof toggleWebcam === "function") {
      await toggleWebcam();
    }
    localStorage.removeItem("acad_lecturer_token");
    localStorage.removeItem("acad_active_lecturer");
    localStorage.removeItem("acad_selected_class");
    hasExplicitlySelectedClass = false;
    if (typeof activeLecturer === "object" && activeLecturer) {
      activeLecturer.role = "lecturer";
    }
    syncAdminRoleVisibility();
    currentTab = "dashboard";
  } catch (e) {}

  const classModal = document.getElementById("classSelectionModal");
  if (classModal) classModal.classList.add("hidden");
  if (typeof closeMobileSidebar === "function") closeMobileSidebar();

  const gatePass = document.getElementById("gateLecturerPasswordInput");
  if (gatePass) gatePass.value = "";
  const gateAlert = document.getElementById("gateLoginAlert");
  if (gateAlert) gateAlert.classList.add("hidden");

  showLandingGateView();
}

async function populateDynamicMeetings(sks) {
  try {
    const res = await fetch("/api/course");
    const json = await res.json();
    const meetings = json.meetings || [];
    const select = document.getElementById("meetingSelect");
    const dashSelect = document.getElementById("dashMeetingDetailSelect");
    allMeetingsList = meetings;

    const activeM = meetings.find(m => m.status === 'active') || meetings.find(m => m.id === 8) || meetings[0];
    const defaultId = activeM ? activeM.id : 8;

    const optionsHtml = meetings.map(m => `
      <option value="${m.id}" ${m.id === defaultId ? "selected" : ""}>
        ${formatCleanMeetingOption(m)}
      </option>
    `).join("");

    if (select) select.innerHTML = optionsHtml;
    if (dashSelect) dashSelect.innerHTML = optionsHtml;

    // Load active/default meeting stats
    loadMeetingSpecificStats(defaultId);
  } catch (err) {
    console.error("Error populating meetings:", err);
  }
}

// ==========================================
// 7. STATISTIK PERTEMUAN SPESIFIK (TAB 1)
// ==========================================

async function loadMeetingSpecificStats(meetingId) {
  try {
    const res = await fetch(`/api/meetings/${meetingId}/detailed-stats`);
    const json = await res.json();
    if (!json.success || !json.data) return;
    const d = json.data;
    const m = d.meeting || {};
    const att = d.attendance || {};
    const q = d.quiz || {};

    // Always update the 4 Home Attendance Donut Rings cleanly
    updateAttendanceDonutsFromStats(d);

    // Optional Meeting Metadata fields (guarded cleanly)
    const isToday = m.meeting_no === 8;
    const elBadge = document.getElementById("specMeetingBadge");
    if (elBadge) elBadge.textContent = `Pertemuan ${m.meeting_no} ${isToday ? "(Aktif Hari Ini)" : `(${m.status})`}`;
    const elDate = document.getElementById("specMeetingDate");
    if (elDate) elDate.textContent = `${m.date_str} • Kampus Viktor`;
    const topicEl = document.getElementById("specMeetingTopic");
    if (topicEl) {
      if (m.topic && m.topic.trim()) {
        topicEl.textContent = m.topic;
        topicEl.className = "text-xs font-bold text-slate-900 mt-1 bg-white p-3 rounded-lg border border-slate-200 shadow-xs";
      } else {
        topicEl.innerHTML = '<span class="text-slate-400 italic font-normal">Materi pertemuan belum diisi oleh dosen. Klik tombol <strong>"Isi / Ubah Materi"</strong> di atas untuk menambahkan pokok bahasan.</span>';
        topicEl.className = "text-xs text-slate-500 mt-1 bg-white p-3 rounded-lg border border-dashed border-slate-300 shadow-xs";
      }
    }
    const elRate = document.getElementById("specMeetingRateBadge");
    if (elRate) elRate.textContent = `${att.rate}% Hadir`;

    const total = att.total_students || 32;
    const bH = document.getElementById("specBarHadir"); if (bH) bH.style.width = `${((att.hadir || 0) / total) * 100}%`;
    const bI = document.getElementById("specBarIzin"); if (bI) bI.style.width = `${((att.izin || 0) / total) * 100}%`;
    const bS = document.getElementById("specBarSakit"); if (bS) bS.style.width = `${((att.sakit || 0) / total) * 100}%`;

    const qBadge = document.getElementById("specQuizStatusBadge");
    const qTitle = document.getElementById("specQuizTitle");
    const qSub = document.getElementById("specQuizSubtext");
    const qAvg = document.getElementById("specQuizAvgBadge");
    const qCnt = document.getElementById("specQuizSubmitCount");
    const qWin = document.getElementById("specQuizTopWinner");
    const qScr = document.getElementById("specQuizTopScore");
    if (qBadge || qTitle) {
      if (q.has_quiz) {
        if (qBadge) {
          qBadge.textContent = `Ada Quiz: ${q.quiz_code}`;
          qBadge.className = "text-[10px] bg-blue-100 text-[#1e40af] font-bold px-2.5 py-0.5 rounded-full border border-blue-300";
        }
        if (qTitle) qTitle.textContent = q.title;
        if (qSub) qSub.textContent = `${q.question_count} Butir Soal (Tipe: ${q.quiz_type})`;
        if (qAvg) qAvg.textContent = `Rerata: ${q.class_average} / 100`;
        if (qCnt) qCnt.textContent = q.submissions_count || 0;
        if (q.top_scorer) {
          if (qWin) qWin.textContent = q.top_scorer.name;
          if (qScr) qScr.textContent = `Skor: ${q.top_scorer.score} • ${q.top_scorer.duration}`;
        } else {
          if (qWin) qWin.textContent = "Belum Ada Submit";
          if (qScr) qScr.textContent = "-";
        }
      } else {
        if (qBadge) {
          qBadge.textContent = "Tidak Ada Quiz Sesi Ini";
          qBadge.className = "text-[10px] bg-slate-100 text-slate-600 font-bold px-2.5 py-0.5 rounded-full border border-slate-300";
        }
        if (qTitle) qTitle.textContent = "Belum Ada Kuis Diterbitkan";
        if (qSub) qSub.textContent = "Dosen dapat membuat kuis baru pada Tab Quiz Evaluasi.";
        if (qAvg) qAvg.textContent = "Rerata: -";
        if (qCnt) qCnt.textContent = "0";
        if (qWin) qWin.textContent = "-";
        if (qScr) qScr.textContent = "-";
      }
    }
  } catch (err) {
    console.error("Error loading meeting specific stats:", err);
  }
}

// ==========================================
// 8. PRESENSI ABSENSI 3 MODES (TAB 2)
// ==========================================

function switchAttendanceMode(mode) {
  const qrView = document.getElementById("attendanceSubViewQr");
  const ktmView = document.getElementById("attendanceSubViewKtm");
  const btnQr = document.getElementById("btnModeQr");
  const btnKtm = document.getElementById("btnModeKtm");
  const btnManual = document.getElementById("btnModeManual");

  [btnQr, btnKtm, btnManual].forEach(b => {
    if (b) b.className = "px-3.5 py-1.5 rounded-lg font-semibold transition text-slate-500 hover:text-blue-600 hover:bg-blue-50/60 flex items-center space-x-1.5 cursor-pointer";
  });

  if (mode === "qr") {
    if (qrView) qrView.classList.remove("hidden");
    if (ktmView) ktmView.classList.add("hidden");
    if (btnQr) btnQr.className = "px-3.5 py-1.5 rounded-lg font-bold transition bg-blue-600 text-white shadow-xs flex items-center space-x-1.5 cursor-pointer";
    refreshMeetingQrCode();
  } else if (mode === "ktm") {
    if (qrView) qrView.classList.add("hidden");
    if (ktmView) ktmView.classList.remove("hidden");
    if (btnKtm) btnKtm.className = "px-3.5 py-1.5 rounded-lg font-bold transition bg-blue-600 text-white shadow-xs flex items-center space-x-1.5 cursor-pointer";
  } else if (mode === "manual") {
    if (btnManual) btnManual.className = "px-3.5 py-1.5 rounded-lg font-bold transition bg-blue-600 text-white shadow-xs flex items-center space-x-1.5 cursor-pointer";
    const tblTarget = document.getElementById("attendanceTableTitle") || document.getElementById("attendanceTableBody");
    if (tblTarget) tblTarget.scrollIntoView({ behavior: "smooth" });
  }
  safeCreateIcons();
}

async function refreshMeetingQrCode(targetMeetingId) {
  const mId = targetMeetingId || activeMeetingId || 5;
  try {
    const res = await fetch(`/api/attendance/meeting-qr/${mId}`);
    const json = await res.json();
    if (!json.success) return;
    const token = json.qr_token;
    let url = json.scan_url || `${window.location.origin}/attendance/scan/${token}`;
    if (
      url.includes("localhost") &&
      window.location.hostname !== "localhost" &&
      window.location.hostname !== "127.0.0.1"
    ) {
      url = `${window.location.origin}/attendance/scan/${token}`;
    }
    const mNo = json.meeting_no || mId;
    const isAct = json.status === "active";
    const isQrOpen = Boolean(json.qr_open);

    // Update QR visual only when barcode is explicitly Open (hidden when Closed)
    const qrApi = (isQrOpen && url)
      ? `https://api.qrserver.com/v1/create-qr-code/?size=240x240&data=${encodeURIComponent(url)}`
      : "";
    const projQrApi = (isQrOpen && url)
      ? `https://api.qrserver.com/v1/create-qr-code/?size=350x350&data=${encodeURIComponent(url)}`
      : "";

    const qrImgEl = document.getElementById("meetingQrImg");
    if (qrImgEl) {
      if (isQrOpen && qrApi) qrImgEl.src = qrApi;
      else qrImgEl.removeAttribute("src");
    }

    // Update session label in security box
    const qrSessionMeetingNameEl = document.getElementById("qrSessionMeetingName");
    if (qrSessionMeetingNameEl) {
      qrSessionMeetingNameEl.textContent = `Pertemuan ${mNo} ${isAct ? "(Aktif)" : ""}`;
    }
    const qrSessionStatusBadgeEl = document.getElementById("qrSessionStatusBadge");
    if (qrSessionStatusBadgeEl) {
      if (isAct) {
        qrSessionStatusBadgeEl.className = "px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-300";
        qrSessionStatusBadgeEl.textContent = "Terkunci Sesi Aktif";
      } else {
        qrSessionStatusBadgeEl.className = "px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800 border border-amber-300";
        qrSessionStatusBadgeEl.textContent = "Sesi Tidak Aktif";
      }
    }

    syncGpsGeofenceUi(json);
    syncMeetingQrOpenUi(json);

    // Projector Modal
    const projModalQrImgEl = document.getElementById("projModalQrImg");
    if (projModalQrImgEl) {
      if (isQrOpen && projQrApi) projModalQrImgEl.src = projQrApi;
      else projModalQrImgEl.removeAttribute("src");
    }
    const projModalMeetingInfoEl = document.getElementById("projModalMeetingInfo");
    if (projModalMeetingInfoEl) {
      const rawClsCode = json.class_code || document.getElementById("classSelector")?.value || "07TPLP003";
      const clsCode = getClassDisplayCode(findClassMeta(rawClsCode) || rawClsCode);
      projModalMeetingInfoEl.textContent = `Pertemuan ${mNo} • Kelas ${clsCode} (Universitas Pamulang)`;
    }
  } catch (err) {
    console.error("Error refresh meeting QR:", err);
  }
}

function syncMeetingQrOpenUi(cfg) {
  if (!cfg) return;
  const isQrOpen = Boolean(cfg.qr_open);
  const badgeEl = document.getElementById("qrOpenClosedBadge");
  const imgBoxEl = document.getElementById("meetingQrImgBox");
  const closedCardEl = document.getElementById("meetingQrClosedCard");
  const openDetailsEl = document.getElementById("meetingQrOpenDetails");
  const closedNoticeEl = document.getElementById("meetingQrClosedNotice");
  const toggleBtn = document.getElementById("btnToggleMeetingQrOpen");
  const projBtn = document.getElementById("btnOpenQrProjector");
  const projBadge = document.getElementById("projModalQrOpenBadge");
  const projBox = document.getElementById("projModalQrBox");
  const projClosedCard = document.getElementById("projModalQrClosedCard");
  const projScanInstrEl = document.getElementById("projModalScanInstruction");

  if (badgeEl) {
    if (isQrOpen) {
      badgeEl.className = "px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-300";
      badgeEl.textContent = "Barcode Terbuka";
    } else {
      badgeEl.className = "px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-rose-100 text-rose-800 border border-rose-300";
      badgeEl.textContent = "Barcode Ditutup";
    }
  }
  if (imgBoxEl) imgBoxEl.classList.toggle("hidden", !isQrOpen);
  if (closedCardEl) closedCardEl.classList.toggle("hidden", isQrOpen);
  if (openDetailsEl) openDetailsEl.classList.toggle("hidden", !isQrOpen);
  if (closedNoticeEl) closedNoticeEl.classList.toggle("hidden", isQrOpen);
  if (projBtn) projBtn.classList.toggle("hidden", !isQrOpen);

  if (toggleBtn) {
    if (isQrOpen) {
      toggleBtn.className = "bg-rose-600 hover:bg-rose-700 text-white font-bold px-3 py-1.5 rounded-xl text-xs transition flex items-center space-x-1.5 shadow-2xs cursor-pointer";
      toggleBtn.innerHTML = `<i data-lucide="lock" class="w-3.5 h-3.5"></i><span id="btnToggleMeetingQrText">Close Barcode</span>`;
      toggleBtn.title = "Sembunyikan barcode & tutup absensi scan mahasiswa";
    } else {
      toggleBtn.className = "bg-emerald-600 hover:bg-emerald-700 text-white font-bold px-3 py-1.5 rounded-xl text-xs transition flex items-center space-x-1.5 shadow-2xs cursor-pointer";
      toggleBtn.innerHTML = `<i data-lucide="unlock" class="w-3.5 h-3.5"></i><span id="btnToggleMeetingQrText">Open Barcode</span>`;
      toggleBtn.title = "Tampilkan barcode & buka absensi scan mahasiswa";
    }
    if (window.lucide && typeof lucide.createIcons === "function") lucide.createIcons();
  }
  if (projBadge) {
    if (isQrOpen) {
      projBadge.className = "text-xs bg-emerald-50 text-emerald-700 font-bold px-3 py-1 rounded-full uppercase border border-emerald-200";
      projBadge.textContent = "Barcode Terbuka";
    } else {
      projBadge.className = "text-xs bg-rose-50 text-rose-700 font-bold px-3 py-1 rounded-full uppercase border border-rose-200";
      projBadge.textContent = "Barcode Ditutup";
    }
  }
  if (projBox) projBox.classList.toggle("hidden", !isQrOpen);
  if (projClosedCard) projClosedCard.classList.toggle("hidden", isQrOpen);
  if (projScanInstrEl) projScanInstrEl.classList.toggle("hidden", !isQrOpen);
}

async function toggleMeetingQrOpenClose() {
  const mId = activeMeetingId || 1;
  const toggleBtn = document.getElementById("btnToggleMeetingQrOpen");
  if (toggleBtn) toggleBtn.disabled = true;
  try {
    const res = await fetch(`/api/attendance/meeting-qr/${mId}/toggle`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({})
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || !json.success) {
      if (res.status === 404) {
        throw new Error("Rute API server versi lama belum dimuat ulang (404). Tutup lalu jalankan ulang server aplikasi agar pembaruan aktif.");
      }
      throw new Error(json.detail || json.message || "Gagal mengubah status barcode.");
    }
    syncMeetingQrOpenUi(json);
    await refreshMeetingQrCode(mId);
    if (typeof showAppToast === "function") {
      showAppToast(json.message || (json.qr_open ? "Barcode QR dibuka dan ditampilkan." : "Barcode QR ditutup dan disembunyikan."));
    }
  } catch (err) {
    if (window.showAppAlert) {
      window.showAppAlert("Gagal mengubah status barcode QR: " + err.message, "Kendala Presensi QR", "error");
    } else {
      alert("Gagal mengubah status barcode QR: " + err.message);
    }
  } finally {
    const btnNow = document.getElementById("btnToggleMeetingQrOpen");
    if (btnNow) btnNow.disabled = false;
  }
}

const UNPAM_CAMPUS_GPS_PRESETS = {
  viktor: { lat: -6.346240, lng: 106.691720, radius: 400, label: "UNPAM Kampus 2 Viktor" },
  pusat: { lat: -6.346850, lng: 106.742550, radius: 400, label: "UNPAM Kampus 1 Pusat (Surya Kencana)" },
  witana: { lat: -6.350800, lng: 106.735500, radius: 400, label: "UNPAM Kampus 3 Witana Harja" },
  serang: { lat: -6.133500, lng: 106.243000, radius: 400, label: "UNPAM Kampus 4 Serang" }
};

async function applyUnpamCampusPreset(campusKey) {
  const preset = UNPAM_CAMPUS_GPS_PRESETS[campusKey];
  if (!preset) return;
  const cbEl = document.getElementById("gpsRequiredCheckbox");
  if (cbEl) cbEl.checked = true;
  const latEl = document.getElementById("gpsLatInput");
  if (latEl) latEl.value = preset.lat.toFixed(6);
  const lngEl = document.getElementById("gpsLngInput");
  if (lngEl) lngEl.value = preset.lng.toFixed(6);
  const radEl = document.getElementById("gpsRadiusSelect");
  if (radEl) radEl.value = String(preset.radius);
  const lblEl = document.getElementById("gpsLabelInput");
  if (lblEl) lblEl.value = preset.label;
  await saveClassroomGpsConfig({
    lat: preset.lat,
    lng: preset.lng,
    radius: preset.radius,
    label: preset.label
  });
}

function syncGpsGeofenceUi(cfg) {
  if (!cfg) return;
  const gpsRequired = cfg.gps_required !== undefined ? Boolean(cfg.gps_required) : true;
  const hasCoords = cfg.gps_lat !== null && cfg.gps_lat !== undefined && cfg.gps_lng !== null && cfg.gps_lng !== undefined;
  const radiusM = parseInt(cfg.gps_radius_m || 150, 10);

  const cbEl = document.getElementById("gpsRequiredCheckbox");
  if (cbEl) cbEl.checked = gpsRequired;
  const latEl = document.getElementById("gpsLatInput");
  if (latEl) latEl.value = hasCoords ? Number(cfg.gps_lat).toFixed(6) : "";
  const lngEl = document.getElementById("gpsLngInput");
  if (lngEl) lngEl.value = hasCoords ? Number(cfg.gps_lng).toFixed(6) : "";
  const radEl = document.getElementById("gpsRadiusSelect");
  if (radEl) {
    radEl.value = String(radiusM);
  }
  const lblEl = document.getElementById("gpsLabelInput");
  if (lblEl) lblEl.value = cfg.gps_label || "";

  const activeTextEl = document.getElementById("gpsActiveLocationText");
  if (activeTextEl) {
    if (hasCoords) {
      const cleanLabel = String(cfg.gps_label || "").replace(/\s*\(Radius\s+\d+\s*m\)/gi, "").trim();
      activeTextEl.textContent = cleanLabel || "Lokasi Perangkat Dosen";
    } else {
      activeTextEl.textContent = gpsRequired ? "Belum dipilih (bebas titik kampus)" : "GPS Nonaktif";
    }
  }

  Object.entries(UNPAM_CAMPUS_GPS_PRESETS).forEach(([k, p]) => {
    const btn = document.getElementById(`gpsPresetBtn_${k}`);
    if (!btn) return;
    const isMatched = hasCoords && Math.abs(Number(cfg.gps_lat) - p.lat) < 0.001 && Math.abs(Number(cfg.gps_lng) - p.lng) < 0.001;
    btn.className = isMatched
      ? "px-2.5 py-1.5 rounded-lg bg-blue-600 text-white border border-blue-600 text-[11px] font-bold transition cursor-pointer shadow-2xs"
      : "px-2.5 py-1.5 rounded-lg bg-white hover:bg-blue-50 text-slate-700 border border-slate-200 text-[11px] font-semibold transition cursor-pointer";
  });

  const pillEl = document.getElementById("gpsGeofenceStatusPill");
  if (pillEl) {
    if (!gpsRequired) {
      pillEl.className = "px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 text-amber-800 border border-amber-200";
      pillEl.textContent = "GPS Nonaktif";
    } else if (hasCoords) {
      pillEl.className = "px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-emerald-100 text-emerald-800 border border-emerald-200";
      pillEl.textContent = "Lokasi Terkunci";
    } else {
      pillEl.className = "px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-blue-100 text-blue-800 border border-blue-200";
      pillEl.textContent = "GPS Aktif";
    }
  }

  const projNote = document.getElementById("projModalSecurityNote");
  if (projNote) {
    if (!gpsRequired) {
      projNote.textContent = "Syarat Presensi: Foto Kartu KTM Fisik + Input NIM";
    } else if (hasCoords) {
      projNote.textContent = `Syarat Presensi: Wajib Aktifkan GPS (Radius Maks. ${radiusM} m) + Foto KTM Fisik`;
    } else {
      projNote.textContent = "Syarat Presensi: Wajib Aktifkan GPS Perangkat + Foto KTM Fisik";
    }
  }
}

function setGpsConfigFeedback(message, isError = false) {
  const fb = document.getElementById("gpsConfigFeedback");
  if (!fb) return;
  fb.textContent = message;
  fb.className = isError
    ? "text-[11px] font-semibold text-rose-600"
    : "text-[11px] font-semibold text-emerald-700";
  fb.classList.remove("hidden");
  clearTimeout(window.__gpsFbTimer);
  window.__gpsFbTimer = setTimeout(() => fb.classList.add("hidden"), 4500);
}

async function saveClassroomGpsConfig(overrideCoords = null) {
  const mId = activeMeetingId || 1;
  const gpsRequired = Boolean(document.getElementById("gpsRequiredCheckbox")?.checked ?? true);
  const rawLat = overrideCoords && Object.prototype.hasOwnProperty.call(overrideCoords, "lat")
    ? overrideCoords.lat
    : document.getElementById("gpsLatInput")?.value.trim();
  const rawLng = overrideCoords && Object.prototype.hasOwnProperty.call(overrideCoords, "lng")
    ? overrideCoords.lng
    : document.getElementById("gpsLngInput")?.value.trim();
  const radiusM = overrideCoords && overrideCoords.radius
    ? parseInt(overrideCoords.radius, 10)
    : parseInt(document.getElementById("gpsRadiusSelect")?.value || "150", 10);
  const gpsLabel = (overrideCoords && overrideCoords.label !== undefined
    ? String(overrideCoords.label)
    : (document.getElementById("gpsLabelInput")?.value || "")).trim();

  let parsedLat = null;
  let parsedLng = null;
  if (rawLat !== "" && rawLat !== null && rawLat !== undefined && rawLng !== "" && rawLng !== null && rawLng !== undefined) {
    parsedLat = parseFloat(rawLat);
    parsedLng = parseFloat(rawLng);
    if (Number.isNaN(parsedLat) || Number.isNaN(parsedLng)) {
      setGpsConfigFeedback("Koordinat Latitude/Longitude harus berupa angka desimal.", true);
      return;
    }
  } else if ((rawLat && !rawLng) || (!rawLat && rawLng)) {
    setGpsConfigFeedback("Isi kedua kolom Latitude dan Longitude secara berpasangan.", true);
    return;
  }

  try {
    const res = await fetch(`/api/attendance/meeting-gps/${mId}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        gps_required: gpsRequired,
        gps_lat: parsedLat,
        gps_lng: parsedLng,
        gps_radius_m: radiusM,
        gps_label: gpsLabel,
      }),
    });
    const json = await res.json();
    if (!res.ok || !json.success) {
      setGpsConfigFeedback(json?.detail || "Gagal menyimpan aturan GPS.", true);
      return;
    }
    syncGpsGeofenceUi(json.meeting);
    setGpsConfigFeedback(
      parsedLat !== null
        ? `Lokasi kelas terkunci (${parsedLat.toFixed(5)}, ${parsedLng.toFixed(5)}, radius ${json.meeting?.gps_radius_m || radiusM} m).`
        : (gpsRequired ? "Aturan wajib GPS perangkat diaktifkan." : "Kewajiban GPS dinonaktifkan untuk sesi ini.")
    );
  } catch (err) {
    setGpsConfigFeedback(`Koneksi gagal: ${err.message}`, true);
  }
}

function toggleGpsRequirement() {
  saveClassroomGpsConfig();
}

function clearClassroomGpsCoords() {
  const latEl = document.getElementById("gpsLatInput");
  const lngEl = document.getElementById("gpsLngInput");
  if (latEl) latEl.value = "";
  if (lngEl) lngEl.value = "";
  saveClassroomGpsConfig({ lat: null, lng: null });
}

function captureAndSaveClassroomGps() {
  if (!navigator.geolocation) {
    setGpsConfigFeedback("Browser ini tidak mendukung Geolocation GPS.", true);
    return;
  }
  const btn = document.getElementById("btnCaptureClassGps");
  const origHtml = btn ? btn.innerHTML : "";
  if (btn) {
    btn.disabled = true;
    btn.textContent = "Mendeteksi GPS...";
  }
  navigator.geolocation.getCurrentPosition(
    async (pos) => {
      const cbEl = document.getElementById("gpsRequiredCheckbox");
      if (cbEl) cbEl.checked = true;
      const lat = Number(pos.coords.latitude.toFixed(6));
      const lng = Number(pos.coords.longitude.toFixed(6));
      await saveClassroomGpsConfig({ lat, lng, radius: 150, label: "Lokasi Perangkat Dosen" });
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = origHtml;
        if (window.lucide) lucide.createIcons();
      }
    },
    (err) => {
      const msg = err.code === 1
        ? "Izin lokasi browser ditolak. Izinkan akses lokasi lalu coba lagi."
        : "Gagal memperoleh koordinat GPS perangkat. Pastikan layanan lokasi aktif atau isi koordinat manual.";
      setGpsConfigFeedback(msg, true);
      if (btn) {
        btn.disabled = false;
        btn.innerHTML = origHtml;
        if (window.lucide) lucide.createIcons();
      }
    },
    { enableHighAccuracy: true, timeout: 12000, maximumAge: 0 }
  );
}

function openQrProjectorModal() {
  const m = document.getElementById("qrProjectorModal");
  if (m) m.classList.remove("hidden");
  safeCreateIcons();
}

function closeQrProjectorModal() {
  const m = document.getElementById("qrProjectorModal");
  if (m) m.classList.add("hidden");
}

async function updateStudentAttendanceManual(nim, newStatus) {
  try {
    const res = await fetch("/api/attendance/manual-update", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ meeting_id: activeMeetingId, student_nim: nim, status: newStatus })
    });
    const json = await res.json();
    if (json.success) {
      loadAttendanceTable();
      loadMeetingSpecificStats(activeMeetingId);
      initDashboard();
    }
  } catch (err) {
    alert("Gagal mengubah presensi manual: " + err.message);
  }
}

// Canonical unified attendance table loader
async function loadAttendanceTable() {
  try {
    const res = await fetch(`/api/attendance/${activeMeetingId}`);
    const json = await res.json();
    if (!json.success) return;
    const records = json.records || json.attendance || [];
    const nextRosterMap = {};
    records.forEach((r) => {
      if (r && r.nim) {
        nextRosterMap[String(r.nim).trim()] = {
          nim: String(r.nim).trim(),
          name: r.name || "",
          status: r.status || "Belum Hadir",
          timestamp: r.timestamp || "",
          method: r.method || ""
        };
      }
    });
    activeRosterByNim = nextRosterMap;
    const hadirCount = records.filter(r => r.status === "Hadir").length;

    // Update Counter Badges
    const badge = document.getElementById("attendanceSummaryBadge");
    if (badge) badge.textContent = `Hadir: ${hadirCount} / ${records.length}`;
    const qrBadge = document.getElementById("qrAttendanceCounterBadge");
    if (qrBadge) qrBadge.textContent = `Presensi Masuk: ${hadirCount} / ${records.length} Mahasiswa`;
    const qrText = document.getElementById("qrAttendanceCounterText");
    if (qrText) qrText.textContent = `Presensi Masuk: ${hadirCount} / ${records.length} Mahasiswa`;

    // Pre-fill persistent verified student card if missing
    if (!lastVerifiedStudent && records.length > 0) {
      const attendees = records.filter(r => r.status === "Hadir" && r.timestamp);
      if (attendees.length > 0) {
        populateVerifiedAttendanceCard(attendees[attendees.length - 1]);
      }
    }

    // Populate universal resetStudentSelector dropdown
    const resetSel = document.getElementById("resetStudentSelector");
    if (resetSel && records.length > 0) {
      const currentVal = resetSel.value;
      resetSel.innerHTML = records.map((st) => `
        <option value="${st.nim}">${st.name}</option>
      `).join("");
      if (currentVal && Array.from(resetSel.options).some(o => o.value === currentVal)) {
        resetSel.value = currentVal;
      }
    }

    const tbody = document.getElementById("attendanceTableBody");
    if (!tbody) return;
    tbody.innerHTML = records.map((r, idx) => {
      let statusColor = "bg-slate-100 text-slate-700 font-semibold border border-slate-200 whitespace-nowrap";
      if (r.status === "Hadir") statusColor = "bg-emerald-50 text-emerald-800 font-bold border border-emerald-300 whitespace-nowrap";
      else if (r.status === "Izin") statusColor = "bg-blue-50 text-blue-800 font-bold border border-blue-300 whitespace-nowrap";
      else if (r.status === "Sakit") statusColor = "bg-amber-50 text-amber-800 font-bold border border-amber-300 whitespace-nowrap";
      else if (r.status === "Absen" || r.status === "Alpa") statusColor = "bg-rose-50 text-rose-800 font-bold border border-rose-300 whitespace-nowrap";
      else if (r.status === "Belum Hadir") statusColor = "bg-slate-100 text-slate-600 font-medium border border-slate-200 whitespace-nowrap";
      const isEven = idx % 2 === 0;
      const rowBg = isEven ? "bg-white" : "bg-slate-50/50";
      return `
        <tr class="${rowBg} hover:bg-blue-50/40 transition border-b border-slate-100">
          <td class="py-2.5 px-3.5 font-mono text-slate-600 font-medium text-xs whitespace-nowrap">${idx + 1}</td>
          <td class="py-2.5 px-3.5 font-mono font-bold text-slate-900 text-xs whitespace-nowrap">${r.nim}</td>
          <td class="py-2.5 px-3.5 font-bold text-slate-900 text-xs whitespace-nowrap">${r.name}</td>
          <td class="py-2.5 px-3.5 whitespace-nowrap">
            <span class="inline-flex items-center px-2.5 py-1 rounded-full text-[11px] font-semibold whitespace-nowrap ${statusColor}">
              ${r.status === 'Hadir' ? '<span class="w-1.5 h-1.5 rounded-full bg-emerald-500 mr-1.5"></span>' : ''}
              ${r.status}
            </span>
          </td>
          <td class="py-2.5 px-3.5 font-mono text-slate-600 text-xs whitespace-nowrap">${r.timestamp || "-"}</td>
          <td class="py-2.5 px-3.5 text-slate-500 text-xs whitespace-nowrap">${r.method || "-"}</td>
          <td class="py-2.5 px-3.5 text-right whitespace-nowrap">
            <div class="inline-flex items-center justify-end whitespace-nowrap">
              <select onchange="updateStudentAttendanceManual('${r.nim}', this.value)"
                class="text-xs font-semibold rounded-xl px-2.5 py-1 border transition shadow-2xs focus:outline-hidden cursor-pointer whitespace-nowrap ${
                  r.status === 'Hadir'
                    ? 'bg-emerald-50 text-emerald-800 border-emerald-300 hover:bg-emerald-100'
                    : r.status === 'Izin'
                    ? 'bg-blue-50 text-blue-800 border-blue-300 hover:bg-blue-100'
                    : r.status === 'Sakit'
                    ? 'bg-amber-50 text-amber-800 border-amber-300 hover:bg-amber-100'
                    : r.status === 'Absen' || r.status === 'Alpa'
                    ? 'bg-rose-50 text-rose-800 border-rose-300 hover:bg-rose-100'
                    : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                }">
                <option value="Hadir" ${r.status === 'Hadir' ? 'selected' : ''}>Hadir</option>
                <option value="Izin" ${r.status === 'Izin' ? 'selected' : ''}>Izin</option>
                <option value="Sakit" ${r.status === 'Sakit' ? 'selected' : ''}>Sakit</option>
                <option value="Absen" ${r.status === 'Absen' || r.status === 'Alpa' ? 'selected' : ''}>Absen</option>
                <option value="Belum Hadir" ${r.status === 'Belum Hadir' ? 'selected' : ''}>Belum Hadir</option>
              </select>
            </div>
          </td>
        </tr>
      `;
    }).join("");

  } catch (err) {
    console.error("Error loading attendance table:", err);
  }
}

// ==========================================
// 9. QUIZ LEADERBOARD & HISTORY GAME (TAB 3)
// ==========================================

function updateTotalQuestionsSummary() {
  const pgEl = document.getElementById("quizPgCountInput");
  const esEl = document.getElementById("quizEssayCountInput");
  const sumEl = document.getElementById("quizTotalSummaryBadge");
  if (!pgEl || !esEl || !sumEl) return;
  const pg = parseInt(pgEl.value) || 0;
  const es = parseInt(esEl.value) || 0;
  sumEl.textContent = `Total: ${pg + es} Soal (${pg} PG + ${es} Essay)`;
}

async function loadQuizLeaderboard(quizId, isSilent = false) {
  try {
    const res = await fetch(`/api/quizzes/${quizId}/leaderboard`);
    const json = await res.json();
    if (!json.success) return;
    const lb = json.leaderboard || [];

    const tbody = document.getElementById("quizLeaderboardTableBody");
    if (!tbody) return;

    if (lb.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" class="py-6 text-center text-slate-400 italic">Belum ada mahasiswa yang mengumpulkan kuis ini.</td></tr>`;
      return;
    }

    const newHtml = lb.map((s, idx) => {
      let medal = `<span class="font-mono text-slate-400 font-bold">#${s.rank}</span>`;
      if (s.rank === 1) medal = `<span class="px-2 py-0.5 rounded-full text-xs font-bold bg-amber-100 text-amber-800 border border-amber-300">1 (Juara)</span>`;
      else if (s.rank === 2) medal = `<span class="px-2 py-0.5 rounded-full text-xs font-bold bg-slate-100 text-slate-700 border border-slate-300">2</span>`;
      else if (s.rank === 3) medal = `<span class="px-2 py-0.5 rounded-full text-xs font-bold bg-amber-50 text-amber-900 border border-amber-200">3</span>`;

      const isEven = idx % 2 === 0;
      const rowBg = isEven ? "bg-white" : "bg-slate-50/60";

      return `
        <tr class="${rowBg} hover:bg-blue-50/50 transition border-b border-slate-100">
          <td class="py-2.5 px-3 font-mono">${medal}</td>
          <td class="py-2.5 px-3 font-mono font-bold text-slate-900">${s.nim}</td>
          <td class="py-2.5 px-3 font-semibold text-slate-800">${s.name}</td>
          <td class="py-2.5 px-3 font-mono font-extrabold text-emerald-700 text-sm">${s.score}</td>
          <td class="py-2.5 px-3 font-mono text-slate-700 font-bold bg-slate-100 px-2 rounded border border-slate-200">${s.duration_formatted}</td>
          <td class="py-2.5 px-3 text-slate-500 text-[11px]">PG: ${s.score_pg} • Essay: ${s.score_essay}</td>
          <td class="py-2.5 px-3 text-right font-mono text-slate-400 text-[11px]">${s.submitted_at}</td>
        </tr>
      `;
    }).join("");

    if (tbody.innerHTML !== newHtml) {
      tbody.innerHTML = newHtml;
    }

    // Update activeQuizSelector text count if changed
    const sel = document.getElementById("activeQuizSelector");
    if (sel) {
      const opt = sel.querySelector(`option[value="${quizId}"]`);
      if (opt && !opt.textContent.includes(`(${lb.length} Jawaban)`)) {
        const textParts = opt.textContent.split("(");
        if (textParts.length > 0) {
          opt.textContent = `${textParts[0].trim()} (${lb.length} Jawaban)`;
        }
      }
    }
  } catch (err) {
    if (!isSilent) console.error("Error loading quiz leaderboard:", err);
  }
}

async function loadQuizHistory() {
  try {
    const res = await fetch("/api/quizzes/history");
    const json = await res.json();
    if (!json.success) return;
    const hist = json.history || [];

    // Also populate activeQuizSelector with history options
    const selector = document.getElementById("activeQuizSelector");
    if (selector && hist.length > 0) {
      selector.innerHTML = hist.map(q => `
        <option value="${q.quiz_id}" ${q.quiz_id === 13 ? "selected" : ""}>
          ${q.quiz_code} (P${q.meeting_no}): ${q.title} (${q.total_submissions} Mhs)
        </option>
      `).join("");
      // Load leaderboard for selected quiz
      loadQuizLeaderboard(selector.value || hist[0].quiz_id);
    }

    const badge = document.getElementById("quizHistoryCountBadge");
    if (badge) {
      badge.textContent = `Total Riwayat: ${hist.length} Paket`;
    }

    const tbody = document.getElementById("quizHistoryTableBody");
    if (!tbody) return;
    tbody.innerHTML = hist.map(h => {
      const winner = h.top_scorer ? `${h.top_scorer.name} (${h.top_scorer.score} • ${h.top_scorer.duration_formatted})` : `<span class="text-slate-400 font-normal">-</span>`;
      const isActive = Boolean(h.is_active);
      return `
        <tr class="${h.meeting_no % 2 === 0 ? 'bg-white' : 'bg-slate-50/60'} hover:bg-blue-50/50 transition border-b border-slate-100">
          <td class="py-2.5 px-3 font-mono font-bold text-slate-900">${h.quiz_code}</td>
          <td class="py-2.5 px-3 font-semibold text-slate-800">
            <div>P${h.meeting_no}: ${h.title}</div>
            <div class="text-[11px] text-slate-400 font-normal">${h.date_str}</div>
          </td>
          <td class="py-2.5 px-3 font-mono text-slate-600 text-[11px]">${h.question_count} Soal (${h.quiz_type})</td>
          <td class="py-2.5 px-3 font-semibold text-slate-900">${h.total_submissions} / 32 Mhs</td>
          <td class="py-2.5 px-3 font-medium text-emerald-700 text-xs">${winner}</td>
          <td class="py-2.5 px-3 font-mono font-bold text-slate-800">${h.class_average}%</td>
          <td class="py-2.5 px-3">
            <span class="px-2.5 py-0.5 rounded-full text-[10px] font-bold ${isActive ? 'bg-emerald-50 text-emerald-700 border border-emerald-200' : 'bg-slate-100 text-slate-600 border border-slate-200'}">
              ${isActive ? 'Sedang Berlangsung' : 'Ditutup'}
            </span>
          </td>
          <td class="py-2.5 px-3 text-right">
            <div class="flex items-center justify-end space-x-1.5">
              <button onclick="toggleQuizFromHistory(${h.quiz_id})" 
                class="text-xs px-2.5 py-1 rounded-lg transition font-semibold flex items-center space-x-1 shadow-2xs cursor-pointer ${isActive ? 'bg-rose-50 hover:bg-rose-100 text-rose-700 border border-rose-300' : 'bg-emerald-50 hover:bg-emerald-100 text-emerald-700 border border-emerald-300'}"
                title="${isActive ? 'Tutup sesi kuis ini agar mahasiswa tidak dapat masuk' : 'Buka kembali sesi kuis ini'}">
                <i data-lucide="${isActive ? 'lock' : 'unlock'}" class="w-3 h-3"></i>
                <span>${isActive ? 'Tutup' : 'Buka'}</span>
              </button>
              <button onclick="loadLeaderboardFromHistory(${h.quiz_id})" 
                class="text-xs bg-blue-600 hover:bg-blue-700 text-white font-semibold px-2.5 py-1 rounded-lg transition shadow-2xs flex items-center space-x-1 cursor-pointer"
                title="Lihat papan peringkat dan analisis nilai">
                <i data-lucide="bar-chart-2" class="w-3 h-3"></i>
                <span>Peringkat</span>
              </button>
            </div>
          </td>
        </tr>
      `;
    }).join("");
    safeCreateIcons();

  } catch (err) {
    console.error("Error loading quiz history:", err);
  }
}


async function toggleQuizFromHistory(quizId) {
  const ok = await window.showAppConfirm("Ubah status aktif sesi kuis ini?", "Konfirmasi Status Kuis", "Ya, Ubah Status", "Batal");
  if (!ok) return;
  try {
    const res = await fetch(`/api/quizzes/${quizId}/toggle-status`, { method: "POST" });
    const json = await res.json();
    if (json.success) {
      await window.showAppAlert(json.message || "Status kuis berhasil diubah.", "Status Kuis", "success");
      await loadQuizHistory();
      if (typeof loadQuizzesList === "function") await loadQuizzesList();
      safeCreateIcons();
    } else {
      window.showAppAlert("Gagal mengubah status kuis: " + (json.detail || "Terjadi kendala."), "Kendala Operasi", "error");
    }
  } catch (err) {
    window.showAppAlert("Gagal menghubungi server: " + err.message, "Kesalahan Jaringan", "error");
  }
}

async function closeAllActiveQuizzes() {
  const ok = await window.showAppConfirm("Tutup seluruh sesi kuis yang sedang aktif saat ini? Mahasiswa tidak akan dapat mengakses kuis yang telah ditutup.", "Konfirmasi Tutup Semua Kuis", "Ya, Tutup Semua Kuis", "Batal");
  if (!ok) {
    return;
  }
  try {
    const res = await fetch("/api/quizzes/close-all", { method: "POST" });
    const json = await res.json();
    if (json.success) {
      alert(json.message);
      await loadQuizHistory();
      if (typeof loadQuizzesList === "function") await loadQuizzesList();
      safeCreateIcons();
    } else {
      alert("Gagal menutup kuis: " + (json.detail || "Terjadi kendala."));
    }
  } catch (err) {
    alert("Gagal menghubungi server: " + err.message);
  }
}

function loadLeaderboardFromHistory(quizId) {
  const sel = document.getElementById("activeQuizSelector");
  if (sel) sel.value = quizId;
  loadQuizLeaderboard(quizId);
  document.getElementById("activeQuizSelector").scrollIntoView({ behavior: "smooth" });
}

// Hook into initial page load
window.addEventListener("DOMContentLoaded", () => {
  populateDynamicMeetings(2);
  loadQuizHistory();
  refreshMeetingQrCode();
});



// ==========================================
// 4. SILABUS & RPS PERKULIAHAN (FITUR 4)
// ==========================================

let syllabusMatrixData = [];
let currentSelectedRpsMeeting = null;

async function loadSyllabusRps() {
  try {
    const classCode = document.getElementById("classSelector") ? document.getElementById("classSelector").value : "07TPLP003";
    const res = await fetch(`/api/syllabus?class_code=${encodeURIComponent(classCode)}`);
    const json = await res.json();
    if (!json.success || !json.data) return;

    const data = json.data;
    syllabusMatrixData = data.matrix || [];

    // 1. Update Summary KPIs
    if (document.getElementById("rpsTotalMeetingsText")) {
      document.getElementById("rpsTotalMeetingsText").textContent = data.summary.total_meetings;
    }
    if (document.getElementById("rpsProgressPctText")) {
      document.getElementById("rpsProgressPctText").textContent = data.summary.progress_percentage + "%";
    }
    if (document.getElementById("rpsCompletedCountText")) {
      document.getElementById("rpsCompletedCountText").textContent = `(${data.summary.completed_meetings}/${data.summary.total_meetings} Sesi)`;
    }
    if (document.getElementById("rpsUpcomingCountText")) {
      document.getElementById("rpsUpcomingCountText").textContent = data.summary.upcoming_meetings;
    }
    if (document.getElementById("rpsSksBadge")) {
      document.getElementById("rpsSksBadge").textContent = `${data.course.sks} SKS (${data.summary.total_meetings} Pertemuan)`;
    }

    // 2. Render Table Matrix
    const tbody = document.getElementById("rpsMatrixTableBody");
    if (tbody) {
      if (syllabusMatrixData.length === 0) {
        tbody.innerHTML = `<tr><td colspan="9" class="py-6 text-center text-slate-400">Belum ada silabus untuk kelas ini.</td></tr>`;
      } else {
        tbody.innerHTML = syllabusMatrixData.map((m) => {
          let badgeClass = "bg-slate-100 text-slate-600 border border-slate-200";
          let statusLabel = "Mendatang";
          if (m.status === "completed") {
            badgeClass = "bg-emerald-50 text-emerald-800 border border-emerald-300";
            statusLabel = "Selesai";
          } else if (m.status === "active") {
            badgeClass = "bg-blue-50 text-[#1e40af] border border-blue-300 font-bold";
            statusLabel = "Aktif (Pekan Ini)";
          }

          const quizBadge = m.has_quiz 
            ? '<span class="inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold bg-amber-50 text-amber-800 border border-amber-300">Ada Quiz</span>'
            : '<span class="text-slate-400 text-[10px]">-</span>';

          return `
            <tr class="hover:bg-blue-50/40 transition cursor-pointer" onclick="selectSyllabusMeeting(${m.meeting_no})">
              <td class="py-3 px-3 font-mono font-bold text-[#1e40af]">P${m.meeting_no}</td>
              <td class="py-3 px-3 font-mono text-[11px] text-slate-600 whitespace-nowrap">${m.date_str}</td>
              <td class="py-3 px-3 max-w-[220px]">
                <p class="font-medium text-slate-800 text-[11px] leading-snug line-clamp-2">${m.sub_cpmk}</p>
              </td>
              <td class="py-3 px-3 font-semibold text-slate-900">${m.topic}</td>
              <td class="py-3 px-3 text-[11px] text-slate-600">${m.metode}</td>
              <td class="py-3 px-3">
                <span class="inline-flex items-center space-x-1 font-mono text-[10px] text-slate-500 bg-slate-50 px-2 py-0.5 rounded border border-slate-200">
                  <i data-lucide="file-text" class="w-3 h-3 text-[#1e40af]"></i>
                  <span>${m.modul_filename || "Modul.pdf"}</span>
                </span>
              </td>
              <td class="py-3 px-3">${quizBadge}</td>
              <td class="py-3 px-3 whitespace-nowrap">
                <span class="px-2 py-0.5 rounded-full text-[10px] font-bold ${badgeClass}">
                  ${statusLabel}
                </span>
              </td>
              <td class="py-3 px-3 text-right whitespace-nowrap">
                <button onclick="event.stopPropagation(); selectSyllabusMeeting(${m.meeting_no})" class="text-xs bg-white hover:bg-slate-100 text-[#1e40af] border border-blue-200 font-bold px-2.5 py-1 rounded shadow-2xs transition">
                  Lihat Intisari
                </button>
              </td>
            </tr>
          `;
        }).join("");
      }
    }

    // 3. Select default active meeting (P5 or first active)
    const activeM = syllabusMatrixData.find(m => m.status === "active") || syllabusMatrixData[4] || syllabusMatrixData[0];
    if (activeM) {
      selectSyllabusMeeting(activeM.meeting_no);
    }

    safeCreateIcons();
  } catch (err) {
    console.error("Gagal memuat silabus RPS:", err);
  }
}

function selectSyllabusMeeting(meetingNo) {
  const m = syllabusMatrixData.find(item => item.meeting_no === meetingNo);
  if (!m) return;
  currentSelectedRpsMeeting = m;

  if (document.getElementById("detailPanelMeetingBadge")) {
    document.getElementById("detailPanelMeetingBadge").textContent = "P" + m.meeting_no;
  }
  if (document.getElementById("detailPanelTopicTitle")) {
    document.getElementById("detailPanelTopicTitle").textContent = m.topic;
  }
  if (document.getElementById("detailPanelDateMeta")) {
    let statText = m.status === "completed" ? "Selesai" : (m.status === "active" ? "Sesi Aktif" : "Sesi Mendatang");
    document.getElementById("detailPanelDateMeta").textContent = `Pertemuan ${m.meeting_no} • Tanggal: ${m.date_str} • Status: ${statText}`;
  }
  if (document.getElementById("detailPanelSubCpmk")) {
    document.getElementById("detailPanelSubCpmk").textContent = m.sub_cpmk;
  }
  if (document.getElementById("detailPanelIndikator")) {
    document.getElementById("detailPanelIndikator").textContent = m.indikator;
  }
  if (document.getElementById("detailPanelMetode")) {
    document.getElementById("detailPanelMetode").textContent = m.metode;
  }
  if (document.getElementById("detailPanelSummaryText")) {
    document.getElementById("detailPanelSummaryText").innerHTML = `
      <p class="font-medium text-slate-900">${m.ringkasan_materi}</p>
      <p class="text-slate-600 text-[11px] mt-1">Disusun mengikuti RPS dan modul bahan ajar program studi.</p>
    `;
  }
  if (document.getElementById("detailPanelFilename")) {
    document.getElementById("detailPanelFilename").textContent = m.modul_filename || "Modul_Kuliah.pdf";
  }

  safeCreateIcons();
}

function useRpsAsQuizTopic() {
  if (!currentSelectedRpsMeeting) return;
  switchTab("autoquiz");
  const topicInput = document.getElementById("quizTopicInput");
  const matInput = document.getElementById("quizMaterialInput");
  if (topicInput) topicInput.value = currentSelectedRpsMeeting.topic;
  if (matInput) {
    matInput.value = `Ringkasan Materi Pertemuan ${currentSelectedRpsMeeting.meeting_no}: ${currentSelectedRpsMeeting.topic}. ${currentSelectedRpsMeeting.ringkasan_materi} Sub-CPMK: ${currentSelectedRpsMeeting.sub_cpmk}`;
  }
}

function downloadSampleModule() {
  if (!currentSelectedRpsMeeting) return;
  alert(`Mengunduh berkas ${currentSelectedRpsMeeting.modul_filename || "Modul_Perkuliahan.pdf"} (Bahan Ajar Resmi Universitas Pamulang)...`);
}


// ==========================================
// QUIZ PIN PROJECTOR MODAL (KAHOOT STYLE)
// ==========================================

function openQuizPinProjectorModal() {
  const modal = document.getElementById("quizPinProjectorModal");
  if (!modal) return;

  const currentQuizCode = (activePublishedQuiz && activePublishedQuiz.quiz_code) ? activePublishedQuiz.quiz_code : "QZ-P8-ETS";
  const currentPin = (activePublishedQuiz && activePublishedQuiz.session_pin) ? activePublishedQuiz.session_pin : "8421";
  const currentTitle = (activePublishedQuiz && activePublishedQuiz.title) ? activePublishedQuiz.title : "Kuis Perkuliahan";

  if (document.getElementById("modalProjectorQuizTitle")) {
    document.getElementById("modalProjectorQuizTitle").textContent = currentTitle;
  }
  if (document.getElementById("modalProjectorPinNumber")) {
    document.getElementById("modalProjectorPinNumber").textContent = currentPin;
  }
  if (document.getElementById("modalProjectorQuizCode")) {
    document.getElementById("modalProjectorQuizCode").textContent = "KODE: " + currentQuizCode;
  }
  if (document.getElementById("modalProjectorPinHint")) {
    document.getElementById("modalProjectorPinHint").textContent = currentPin;
  }
  if (document.getElementById("modalProjectorQrImg")) {
    const fullUrl = `${window.location.origin}/quiz/${currentQuizCode}`;
    document.getElementById("modalProjectorQrImg").src = `https://api.qrserver.com/v1/create-qr-code/?size=160x160&data=${encodeURIComponent(fullUrl)}`;
  }

  modal.classList.remove("hidden");
  safeCreateIcons();
}

function closeQuizPinProjectorModal() {
  const modal = document.getElementById("quizPinProjectorModal");
  if (modal) modal.classList.add("hidden");
}


// ==========================================
// MODAL: ATUR / ISI MATERI PERTEMUAN (DOSEN)
// ==========================================

async function openEditMeetingTopicModal(targetMeetingId) {
  try {
    const res = await fetch("/api/course");
    const json = await res.json();
    const meetings = json.meetings || [];
    
    // Determine meeting id (prioritize header #meetingSelect so chosen meeting e.g. P9 opens directly)
    let mId = targetMeetingId;
    if (!mId) {
      const headerSel = document.getElementById("meetingSelect");
      const dashSel = document.getElementById("dashMeetingDetailSelect");
      const val = (headerSel && headerSel.value) || (dashSel && dashSel.value);
      mId = val ? parseInt(val) : (meetings[0] ? meetings[0].id : 1);
    }

    const modalSelect = document.getElementById("modalEditMeetingNo");
    if (modalSelect) {
      modalSelect.innerHTML = meetings.map(m => `
        <option value="${m.id}" ${m.id === mId ? "selected" : ""}>
          ${formatCleanMeetingOption(m)}
        </option>
      `).join("");
    }

    await loadMeetingDataIntoModal(mId);

    const modal = document.getElementById("editMeetingTopicModal");
    if (modal) {
      modal.classList.remove("hidden");
      safeCreateIcons();
    }
  } catch (err) {
    console.error("Gagal membuka modal edit pertemuan:", err);
    alert("Gagal memuat data pertemuan: " + err.message);
  }
}

async function onModalMeetingChange(meetingId) {
  await loadMeetingDataIntoModal(parseInt(meetingId));
}

async function loadMeetingDataIntoModal(meetingId) {
  try {
    const res = await fetch(`/api/meetings/${meetingId}/detailed-stats`);
    const json = await res.json();
    if (!json.success || !json.data) return;

    const m = json.data.meeting || {};
    
    document.getElementById("modalEditMeetingTopic").value = m.topic || "";
    document.getElementById("modalEditMeetingDate").value = m.date_str || "";
    document.getElementById("modalEditMeetingCpmk").value = m.sub_cpmk || "";
    document.getElementById("modalEditMeetingMetode").value = m.metode || "";
    document.getElementById("modalEditMeetingSummary").value = m.ringkasan_materi || "";

    // Set radio status
    const radios = document.getElementsByName("modalEditMeetingStatus");
    const curStatus = m.status || "upcoming";
    radios.forEach(r => {
      r.checked = (r.value === curStatus);
    });
  } catch (err) {
    console.error("Error loading meeting modal data:", err);
  }
}

function closeEditMeetingTopicModal() {
  const modal = document.getElementById("editMeetingTopicModal");
  if (modal) modal.classList.add("hidden");
}

async function saveMeetingTopic() {
  try {
    const mSelect = document.getElementById("modalEditMeetingNo");
    const meetingId = parseInt(mSelect.value);
    
    const topic = document.getElementById("modalEditMeetingTopic").value.trim();
    const dateStr = document.getElementById("modalEditMeetingDate").value.trim();
    const cpmk = document.getElementById("modalEditMeetingCpmk").value.trim();
    const metode = document.getElementById("modalEditMeetingMetode").value.trim();
    const summary = document.getElementById("modalEditMeetingSummary").value.trim();

    const radios = document.getElementsByName("modalEditMeetingStatus");
    let status = null;
    radios.forEach(r => {
      if (r.checked) status = r.value;
    });

    const payload = {
      topic: topic,
      date_str: dateStr,
      sub_cpmk: cpmk,
      metode: metode,
      ringkasan_materi: summary
    };
    if (status) payload.status = status;

    const res = await fetch(`/api/meetings/${meetingId}/update`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const json = await res.json();

    if (!json.success) {
      alert("Gagal menyimpan materi: " + (json.detail || json.message));
      return;
    }

    closeEditMeetingTopicModal();
    if (typeof showAppToast === "function") {
      showAppToast("Judul dan materi pertemuan berhasil disimpan.");
    }

    // Refresh dynamic meetings dropdown, session bar, and stats
    await loadMeetingSessions();
    await populateDynamicMeetings();
    await loadMeetingSpecificStats(meetingId);
    if (typeof loadSyllabusRps === "function") {
      loadSyllabusRps();
    }
  } catch (err) {
    console.error("Gagal menyimpan topik pertemuan:", err);
    alert("Terjadi kesalahan: " + err.message);
  }
}

// ==========================================
// MODAL: INPUT NILAI KUIS MANUAL (KERTAS)
// ==========================================

async function openManualQuizModal() {
  try {
    // Populate meeting select
    const mSelect = document.getElementById("modalManualQuizMeetingSelect");
    if (mSelect && allMeetingsList.length > 0) {
      mSelect.innerHTML = allMeetingsList.map(m => `
        <option value="${m.id}">${formatCleanMeetingOption(m)}</option>
      `).join("");
    }

    // Populate students list with score inputs
    const tbody = document.getElementById("manualQuizStudentTbody");
    if (tbody) {
      tbody.innerHTML = allStudentsList.map((st, idx) => {
        const isEven = idx % 2 === 0;
        const rowBg = isEven ? "bg-white" : "bg-slate-50/60";
        return `
        <tr class="${rowBg} hover:bg-blue-50/50 border-b border-slate-100">
          <td class="py-2 px-3 text-slate-400 font-mono text-[11px]">${idx + 1}</td>
          <td class="py-2 px-3 font-mono font-bold text-slate-900">${st.nim}</td>
          <td class="py-2 px-3 font-semibold text-slate-800">${st.name}</td>
          <td class="py-2 px-3 text-right">
            <input type="number" min="0" max="100" placeholder="0-100" data-nim="${st.nim}" class="manual-score-input w-20 text-center font-mono font-bold bg-white text-slate-900 border border-slate-200 rounded-lg px-2 py-1 text-xs focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500">
          </td>
        </tr>
      `;
      }).join("");
    }

    const modal = document.getElementById("manualQuizModal");
    if (modal) {
      modal.classList.remove("hidden");
      safeCreateIcons();
    }
  } catch (err) {
    console.error("Gagal membuka modal kuis manual:", err);
    alert("Gagal memuat form kuis manual: " + err.message);
  }
}

function closeManualQuizModal() {
  const modal = document.getElementById("manualQuizModal");
  if (modal) modal.classList.add("hidden");
}

// ==========================================
// MODAL: KOREKSI FOTO LEMBAR JAWABAN ESSAY
// ==========================================
let currentGradingQuizKey = null;
let currentGradingStudentNim = null;

async function openEssayGradingModal() {
  const sel = document.getElementById("activeQuizSelector");
  const qKey = sel?.value || activePublishedQuiz?.quiz_code || activePublishedQuiz?.id;
  if (!qKey) {
    window.showAppAlert("Pilih atau terbitkan kuis terlebih dahulu.", "Koreksi Essay", "info");
    return;
  }
  currentGradingQuizKey = qKey;
  currentGradingStudentNim = null;
  const modal = document.getElementById("essayGradingModal");
  const listEl = document.getElementById("essayGradingStudentList");
  const emptyEl = document.getElementById("essayGradingDetailEmpty");
  const detailEl = document.getElementById("essayGradingDetailPane");
  if (emptyEl) emptyEl.classList.remove("hidden");
  if (detailEl) detailEl.classList.add("hidden");
  if (listEl) listEl.innerHTML = `<p class="text-xs text-slate-400 text-center py-6">Memuat daftar pengumpul...</p>`;
  if (modal) {
    modal.classList.remove("hidden");
    safeCreateIcons();
  }

  try {
    const res = await fetch(`/api/quizzes/code/${encodeURIComponent(qKey)}/leaderboard-detail`);
    const json = await res.json();
    if (!res.ok || !json.success) throw new Error(json.detail || "Gagal memuat daftar kuis");
    const subEl = document.getElementById("essayGradingModalSubtitle");
    if (subEl) subEl.textContent = `${json.quiz?.title || qKey} (${json.summary?.submitted_count || 0} pengumpul)`;
    const rows = json.leaderboard || [];
    if (rows.length === 0) {
      listEl.innerHTML = `<p class="text-xs text-slate-400 text-center py-6">Belum ada mahasiswa yang mengumpulkan kuis ini.</p>`;
      return;
    }
    listEl.innerHTML = rows.map(r => {
      const photoBadge = r.has_essay_photo
        ? `<span class="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800 text-[10px] font-bold">Ada Foto</span>`
        : `<span class="px-1.5 py-0.5 rounded bg-slate-100 text-slate-500 text-[10px] font-semibold">Tanpa Foto</span>`;
      const gradedBadge = r.essay_graded
        ? `<span class="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-700 text-[10px] font-bold">Essay: ${r.score_essay}</span>`
        : `<span class="px-1.5 py-0.5 rounded bg-blue-50 text-blue-700 text-[10px] font-semibold">PG: ${r.score_pg}</span>`;
      return `
        <button type="button" onclick="selectEssaySubmissionStudent('${r.nim}')"
          class="w-full text-left p-2.5 rounded-xl bg-white hover:bg-blue-50/70 border border-slate-200 transition space-y-1 cursor-pointer">
          <div class="flex items-center justify-between gap-2">
            <span class="text-xs font-bold text-slate-900 truncate">${r.name}</span>
            <span class="text-xs font-mono font-black text-blue-700">${r.score}</span>
          </div>
          <div class="flex items-center justify-between gap-2">
            <span class="text-[10px] font-mono text-slate-500">${r.nim}</span>
            <div class="flex items-center gap-1">${photoBadge}${gradedBadge}</div>
          </div>
        </button>
      `;
    }).join("");
  } catch (err) {
    if (listEl) listEl.innerHTML = `<p class="text-xs text-rose-600 text-center py-6">${err.message}</p>`;
  }
}
window.openEssayGradingModal = openEssayGradingModal;

function closeEssayGradingModal() {
  const modal = document.getElementById("essayGradingModal");
  if (modal) modal.classList.add("hidden");
}
window.closeEssayGradingModal = closeEssayGradingModal;

async function selectEssaySubmissionStudent(nim) {
  if (!currentGradingQuizKey || !nim) return;
  currentGradingStudentNim = nim;
  const emptyEl = document.getElementById("essayGradingDetailEmpty");
  const detailEl = document.getElementById("essayGradingDetailPane");
  if (emptyEl) emptyEl.classList.add("hidden");
  if (detailEl) detailEl.classList.remove("hidden");

  try {
    const res = await fetch(`/api/quizzes/${encodeURIComponent(currentGradingQuizKey)}/submission-photo/${encodeURIComponent(nim)}`);
    const json = await res.json();
    if (!res.ok || !json.success) throw new Error(json.detail || "Gagal memuat foto jawaban");
    const sub = json.submission || {};
    document.getElementById("egStudentName").textContent = sub.name || nim;
    document.getElementById("egStudentNimMeta").textContent = `NIM: ${sub.student_nim || nim} • Dikirim: ${sub.submitted_at || "-"}`;
    document.getElementById("egScoresSummary").textContent = `PG: ${sub.score_pg ?? 0} | Essay: ${sub.score_essay ?? 0} | Akhir: ${sub.score ?? 0}`;
    document.getElementById("egEssayScoreInput").value = sub.score_essay ?? 0;
    let cleanFb = String(sub.essay_feedback || "").trim();
    if (cleanFb.startsWith("{")) {
      try {
        const parsedFb = JSON.parse(cleanFb);
        if (parsedFb && typeof parsedFb === "object") {
          cleanFb = parsedFb.note || Object.values(parsedFb).filter(Boolean).join("; ") || "";
        }
      } catch (_) {}
    }
    document.getElementById("egEssayFeedbackInput").value = cleanFb;

    const imgEl = document.getElementById("egPhotoImg");
    const noPhotoEl = document.getElementById("egNoPhotoBox");
    const linkEl = document.getElementById("egOpenFullPhotoLink");
    if (sub.essay_photo_data) {
      if (imgEl) { imgEl.src = sub.essay_photo_data; imgEl.classList.remove("hidden"); }
      if (noPhotoEl) noPhotoEl.classList.add("hidden");
      if (linkEl) { linkEl.href = sub.essay_photo_data; linkEl.classList.remove("hidden"); }
    } else {
      if (imgEl) { imgEl.src = ""; imgEl.classList.add("hidden"); }
      if (noPhotoEl) noPhotoEl.classList.remove("hidden");
      if (linkEl) linkEl.classList.add("hidden");
    }
  } catch (err) {
    window.showAppAlert("Gagal memuat detail jawaban: " + err.message, "Koreksi Essay", "error");
  }
}
window.selectEssaySubmissionStudent = selectEssaySubmissionStudent;

async function saveStudentEssayGrade(e) {
  if (e) e.preventDefault();
  if (!currentGradingQuizKey || !currentGradingStudentNim) return;
  const scoreVal = parseFloat(document.getElementById("egEssayScoreInput")?.value || "0");
  const fbVal = document.getElementById("egEssayFeedbackInput")?.value || "";
  const btn = document.getElementById("btnSaveEssayGrade");
  if (btn) btn.disabled = true;
  try {
    const res = await fetch(`/api/quizzes/${encodeURIComponent(currentGradingQuizKey)}/grade-essay`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        student_nim: currentGradingStudentNim,
        score_essay: Number.isNaN(scoreVal) ? 0 : scoreVal,
        essay_feedback: fbVal
      })
    });
    const json = await res.json();
    if (!res.ok || !json.success) throw new Error(json.detail || "Gagal menyimpan nilai essay");
    const r = json.result || {};
    document.getElementById("egScoresSummary").textContent = `PG: ${r.score_pg ?? 0} | Essay: ${r.score_essay ?? 0} | Akhir: ${r.score ?? 0}`;
    if (typeof showAppToast === "function") showAppToast("Nilai essay berhasil disimpan.");
    await openEssayGradingModal();
    await selectEssaySubmissionStudent(currentGradingStudentNim);
    if (typeof loadQuizzesList === "function") await loadQuizzesList();
  } catch (err) {
    window.showAppAlert("Gagal menyimpan nilai essay: " + err.message, "Koreksi Essay", "error");
  } finally {
    if (btn) btn.disabled = false;
  }
}
window.saveStudentEssayGrade = saveStudentEssayGrade;

function quickFillScores(score) {
  const inputs = document.querySelectorAll(".manual-score-input");
  inputs.forEach(inp => {
    inp.value = score;
  });
}

async function saveManualQuizScores() {
  try {
    const meetingId = parseInt(document.getElementById("modalManualQuizMeetingSelect").value);
    const title = document.getElementById("modalManualQuizTitle").value.trim() || `Kuis Manual Pertemuan ${meetingId}`;
    
    const inputs = document.querySelectorAll(".manual-score-input");
    const scores = {};
    let filledCount = 0;

    inputs.forEach(inp => {
      const nim = inp.getAttribute("data-nim");
      const val = inp.value.trim();
      if (val !== "" && !isNaN(val)) {
        scores[nim] = parseFloat(val);
        filledCount++;
      }
    });

    if (filledCount === 0) {
      alert("Silakan masukkan nilai untuk setidaknya satu mahasiswa!");
      return;
    }

    const payload = {
      meeting_id: meetingId,
      title: title,
      scores: scores
    };

    const res = await fetch("/api/quizzes/manual-grade", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
    const json = await res.json();

    if (!json.success) {
      alert("Gagal menyimpan nilai kuis: " + (json.detail || json.message));
      return;
    }

    closeManualQuizModal();
    showAppToast(`Berhasil menyimpan nilai kuis manual (${filledCount} mahasiswa dinilai)!`);
    
    // Refresh students list and dashboard
    await loadAllStudents();
    await initDashboard();
  } catch (err) {
    console.error("Gagal menyimpan nilai kuis manual:", err);
    alert("Terjadi kesalahan: " + err.message);
  }
}
window.saveManualQuiz = saveManualQuizScores;


// ==========================================
// QUIZ REAL-TIME SYNC POLLING (AUTO-REFRESH)
// ==========================================
let quizRealtimePollInterval = null;

function startQuizRealtimeSync() {
  if (quizRealtimePollInterval) return;
  quizRealtimePollInterval = setInterval(async () => {
    if (typeof currentTab !== "undefined" && currentTab !== "autoquiz") return;
    if (typeof document !== "undefined" && document.hidden) return;
    if (isQuizSyncInFlight) return;

    isQuizSyncInFlight = true;
    try {
      if (activePublishedQuiz && activePublishedQuiz.quiz_code) {
        await refreshLiveQuizSubmissions(activePublishedQuiz.quiz_code);
      }

      const sel = document.getElementById("activeQuizSelector");
      const currentQuizId = sel ? sel.value : (activePublishedQuiz ? activePublishedQuiz.id : null);
      if (currentQuizId) {
        await loadQuizLeaderboard(currentQuizId, true);
      }
    } finally {
      isQuizSyncInFlight = false;
    }
  }, 4500);
}

function stopQuizRealtimeSync() {
  if (quizRealtimePollInterval) {
    clearInterval(quizRealtimePollInterval);
    quizRealtimePollInterval = null;
  }
}

// ==========================================
// 9. FOTO PROFIL DOSEN ALA INSTAGRAM (BULAT -> KOTAK)
// ==========================================
const LECTURER_AVATAR_CACHE_KEY = "acad_lecturer_avatars_v1";
let currentDisplayedProfileNidn = "2310";
let currentDisplayedProfileName = "Satrio Adjie Wicaksono, S.Kom., M.Kom.";
const avatarCropState = {
  img: null,
  zoom: 1,
  offsetX: 0,
  offsetY: 0,
  isDragging: false,
  lastX: 0,
  lastY: 0,
  isEditing: false,
  pointerBound: false
};

function getLecturerAvatarCache() {
  try {
    return JSON.parse(localStorage.getItem(LECTURER_AVATAR_CACHE_KEY) || "{}") || {};
  } catch (e) {
    return {};
  }
}

function setLecturerAvatarCache(nidn, avatarUrl) {
  if (!nidn) return;
  try {
    const cache = getLecturerAvatarCache();
    if (avatarUrl) {
      cache[String(nidn)] = avatarUrl;
    } else {
      delete cache[String(nidn)];
    }
    localStorage.setItem(LECTURER_AVATAR_CACHE_KEY, JSON.stringify(cache));
  } catch (e) {}
}

function getLecturerInitialsAvatar(name) {
  const cleanName = String(name || "Dosen")
    .split(",")[0]
    .replace(/^(Dr\.|Prof\.|Ir\.|H\.|Hj\.)\s+/gi, "")
    .trim();
  const words = cleanName.split(/\s+/).filter(Boolean);
  const initials = words.length >= 2
    ? (words[0][0] + words[1][0]).toUpperCase()
    : cleanName.slice(0, 2).toUpperCase() || "DS";
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#1D4ED8"/><stop offset="100%" stop-color="#2563EB"/></linearGradient></defs><rect width="256" height="256" fill="url(#g)"/><circle cx="128" cy="128" r="118" fill="none" stroke="rgba(255,255,255,0.16)" stroke-width="2"/><text x="128" y="144" text-anchor="middle" font-family="Inter,Arial,sans-serif" font-size="88" font-weight="800" fill="#FFFFFF" letter-spacing="2">${initials}</text></svg>`;
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

function resolveLecturerAvatar(nidn, name, explicitUrl = undefined) {
  if (typeof explicitUrl === "string" && explicitUrl.trim()) return explicitUrl.trim();
  const key = String(nidn || "");
  if (LECTURER_UNPAM_MAP[key] && LECTURER_UNPAM_MAP[key].avatar_url) {
    return LECTURER_UNPAM_MAP[key].avatar_url;
  }
  if (typeof activeLecturer === "object" && activeLecturer && String(activeLecturer.nidn || "") === key && activeLecturer.avatar_url) {
    return activeLecturer.avatar_url;
  }
  const cache = getLecturerAvatarCache();
  if (cache[key]) return cache[key];
  for (const elId of ["rightLecturerAvatar", "headerLecturerAvatar", "settingsLecturerAvatar"]) {
    const domSrc = document.getElementById(elId)?.getAttribute("src") || "";
    if (domSrc && !domSrc.startsWith("data:image/svg+xml")) {
      return domSrc;
    }
  }
  return getLecturerInitialsAvatar(name);
}

function syncLecturerAvatarElements(nidn, name, explicitUrl = undefined) {
  currentDisplayedProfileNidn = String(nidn || activeLecturer.nidn || "2310");
  currentDisplayedProfileName = name || activeLecturer.name || "Dosen Pengampu";
  const resolved = resolveLecturerAvatar(currentDisplayedProfileNidn, currentDisplayedProfileName, explicitUrl);

  const headerImg = document.getElementById("headerLecturerAvatar");
  if (headerImg) headerImg.src = resolved;
  const rightImg = document.getElementById("rightLecturerAvatar");
  if (rightImg) rightImg.src = resolved;

  const sqImg = document.getElementById("avatarSquarePreviewImg");
  if (sqImg && !avatarCropState.isEditing) {
    sqImg.src = resolved;
  }
}

function openProfilePhotoModal() {
  const modal = document.getElementById("profilePhotoModal");
  const modalBox = document.getElementById("profilePhotoModalBox");
  const frame = document.getElementById("avatarSquareFrame");
  const previewImg = document.getElementById("avatarSquarePreviewImg");
  const canvas = document.getElementById("avatarCropCanvas");
  const ring = document.getElementById("avatarCropRingOverlay");
  const controls = document.getElementById("avatarCropControls");
  const saveBtn = document.getElementById("btnSaveAvatar");
  const label = document.getElementById("avatarModalLecturerLabel");
  const hint = document.getElementById("avatarModalHintText");
  const fileInput = document.getElementById("avatarFileInput");
  if (!modal || !frame) return;

  const nidn = document.getElementById("rightLecturerNidn")?.textContent?.trim() || currentDisplayedProfileNidn;
  const name = document.getElementById("rightLecturerName")?.textContent?.trim() || currentDisplayedProfileName;
  currentDisplayedProfileNidn = nidn;
  currentDisplayedProfileName = name;

  avatarCropState.isEditing = false;
  avatarCropState.img = null;
  if (fileInput) fileInput.value = "";
  if (canvas) canvas.classList.add("hidden");
  if (ring) ring.classList.add("hidden");
  if (controls) controls.classList.add("hidden");
  if (saveBtn) saveBtn.classList.add("hidden");
  if (previewImg) {
    previewImg.classList.remove("hidden");
    previewImg.src = resolveLecturerAvatar(nidn, name);
  }
  if (label) label.textContent = `${name} (${nidn})`;
  if (hint) hint.textContent = "Tampilan penuh dalam bingkai kotak. Klik Pilih Foto untuk mengganti gambar profil.";

  // Start circular/scaled and smoothly expand into square frame (bulat -> kotak)
  frame.classList.add("rounded-full", "scale-75");
  frame.classList.remove("rounded-2xl", "scale-100");
  modal.classList.remove("hidden");

  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      frame.classList.remove("rounded-full", "scale-75");
      frame.classList.add("rounded-2xl", "scale-100");
      if (modalBox) {
        modalBox.classList.remove("scale-95");
        modalBox.classList.add("scale-100");
      }
    });
  });

  bindAvatarCanvasPointerEvents();
  if (!modal.dataset.backdropBound) {
    modal.dataset.backdropBound = "1";
    modal.addEventListener("click", (e) => {
      if (e.target === modal) closeProfilePhotoModal();
    });
  }
  if (window.lucide) lucide.createIcons();
}

function closeProfilePhotoModal() {
  const modal = document.getElementById("profilePhotoModal");
  const modalBox = document.getElementById("profilePhotoModalBox");
  const frame = document.getElementById("avatarSquareFrame");
  avatarCropState.isEditing = false;
  avatarCropState.img = null;
  if (frame) {
    frame.classList.add("rounded-full", "scale-75");
    frame.classList.remove("rounded-2xl", "scale-100");
  }
  if (modalBox) {
    modalBox.classList.add("scale-95");
    modalBox.classList.remove("scale-100");
  }
  setTimeout(() => {
    if (modal) modal.classList.add("hidden");
  }, 150);
}

function bindAvatarCanvasPointerEvents() {
  const canvas = document.getElementById("avatarCropCanvas");
  if (!canvas || avatarCropState.pointerBound) return;
  avatarCropState.pointerBound = true;

  canvas.addEventListener("pointerdown", (e) => {
    if (!avatarCropState.isEditing) return;
    avatarCropState.isDragging = true;
    avatarCropState.lastX = e.clientX;
    avatarCropState.lastY = e.clientY;
    try { canvas.setPointerCapture(e.pointerId); } catch (err) {}
  });

  canvas.addEventListener("pointermove", (e) => {
    if (!avatarCropState.isDragging || !avatarCropState.img) return;
    const dx = e.clientX - avatarCropState.lastX;
    const dy = e.clientY - avatarCropState.lastY;
    avatarCropState.lastX = e.clientX;
    avatarCropState.lastY = e.clientY;
    const ratio = canvas.width / (canvas.getBoundingClientRect().width || canvas.width);
    avatarCropState.offsetX += dx * ratio;
    avatarCropState.offsetY += dy * ratio;
    renderAvatarCropCanvas();
  });

  const endDrag = (e) => {
    avatarCropState.isDragging = false;
    try { canvas.releasePointerCapture(e.pointerId); } catch (err) {}
  };
  canvas.addEventListener("pointerup", endDrag);
  canvas.addEventListener("pointercancel", endDrag);
}

function handleProfilePhotoFileSelect(input) {
  if (!input || !input.files || !input.files[0]) return;
  const file = input.files[0];
  if (!/^image\/(png|jpeg|jpg|webp)$/i.test(file.type)) {
    if (window.showAppAlert) window.showAppAlert("Format berkas harus JPG, PNG, atau WebP.", "Format Tidak Didukung", "error");
    return;
  }

  const reader = new FileReader();
  reader.onload = (ev) => {
    const img = new Image();
    img.onload = () => {
      avatarCropState.img = img;
      avatarCropState.zoom = 1;
      avatarCropState.offsetX = 0;
      avatarCropState.offsetY = 0;
      avatarCropState.isEditing = true;

      const slider = document.getElementById("avatarZoomSlider");
      const zoomVal = document.getElementById("avatarZoomValue");
      if (slider) slider.value = "1";
      if (zoomVal) zoomVal.textContent = "1.0x";

      document.getElementById("avatarSquarePreviewImg")?.classList.add("hidden");
      document.getElementById("avatarCropCanvas")?.classList.remove("hidden");
      document.getElementById("avatarCropRingOverlay")?.classList.remove("hidden");
      document.getElementById("avatarCropControls")?.classList.remove("hidden");
      document.getElementById("btnSaveAvatar")?.classList.remove("hidden");
      const hint = document.getElementById("avatarModalHintText");
      if (hint) hint.textContent = "Area di dalam garis lingkaran akan tampil pada foto profil bulat.";

      renderAvatarCropCanvas();
    };
    img.src = ev.target.result;
  };
  reader.readAsDataURL(file);
}

function updateAvatarZoom(val) {
  avatarCropState.zoom = Math.max(1, Math.min(2.8, parseFloat(val) || 1));
  const zoomVal = document.getElementById("avatarZoomValue");
  if (zoomVal) zoomVal.textContent = `${avatarCropState.zoom.toFixed(1)}x`;
  renderAvatarCropCanvas();
}

function renderAvatarCropCanvas() {
  const canvas = document.getElementById("avatarCropCanvas");
  const img = avatarCropState.img;
  if (!canvas || !img) return;
  const ctx = canvas.getContext("2d");
  const size = canvas.width;

  const baseScale = Math.max(size / img.width, size / img.height);
  const drawW = img.width * baseScale * avatarCropState.zoom;
  const drawH = img.height * baseScale * avatarCropState.zoom;
  const maxOffsetX = Math.max(0, (drawW - size) / 2);
  const maxOffsetY = Math.max(0, (drawH - size) / 2);

  avatarCropState.offsetX = Math.max(-maxOffsetX, Math.min(maxOffsetX, avatarCropState.offsetX));
  avatarCropState.offsetY = Math.max(-maxOffsetY, Math.min(maxOffsetY, avatarCropState.offsetY));

  const x = (size - drawW) / 2 + avatarCropState.offsetX;
  const y = (size - drawH) / 2 + avatarCropState.offsetY;

  ctx.clearRect(0, 0, size, size);
  ctx.fillStyle = "#FFFFFF";
  ctx.fillRect(0, 0, size, size);
  ctx.imageSmoothingEnabled = true;
  ctx.imageSmoothingQuality = "high";
  ctx.drawImage(img, x, y, drawW, drawH);
}

async function saveCroppedProfileAvatar() {
  const canvas = document.getElementById("avatarCropCanvas");
  const saveBtn = document.getElementById("btnSaveAvatar");
  if (!canvas || !avatarCropState.img) return;

  const dataUrl = canvas.toDataURL("image/jpeg", 0.88);
  const nidn = currentDisplayedProfileNidn || activeLecturer.nidn || "2310";
  const name = currentDisplayedProfileName || activeLecturer.name || "Dosen Pengampu";

  if (saveBtn) {
    saveBtn.disabled = true;
    saveBtn.textContent = "Menyimpan...";
  }
  try {
    const res = await fetch("/api/lecturers/avatar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nidn, avatar_url: dataUrl })
    });
    const json = await res.json();
    if (!res.ok || !json.success) {
      throw new Error(json.detail || json.message || "Gagal menyimpan foto profil.");
    }

    setLecturerAvatarCache(nidn, dataUrl);
    if (LECTURER_UNPAM_MAP[nidn]) LECTURER_UNPAM_MAP[nidn].avatar_url = dataUrl;
    if (activeLecturer && String(activeLecturer.nidn) === String(nidn)) {
      activeLecturer.avatar_url = dataUrl;
      try {
        const stored = JSON.parse(localStorage.getItem("acad_active_lecturer") || "{}");
        if (stored && stored.nidn) {
          stored.avatar_url = dataUrl;
          localStorage.setItem("acad_active_lecturer", JSON.stringify(stored));
        }
      } catch (e) {}
    }

    avatarCropState.isEditing = false;
    syncLecturerAvatarElements(nidn, name, dataUrl);
    closeProfilePhotoModal();
    if (typeof showAppToast === "function") showAppToast("Foto profil berhasil diperbarui.");
  } catch (err) {
    if (window.showAppAlert) window.showAppAlert(err.message || "Gagal menyimpan foto.", "Kesalahan", "error");
  } finally {
    if (saveBtn) {
      saveBtn.disabled = false;
      saveBtn.textContent = "Simpan Foto";
    }
  }
}

async function resetProfileAvatar() {
  const nidn = currentDisplayedProfileNidn || activeLecturer.nidn || "2310";
  const name = currentDisplayedProfileName || activeLecturer.name || "Dosen Pengampu";
  try {
    const res = await fetch("/api/lecturers/avatar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nidn, avatar_url: "" })
    });
    const json = await res.json();
    if (!res.ok || !json.success) {
      throw new Error(json.detail || json.message || "Gagal mereset foto profil.");
    }
    setLecturerAvatarCache(nidn, "");
    if (LECTURER_UNPAM_MAP[nidn]) LECTURER_UNPAM_MAP[nidn].avatar_url = "";
    if (activeLecturer && String(activeLecturer.nidn) === String(nidn)) {
      activeLecturer.avatar_url = "";
      try {
        const stored = JSON.parse(localStorage.getItem("acad_active_lecturer") || "{}");
        if (stored && stored.nidn) {
          stored.avatar_url = "";
          localStorage.setItem("acad_active_lecturer", JSON.stringify(stored));
        }
      } catch (e) {}
    }
    avatarCropState.isEditing = false;
    syncLecturerAvatarElements(nidn, name, "");
    closeProfilePhotoModal();
    if (typeof showAppToast === "function") showAppToast("Foto profil dikembalikan ke inisial nama.");
  } catch (err) {
    if (window.showAppAlert) window.showAppAlert(err.message || "Gagal mereset foto.", "Kesalahan", "error");
  }
}
