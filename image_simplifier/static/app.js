"use strict";

const DEBOUNCE_MILLISECONDS = 200;
const MIN_SCALE = 0.02;
const MAX_SCALE = 64;

const fileInput = document.getElementById("file");
const settingsForm = document.getElementById("settings");
const statusText = document.getElementById("status");
const shuffleButton = document.getElementById("shuffle");
const recalculateButton = document.getElementById("recalculate");
const saveButton = document.getElementById("save");
const originalImage = document.getElementById("original");
const resultImage = document.getElementById("result");
const clustersImage = document.getElementById("clusters");
const previewImages = [originalImage, resultImage, clustersImage];
const viewports = [...document.querySelectorAll(".viewport")];

let currentImage = null; // { id, name }
let seed = createSeed();
let view = { scale: 1, x: 0, y: 0 };
let lastPointer = { x: 0, y: 0 };

// --- Server communication ---------------------------------------------------

async function request(url, options) {
  let response;
  try {
    response = await fetch(url, options);
  } catch {
    throw new Error("The program does not respond. Is it still running?");
  }
  if (!response.ok) {
    throw new Error((await response.json()).error);
  }
  return response;
}

async function fetchResult(imageId, extraParameters = {}) {
  const parameters = new URLSearchParams(new FormData(settingsForm));
  parameters.set("id", imageId);
  for (const [name, value] of Object.entries(extraParameters)) {
    parameters.set(name, value);
  }
  const response = await request(`/api/result.png?${parameters}`);
  return {
    colorCount: Number(response.headers.get("X-Color-Count")),
    blob: await response.blob(),
  };
}

// --- Opening, updating and saving -------------------------------------------

async function openFile(file) {
  showStatus("Loading image …");
  try {
    const response = await request("/api/images", { method: "POST", body: file });
    const { id } = await response.json();
    await showImage(originalImage, file);
    currentImage = { id, name: file.name };
    resultImage.hidden = true;
    clustersImage.hidden = true;
    saveButton.disabled = true;
    shuffleButton.disabled = false;
    recalculateButton.disabled = false;
    fitView();
    updatePreviews();
  } catch (error) {
    showStatus(error.message, true);
  }
}

/** Runs one update at a time; changes made meanwhile cause one more update. */
const updatePreviews = (() => {
  let isRunning = false;
  let isOutdated = false;

  return async () => {
    isOutdated = true;
    if (isRunning || !currentImage) {
      return;
    }
    isRunning = true;
    while (isOutdated) {
      isOutdated = false;
      await loadPreviews(() => isOutdated);
    }
    isRunning = false;
  };
})();

async function loadPreviews(isOutdated) {
  const { id } = currentImage;
  showStatus("Calculating …");
  saveButton.disabled = true;
  try {
    const result = await fetchResult(id);
    if (isOutdated()) {
      return;
    }
    const clusters = await fetchResult(id, { seed });
    if (isOutdated()) {
      return;
    }
    await showImage(resultImage, result.blob);
    await showImage(clustersImage, clusters.blob);
    saveButton.disabled = isOutdated();
    const unit = result.colorCount === 1 ? "color" : "colors";
    showStatus(`${currentImage.name}: ${result.colorCount} ${unit}`);
  } catch (error) {
    showStatus(error.message, true);
  }
}

async function showImage(element, blob) {
  const previousUrl = element.src;
  element.src = URL.createObjectURL(blob);
  await element.decode();
  element.hidden = false;
  if (previousUrl) {
    URL.revokeObjectURL(previousUrl);
  }
}

function saveResult() {
  const link = document.createElement("a");
  link.href = resultImage.src;
  link.download = `${currentImage.name.replace(/\.png$/i, "")}_simplified.png`;
  link.click();
}

function showStatus(message, isError = false) {
  statusText.textContent = message;
  statusText.classList.toggle("error", isError);
}

function showSettingValues() {
  for (const setting of settingsForm.querySelectorAll(".setting")) {
    setting.querySelector("output").value = setting.querySelector("input").value;
  }
}

function createSeed() {
  return Math.floor(Math.random() * 2 ** 32);
}

function debounce(action, milliseconds) {
  let timer;
  return () => {
    clearTimeout(timer);
    timer = setTimeout(action, milliseconds);
  };
}

// --- Shared zoom and pan ----------------------------------------------------

function applyView() {
  for (const image of previewImages) {
    image.style.transform = `translate(${view.x}px, ${view.y}px) scale(${view.scale})`;
    image.classList.toggle("enlarged", view.scale > 1);
  }
}

function fitView() {
  const { clientWidth, clientHeight } = viewports[0];
  const { naturalWidth, naturalHeight } = originalImage;
  const scale = Math.min(clientWidth / naturalWidth, clientHeight / naturalHeight, 1);
  view = {
    scale,
    x: (clientWidth - naturalWidth * scale) / 2,
    y: (clientHeight - naturalHeight * scale) / 2,
  };
  applyView();
}

function zoom(event) {
  event.preventDefault();
  const bounds = event.currentTarget.getBoundingClientRect();
  const pointerX = event.clientX - bounds.left;
  const pointerY = event.clientY - bounds.top;
  const requestedScale = view.scale * Math.exp(-event.deltaY * 0.0015);
  const scale = Math.min(MAX_SCALE, Math.max(MIN_SCALE, requestedScale));
  const factor = scale / view.scale;
  view = {
    scale,
    x: pointerX - (pointerX - view.x) * factor,
    y: pointerY - (pointerY - view.y) * factor,
  };
  applyView();
}

function startPan(event) {
  event.currentTarget.setPointerCapture(event.pointerId);
  lastPointer = { x: event.clientX, y: event.clientY };
}

function pan(event) {
  if (event.currentTarget.hasPointerCapture(event.pointerId)) {
    view.x += event.clientX - lastPointer.x;
    view.y += event.clientY - lastPointer.y;
    lastPointer = { x: event.clientX, y: event.clientY };
    applyView();
  }
}

// --- Event wiring -----------------------------------------------------------

const updatePreviewsSoon = debounce(updatePreviews, DEBOUNCE_MILLISECONDS);

fileInput.addEventListener("change", () => {
  const [file] = fileInput.files;
  if (file) {
    openFile(file);
  }
  fileInput.value = ""; // Allows opening the same file again.
});

settingsForm.addEventListener("input", () => {
  showSettingValues();
  updatePreviewsSoon();
});
settingsForm.addEventListener("submit", (event) => event.preventDefault());

shuffleButton.addEventListener("click", () => {
  seed = createSeed();
  updatePreviews();
});
recalculateButton.addEventListener("click", () => {
  fitView();
  updatePreviews();
});
saveButton.addEventListener("click", saveResult);

window.addEventListener("dragover", (event) => event.preventDefault());
window.addEventListener("drop", (event) => {
  event.preventDefault();
  const [file] = event.dataTransfer.files;
  if (file) {
    openFile(file);
  }
});

for (const viewport of viewports) {
  viewport.addEventListener("wheel", zoom, { passive: false });
  viewport.addEventListener("pointermove", pan);
  viewport.addEventListener("pointerdown", startPan);
}

showSettingValues();
