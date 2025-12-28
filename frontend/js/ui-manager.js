/**
 * UI Manager Module - Handle UI state and updates
 */

let isPredicting = false;

// Stability tracker for auto-save
let stabilityTracker = {
  lastLetter: null,
  lastConfidence: 0,
  startTime: null,
  stableThreshold: 4000, // 4 seconds
  alreadySaved: false
};

/**
 * Update status indicator
 */
function updateStatus(text, connected) {
  const el = document.getElementById('statusIndicator');
  el.querySelector('span').textContent = text + (connected ? ' ✓' : ' ✗');
  el.classList.toggle('connected', !!connected);
}

// Throttle prediction updates - only update once per 2 seconds
let lastPredictionTime = 0;
let lastPredictionLetter = '';
const PREDICTION_THROTTLE_MS = 2000; // 2 seconds

/**
 * Update display with prediction results
 */
function updateDisplay(data) {
  try {
    const letter = data.predicted_letter || '-';
    const now = Date.now();
    
    // Throttle: skip if same letter within 2 seconds
    if (letter === lastPredictionLetter && (now - lastPredictionTime) < PREDICTION_THROTTLE_MS) {
      console.log(`[THROTTLE] Skipping repeated letter "${letter}" within 2s`);
      return;
    }
    
    // Update throttle tracker
    lastPredictionTime = now;
    lastPredictionLetter = letter;
    
    let conf = 0;

    if (typeof data.confidence_percentage === 'number') {
      conf = data.confidence_percentage * 100;  // ← CONVERT TO PERCENTAGE!
    } else if (typeof data.confidence === 'number') {
      conf = data.confidence * 100;
    }
    conf = Math.max(0, Math.min(100, conf));

    // Update detected letter
    const letterEl = document.getElementById('detectedLetter');
    const confBarEl = document.getElementById('confidenceBar');
    const confTextEl = document.getElementById('confidenceText');
    const top5El = document.getElementById('top5Container');

    if (!letterEl || !confBarEl || !confTextEl || !top5El) {
      console.error('Missing UI elements:', {
        letterEl: !!letterEl,
        confBarEl: !!confBarEl,
        confTextEl: !!confTextEl,
        top5El: !!top5El
      });
      return;
    }

    letterEl.textContent = letter;
    letterEl.classList.remove('empty');
    confBarEl.style.width = conf + '%';
    confTextEl.textContent = `Confidence: ${conf.toFixed(1)}%`;

    // Speak if confident enough
    const ttsToggle = document.getElementById('ttsToggle');
    const ttsEnabled = ttsToggle ? ttsToggle.checked : true;
    if (conf > 60 && letter !== '-' && ttsEnabled) {
      speakLetter(letter);
      // Add to history ONLY if spoken
      addToPredictionHistory(letter);
    }

    // Update top 5
    const top5 = (data.top5_predictions || [])
      .map(p => (Array.isArray(p) ? { letter: p[0], prob: p[1] } : { letter: p.letter || '-', prob: p.prob || 0 }))
      .slice(0, 5);

    top5El.innerHTML = '';
    (top5.length ? top5 : Array(5).fill({ letter: '-', prob: 0 })).forEach((p, i) => {
      const div = document.createElement('div');
      div.className = 'detection-item' + (i === 0 ? ' active' : '');
      div.innerHTML = `<div class="letter">${p.letter}</div><div class="prob">${((p.prob || 0) * 100).toFixed(1)}%</div>`;
      top5El.appendChild(div);
    });

    // Display timing info
    if (data.timings) {
      const timingText = `⏱️ ${data.timings.total_ms}ms (Server: ${data.timings.server_ms}ms | Network: ${data.timings.network_ms}ms)`;
      confTextEl.textContent += ` | ${timingText}`;
    }

    // Auto-save stability tracking
    if (letter !== '-' && conf > 60) {
      if (letter === stabilityTracker.lastLetter && conf === stabilityTracker.lastConfidence) {
        // Same prediction
        if (!stabilityTracker.startTime) {
          stabilityTracker.startTime = Date.now();
          stabilityTracker.alreadySaved = false;
          console.log(`[STABILITY] Starting timer for letter "${letter}"`);
        } else {
          const elapsed = Date.now() - stabilityTracker.startTime;
          if (elapsed >= stabilityTracker.stableThreshold && !stabilityTracker.alreadySaved) {
            autoSaveDataset(letter, conf / 100, data.raw_features || []);
          }
        }
      } else {
        // Different prediction
        if (stabilityTracker.startTime) {
          console.log(`[STABILITY] Reset: "${stabilityTracker.lastLetter}" → "${letter}"`);
        }
        stabilityTracker.lastLetter = letter;
        stabilityTracker.lastConfidence = conf;
        stabilityTracker.startTime = null;
        stabilityTracker.alreadySaved = false;
      }
    } else {
      // Reset when confidence drops
      stabilityTracker.lastLetter = null;
      stabilityTracker.startTime = null;
      stabilityTracker.alreadySaved = false;
    }
  } catch (err) {
    console.error('Error in updateDisplay:', err);
  }
}

/**
 * Reset display to initial state
 */
function resetDisplay() {
  try {
    const letterEl = document.getElementById('detectedLetter');
    const confBarEl = document.getElementById('confidenceBar');
    const confTextEl = document.getElementById('confidenceText');
    const top5El = document.getElementById('top5Container');

    if (letterEl) {
      letterEl.textContent = '-';
      letterEl.classList.add('empty');
    }
    if (confBarEl) confBarEl.style.width = '0%';
    if (confTextEl) confTextEl.textContent = 'Confidence: 0%';
    if (top5El) {
      top5El.innerHTML = Array(5)
        .fill(0)
        .map(() => '<div class="detection-item"><div class="letter">-</div><div class="prob">0%</div></div>')
        .join('');
    }
  } catch (err) {
    console.error('Error in resetDisplay:', err);
  }
}

/**
 * Show save notification
 */
function showSaveNotification(msg) {
  const existing = document.getElementById('saveNotif');
  if (existing) existing.remove();

  const notif = document.createElement('div');
  notif.id = 'saveNotif';
  notif.style.cssText = 'position:fixed; top:20px; right:20px; background:#28a745; color:white; padding:12px 16px; border-radius:6px; font-weight:bold; z-index:9999; animation:fadeInOut 2s';
  notif.textContent = msg;
  document.body.appendChild(notif);

  setTimeout(() => notif.remove(), 2000);
}

/**
 * Show error message
 */
function showError(msg) {
  const el = document.getElementById('errorMessage');
  el.textContent = msg;
  el.classList.add('show');
}

/**
 * Show audio error message
 */
function showAudioError(msg) {
  const el = document.getElementById('audioErrorMessage');
  el.textContent = msg;
  el.classList.add('show');
}

/**
 * Switch between modes
 */
function switchMode(evt, mode) {
  console.log('switchMode called:', mode);
  
  document.querySelectorAll('.mode-btn').forEach(b => b.classList.remove('active'));
  evt.currentTarget.classList.add('active');

  // Get available height
  const container = document.querySelector('.container');
  const header = document.querySelector('.header');
  const selector = document.querySelector('.mode-selector');
  const availableHeight = container.offsetHeight - header.offsetHeight - selector.offsetHeight;

  // Hide all content
  document.querySelectorAll('.content').forEach(c => {
    c.classList.remove('active');
    c.style.display = 'none';
    c.style.height = '0';
  });
  
  // Show active content
  const activeContent = document.getElementById(mode);
  if (activeContent) {
    activeContent.classList.add('active');
    activeContent.style.display = 'flex';
    activeContent.style.height = availableHeight + 'px';
    activeContent.style.overflow = 'hidden';
    activeContent.style.flexDirection = 'column';
    
    console.log('Activated:', mode, 'Height set to:', availableHeight);
  }

  if (mode !== 'sign-to-audio' && typeof leapActive !== 'undefined' && leapActive) {
    toggleLeapMotion();
  }
  if (mode !== 'audio-to-sign' && typeof isRecording !== 'undefined' && isRecording) {
    stopVoiceRecognition();
  }
}

/* ============================================================
   PREDICTION HISTORY - DISPLAY ALL PREDICTED LETTERS
   ============================================================ */

let predictionHistory = [];

/**
 * Add letter to prediction history
 */
function addToPredictionHistory(letter) {
  if (letter === '-') return;
  
  predictionHistory.push(letter);
  console.log(`[HISTORY] Added: ${letter}, Total: ${predictionHistory.join('')}`);
  
  updateHistoryDisplay();
}

/**
 * Update history display in Formed Word section
 */
function updateHistoryDisplay() {
  const historyEl = document.getElementById('formedWord');
  if (!historyEl) {
    console.error('[HISTORY] Element #formedWord not found');
    return;
  }
  
  const word = predictionHistory.join('');
  if (word === '') {
    historyEl.textContent = '-';
    historyEl.classList.add('empty');
  } else {
    historyEl.textContent = word;
    historyEl.classList.remove('empty');
    
    // Speak the full formed word
    if (typeof speakFullWord === 'function') {
      speakFullWord(word);
    }
  }
  
  console.log(`[HISTORY] Display updated: "${word}"`);
}

/**
 * Clear prediction history
 */
function clearHistory() {
  predictionHistory = [];
  updateHistoryDisplay();
  console.log('[HISTORY] Cleared');
}

/**
 * Remove last prediction
 */
function removeLastPrediction() {
  if (predictionHistory.length > 0) {
    const removed = predictionHistory.pop();
    updateHistoryDisplay();
    console.log(`[HISTORY] Removed: ${removed}`);
  }
}
