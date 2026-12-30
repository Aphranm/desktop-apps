let appState = null;
let activeSubjectId = null;
let currentFolderData = null;
let pendingPairPath = null;
let pendingPairName = "";
let editingSubjectId = null;
let editingTaskRef = null; // { subjectId, taskId }

let apiRef = null;
let authStatus = { initialized: false, unlocked: false, vault_path: "" };
let authBusy = false;
let lockBusy = false;

// Pomodoro / Vision state
let timerSeconds = 25 * 60;
let timerTotalSeconds = 25 * 60;
let timerInterval = null;
let visionPoll = null;
let lastVisionStatus = "off";
let toastTimer = null;

const $ = (id) => document.getElementById(id);

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function waitForApi() {
  return new Promise((resolve) => {
    if (window.pywebview && window.pywebview.api) return resolve(window.pywebview.api);
    window.addEventListener("pywebviewready", () => resolve(window.pywebview.api), { once: true });
  });
}

function showToast(message, isError = false) {
  const toast = $("toast");
  if (!toast || !message) return;
  toast.textContent = message;
  toast.classList.toggle("error", Boolean(isError));
  toast.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.add("hidden"), 3200);
}

async function callApi(method, ...args) {
  try {
    if (!apiRef || typeof apiRef[method] !== "function") {
      throw new Error(`API method unavailable: ${method}`);
    }
    return await apiRef[method](...args);
  } catch (err) {
    const message = (err && err.message) || String(err);
    console.error(`[SPI] ${method} failed:`, err);
    showToast(message || "Unexpected error.", true);
    return { ok: false, error: message };
  }
}

// ---------------------------------------------------------------------------
// Boot & authentication
// ---------------------------------------------------------------------------

async function boot() {
  const api = await waitForApi();
  apiRef = api;

  const status = await callApi("auth_status");
  if (status && status.vault_path) {
    authStatus = status;
    $("vault-path-label").textContent = `Vault: ${status.vault_path}`;
  } else {
    $("vault-path-label").textContent = "Vault path unavailable";
  }

  configureAuthScreen(authStatus);
  bindAuthEvents();
  bindEvents();

  if (authStatus.unlocked) {
    await enterApp();
  }
}

function configureAuthScreen(status) {
  const setupMode = !status.initialized;
  $("auth-title").textContent = setupMode ? "Create Master Password" : "Unlock Your Study Vault";
  $("auth-subtitle").textContent = setupMode
    ? "Encrypts your study vault locally. Choose a password you will remember — it cannot be recovered."
    : "Your progress, tasks, and file links are AES-encrypted locally.";
  $("auth-confirm").classList.toggle("hidden", !setupMode);
  $("auth-submit").textContent = setupMode ? "Create Encrypted Vault" : "Unlock";
  $("auth-password").placeholder = setupMode ? "Create Master Password" : "Enter Master Password";
  $("auth-password").autocomplete = setupMode ? "new-password" : "current-password";
  $("auth-confirm").autocomplete = "new-password";
  $("auth-error").textContent = "";
  $("auth-password").value = "";
  $("auth-confirm").value = "";
  setTimeout(() => $("auth-password").focus(), 80);
}

function bindAuthEvents() {
  $("auth-submit").onclick = handleAuthSubmit;
  $("auth-password").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      handleAuthSubmit();
    }
  });
  $("auth-confirm").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      handleAuthSubmit();
    }
  });
}

async function handleAuthSubmit() {
  if (authBusy) return;
  const password = $("auth-password").value;
  const confirm = $("auth-confirm").value;
  const submitBtn = $("auth-submit");
  $("auth-error").textContent = "";

  if (!password) {
    $("auth-error").textContent = "Enter your Master Password.";
    $("auth-password").focus();
    return;
  }

  authBusy = true;
  submitBtn.disabled = true;
  submitBtn.textContent = "Working...";

  try {
    // Refresh status right before submitting so the UI can never set up over an existing vault.
    const live = await apiRef.auth_status();
    authStatus = { ...authStatus, ...live };
    $("vault-path-label").textContent = `Vault: ${live.vault_path}`;

    let res;
    if (!live.initialized) {
      if (password.length < 4) {
        $("auth-error").textContent = "Password must be at least 4 characters.";
        return;
      }
      if (password !== confirm) {
        $("auth-error").textContent = "Passwords do not match.";
        return;
      }
      submitBtn.textContent = "Creating vault...";
      res = await apiRef.setup_password(password);
    } else {
      submitBtn.textContent = "Unlocking...";
      res = await apiRef.unlock(password);
    }

    if (!res || !res.ok) {
      $("auth-error").textContent = (res && res.error) || "Could not open the vault.";
      return;
    }

    authStatus.initialized = true;
    authStatus.unlocked = true;
    await enterApp();
  } catch (err) {
    $("auth-error").textContent = (err && err.message) || "Unexpected error while opening the vault.";
  } finally {
    authBusy = false;
    submitBtn.disabled = false;
    const setupMode = !authStatus.initialized;
    submitBtn.textContent = setupMode ? "Create Encrypted Vault" : "Unlock";
  }
}

async function enterApp() {
  $("auth-password").value = "";
  $("auth-confirm").value = "";
  $("auth-error").textContent = "";
  $("auth-screen").classList.add("hidden");
  $("app-shell").classList.remove("hidden");

  resetVisionUI();
  const ok = await refreshState();
  if (!ok) return;

  resetTimer();
  await loadFolder("");
}

async function lockVault() {
  if (lockBusy) return;
  lockBusy = true;
  try {
    stopTimer();
    stopVisionPolling();
    closeModals();
    await callApi("lock");

    clearSensitiveUI();
    resetVisionUI();
    resetTimer();

    const status = await callApi("auth_status");
    if (status && status.vault_path) authStatus = status;

    $("app-shell").classList.add("hidden");
    $("auth-screen").classList.remove("hidden");
    configureAuthScreen(authStatus);
  } finally {
    lockBusy = false;
  }
}

function clearSensitiveUI() {
  appState = null;
  activeSubjectId = null;
  currentFolderData = null;
  pendingPairPath = null;
  pendingPairName = "";
  editingSubjectId = null;
  editingTaskRef = null;

  $("subject-list").innerHTML = "";
  $("task-list").innerHTML = "";
  $("browser-grid").innerHTML = "";
  $("breadcrumbs").innerHTML = "";
  $("active-subject-title").textContent = "General Studies";
  $("subject-progress-bar").style.width = "0%";
  $("subject-progress-text").textContent = "0% complete";
  $("stat-minutes").textContent = "0";
  $("stat-sessions").textContent = "0";
  $("new-task-input").value = "";
  $("subject-name-input").value = "";
  $("subject-error").textContent = "";
  $("edit-task-input").value = "";
  $("edit-task-error").textContent = "";
  $("pair-subject-select").innerHTML = "";
  $("pair-task-select").innerHTML = "";
  $("pair-new-task").value = "";
  $("pair-file-name").textContent = "";
  $("pair-error").textContent = "";
  switchTab("tasks");
}

// ---------------------------------------------------------------------------
// Subjects & tasks
// ---------------------------------------------------------------------------

async function refreshState() {
  const res = await callApi("get_state");
  if (!res || !res.ok || !res.data) return false;
  appState = res.data;

  if (!Array.isArray(appState.subjects)) appState.subjects = [];
  if (!appState.settings || typeof appState.settings !== "object") appState.settings = {};
  if (!appState.stats || typeof appState.stats !== "object") {
    appState.stats = { total_focus_minutes: 0, sessions_completed: 0 };
  }

  if (!activeSubjectId || !appState.subjects.some((s) => s.id === activeSubjectId)) {
    activeSubjectId = appState.subjects[0]?.id || null;
  }

  $("stat-minutes").textContent = appState.stats.total_focus_minutes ?? 0;
  $("stat-sessions").textContent = appState.stats.sessions_completed ?? 0;
  renderSubjects();
  renderTasks();
  return true;
}

function renderSubjects() {
  const list = $("subject-list");
  list.innerHTML = "";
  if (!appState) return;

  appState.subjects.forEach((sub) => {
    const div = el("div", `subject-item ${sub.id === activeSubjectId ? "active" : ""}`);
    div.title = sub.name;

    const left = el("div", "subject-left");
    const dot = el("span", "color-dot");
    dot.style.background = sub.color || "#6366f1";
    const name = el("span", "subject-name", sub.name);
    left.append(dot, name);

    const right = el("div", "subject-actions");
    const taskCount = (sub.tasks || []).length;
    const count = el("span", "v-meta subject-count", String(taskCount));
    count.title = `${taskCount} task${taskCount === 1 ? "" : "s"}`;

    const editBtn = el("button", "btn-ghost subject-action-btn", "✎");
    editBtn.title = "Edit Subject";
    editBtn.setAttribute("aria-label", `Edit subject ${sub.name}`);
    editBtn.onclick = (e) => {
      e.stopPropagation();
      openSubjectModal(sub);
    };

    const delBtn = el("button", "btn-danger subject-action-btn", "✕");
    delBtn.title = "Delete Subject";
    delBtn.setAttribute("aria-label", `Delete subject ${sub.name}`);
    delBtn.onclick = async (e) => {
      e.stopPropagation();
      if (!confirm(`Delete subject "${sub.name}" and its tasks?`)) return;
      delBtn.disabled = true;
      const r = await callApi("delete_subject", sub.id);
      if (r && r.ok) {
        await refreshState();
        showToast(`Subject "${sub.name}" deleted.`);
      } else {
        delBtn.disabled = false;
        if (r && r.error) showToast(r.error, true);
      }
    };

    right.append(count, editBtn, delBtn);
    div.append(left, right);
    div.onclick = () => {
      activeSubjectId = sub.id;
      renderSubjects();
      renderTasks();
    };
    list.appendChild(div);
  });
}

function renderEmptyState(container, message) {
  container.innerHTML = "";
  container.appendChild(el("div", "empty-state", message));
}

function fileNameFromPath(filePath) {
  return String(filePath).split(/[\\/]/).filter(Boolean).pop() || String(filePath);
}

function renderTasks() {
  const container = $("task-list");
  container.innerHTML = "";
  if (!appState) return;

  const sub = appState.subjects.find((s) => s.id === activeSubjectId);
  if (!sub) {
    $("active-subject-title").textContent = "No Subject Selected";
    $("subject-progress-bar").style.width = "0%";
    $("subject-progress-text").textContent = "0% complete";
    renderEmptyState(container, "Create a subject with the + button in the sidebar to start adding tasks.");
    return;
  }

  $("active-subject-title").textContent = sub.name;
  const tasks = sub.tasks || [];
  const total = tasks.length;
  const doneCount = tasks.filter((t) => t.done).length;
  const pct = total ? Math.round((doneCount / total) * 100) : 0;
  $("subject-progress-bar").style.width = `${pct}%`;
  $("subject-progress-text").textContent = `${pct}% complete (${doneCount}/${total})`;

  if (!total) {
    renderEmptyState(
      container,
      "No tasks yet. Add one above, or open the Visual Folder Browser and pair a file to a new task in one click."
    );
    return;
  }

  tasks.forEach((task) => {
    const card = el("div", "task-card");

    const top = el("div", "task-top");
    const left = el("div", "task-left");

    const chk = el("input");
    chk.type = "checkbox";
    chk.checked = Boolean(task.done);
    chk.title = task.done ? "Mark as not done" : "Mark as done";
    chk.onchange = async () => {
      const r = await callApi("toggle_task", sub.id, task.id);
      if (r && r.ok) {
        await refreshState();
      } else {
        chk.checked = Boolean(task.done);
        if (r && r.error) showToast(r.error, true);
      }
    };

    const title = el("span", `task-title ${task.done ? "done" : ""}`, task.title);
    left.append(chk, title);

    const actions = el("div", "task-actions");

    const editBtn = el("button", "btn-ghost", "✎ Edit");
    editBtn.title = "Edit Task";
    editBtn.onclick = () => openEditTaskModal(sub.id, task);

    const attachBtn = el("button", "btn-ghost", "+ Attach File");
    attachBtn.onclick = async () => {
      attachBtn.disabled = true;
      try {
        const r = await callApi("pick_files_to_pair", sub.id, task.id);
        if (r && r.ok) {
          const count = (r.added || []).length;
          await refreshState();
          if (count) showToast(`${count} file${count === 1 ? "" : "s"} attached to "${task.title}".`);
        } else if (r && r.error) {
          showToast(r.error, true);
        }
      } finally {
        attachBtn.disabled = false;
      }
    };

    const delBtn = el("button", "btn-danger", "Delete");
    delBtn.onclick = async () => {
      const r = await callApi("delete_task", sub.id, task.id);
      if (r && r.ok) {
        await refreshState();
      } else if (r && r.error) {
        showToast(r.error, true);
      }
    };

    actions.append(editBtn, attachBtn, delBtn);
    top.append(left, actions);
    card.appendChild(top);

    if (task.paired_files && task.paired_files.length) {
      const row = el("div", "paired-files-row");
      task.paired_files.forEach((fp) => {
        const chip = el("div", "file-chip");
        const name = fileNameFromPath(fp);

        const openBtn = el("button", "file-open", `📄 ${name}`);
        openBtn.title = fp;
        openBtn.onclick = () => openPath(fp);

        const rmBtn = el("button", "btn-ghost file-remove", "✕");
        rmBtn.title = "Unpair this file";
        rmBtn.onclick = async () => {
          const r = await callApi("unpair_file_from_task", sub.id, task.id, fp);
          if (r && r.ok) {
            await refreshState();
          } else if (r && r.error) {
            showToast(r.error, true);
          }
        };

        chip.append(openBtn, rmBtn);
        row.appendChild(chip);
      });
      card.appendChild(row);
    }

    container.appendChild(card);
  });
}

async function addTaskFromInput() {
  const input = $("new-task-input");
  const title = input.value.trim();
  if (!title) {
    input.focus();
    return;
  }
  if (!activeSubjectId) {
    showToast("Create a subject first.", true);
    return;
  }

  const btn = $("btn-add-task");
  btn.disabled = true;
  try {
    const res = await callApi("add_task", activeSubjectId, title, []);
    if (res && res.ok) {
      input.value = "";
      await refreshState();
    } else if (res && res.error) {
      showToast(res.error, true);
    }
  } finally {
    btn.disabled = false;
    input.focus();
  }
}

// ---------------------------------------------------------------------------
// Visual folder browser
// ---------------------------------------------------------------------------

async function loadFolder(path = "") {
  const res = await callApi("browse_folder", path || "");
  if (!res || !res.ok) {
    if (!currentFolderData) {
      $("breadcrumbs").innerHTML = "";
      renderEmptyState($("browser-grid"), (res && res.error) || "Could not open this folder.");
    }
    return;
  }

  currentFolderData = res;
  renderBreadcrumbs(res.breadcrumbs || []);
  renderBrowserGrid(res.folders || [], res.files || []);
}

function renderBreadcrumbs(crumbs) {
  const wrap = $("breadcrumbs");
  wrap.innerHTML = "";
  crumbs.forEach((c, index) => {
    if (index > 0) wrap.appendChild(el("span", "crumb-sep", "›"));
    const b = el("button", "crumb", c.label);
    b.type = "button";
    b.title = c.path;
    b.onclick = () => loadFolder(c.path);
    wrap.appendChild(b);
  });
}

function renderBrowserGrid(folders, files) {
  const grid = $("browser-grid");
  grid.innerHTML = "";

  if (!folders.length && !files.length) {
    renderEmptyState(grid, "This folder is empty.");
    return;
  }

  // Visual folder cards
  folders.forEach((folder) => {
    const card = el("div", "v-card");

    const preview = el("div", "v-preview clickable");
    preview.title = `Open ${folder.name}`;
    preview.onclick = () => loadFolder(folder.path);

    const thumbs = Array.isArray(folder.thumbs) ? folder.thumbs : [];
    const samples = Array.isArray(folder.sample_names) ? folder.sample_names : [];

    if (thumbs.length > 0) {
      const collage = el("div", `folder-collage count-${Math.min(thumbs.length, 4)}`);
      thumbs.slice(0, 4).forEach((src) => {
        const img = el("img");
        img.src = src;
        img.alt = "";
        collage.appendChild(img);
      });
      preview.appendChild(collage);
      if (samples.length) {
        preview.appendChild(el("div", "preview-caption", samples.join(" • ")));
      }
    } else {
      const list = el("div", "folder-text-preview");
      list.appendChild(el("div", "folder-glyph", "📁"));
      samples.slice(0, 4).forEach((n) => list.appendChild(el("div", "folder-sample", n)));
      if (!samples.length) list.appendChild(el("div", "folder-sample", "Empty folder"));
      const totalItems = Number(folder.subfolder_count || 0) + Number(folder.file_count || 0);
      if (totalItems > samples.length) {
        const remaining = totalItems - samples.length;
        list.appendChild(el("div", "folder-more", `+${remaining} more item${remaining === 1 ? "" : "s"}`));
      }
      preview.appendChild(list);
    }

    preview.appendChild(
      el("span", "preview-count", `📁 ${folder.subfolder_count} · 📄 ${folder.file_count}`)
    );

    const subCount = Number(folder.subfolder_count || 0);
    const fileCount = Number(folder.file_count || 0);
    const body = el("div", "v-body");
    const name = el("div", "v-name", folder.name);
    name.title = folder.name;
    const meta = el("div", "v-meta", `${subCount} folder${subCount === 1 ? "" : "s"} • ${fileCount} file${fileCount === 1 ? "" : "s"}`);
    meta.title = folder.modified ? `Modified ${folder.modified}` : "";
    body.append(name, meta);

    const actions = el("div", "v-actions");
    const openBtn = el("button", "btn-primary", "Open Folder");
    openBtn.onclick = () => loadFolder(folder.path);
    actions.appendChild(openBtn);
    body.appendChild(actions);

    card.append(preview, body);
    grid.appendChild(card);
  });

  // Visual file cards
  files.forEach((file) => {
    const card = el("div", "v-card");

    const preview = el("div", "v-preview clickable");
    preview.title = `Open ${file.name}`;
    preview.onclick = () => openPath(file.path);

    if (file.thumbnail) {
      const img = el("img", "full-thumb");
      img.src = file.thumbnail;
      img.alt = file.name;
      preview.appendChild(img);
    } else if (file.snippet) {
      const pre = el("div", "text-snippet", file.snippet);
      preview.appendChild(pre);
    } else {
      preview.appendChild(el("div", "ext-badge", file.ext || "FILE"));
    }

    const body = el("div", "v-body");
    const name = el("div", "v-name", file.name);
    name.title = file.name;
    const meta = el("div", "v-meta", `${file.ext || "FILE"} • ${file.size || "0 B"}`);
    meta.title = file.modified ? `Modified ${file.modified}` : "";
    body.append(name, meta);

    const actions = el("div", "v-actions");

    const openBtn = el("button", "btn-ghost", "Open");
    openBtn.onclick = () => openPath(file.path);

    const pairBtn = el("button", "btn-primary", "🔗 Pair");
    pairBtn.onclick = () => openPairModal(file.path, file.name);

    actions.append(openBtn, pairBtn);
    body.appendChild(actions);
    card.append(preview, body);
    grid.appendChild(card);
  });
}

async function openPath(path) {
  const r = await callApi("open_path", path);
  if (r && !r.ok && r.error) showToast(r.error, true);
}

// ---------------------------------------------------------------------------
// Pair file modal
// ---------------------------------------------------------------------------

function openPairModal(filePath, fileName) {
  if (!appState || !appState.subjects.length) {
    showToast("Create a subject before pairing files.", true);
    return;
  }

  pendingPairPath = filePath;
  pendingPairName = fileName;
  $("pair-file-name").textContent = `File: ${fileName}`;
  $("pair-new-task").value = "";
  $("pair-error").textContent = "";

  const subSel = $("pair-subject-select");
  subSel.innerHTML = "";
  appState.subjects.forEach((s) => {
    const opt = el("option", "", s.name);
    opt.value = s.id;
    subSel.appendChild(opt);
  });
  subSel.value = activeSubjectId && appState.subjects.some((s) => s.id === activeSubjectId)
    ? activeSubjectId
    : appState.subjects[0].id;

  populatePairTasks();
  $("pair-modal").classList.remove("hidden");
  setTimeout(() => $("pair-new-task").focus(), 50);
}

function populatePairTasks() {
  const sub = appState?.subjects.find((s) => s.id === $("pair-subject-select").value);
  const taskSel = $("pair-task-select");
  taskSel.innerHTML = "";
  $("pair-error").textContent = "";

  const tasks = sub?.tasks || [];
  if (!tasks.length) {
    const opt = el("option", "", "No tasks yet — create one below");
    opt.value = "";
    taskSel.appendChild(opt);
    taskSel.disabled = true;
    return;
  }

  taskSel.disabled = false;
  tasks.forEach((t) => {
    const opt = el("option", "", t.title + (t.done ? " (done)" : ""));
    opt.value = t.id;
    taskSel.appendChild(opt);
  });
}

function closePairModal() {
  $("pair-modal").classList.add("hidden");
  pendingPairPath = null;
  pendingPairName = "";
  $("pair-error").textContent = "";
}

async function confirmPair() {
  $("pair-error").textContent = "";
  if (!pendingPairPath) {
    $("pair-error").textContent = "No file selected.";
    return;
  }

  const subId = $("pair-subject-select").value;
  if (!subId) {
    $("pair-error").textContent = "Create a subject first.";
    return;
  }

  const btn = $("pair-confirm");
  btn.disabled = true;
  try {
    const newTitle = $("pair-new-task").value.trim();
    const fileName = pendingPairName;
    let message = "";

    if (newTitle) {
      const res = await callApi("add_task", subId, newTitle, [pendingPairPath]);
      if (!res || !res.ok) {
        $("pair-error").textContent = (res && res.error) || "Could not create the task.";
        return;
      }
      message = `Paired "${fileName}" to new task "${newTitle}".`;
    } else {
      const taskId = $("pair-task-select").value;
      if (!taskId) {
        $("pair-error").textContent = "Choose a task or enter a new task title.";
        return;
      }
      const res = await callApi("pair_file_to_task", subId, taskId, pendingPairPath);
      if (!res || !res.ok) {
        $("pair-error").textContent = (res && res.error) || "Could not pair the file.";
        return;
      }
      const taskTitle = $("pair-task-select").selectedOptions[0]?.textContent || "task";
      message = `Paired "${fileName}" to "${taskTitle}".`;
    }

    closePairModal();
    await refreshState();
    showToast(message);
  } finally {
    btn.disabled = false;
  }
}

// ---------------------------------------------------------------------------
// Subject, task edit & archive modals
// ---------------------------------------------------------------------------

function openSubjectModal(subject = null) {
  editingSubjectId = subject ? subject.id : null;
  $("subject-modal-title").textContent = subject ? "Edit Subject" : "Create Subject";
  $("subject-save").textContent = subject ? "Save Changes" : "Create Subject";
  $("subject-name-input").value = subject ? subject.name : "";
  $("subject-color-input").value = (subject && subject.color) || "#6366f1";
  $("subject-error").textContent = "";
  $("subject-modal").classList.remove("hidden");
  setTimeout(() => {
    $("subject-name-input").focus();
    if (subject) $("subject-name-input").select();
  }, 50);
}

function closeSubjectModal() {
  $("subject-modal").classList.add("hidden");
  $("subject-error").textContent = "";
  editingSubjectId = null;
}

async function saveSubject() {
  const btn = $("subject-save");
  if (btn.disabled) return;
  const input = $("subject-name-input");
  const name = input.value.trim();
  const color = $("subject-color-input").value || "#6366f1";
  const editingId = editingSubjectId;
  const editing = Boolean(editingId);
  $("subject-error").textContent = "";

  if (!name) {
    $("subject-error").textContent = "Subject name cannot be empty.";
    input.focus();
    return;
  }

  btn.disabled = true;
  try {
    const res = editing
      ? await callApi("edit_subject", editingId, name, color)
      : await callApi("add_subject", name, color);
    if (!res || !res.ok) {
      $("subject-error").textContent =
        (res && res.error) || (editing ? "Could not update the subject." : "Could not create the subject.");
      return;
    }
    if (!editing) activeSubjectId = res.subject.id;
    closeSubjectModal();
    await refreshState();
    showToast(editing ? `Subject "${name}" updated.` : `Subject "${name}" created.`);
  } finally {
    btn.disabled = false;
  }
}

function openEditTaskModal(subjectId, task) {
  editingTaskRef = { subjectId, taskId: task.id };
  $("edit-task-input").value = task.title;
  $("edit-task-error").textContent = "";
  $("edit-task-modal").classList.remove("hidden");
  setTimeout(() => {
    $("edit-task-input").focus();
    $("edit-task-input").select();
  }, 50);
}

function closeEditTaskModal() {
  $("edit-task-modal").classList.add("hidden");
  $("edit-task-error").textContent = "";
  editingTaskRef = null;
}

async function saveEditTask() {
  const btn = $("edit-task-save");
  if (btn.disabled) return;
  const input = $("edit-task-input");
  const title = input.value.trim();
  $("edit-task-error").textContent = "";
  if (!editingTaskRef) {
    closeEditTaskModal();
    return;
  }
  if (!title) {
    $("edit-task-error").textContent = "Task title cannot be empty.";
    input.focus();
    return;
  }

  const ref = { ...editingTaskRef };
  btn.disabled = true;
  try {
    const res = await callApi("edit_task", ref.subjectId, ref.taskId, title);
    if (!res || !res.ok) {
      $("edit-task-error").textContent = (res && res.error) || "Could not update the task.";
      return;
    }
    closeEditTaskModal();
    await refreshState();
    showToast(`Task updated to "${title}".`);
  } finally {
    btn.disabled = false;
  }
}

async function archiveAndReset() {
  if (!confirm("Archive your current data safely and reset the app to a clean slate?")) return;
  const btn = $("btn-archive-reset");
  btn.disabled = true;
  try {
    const res = await callApi("archive_and_reset");
    if (!res || !res.ok) {
      if (res && res.error) showToast(res.error, true);
      return;
    }
    closeModals();
    clearSensitiveUI();
    resetTimer();
    await refreshState();
    resetTimer();
    alert(`Archived safely to:\n${res.archive_path}\n\nYour workspace is now clean.`);
    showToast("Workspace archived and reset.");
  } finally {
    btn.disabled = false;
  }
}

function closeModals() {
  closePairModal();
  closeSubjectModal();
  closeEditTaskModal();
}

// ---------------------------------------------------------------------------
// Tabs, Pomodoro & Vision Guard
// ---------------------------------------------------------------------------

function switchTab(tab) {
  document.querySelectorAll(".nav-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tab);
  });
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("active", p.id === `tab-${tab}`);
  });
  if (tab === "browser" && !currentFolderData && appState) loadFolder("");
}

function getPomodoroMinutes() {
  const raw = Number(appState?.settings?.pomodoro_minutes);
  return Number.isFinite(raw) && raw > 0 ? Math.max(1, Math.round(raw)) : 25;
}

function renderTimer() {
  const m = String(Math.floor(timerSeconds / 60)).padStart(2, "0");
  const s = String(timerSeconds % 60).padStart(2, "0");
  $("timer-display").textContent = `${m}:${s}`;
}

function updateTimerCaption() {
  const mins = Math.max(1, Math.round(timerTotalSeconds / 60));
  const ttsOn = appState?.settings?.tts_enabled !== false;
  $("timer-caption").textContent = `${mins}-minute focus session${ttsOn ? " • voice cues on" : ""}`;
}

function stopTimer() {
  if (timerInterval) {
    clearInterval(timerInterval);
    timerInterval = null;
  }
}

function resetTimer() {
  stopTimer();
  timerTotalSeconds = getPomodoroMinutes() * 60;
  timerSeconds = timerTotalSeconds;
  renderTimer();
  updateTimerCaption();
}

function startTimer() {
  if (timerInterval || !appState) return;
  if (timerSeconds <= 0) timerSeconds = timerTotalSeconds;
  try {
    apiRef.speak("Focus session started.").catch(() => {});
  } catch (_) { /* TTS is optional */ }
  timerInterval = setInterval(tickTimer, 1000);
}

function tickTimer() {
  timerSeconds = Math.max(0, timerSeconds - 1);
  renderTimer();
  if (timerSeconds <= 0) finishTimer();
}

async function finishTimer() {
  stopTimer();
  const plannedMinutes = Math.max(1, Math.round(timerTotalSeconds / 60));
  try {
    apiRef.speak("Focus session complete. Great work.").catch(() => {});
  } catch (_) { /* TTS is optional */ }

  if (!appState) return;
  const res = await callApi("log_focus", plannedMinutes);
  if (res && res.ok) {
    await refreshState();
    showToast(`Focus session logged: ${plannedMinutes} min.`);
  } else if (res && res.error) {
    showToast(res.error, true);
  }
  resetTimer();
}

function setVisionBadge(status) {
  lastVisionStatus = status;
  const badge = $("vision-badge");
  const labels = {
    off: "OFF",
    starting: "STARTING",
    focused: "FOCUSED",
    away: "AWAY",
    no_camera: "NO CAMERA",
    unavailable: "UNAVAILABLE",
  };
  badge.dataset.status = status;
  badge.textContent = `Status: ${labels[status] || String(status).toUpperCase()}`;
}

function stopVisionPolling() {
  if (visionPoll) {
    clearInterval(visionPoll);
    visionPoll = null;
  }
}

function resetVisionUI() {
  stopVisionPolling();
  setVisionBadge("off");
}

function startVisionPolling() {
  if (visionPoll) return;
  visionPoll = setInterval(async () => {
    if (!appState) return;
    try {
      const s = await apiRef.vision_status();
      if (!appState) return;
      const previous = lastVisionStatus;
      setVisionBadge(s.status);
      if (s.status !== previous && (s.status === "no_camera" || s.status === "unavailable")) {
        stopVisionPolling();
        showToast(
          s.status === "no_camera"
            ? "No webcam found — Vision Guard stopped."
            : "Vision Guard is unavailable on this machine.",
          true
        );
      }
    } catch (err) {
      console.error("[SPI] vision_status failed:", err);
    }
  }, 1000);
}

// ---------------------------------------------------------------------------
// Event bindings
// ---------------------------------------------------------------------------

function bindEvents() {
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.onclick = () => switchTab(btn.dataset.tab);
  });

  // Tasks
  $("btn-add-task").onclick = addTaskFromInput;
  $("new-task-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      addTaskFromInput();
    }
  });

  // Subjects
  $("btn-new-subject").onclick = () => openSubjectModal();
  $("subject-cancel").onclick = closeSubjectModal;
  $("subject-save").onclick = saveSubject;
  $("subject-name-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      saveSubject();
    }
  });
  $("subject-modal").addEventListener("click", (e) => {
    if (e.target === $("subject-modal")) closeSubjectModal();
  });

  // Edit task modal
  $("edit-task-cancel").onclick = closeEditTaskModal;
  $("edit-task-save").onclick = saveEditTask;
  $("edit-task-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      saveEditTask();
    }
  });
  $("edit-task-modal").addEventListener("click", (e) => {
    if (e.target === $("edit-task-modal")) closeEditTaskModal();
  });

  // Pairing modal
  $("pair-subject-select").onchange = populatePairTasks;
  $("pair-cancel").onclick = closePairModal;
  $("pair-confirm").onclick = confirmPair;
  $("pair-new-task").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      confirmPair();
    }
  });
  $("pair-modal").addEventListener("click", (e) => {
    if (e.target === $("pair-modal")) closePairModal();
  });

  // Browser
  $("btn-pick-root").onclick = async () => {
    const r = await callApi("pick_root_folder");
    if (r && r.ok) {
      await loadFolder(r.path);
      showToast("Study folder updated.");
    }
  };
  $("btn-up-folder").onclick = () => {
    if (currentFolderData?.parent_path) loadFolder(currentFolderData.parent_path);
  };
  $("btn-refresh-folder").onclick = () => {
    loadFolder(currentFolderData?.current_path || "");
  };

  // Archive & Reset, Lock
  $("btn-archive-reset").onclick = archiveAndReset;
  $("btn-lock").onclick = lockVault;

  // Timer
  $("btn-timer-start").onclick = startTimer;
  $("btn-timer-pause").onclick = stopTimer;
  $("btn-timer-reset").onclick = resetTimer;

  // Vision Guard
  $("btn-vision-on").onclick = async () => {
    const s = await callApi("toggle_vision", true);
    if (!s) return;
    setVisionBadge(s.status || "starting");
    startVisionPolling();
  };
  $("btn-vision-off").onclick = async () => {
    await callApi("toggle_vision", false);
    resetVisionUI();
  };

  // Escape closes any open modal
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    if (!$("pair-modal").classList.contains("hidden")) closePairModal();
    if (!$("subject-modal").classList.contains("hidden")) closeSubjectModal();
    if (!$("edit-task-modal").classList.contains("hidden")) closeEditTaskModal();
  });
}

boot();
