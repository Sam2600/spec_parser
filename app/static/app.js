/* Excel Spec Parser — frontend logic. Vanilla JS, no dependencies. */
(function () {
  "use strict";

  const ACCEPTED_EXT = ".xlsx";

  // DOM refs --------------------------------------------------------------
  const form = document.getElementById("upload-form");
  const dropzone = document.getElementById("dropzone");
  const fileInput = document.getElementById("file-input");
  const fileLabel = document.getElementById("file-label");
  const uploadBtn = document.getElementById("upload-btn");
  const resetBtn = document.getElementById("reset-btn");
  const statusEl = document.getElementById("status");
  const resultCard = document.getElementById("result-card");
  const resultWorkbook = document.getElementById("result-workbook");
  const resultSheets = document.getElementById("result-sheets");
  const resultOutput = document.getElementById("result-output");
  const previewBtn = document.getElementById("preview-btn");
  const classifyBtn = document.getElementById("classify-btn");
  const copyBtn = document.getElementById("copy-btn");
  const jsonPreview = document.getElementById("json-preview");

  // Classification UI
  const classifyCard = document.getElementById("classify-card");
  const classifyStatus = document.getElementById("classify-status");
  const classifySummary = document.getElementById("classify-summary");
  const classifyTableWrap = document.getElementById("classify-table-wrap");
  const classifyTbody = document.getElementById("classify-tbody");
  const classifyJsonPre = document.getElementById("classify-json");
  const runClassifyBtn = document.getElementById("run-classify-btn");
  const classifyJsonBtn = document.getElementById("classify-json-btn");
  const classifyDownload = document.getElementById("classify-download");
  const ctxProjectType = document.getElementById("ctx-project-type");
  const ctxSheetHints = document.getElementById("ctx-sheet-hints");
  const ctxTerminology = document.getElementById("ctx-terminology");

  let selectedFile = null;
  let lastOutputName = null;
  let lastJsonText = null;
  let lastClassifyResult = null;
  let lastClassifyOutputName = null;

  // Helpers ---------------------------------------------------------------

  function setStatus(kind, message, opts) {
    opts = opts || {};
    statusEl.hidden = false;
    statusEl.className = "status is-" + kind;
    statusEl.innerHTML = "";
    if (opts.spinner) {
      const sp = document.createElement("span");
      sp.className = "spinner";
      statusEl.appendChild(sp);
    }
    const text = document.createElement("span");
    text.textContent = message;
    statusEl.appendChild(text);
  }

  function clearStatus() {
    statusEl.hidden = true;
    statusEl.textContent = "";
  }

  function setFile(file) {
    if (file && !file.name.toLowerCase().endsWith(ACCEPTED_EXT)) {
      setStatus("error", "Only .xlsx files are accepted.");
      return;
    }
    selectedFile = file || null;
    if (selectedFile) {
      dropzone.classList.add("has-file");
      fileLabel.hidden = false;
      fileLabel.textContent =
        selectedFile.name + "  (" + formatBytes(selectedFile.size) + ")";
      uploadBtn.disabled = false;
      resetBtn.disabled = false;
      clearStatus();
    } else {
      dropzone.classList.remove("has-file");
      fileLabel.hidden = true;
      fileLabel.textContent = "";
      uploadBtn.disabled = true;
      resetBtn.disabled = true;
    }
  }

  function formatBytes(n) {
    if (!Number.isFinite(n)) return "";
    if (n < 1024) return n + " B";
    if (n < 1024 * 1024) return (n / 1024).toFixed(1) + " KB";
    return (n / (1024 * 1024)).toFixed(2) + " MB";
  }

  function basename(path) {
    if (!path) return "";
    const parts = String(path).split(/[\\/]/);
    return parts[parts.length - 1] || "";
  }

  function resetAll() {
    setFile(null);
    fileInput.value = "";
    resultCard.hidden = true;
    jsonPreview.hidden = true;
    jsonPreview.textContent = "";
    copyBtn.hidden = true;
    lastOutputName = null;
    lastJsonText = null;
    resetClassifyUI();
    clearStatus();
  }

  function resetClassifyUI() {
    classifyCard.hidden = true;
    classifyStatus.hidden = true;
    classifyStatus.textContent = "";
    classifySummary.hidden = true;
    classifySummary.innerHTML = "";
    classifyTableWrap.hidden = true;
    classifyTbody.innerHTML = "";
    classifyJsonPre.hidden = true;
    classifyJsonPre.textContent = "";
    classifyJsonBtn.hidden = true;
    classifyDownload.hidden = true;
    classifyDownload.removeAttribute("href");
    lastClassifyResult = null;
    lastClassifyOutputName = null;
  }

  function setClassifyStatus(kind, message, opts) {
    opts = opts || {};
    classifyStatus.hidden = false;
    classifyStatus.className = "status is-" + kind;
    classifyStatus.innerHTML = "";
    if (opts.spinner) {
      const sp = document.createElement("span");
      sp.className = "spinner";
      classifyStatus.appendChild(sp);
    }
    const text = document.createElement("span");
    text.textContent = message;
    classifyStatus.appendChild(text);
  }

  // Drag & drop ----------------------------------------------------------

  ["dragenter", "dragover"].forEach(function (ev) {
    dropzone.addEventListener(ev, function (e) {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.add("is-dragover");
    });
  });

  ["dragleave", "drop"].forEach(function (ev) {
    dropzone.addEventListener(ev, function (e) {
      e.preventDefault();
      e.stopPropagation();
      dropzone.classList.remove("is-dragover");
    });
  });

  dropzone.addEventListener("drop", function (e) {
    const dt = e.dataTransfer;
    if (!dt || !dt.files || dt.files.length === 0) return;
    setFile(dt.files[0]);
  });

  // File picker
  fileInput.addEventListener("change", function () {
    setFile(fileInput.files && fileInput.files[0]);
  });

  // Reset
  resetBtn.addEventListener("click", resetAll);

  // Upload (XHR so we can show progress) ---------------------------------

  form.addEventListener("submit", function (e) {
    e.preventDefault();
    if (!selectedFile) return;

    const data = new FormData();
    data.append("file", selectedFile, selectedFile.name);

    uploadBtn.disabled = true;
    resetBtn.disabled = true;
    resultCard.hidden = true;
    jsonPreview.hidden = true;
    copyBtn.hidden = true;
    setStatus("pending", "Uploading 0%...", { spinner: true });

    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/upload", true);

    xhr.upload.addEventListener("progress", function (evt) {
      if (evt.lengthComputable) {
        const pct = Math.round((evt.loaded / evt.total) * 100);
        if (pct < 100) {
          setStatus("pending", "Uploading " + pct + "%...", { spinner: true });
        } else {
          setStatus("pending", "Parsing workbook...", { spinner: true });
        }
      }
    });

    xhr.onerror = function () {
      uploadBtn.disabled = false;
      resetBtn.disabled = false;
      setStatus("error", "Network error. Could not reach the server.");
    };

    xhr.onload = function () {
      uploadBtn.disabled = false;
      resetBtn.disabled = false;

      let payload = null;
      try {
        payload = xhr.responseText ? JSON.parse(xhr.responseText) : null;
      } catch (err) {
        payload = null;
      }

      if (xhr.status >= 200 && xhr.status < 300 && payload) {
        showResult(payload);
        setStatus("success", "Workbook parsed successfully.");
      } else {
        const detail =
          (payload && (payload.detail || payload.message)) ||
          xhr.statusText ||
          "Upload failed.";
        const msg =
          typeof detail === "string" ? detail : JSON.stringify(detail);
        setStatus("error", "Error " + xhr.status + ": " + msg);
      }
    };

    xhr.send(data);
  });

  function showResult(payload) {
    resultCard.hidden = false;
    resultWorkbook.textContent = payload.workbook_name || "—";
    resultSheets.textContent =
      payload.sheet_count != null ? String(payload.sheet_count) : "—";
    resultOutput.textContent = payload.output_file || "—";
    lastOutputName = basename(payload.output_file);
    jsonPreview.hidden = true;
    jsonPreview.textContent = "";
    copyBtn.hidden = true;
    lastJsonText = null;
    resetClassifyUI();
  }

  // Preview JSON ---------------------------------------------------------

  previewBtn.addEventListener("click", function () {
    if (!lastOutputName) return;
    previewBtn.disabled = true;
    const prevLabel = previewBtn.textContent;
    previewBtn.textContent = "Loading...";

    fetch("/output/" + encodeURIComponent(lastOutputName))
      .then(function (res) {
        return res.text().then(function (text) {
          if (!res.ok) {
            let detail = text;
            try {
              const parsed = JSON.parse(text);
              detail = parsed.detail || text;
            } catch (e) {
              /* keep raw */
            }
            throw new Error("HTTP " + res.status + ": " + detail);
          }
          return text;
        });
      })
      .then(function (text) {
        let pretty = text;
        try {
          pretty = JSON.stringify(JSON.parse(text), null, 2);
        } catch (e) {
          /* serve as-is */
        }
        lastJsonText = pretty;
        jsonPreview.textContent = pretty;
        jsonPreview.hidden = false;
        copyBtn.hidden = false;
      })
      .catch(function (err) {
        setStatus("error", "Could not load JSON: " + err.message);
      })
      .finally(function () {
        previewBtn.disabled = false;
        previewBtn.textContent = prevLabel;
      });
  });

  copyBtn.addEventListener("click", function () {
    if (!lastJsonText) return;
    const done = function () {
      const prev = copyBtn.textContent;
      copyBtn.textContent = "Copied!";
      setTimeout(function () {
        copyBtn.textContent = prev;
      }, 1500);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(lastJsonText).then(done, function () {
        fallbackCopy(lastJsonText);
        done();
      });
    } else {
      fallbackCopy(lastJsonText);
      done();
    }
  });

  function fallbackCopy(text) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
    } catch (e) {
      /* ignore */
    }
    document.body.removeChild(ta);
  }

  // Classification -------------------------------------------------------

  function parseJsonOrEmpty(raw, fieldLabel) {
    const text = (raw || "").trim();
    if (!text) return {};
    try {
      const parsed = JSON.parse(text);
      if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
        return parsed;
      }
      throw new Error("must be a JSON object");
    } catch (err) {
      throw new Error(fieldLabel + ": " + err.message);
    }
  }

  function buildContext() {
    const projectType = (ctxProjectType.value || "").trim();
    const sheetHints = parseJsonOrEmpty(ctxSheetHints.value, "Sheet hints");
    const terminology = parseJsonOrEmpty(ctxTerminology.value, "Terminology");
    const ctx = {};
    if (projectType) ctx.project_type = projectType;
    if (Object.keys(sheetHints).length > 0) ctx.sheet_hints = sheetHints;
    if (Object.keys(terminology).length > 0) ctx.terminology = terminology;
    return Object.keys(ctx).length ? ctx : null;
  }

  function confidenceClass(c) {
    if (c >= 0.7) return "is-strong";
    if (c >= 0.45) return "is-possible";
    return "is-weak";
  }

  function renderClassifyResult(payload) {
    lastClassifyResult = payload.result;
    lastClassifyOutputName = basename(payload.output_file || "");

    const result = payload.result || {};
    const sheets = result.classified_sheets || [];

    // Summary
    const counts = {};
    sheets.forEach(function (s) {
      counts[s.sheet_type] = (counts[s.sheet_type] || 0) + 1;
    });
    classifySummary.hidden = false;
    classifySummary.innerHTML = "";
    Object.keys(counts)
      .sort()
      .forEach(function (type) {
        const pill = document.createElement("span");
        pill.className = "pill type-" + type;
        pill.textContent = type + " · " + counts[type];
        classifySummary.appendChild(pill);
      });

    // Table
    classifyTbody.innerHTML = "";
    sheets.forEach(function (s) {
      const tr = document.createElement("tr");

      const tdName = document.createElement("td");
      tdName.className = "sheet-name";
      tdName.textContent = s.sheet_name;
      tr.appendChild(tdName);

      const tdType = document.createElement("td");
      const typePill = document.createElement("span");
      typePill.className = "pill type-" + s.sheet_type;
      typePill.textContent = s.sheet_type;
      tdType.appendChild(typePill);
      tr.appendChild(tdType);

      const tdConf = document.createElement("td");
      tdConf.className = "confidence " + confidenceClass(s.confidence || 0);
      tdConf.textContent = (Math.round((s.confidence || 0) * 1000) / 10) + "%";
      tr.appendChild(tdConf);

      const tdScore = document.createElement("td");
      tdScore.className = "score";
      tdScore.textContent = String(s.score);
      tr.appendChild(tdScore);

      const tdRules = document.createElement("td");
      tdRules.className = "rules";
      const rules = (s.matched_rules || []).map(function (r) { return r.name; });
      tdRules.textContent = rules.length ? rules.join(", ") : "—";
      tr.appendChild(tdRules);

      classifyTbody.appendChild(tr);
    });
    classifyTableWrap.hidden = false;

    // JSON toggle + download
    classifyJsonBtn.hidden = false;
    classifyJsonPre.textContent = JSON.stringify(result, null, 2);

    if (lastClassifyOutputName) {
      classifyDownload.href = "/classified/" + encodeURIComponent(lastClassifyOutputName);
      classifyDownload.setAttribute("download", lastClassifyOutputName);
      classifyDownload.hidden = false;
    } else {
      classifyDownload.hidden = true;
      classifyDownload.removeAttribute("href");
    }
  }

  classifyBtn.addEventListener("click", function () {
    if (!lastOutputName) return;
    classifyCard.hidden = false;
    classifyCard.scrollIntoView({ behavior: "smooth", block: "start" });
  });

  classifyJsonBtn.addEventListener("click", function () {
    const willShow = classifyJsonPre.hidden;
    classifyJsonPre.hidden = !willShow;
    classifyJsonBtn.textContent = willShow ? "Hide JSON" : "View JSON";
  });

  runClassifyBtn.addEventListener("click", function () {
    if (!lastOutputName) {
      setClassifyStatus("error", "Upload a workbook first.");
      return;
    }

    let context;
    try {
      context = buildContext();
    } catch (err) {
      setClassifyStatus("error", err.message);
      return;
    }

    runClassifyBtn.disabled = true;
    setClassifyStatus("pending", "Classifying sheets...", { spinner: true });
    classifyTableWrap.hidden = true;
    classifySummary.hidden = true;
    classifyJsonPre.hidden = true;
    classifyJsonBtn.hidden = true;
    classifyDownload.hidden = true;

    const body = { filename: lastOutputName, save: true };
    if (context) body.context = context;

    fetch("/classify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    })
      .then(function (res) {
        return res.text().then(function (text) {
          if (!res.ok) {
            let detail = text;
            try {
              detail = JSON.parse(text).detail || text;
            } catch (e) {
              /* keep raw */
            }
            throw new Error("HTTP " + res.status + ": " + detail);
          }
          return JSON.parse(text);
        });
      })
      .then(function (payload) {
        renderClassifyResult(payload);
        setClassifyStatus(
          "success",
          "Classified " + payload.sheet_count + " sheet" +
            (payload.sheet_count === 1 ? "" : "s") + "."
        );
      })
      .catch(function (err) {
        setClassifyStatus("error", err.message);
      })
      .finally(function () {
        runClassifyBtn.disabled = false;
      });
  });
})();
