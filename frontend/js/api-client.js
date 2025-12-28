/**
 * API Client Module - Handles all API communications
 */

const API_URL = (location.origin.includes('localhost') || location.hostname === '127.0.0.1') 
  ? 'http://localhost:8000' 
  : location.origin;

const DEBUG_MODE = false;

/**
 * Check API health status
 */
async function checkAPIStatus() {
  try {
    const r = await fetch(`${API_URL}/health`);
    const d = await r.json();
    const ok = d?.model_loaded && d?.scaler_loaded;
    updateStatus(ok ? 'API Ready' : 'Model Not Ready', ok);
  } catch (e) {
    updateStatus('API Offline', false);
  }
}

/**
 * Load Kamus BISINDO from file
 */
async function loadKamusFromDatabase() {
  try {
    const kamusImage = document.getElementById('kamusImage');
    if (!kamusImage) {
      console.error('❌ kamusImage element not found');
      return;
    }
    
    console.log('📚 Loading Kamus BISINDO...');
    
    // Direct load from /data folder
    const timestamp = new Date().getTime();
    const imageUrl = `/data/KAMUS BISINDO.jpg?t=${timestamp}`;
    
    console.log('🔗 Image URL:', imageUrl);
    
    // Set image src
    kamusImage.src = imageUrl;
    
    // Add error handler
    kamusImage.onerror = () => {
      console.error('❌ Failed to load image from:', imageUrl);
      kamusImage.alt = 'Kamus BISINDO (Failed to load)';
    };
    
    // Add success handler
    kamusImage.onload = () => {
      console.log('✅ Kamus BISINDO loaded successfully');
    };
    
  } catch (error) {
    console.error('❌ Error loading Kamus:', error);
  }
}

/**
 * Send features to API for prediction
 */
async function sendFeatures(features) {
  if (isPredicting) return;
  isPredicting = true;
  const t_client_start = performance.now();

  try {
    const t_send = performance.now();
    const res = await fetch(`${API_URL}/predict`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ features, client_timestamp: t_client_start })
    });

    if (!res.ok) throw new Error('Prediction failed');
    const data = await res.json();
    const t_receive = performance.now();

    // Calculate latencies
    const client_latency = t_receive - t_client_start;
    const network_latency = (t_receive - t_send) - (data.server_latency || 0);
    const server_latency = data.server_latency || 0;

    data.raw_features = features;
    data.timings = {
      total_ms: Math.round(client_latency * 100) / 100,
      server_ms: Math.round(server_latency * 100) / 100,
      network_ms: Math.round(network_latency * 100) / 100
    };

    console.log('📥 Prediction received:', data);
    updateDisplay(data);
  } catch (err) {
    console.error('Prediction Error:', err);
    console.error('Error details:', err.message);
  } finally {
    isPredicting = false;
  }
}

/**
 * Save dataset automatically when stable
 */
async function autoSaveDataset(letter, confidence, features) {
  try {
    stabilityTracker.alreadySaved = true;
    console.log(`[AUTO-SAVE] Saving letter "${letter}" with confidence ${(confidence * 100).toFixed(1)}%`);

    const res = await fetch(`${API_URL}/auto-save-dataset`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        label: letter,
        features: features && features.length === 278 ? features : Array(278).fill(0),
        confidence: confidence
      })
    });

    if (res.ok) {
      const result = await res.json();
      console.log(`[AUTO-SAVE SUCCESS] ID: ${result.record_id}`);
      showSaveNotification(`Saved: ${letter}`);
    } else {
      console.error(`[AUTO-SAVE ERROR] Status: ${res.status}`);
    }
  } catch (err) {
    console.error(`[AUTO-SAVE ERROR]`, err);
  }
}

/**
 * Fetch sign asset from database
 */
async function fetchSignAsset(letter) {
  try {
    console.log(`📸 Fetching sign asset for letter: ${letter}`);
    const res = await fetch(`${API_URL}/sign-asset/${letter}`);
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}: Sign asset not found in database`);
    }
    const data = await res.json();
    console.log(`✅ Sign asset response:`, data);
    return data;
  } catch (e) {
    console.error(`❌ Error fetching sign asset for ${letter}:`, e);
    throw e;
  }
}
