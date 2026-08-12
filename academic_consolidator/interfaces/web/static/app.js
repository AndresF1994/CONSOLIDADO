const thresholdsNode = document.getElementById("thresholds");
const resultsNode = document.getElementById("results");
const statusBadge = document.getElementById("status-badge");
const uploadForm = document.getElementById("upload-form");
const pathForm = document.getElementById("path-form");
const fileInput = document.getElementById("upload-files");
const uploadSelection = document.getElementById("upload-selection");
const dropzone = document.querySelector(".dropzone");
const cleanupRunsButton = document.getElementById("cleanup-runs-button");

function setStatus(mode, text) {
  statusBadge.className = `status-badge ${mode}`;
  statusBadge.textContent = text;
}

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function updateFileSelection() {
  const count = fileInput.files?.length ?? 0;
  if (!count) {
    uploadSelection.textContent = "No hay archivos seleccionados.";
    return;
  }
  const names = Array.from(fileInput.files)
    .slice(0, 3)
    .map((file) => file.name)
    .join(", ");
  const suffix = count > 3 ? ` y ${count - 3} mas` : "";
  uploadSelection.textContent = `${count} archivo(s): ${names}${suffix}`;
}

function renderThresholds(payload) {
  const performanceCards = payload.performance_levels.map(
    (rule) => `
      <article class="threshold-card fade-in">
        <strong>${escapeHtml(rule.name)}</strong>
        <span>${rule.lower_bound} <= nota ${rule.upper_bound === null ? "" : `< ${rule.upper_bound}`}</span>
      </article>
    `,
  );

  const alertCards = payload.alerts.map(
    (rule) => `
      <article class="threshold-card fade-in">
        <strong>${escapeHtml(rule.name)}</strong>
        <span>nota ${escapeHtml(rule.comparator)} ${rule.value}</span>
      </article>
    `,
  );

  thresholdsNode.innerHTML = [...performanceCards, ...alertCards].join("");
}

function renderResults(payload) {
  const issues = Array.isArray(payload.issues) ? payload.issues : [];
  const summaryRows = Array.isArray(payload.summary_rows) ? payload.summary_rows : [];
  const allIssuesArePdfWarnings =
    issues.length > 0 &&
    Number(payload.files_processed || 0) === 0 &&
    issues.every(
      (issue) =>
        typeof issue.archivo === "string" &&
        issue.archivo.toLowerCase().endsWith(".pdf") &&
        String(issue.mensaje || "").includes("PDF"),
    );
  const issueMarkup = issues.length
    ? `
      <div class="issues-list">
        ${issues
          .slice(0, 12)
          .map(
            (issue) => `
              <article class="issue-item ${escapeHtml(issue.severidad || "")}">
                <strong>${escapeHtml(issue.mensaje || "Incidencia registrada")}</strong>
                <small>Archivo: ${escapeHtml(issue.archivo || "-")} | Curso: ${escapeHtml(issue.curso || "-")} | Severidad: ${escapeHtml(issue.severidad || "-")}</small>
              </article>
            `,
          )
          .join("")}
      </div>
    `
    : `<p class="empty-state">No se registraron incidencias para esta corrida.</p>`;

  const summaryTableRows = summaryRows
    .map(
      (row) => `
        <tr>
          <td>${escapeHtml(row.seccion || "-")}</td>
          <td>${escapeHtml(row.indicador || "-")}</td>
          <td>${escapeHtml(row.valor ?? row.mensaje ?? "-")}</td>
        </tr>
      `,
    )
    .join("");

  const downloadMarkup = payload.download_url
    ? `<a class="download-link" href="${escapeHtml(payload.download_url)}">Descargar reporte Excel</a>`
    : "";

  const infoMarkup = allIssuesArePdfWarnings
    ? `
      <section class="section-block info-block">
        <h3>Que paso con esta corrida</h3>
        <p>
          Los archivos cargados son PDFs. En esta aplicacion principal el analisis automatico solo se ejecuta sobre
          CSV, XLSX o XLS ya estructurados. Los PDFs se registran como detectados, pero no se analizan todavia en este flujo.
        </p>
      </section>
    `
    : "";

  resultsNode.innerHTML = `
    <div class="results-grid fade-in">
      <div class="metrics-grid">
        <article class="metric-card">
          <span>Archivos detectados</span>
          <strong>${escapeHtml(payload.files_detected || 0)}</strong>
        </article>
        <article class="metric-card">
          <span>Archivos procesados</span>
          <strong>${escapeHtml(payload.files_processed || 0)}</strong>
        </article>
        <article class="metric-card">
          <span>Estudiantes analizados</span>
          <strong>${escapeHtml(payload.students_analyzed || 0)}</strong>
        </article>
        <article class="metric-card">
          <span>Alertas por asignatura</span>
          <strong>${escapeHtml(payload.subject_alerts || 0)}</strong>
        </article>
      </div>

      <div class="run-meta">
        <div><strong>Corrida:</strong> <code>${escapeHtml(payload.run_id || "sin_id")}</code></div>
        <div><strong>Entrada:</strong> <code>${escapeHtml(payload.input_dir || "-")}</code></div>
        <div><strong>Salida:</strong> <code>${escapeHtml(payload.output_path || "-")}</code></div>
        ${downloadMarkup}
      </div>

      ${infoMarkup}

      <section class="section-block">
        <h3>Resumen general</h3>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Seccion</th>
                <th>Indicador</th>
                <th>Valor</th>
              </tr>
            </thead>
            <tbody>${summaryTableRows}</tbody>
          </table>
        </div>
      </section>

      <section class="section-block">
        <h3>Incidencias</h3>
        ${issueMarkup}
      </section>
    </div>
  `;
}

function renderError(message) {
  resultsNode.innerHTML = `
    <div class="empty-state large fade-in">
      <strong>No fue posible completar la corrida.</strong>
      <span>${escapeHtml(message)}</span>
    </div>
  `;
}

async function loadThresholds() {
  try {
    const response = await fetch("/api/v1/config/thresholds");
    if (!response.ok) {
      throw new Error("No se pudieron cargar las reglas del sistema.");
    }
    const payload = await response.json();
    renderThresholds(payload);
  } catch (error) {
    thresholdsNode.innerHTML = `<p class="empty-state">${escapeHtml(error.message)}</p>`;
  }
}

async function submitUpload(event) {
  event.preventDefault();
  if (!fileInput.files?.length) {
    setStatus("error", "Faltan archivos");
    renderError("Selecciona al menos un archivo antes de ejecutar el analisis.");
    return;
  }

  setStatus("running", "Procesando archivos");
  resultsNode.innerHTML = `<div class="empty-state large fade-in"><strong>Procesando carga...</strong><span>Estamos guardando archivos y ejecutando el analisis.</span></div>`;

  const formData = new FormData(uploadForm);

  try {
    const response = await fetch("/api/v1/analysis/upload", {
      method: "POST",
      body: formData,
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || "No se pudo procesar la carga.");
    }
    setStatus("success", "Corrida completada");
    renderResults(payload);
    uploadForm.reset();
    updateFileSelection();
  } catch (error) {
    setStatus("error", "Error");
    renderError(error.message);
  }
}

async function submitPath(event) {
  event.preventDefault();
  setStatus("running", "Procesando carpeta");
  resultsNode.innerHTML = `<div class="empty-state large fade-in"><strong>Analizando carpeta...</strong><span>Estamos ejecutando el pipeline sobre la ruta indicada.</span></div>`;

  const payload = {
    input_dir: pathForm.elements.input_dir.value,
    report_name: pathForm.elements.report_name.value || null,
  };

  try {
    const response = await fetch("/api/v1/analysis/from-path", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.detail || "No se pudo analizar la carpeta.");
    }
    setStatus("success", "Corrida completada");
    renderResults(data);
  } catch (error) {
    setStatus("error", "Error");
    renderError(error.message);
  }
}

async function cleanupSavedRuns() {
  const confirmed = window.confirm(
    "Esto eliminara las corridas web guardadas y sus reportes anteriores. Quieres continuar?",
  );
  if (!confirmed) {
    return;
  }

  setStatus("running", "Limpiando corridas");
  resultsNode.innerHTML = `<div class="empty-state large fade-in"><strong>Limpiando artefactos web...</strong><span>Estamos eliminando corridas anteriores y sus reportes asociados.</span></div>`;

  try {
    const response = await fetch("/api/v1/analysis/runs/cleanup", {
      method: "POST",
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.detail || "No se pudieron limpiar las corridas guardadas.");
    }

    setStatus("success", "Limpieza completada");
    resultsNode.innerHTML = `
      <div class="results-grid fade-in">
        <section class="section-block info-block">
          <h3>Limpieza completada</h3>
          <p>${escapeHtml(payload.message)}</p>
        </section>
        <div class="metrics-grid">
          <article class="metric-card">
            <span>Corridas eliminadas</span>
            <strong>${escapeHtml(payload.removed_run_dirs || 0)}</strong>
          </article>
          <article class="metric-card">
            <span>Salidas eliminadas</span>
            <strong>${escapeHtml(payload.removed_output_dirs || 0)}</strong>
          </article>
          <article class="metric-card">
            <span>Archivos auxiliares</span>
            <strong>${escapeHtml(payload.removed_upload_files || 0)}</strong>
          </article>
        </div>
      </div>
    `;
  } catch (error) {
    setStatus("error", "Error");
    renderError(error.message);
  }
}

["dragenter", "dragover"].forEach((type) => {
  dropzone.addEventListener(type, (event) => {
    event.preventDefault();
    dropzone.classList.add("drag-over");
  });
});

["dragleave", "drop"].forEach((type) => {
  dropzone.addEventListener(type, (event) => {
    event.preventDefault();
    dropzone.classList.remove("drag-over");
  });
});

fileInput.addEventListener("change", updateFileSelection);
uploadForm.addEventListener("submit", submitUpload);
pathForm.addEventListener("submit", submitPath);
cleanupRunsButton.addEventListener("click", cleanupSavedRuns);

loadThresholds();
