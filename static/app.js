"use strict";
// Progressive enhancement. The form and the result page also work with this file switched off.
(function () {
  var MAX_BYTES = 5 * 1024 * 1024;
  var view = document.getElementById("view");
  if (!view) return;
  var reduceMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var savedForm = null; // the form view, kept in memory while a result is shown
  var clearFileOnReturn = false;

  // ----- Result page: count the score up to its real value -----
  function initReport() {
    var score = document.getElementById("score-number");
    if (!score) return;
    var target = parseInt(score.getAttribute("data-score"), 10);
    if (isNaN(target) || reduceMotion || target === 0) return;
    var start = null;
    var duration = 1300;
    score.textContent = "0";
    function frame(now) {
      if (start === null) start = now;
      var t = Math.min((now - start) / duration, 1);
      var eased = 1 - Math.pow(1 - t, 3);
      score.textContent = String(Math.round(target * eased));
      if (t < 1) window.requestAnimationFrame(frame);
      else score.textContent = String(target);
    }
    window.requestAnimationFrame(frame);
  }

  function setScene(name, title) {
    document.body.setAttribute("data-scene", name);
    document.title = title;
  }

  function showResult(html) {
    savedForm = Array.prototype.slice.call(view.childNodes);
    var template = document.createElement("template");
    template.innerHTML = html; // our own server-rendered page; resume text is escaped there
    while (view.firstChild) view.removeChild(view.firstChild);
    view.appendChild(template.content);
    setScene("result", "Your result · ATS Resume Score Checker");
    window.scrollTo(0, 0);
    initReport();
    var heading = document.getElementById("report-title");
    if (heading) heading.focus({ preventScroll: true });
    window.history.pushState({ view: "result" }, "", "#result");
  }

  function restoreForm() {
    if (!savedForm) return false;
    while (view.firstChild) view.removeChild(view.firstChild);
    savedForm.forEach(function (node) { view.appendChild(node); });
    setScene("upload", "ATS Resume Score Checker");
    var progress = document.getElementById("progress");
    var button = document.getElementById("submit");
    if (progress) progress.hidden = true;
    if (button) button.disabled = false;
    if (clearFileOnReturn) { // the form's own elements are back in the page now
      var input = document.getElementById("resume-upload");
      var name = document.getElementById("file-name");
      if (input) input.value = "";
      if (name) name.textContent = "";
      clearFileOnReturn = false;
    }
    window.scrollTo(0, 0);
    return true;
  }

  window.addEventListener("popstate", function () {
    if (!window.location.hash && !restoreForm() && document.getElementById("score-number")) window.location.reload();
  });

  document.addEventListener("click", function (event) {
    var again = event.target.closest && event.target.closest("#again");
    if (again && savedForm) {
      event.preventDefault();
      clearFileOnReturn = true;
      window.history.back();
      return;
    }
    if (event.target.closest && event.target.closest("#print")) window.print();
  });

  initReport();

  // ----- Upload form -----
  var form = document.getElementById("check");
  if (!form || !window.FormData || !window.XMLHttpRequest) return;
  var input = document.getElementById("resume-upload");
  var drop = document.getElementById("drop");
  var fileName = document.getElementById("file-name");
  var error = document.getElementById("error");
  var button = document.getElementById("submit");
  var progress = document.getElementById("progress");
  var fill = document.getElementById("progress-fill");
  var progressText = document.getElementById("progress-text");

  function megabytes(bytes) { return (bytes / (1024 * 1024)).toFixed(1) + " MB"; }

  function fileProblem() {
    var file = input.files && input.files[0];
    if (!file) return "Choose a resume file first.";
    if (!/\.(pdf|docx|txt)$/i.test(file.name)) return "Use a PDF, DOCX or TXT file.";
    if (file.size > MAX_BYTES) return "That file is " + megabytes(file.size) + ". The limit is 5 MB.";
    if (file.size === 0) return "That file is empty.";
    return "";
  }

  function showFile() {
    var file = input.files && input.files[0];
    fileName.textContent = file ? file.name + " (" + megabytes(file.size) + ")" : "";
    error.textContent = file ? fileProblem() : "";
  }

  function fail(message) {
    error.textContent = message;
    progress.hidden = true;
    button.disabled = false;
  }

  input.addEventListener("change", showFile);
  ["dragenter", "dragover"].forEach(function (name) {
    drop.addEventListener(name, function (event) { event.preventDefault(); drop.classList.add("over"); });
  });
  ["dragleave", "drop"].forEach(function (name) {
    drop.addEventListener(name, function (event) { event.preventDefault(); drop.classList.remove("over"); });
  });
  drop.addEventListener("drop", function (event) {
    if (event.dataTransfer && event.dataTransfer.files.length) {
      input.files = event.dataTransfer.files;
      showFile();
    }
  });
  // A file dropped outside the box should not make the browser leave the page
  ["dragover", "drop"].forEach(function (name) {
    window.addEventListener(name, function (event) { if (!drop.contains(event.target)) event.preventDefault(); });
  });

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    var problem = fileProblem();
    if (problem) { fail(problem); input.focus(); return; }

    var request = new XMLHttpRequest();
    request.open("POST", form.action);
    request.setRequestHeader("X-Requested-With", "fetch");
    request.timeout = 60000;
    request.upload.onprogress = function (e) {
      if (e.lengthComputable) {
        var percent = Math.round((100 * e.loaded) / e.total);
        fill.style.width = percent + "%";
        progressText.textContent = "Uploading " + percent + "%";
      }
    };
    request.upload.onload = function () {
      progress.classList.add("working");
      fill.style.width = "";
      progressText.textContent = "Reading and scoring your resume…";
    };
    request.onload = function () {
      if (request.status === 200) { showResult(request.responseText); return; }
      var message = "The server could not process that file. Try again.";
      try { message = JSON.parse(request.responseText).error || message; } catch (ignored) { /* not JSON */ }
      fail(message);
    };
    request.onerror = function () { fail("Could not reach the server. Check your connection and try again."); };
    request.ontimeout = function () { fail("That took too long. Try a smaller file."); };

    error.textContent = "";
    progress.classList.remove("working");
    fill.style.width = "0%";
    progressText.textContent = "Uploading…";
    progress.hidden = false;
    button.disabled = true;
    request.send(new FormData(form));
  });
})();
