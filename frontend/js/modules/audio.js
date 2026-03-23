/**
 * Audio Module - TTS and Voice Recognition
 */

let recognition = null;
let isRecording = false;
let lastTranscript = '';

let ttsEnabled = true;
let lastSpokenLetter = '';
let ttsVoice = null;
let availableVoices = [];

/**
 * Initialize Text-to-Speech
 */
function initTTS() {
  if ('speechSynthesis' in window) {
    const loadVoices = () => {
      availableVoices = speechSynthesis.getVoices();
      ttsVoice = availableVoices.find(v => v.lang.startsWith('id')) || availableVoices[0];
      populateVoiceSelector();
    };

    if (availableVoices.length === 0) {
      speechSynthesis.onvoiceschanged = loadVoices;
    } else {
      loadVoices();
    }

    // Initialize TTS toggle for sign-to-audio mode
    const ttsToggle = document.getElementById('ttsToggle');
    if (ttsToggle) {
      ttsToggle.addEventListener('change', e => {
        ttsEnabled = e.target.checked;
        console.log('[TTS] Toggle changed:', ttsEnabled);
      });
      console.log('[TTS] Toggle initialized. Current state:', ttsToggle.checked);
    } else {
      console.warn('[TTS] Toggle element not found!');
    }

    const audioTtsToggle = document.getElementById('audioTtsToggle');
    if (audioTtsToggle) {
      audioTtsToggle.addEventListener('change', e => {
        console.log('[Audio TTS] Toggle changed:', e.target.checked);
      });
      console.log('[Audio TTS] Toggle initialized');
    }
  }
}

/**
 * Populate voice selector dropdown
 */
function populateVoiceSelector() {
  const select = document.getElementById('voiceSelect');
  if (!select) return;

  select.innerHTML = '';
  availableVoices.forEach((v, i) => {
    const option = document.createElement('option');
    option.value = i;
    option.textContent = `${v.name} (${v.lang})`;
    select.appendChild(option);
  });

  select.onchange = e => {
    ttsVoice = availableVoices[e.target.value];
  };

  document.getElementById('voiceSettings').style.display = 'block';
}

/**
 * Speak a single letter
 */
function speakLetter(letter) {
  if (!ttsEnabled || !('speechSynthesis' in window)) return;
  if (letter === lastSpokenLetter) return;

  speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(letter);
  if (ttsVoice) {
    utterance.voice = ttsVoice;
  }
  utterance.lang = 'id-ID';
  utterance.rate = 0.8;
  speechSynthesis.speak(utterance);
  lastSpokenLetter = letter;
}

/**
 * Speak full formed word
 */
function speakFullWord(word) {
  if (!('speechSynthesis' in window) || !word) return;
  speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(word);
  if (ttsVoice) {
    utterance.voice = ttsVoice;
  }
  utterance.lang = 'id-ID';
  utterance.rate = 0.8;
  speechSynthesis.speak(utterance);
  console.log(`[TTS] Speaking full word: "${word}"`);
}

/**
 * Speak arbitrary text
 */
function speakText(text) {
  if (!('speechSynthesis' in window)) return;
  speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  if (ttsVoice) {
    utterance.voice = ttsVoice;
  }
  utterance.lang = 'id-ID';
  utterance.rate = 0.8;
  speechSynthesis.speak(utterance);
}

/**
 * Repeat last transcript
 */
function repeatTranscript() {
  if (lastTranscript) speakText(lastTranscript);
}

/**
 * Toggle voice recognition
 */
function toggleVoice() {
  console.log('[AUDIO] Toggle voice - isRecording:', isRecording);
  if (!isRecording) startVoiceRecognition();
  else stopVoiceRecognition();
}

/**
 * Start voice recognition
 */
function startVoiceRecognition() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    console.error('[AUDIO] Speech Recognition not supported in this browser');
    showAudioError('Speech Recognition not supported in this browser');
    return;
  }

  console.log('[AUDIO] Starting voice recognition');
  recognition = new SpeechRecognition();
  recognition.lang = 'id-ID';
  recognition.continuous = false;
  recognition.interimResults = true;

  recognition.onstart = () => {
    isRecording = true;
    console.log('[AUDIO] Recording started');
    document.getElementById('voiceBtn').textContent = '⏹️ Merekam...';
    document.getElementById('voiceBtn').classList.add('recording');
    document.getElementById('audio-input').innerHTML =
      '<div style="font-size: 3rem; color: #dc3545; animation: pulse 1s infinite;">🎤</div><div style="margin-top: 10px;">Sedang mendengarkan...</div>';
  };

  recognition.onresult = async e => {
    let text = '';
    for (let i = 0; i < e.results.length; i++) {
      text += e.results[i][0].transcript;
    }

    const el = document.getElementById('voiceTranscript');
    if (e.results[e.results.length - 1].isFinal) {
      console.log('[AUDIO] Final result:', text);
      el.textContent = text;
      el.classList.remove('empty');
      lastTranscript = text;
      document.getElementById('repeatBtn').disabled = false;

      setTimeout(() => {
        // No TTS output for audio recognition
      }, 300);

      const letters = text.toUpperCase().split('').filter(c => /[A-Z]/.test(c));
      console.log('[AUDIO] Extracted letters:', letters);
      if (letters.length) {
        console.log('[AUDIO] Displaying sign sequence for:', letters.join(''));
        await displaySignSequence(letters);
      } else {
        console.warn('[AUDIO] No valid letters found in transcript');
      }
    } else {
      console.log('[AUDIO] Interim result:', text);
      el.textContent = text + '...';
    }
  };

  recognition.onerror = e => {
    console.error('[AUDIO] Recording error:', e.error);
    showAudioError('Recording error: ' + e.error);
    stopVoiceRecognition();
  };

  recognition.onend = () => {
    console.log('[AUDIO] Recording ended');
    stopVoiceRecognition();
  };

  try {
    recognition.start();
  } catch (e) {
    console.error('[AUDIO] Failed to start:', e);
    showAudioError('Failed to start recognition');
  }
}

/**
 * Stop voice recognition
 */
function stopVoiceRecognition() {
  if (recognition) {
    try {
      recognition.stop();
    } catch (e) {
      // Ignore
    }
    recognition = null;
  }

  isRecording = false;
  document.getElementById('voiceBtn').textContent = '🎤 Mulai Rekam';
  document.getElementById('voiceBtn').classList.remove('recording');
  document.getElementById('audio-input').innerHTML = '<div style="font-size: 3rem; margin-bottom: 10px;">🎤</div><div>Siap merekam</div>';
}

/**
 * Display sign sequence from letters
 */
async function displaySignSequence(letters) {
  const wrap = document.getElementById('signDisplay');

  for (let i = 0; i < letters.length; i++) {
    const L = letters[i];
    let displayed = false;

    // Try to load from database first
    try {
      console.log(`🔍 Step ${i+1}/${letters.length}: Fetching sign asset for letter ${L}`);
      const data = await fetchSignAsset(L);
      console.log(`📊 Received sign asset data:`, data);
      
      const imageUrl = `${API_URL}${data.url}`;
      console.log(`🖼️ Constructed image URL: ${imageUrl}`);

      const html = `
        <div style="text-align:center;width:100%;height:100%;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:15px;background:#f4eded;box-sizing:border-box;">
          <img 
            src="${imageUrl}" 
            alt="Sign for ${L}" 
            style="max-width:80%;max-height:65%;object-fit:contain;border-radius:8px;"
            onerror="console.error('❌ Failed to load image:', this.src); this.nextElementSibling.style.display='block';"
            onload="console.log('✅ Image loaded successfully: ${L}')"
          />
          <div style="display:none;color:#dc3545;text-align:center;padding:10px;font-weight:bold;max-width:100%;word-break:break-all;font-size:0.8rem;">
            ❌ Gambar gagal dimuat
          </div>
          <div style="font-size:2rem;font-weight:800;margin-top:8px;color:#d4a5a5;">${L}</div>
        </div>
      `;
      wrap.innerHTML = html;
      displayed = true;
      console.log(`✅ Displaying ${L} from database`);

    } catch (e) {
      console.warn(`⚠️ Database asset not found for ${L}: ${e.message}`);
      console.error(`❌ Error fetching sign asset:`, e);
    }

    // If database didn't work, show placeholder with letter
    if (!displayed) {
      const placeholderHtml = `
        <div style="text-align:center;width:100%;height:100%;display:flex;flex-direction:column;justify-content:center;align-items:center;padding:15px;background:linear-gradient(135deg,#f4eded 0%,#ffe4e1 100%);box-sizing:border-box;">
          <div style="font-size:4rem;font-weight:800;color:#d4a5a5;margin-bottom:15px;text-shadow:2px 2px 4px rgba(0,0,0,0.1);">${L}</div>
          <div style="font-size:0.95rem;color:#666;">
            <strong>Tanda BISINDO untuk huruf ${L}</strong>
          </div>
          <div style="font-size:0.85rem;color:#999;margin-top:5px;">
            (Gambar tidak tersedia)
          </div>
        </div>
      `;
      wrap.innerHTML = placeholderHtml;
      console.log(`📝 Displaying ${L} with placeholder`);
    }

    // Speak letter
    console.log(`🔊 Speaking letter: ${L}`);
    if (ttsEnabled) speakLetter(L);

    // Wait before next letter (2 seconds per letter)
    await new Promise(r => setTimeout(r, 2000));
  }

  // Completion message
  wrap.innerHTML = '<div class="placeholder"><div style="font-size:3rem;">✅</div><div>Selesai!</div></div>';
  console.log('✅ Sign sequence completed');
  
  setTimeout(() => {
    wrap.innerHTML = '<div class="placeholder"><div style="font-size:1rem;">ANIMASI akan ditampilkan di sini</div></div>';
  }, 3000);
}

/**
 * Update audio results panel with prediction data
 */
function updateAudioDisplay(data) {
  try {
    const letter = data.predicted_letter || '-';
    let conf = 0;

    if (typeof data.confidence_percentage === 'number') {
      conf = data.confidence_percentage;
    } else if (typeof data.confidence === 'number') {
      conf = data.confidence * 100;
    }
    conf = Math.max(0, Math.min(100, conf));

    // Update detected letter
    const letterEl = document.getElementById('audioDetectedLetter');
    const confBarEl = document.getElementById('audioConfidenceBar');
    const confTextEl = document.getElementById('audioConfidenceText');
    const top5El = document.getElementById('audioTop5Container');

    if (!letterEl || !confBarEl || !confTextEl || !top5El) {
      console.warn('Missing audio UI elements:', {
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

    // Check for audio TTS toggle
    const audioTtsToggle = document.getElementById('audioTtsToggle');
    const audioTtsEnabled = audioTtsToggle ? audioTtsToggle.checked : ttsEnabled;
    
    // Speak if confident enough
    if (conf > 60 && letter !== '-' && audioTtsEnabled) {
      speakLetter(letter);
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

    console.log('✅ Audio display updated:', { letter, confidence: conf.toFixed(1) + '%' });
  } catch (err) {
    console.error('Error in updateAudioDisplay:', err);
  }
}

/**
 * Reset audio display to initial state
 */
function resetAudioDisplay() {
  try {
    const letterEl = document.getElementById('audioDetectedLetter');
    const confBarEl = document.getElementById('audioConfidenceBar');
    const confTextEl = document.getElementById('audioConfidenceText');
    const top5El = document.getElementById('audioTop5Container');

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
    console.error('Error in resetAudioDisplay:', err);
  }
}
