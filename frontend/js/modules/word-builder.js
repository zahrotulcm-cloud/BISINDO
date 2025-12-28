/**
 * Word Builder Module - Manages word collection from detected letters
 * Handles adding letters, speaking words, and managing word state
 */

// Word State
let currentWord = '';
let lastDetectedLetter = '';
let isAutoAddEnabled = true;

// Track if letter was recently auto-added to prevent duplicates
let lastAutoAddedTime = 0;
const AUTO_ADD_COOLDOWN = 2000; // 2 seconds cooldown between auto-adds

/**
 * Initialize word builder module
 */
function initWordBuilder() {
  const autoAddToggle = document.getElementById('autoAddLetter');
  if (autoAddToggle) {
    autoAddToggle.addEventListener('change', (e) => {
      isAutoAddEnabled = e.target.checked;
      console.log('[Word Builder] Auto-add toggled:', isAutoAddEnabled);
    });
  }
  
  // Load word from server on init
  loadCurrentWord();
  
  console.log('[Word Builder] Module initialized');
}

/**
 * Load current word from server
 */
async function loadCurrentWord() {
  try {
    const response = await fetch('/word/get');
    if (!response.ok) throw new Error('Failed to load word');
    
    const data = await response.json();
    updateWordDisplay(data);
  } catch (error) {
    console.error('[Word Builder] Error loading word:', error);
  }
}

/**
 * Update word display with data from server
 */
function updateWordDisplay(data) {
  currentWord = data.current_word || '';
  
  // Update word display element
  const wordDisplay = document.getElementById('currentWord');
  if (wordDisplay) {
    if (currentWord.length === 0) {
      wordDisplay.textContent = '-';
      wordDisplay.classList.add('empty');
    } else {
      wordDisplay.textContent = currentWord;
      wordDisplay.classList.remove('empty');
    }
  }
  
  // Update letter count
  const letterCount = document.getElementById('letterCount');
  if (letterCount) {
    letterCount.textContent = data.letter_count || 0;
  }
  
  // Show status message if provided
  if (data.message) {
    showWordStatus(data.message, data.status === 'success' ? 'success' : 'error');
  }
}

/**
 * Add a single letter to the word
 */
async function addLetter(letter) {
  if (!letter || letter.length !== 1) {
    showWordStatus('Letter harus satu karakter', 'error');
    return;
  }
  
  try {
    const response = await fetch(`/word/add-letter/${letter.toUpperCase()}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json'
      }
    });
    
    if (!response.ok) {
      const error = await response.json();
      showWordStatus(error.detail || 'Gagal menambah huruf', 'error');
      return;
    }
    
    const data = await response.json();
    updateWordDisplay(data);
    
    console.log('[Word Builder] Added letter:', letter);
  } catch (error) {
    console.error('[Word Builder] Error adding letter:', error);
    showWordStatus('Error: ' + error.message, 'error');
  }
}

/**
 * Add the last detected letter to the word
 */
function addLastDetectedLetter() {
  if (!lastDetectedLetter) {
    showWordStatus('Belum ada huruf yang terdeteksi', 'warning');
    return;
  }
  
  addLetter(lastDetectedLetter);
}

/**
 * Delete the last letter from the word
 */
async function deleteLastLetter() {
  try {
    const response = await fetch('/word/delete-letter', {
      method: 'DELETE',
      headers: {
        'Content-Type': 'application/json'
      }
    });
    
    if (!response.ok) {
      const error = await response.json();
      showWordStatus(error.detail || 'Gagal menghapus huruf', 'error');
      return;
    }
    
    const data = await response.json();
    updateWordDisplay(data);
    
    console.log('[Word Builder] Deleted last letter');
  } catch (error) {
    console.error('[Word Builder] Error deleting letter:', error);
    showWordStatus('Error: ' + error.message, 'error');
  }
}

/**
 * Clear the entire word
 */
async function clearWord() {
  if (currentWord.length === 0) {
    showWordStatus('Kata sudah kosong', 'warning');
    return;
  }
  
  try {
    const response = await fetch('/word/clear', {
      method: 'DELETE',
      headers: {
        'Content-Type': 'application/json'
      }
    });
    
    if (!response.ok) {
      const error = await response.json();
      showWordStatus(error.detail || 'Gagal membersihkan kata', 'error');
      return;
    }
    
    const data = await response.json();
    updateWordDisplay(data);
    
    console.log('[Word Builder] Cleared word');
  } catch (error) {
    console.error('[Word Builder] Error clearing word:', error);
    showWordStatus('Error: ' + error.message, 'error');
  }
}

/**
 * Speak the current word using text-to-speech
 */
function speakCurrentWord() {
  if (!currentWord || currentWord.length === 0) {
    showWordStatus('Tidak ada kata untuk diucapkan', 'warning');
    return;
  }
  
  // Use the speakText function from audio.js module
  if (typeof speakText === 'function') {
    speakText(currentWord);
    showWordStatus(`Mengucapkan: "${currentWord}"`, 'success');
  } else {
    showWordStatus('TTS tidak tersedia', 'error');
  }
}

/**
 * Handle new prediction and optionally auto-add to word
 * This is called from the leap motion prediction handler
 */
function handleNewPrediction(letter, confidence, isStable) {
  lastDetectedLetter = letter;
  
  // Auto-add if enabled, stable, and cooldown has passed
  if (isAutoAddEnabled && isStable && confidence >= 0.7) {
    const now = Date.now();
    if (now - lastAutoAddedTime >= AUTO_ADD_COOLDOWN) {
      addLetter(letter);
      lastAutoAddedTime = now;
      showWordStatus(`Auto-added: ${letter}`, 'success');
    }
  }
}

/**
 * Show status message
 */
function showWordStatus(message, type = 'info') {
  const statusElement = document.getElementById('wordStatus');
  if (!statusElement) return;
  
  statusElement.textContent = message;
  statusElement.className = `word-status status-${type}`;
  
  // Auto-clear after 3 seconds for success/warning messages
  if (type !== 'error') {
    setTimeout(() => {
      statusElement.textContent = '';
      statusElement.className = 'word-status';
    }, 3000);
  }
}

// Initialize word builder when DOM is ready
document.addEventListener('DOMContentLoaded', () => {
  initWordBuilder();
});
