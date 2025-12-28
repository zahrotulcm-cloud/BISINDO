/**
 * BISINDO Translator - Main Application
 * Initializes all modules and sets up event listeners
 */

// Initialize on page load
window.addEventListener('load', () => {
  console.log('🚀 Initializing BISINDO Translator...');
  
  // Verify all required functions exist
  const requiredFunctions = ['checkAPIStatus', 'initLeap', 'initTTS', 'resetDisplay', 'updateDisplay'];
  const missingFunctions = requiredFunctions.filter(fn => typeof window[fn] !== 'function');
  
  if (missingFunctions.length > 0) {
    console.error('❌ Missing functions:', missingFunctions);
    return;
  }
  console.log('✅ All required functions loaded');

  // Check API status
  checkAPIStatus();

  // Load kamus BISINDO from database
  loadKamusFromDatabase();

  // Initialize modules
  initLeap();
  initTTS();

  // Initialize UI
  resetDisplay();

  // Initialize Kamus zoom
  initKamusZoom();

  console.log('✅ BISINDO Translator ready!');
});

// Cleanup on page unload
window.addEventListener('beforeunload', () => {
  try {
    if (leapController) leapController.disconnect();
    if (recognition) recognition.stop();
    if (speechSynthesis) speechSynthesis.cancel();
  } catch (e) {
    // Ignore cleanup errors
  }
});

// Help Modal Functions
function openHelpModal() {
  const modal = document.getElementById('helpModal');
  if (modal) {
    modal.classList.add('show');
  }
}

function closeHelpModal() {
  const modal = document.getElementById('helpModal');
  if (modal) {
    modal.classList.remove('show');
  }
}

// Setup help modal interactions
document.addEventListener('DOMContentLoaded', () => {
  const modal = document.getElementById('helpModal');
  if (modal) {
    modal.addEventListener('click', e => {
      if (e.target === modal) closeHelpModal();
    });

    document.addEventListener('keydown', e => {
      if (e.key === 'Escape') closeHelpModal();
    });
  }
});
