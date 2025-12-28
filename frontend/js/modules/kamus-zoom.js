/**
 * Kamus Zoom Module - Handle zoom in/out functionality for Kamus BISINDO image
 */

let kamusZoomLevel = 1;
let panX = 0;
let panY = 0;
const ZOOM_STEP = 0.2;
const MIN_ZOOM = 0.5;
const MAX_ZOOM = 3;
let isDragging = false;
let dragStartX = 0;
let dragStartY = 0;
let dragStartPanX = 0;
let dragStartPanY = 0;

/**
 * Initialize Kamus zoom controls
 */
function initKamusZoom() {
  const zoomInBtn = document.getElementById('zoomIn');
  const zoomOutBtn = document.getElementById('zoomOut');
  const zoomResetBtn = document.getElementById('zoomReset');
  const kamusImage = document.getElementById('kamusImage');
  const kamusWrapper = document.getElementById('kamusWrapper');

  if (!zoomInBtn || !zoomOutBtn || !zoomResetBtn || !kamusImage) {
    console.warn('[Kamus Zoom] Control elements not found');
    return;
  }

  // Zoom In
  zoomInBtn.addEventListener('click', () => {
    kamusZoomLevel = Math.min(kamusZoomLevel + ZOOM_STEP, MAX_ZOOM);
    updateKamusZoom(kamusImage);
  });

  // Zoom Out
  zoomOutBtn.addEventListener('click', () => {
    kamusZoomLevel = Math.max(kamusZoomLevel - ZOOM_STEP, MIN_ZOOM);
    updateKamusZoom(kamusImage);
  });

  // Reset Zoom
  zoomResetBtn.addEventListener('click', () => {
    kamusZoomLevel = 1;
    panX = 0;
    panY = 0;
    updateKamusZoom(kamusImage);
  });

  // Scroll wheel zoom
  if (kamusWrapper) {
    kamusWrapper.addEventListener('wheel', (e) => {
      if (e.ctrlKey || e.metaKey) {
        e.preventDefault();
        const delta = e.deltaY > 0 ? -ZOOM_STEP : ZOOM_STEP;
        kamusZoomLevel = Math.min(Math.max(kamusZoomLevel + delta, MIN_ZOOM), MAX_ZOOM);
        updateKamusZoom(kamusImage);
      }
    }, { passive: false });

    // Drag to pan
    kamusImage.addEventListener('mousedown', (e) => {
      if (kamusZoomLevel > 1) {
        isDragging = true;
        dragStartX = e.clientX;
        dragStartY = e.clientY;
        dragStartPanX = panX;
        dragStartPanY = panY;
        kamusImage.style.cursor = 'grabbing';
      }
    });

    document.addEventListener('mousemove', (e) => {
      if (isDragging && kamusZoomLevel > 1) {
        const deltaX = e.clientX - dragStartX;
        const deltaY = e.clientY - dragStartY;
        panX = dragStartPanX + deltaX;
        panY = dragStartPanY + deltaY;
        updateKamusZoom(kamusImage);
      }
    });

    document.addEventListener('mouseup', () => {
      isDragging = false;
      kamusImage.style.cursor = 'grab';
    });
  }

  console.log('[Kamus Zoom] Module initialized');
}

/**
 * Update Kamus image zoom
 */
function updateKamusZoom(image) {
  image.style.transform = `translate(${panX}px, ${panY}px) scale(${kamusZoomLevel})`;

  const zoomLevel = document.getElementById('zoomLevel');
  if (zoomLevel) {
    zoomLevel.textContent = `${Math.round(kamusZoomLevel * 100)}%`;
  }

  console.log(`[Kamus Zoom] Level: ${kamusZoomLevel.toFixed(1)}, Pan: (${panX}, ${panY})`);
}
