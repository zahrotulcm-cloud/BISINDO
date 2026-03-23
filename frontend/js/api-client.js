/**
 * API CLIENT MODULE - Menangani Semua Komunikasi HTTP dengan Backend
 * 
 * DESKRIPSI:
 * Module ini bertanggung jawab untuk:
 * - Mengecek status kesehatan API backend
 * - Mengirim data gesture features ke backend untuk prediksi
 * - Menyimpan data training ke database
 * - Mengirim feedback dari user untuk model improvement
 * - Mengambil gambar gesture dari database
 * 
 * BASE URL: http://localhost:8083 (dapat diubah di LOCAL_API_URL)
 */

// ============ KONFIGURASI GLOBAL ============

/**
 * URL lokal untuk API backend
 * Ganti ke URL production saat deploy ke server
 * Contoh: https://api.bisindo.id
 */
const API_URL = 'http://localhost:8000';

/**
 * Flag untuk debug mode
 * Jika true: akan print detailed logs
 * Jika false: minimal logging
 */
const DEBUG_MODE = false;

// ============ FUNGSI-FUNGSI HTTP CLIENT ============

/**
 * FUNGSI: checkAPIStatus()
 * DESKRIPSI: Mengecek apakah backend API online dan model sudah ter-load
 * 
 * PARAMETER: Tidak ada
 * 
 * RETURN: Promise (async function)
 * 
 * ENDPOINT: GET /health
 * 
 * CARA KERJA:
 *   1. Kirim HTTP GET request ke /health
 *   2. Parse response JSON
 *   3. Check apakah model_loaded && scaler_loaded = true
 *   4. Update status indicator di UI (hijau=ready, merah=offline)
 *   5. Jika error: tampilkan "API Offline"
 * 
 * RESPONSE EXPECTED:
 *   {
 *     "status": "ok",
 *     "model_loaded": true,
 *     "scaler_loaded": true
 *   }
 * 
 * DIGUNAKAN SAAT: App initialization (app.js)
 */
async function checkAPIStatus() {
  try {
    const r = await fetch(`${API_URL}/health`);
    const d = await r.json();
    const ok = d?.model_loaded && d?.scaler_loaded;
    // Update status indicator (lihat ui-manager.js → updateStatus)
    updateStatus(ok ? 'API Ready' : 'Model Not Ready', ok);
  } catch (e) {
    // Jika fetch gagal (API offline atau network error)
    updateStatus('API Offline', false);
  }
}

/**
 * FUNGSI: loadKamusFromDatabase()
 * DESKRIPSI: Load gambar kamus BISINDO (dictionary gesture tangan) dari file
 * 
 * PARAMETER: Tidak ada
 * 
 * RETURN: Promise (async function)
 * 
 * CARA KERJA:
 *   1. Cari element dengan id "kamusImage"
 *   2. Jika tidak ada: log error dan return
 *   3. Buat URL ke file: /data/KAMUS BISINDO.jpg
 *   4. Tambahkan timestamp query param untuk bypass cache
 *   5. Set sebagai image src
 *   6. Setup error handler (jika file tidak ditemukan)
 *   7. Setup success handler (jika file berhasil dimuat)
 * 
 * FILE PATH: /data/KAMUS BISINDO.jpg
 * 
 * DIGUNAKAN SAAT: 
 *   - App initialization (app.js)
 *   - User membuka halaman atau refresh
 */
async function loadKamusFromDatabase() {
  try {
    const kamusImage = document.getElementById('kamusImage');
    if (!kamusImage) {
      console.error('❌ kamusImage element not found');
      return;
    }
    
    console.log('📚 Loading Kamus BISINDO...');
    
    // Ambil dari folder /data dengan timestamp untuk bypass browser cache
    const timestamp = new Date().getTime();
    const imageUrl = `/data/KAMUS BISINDO.jpg?t=${timestamp}`;
    
    console.log('🔗 Image URL:', imageUrl);
    
    // Set image src - browser otomatis load
    kamusImage.src = imageUrl;
    
    // Handler jika image gagal di-load
    kamusImage.onerror = () => {
      console.error('❌ Failed to load image from:', imageUrl);
      kamusImage.alt = 'Kamus BISINDO (Failed to load)';
    };
    
    // Handler jika image berhasil di-load
    kamusImage.onload = () => {
      console.log('✅ Kamus BISINDO loaded successfully');
    };
    
  } catch (error) {
    console.error('❌ Error loading Kamus:', error);
  }
}

/**
 * FUNGSI: sendFeatures(features)
 * DESKRIPSI: Mengirim fitur gesture ke backend untuk prediksi huruf
 * 
 * PARAMETER:
 *   - features: Array[278] of float
 *               Diekstrak dari Leap Motion frame data
 *               Contoh: [0.123, 0.456, 0.789, ...]
 * 
 * RETURN: Promise (async function)
 * 
 * ENDPOINT: POST /predict
 * 
 * REQUEST BODY:
 *   {
 *     "features": [0.123, 0.456, ...],  // 278 values
 *     "client_timestamp": 1234567890
 *   }
 * 
 * RESPONSE EXPECTED:
 *   {
 *     "predicted_letter": "A",
 *     "confidence": 0.95,
 *     "confidence_percentage": 95.0,
 *     "top5_predictions": [
 *       {"letter": "A", "prob": 0.95},
 *       {"letter": "B", "prob": 0.03},
 *       ...
 *     ],
 *     "success": true
 *   }
 * 
 * CARA KERJA:
 *   1. Check flag isPredicting (prevent duplicate requests)
 *   2. Set isPredicting = true (lock)
 *   3. Record waktu start client
 *   4. Send POST request dengan JSON body
 *   5. Hitung latency: network, server, total
 *   6. Attach timing info ke response
 *   7. Update UI dengan hasil prediksi
 *   8. Catch error jika prediction gagal
 *   9. Set isPredicting = false (unlock)
 * 
 * DIGUNAKAN SAAT: 
 *   - Setiap frame dari Leap Motion (leap-motion.js)
 *   - User membuat gesture tangan
 */
async function sendFeatures(features) {
  // Prevent multiple simultaneous requests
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

    // Hitung latency untuk performance monitoring
    const client_latency = t_receive - t_client_start;      // Total waktu dari start - receive
    const network_latency = (t_receive - t_send) - (data.server_latency || 0);
    const server_latency = data.server_latency || 0;        // Waktu processing di server

    data.raw_features = features;
    data.timings = {
      total_ms: Math.round(client_latency * 100) / 100,
      server_ms: Math.round(server_latency * 100) / 100,
      network_ms: Math.round(network_latency * 100) / 100
    };

    console.log('📥 Prediction received:', data);
    // Update UI dengan hasil prediksi (lihat ui-manager.js)
    updateDisplay(data);
  } catch (err) {
    console.error('Prediction Error:', err);
    console.error('Error details:', err.message);
  } finally {
    isPredicting = false; // Unlock untuk request berikutnya
  }
}

/**
 * FUNGSI: autoSaveDataset(letter, confidence, features)
 * DESKRIPSI: Automatically save training sample ketika model sudah stabil dalam prediksi
 * 
 * PARAMETER:
 *   - letter: String (A-Z)
 *             Huruf yang diprediksi oleh model
 *   - confidence: Float 0-1
 *                 Confidence score dari prediksi
 *   - features: Array[278] of float
 *               Fitur gesture yang digunakan
 * 
 * RETURN: Promise (async function)
 * 
 * ENDPOINT: POST /auto-save-dataset
 * 
 * REQUEST BODY:
 *   {
 *     "label": "A",
 *     "features": [0.123, 0.456, ...],
 *     "confidence": 0.95
 *   }
 * 
 * RESPONSE EXPECTED:
 *   {
 *     "success": true,
 *     "record_id": 12345
 *   }
 * 
 * CARA KERJA:
 *   1. Set flag alreadySaved untuk prevent duplicate saves
 *   2. Log action untuk debug
 *   3. Send POST request ke /auto-save-dataset
 *   4. Jika success: tampilkan notification & log record ID
 *   5. Jika error: log error untuk debugging
 * 
 * FUNGSI:
 * - Mengumpulkan data training otomatis saat user sudah confident dengan gesture
 * - Akumulasi data ini digunakan untuk model retraining di masa depan
 * - Improve model accuracy melalui feedback loop
 * 
 * DIGUNAKAN SAAT:
 *   - Stabilitas prediksi tinggi (dipicu dari word-builder.js)
 */
async function autoSaveDataset(letter, confidence, features) {
  try {
    // Set flag untuk prevent duplicate saves untuk letter yang sama
    stabilityTracker.alreadySaved = true;
    console.log(`[AUTO-SAVE] Saving letter "${letter}" with confidence ${(confidence * 100).toFixed(1)}%`);

    const res = await fetch(`${API_URL}/auto-save-dataset`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        label: letter,
        // Validate features: harus 278 values, jika tidak gunakan array 0
        features: features && features.length === 278 ? features : Array(278).fill(0),
        confidence: confidence
      })
    });

    if (res.ok) {
      const result = await res.json();
      console.log(`[AUTO-SAVE SUCCESS] ID: ${result.record_id}`);
      // Tampilkan notification ke user (lihat ui-manager.js)
      showSaveNotification(`Saved: ${letter}`);
    } else {
      console.error(`[AUTO-SAVE ERROR] Status: ${res.status}`);
    }
  } catch (err) {
    console.error(`[AUTO-SAVE ERROR]`, err);
  }
}

/**
 * FUNGSI: fetchSignAsset(letter)
 * DESKRIPSI: Ambil metadata & file path gesture image dari database
 * 
 * PARAMETER:
 *   - letter: String (A-Z)
 *             Huruf yang ingin diambil imageenya
 * 
 * RETURN: Promise → Object
 *         {
 *           "id": 1,
 *           "label": "A",
 *           "type": "letter",
 *           "file_path": "sign_images/A.png",
 *           "media_type": "image/png",
 *           "is_active": true
 *         }
 * 
 * ENDPOINT: GET /sign-asset/{letter}
 * 
 * CARA KERJA:
 *   1. Log request untuk tracking
 *   2. Send GET request ke /sign-asset/{letter}
 *   3. Parse response JSON (metadata gambar)
 *   4. Return metadata (file_path digunakan untuk load image)
 *   5. Jika error: throw error untuk handler di caller
 * 
 * DIGUNAKAN SAAT:
 *   - Audio-to-Sign mode: untuk display gesture images
 *   - User mengatakan kata, sistem ambil gambar gesture setiap huruf
 *   - Urutan: User speaks → STT recognize → Extract letters →
 *            FOR each letter: fetchSignAsset() → display image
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
