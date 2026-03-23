/**
 * BISINDO Translator - Aplikasi Utama
 * Menginisialisasi semua modul dan mengatur event listeners
 * 
 * DESKRIPSI:
 * - Mengontrol alur startup aplikasi
 * - Memverifikasi semua fungsi tersedia
 * - Menginisialisasi Leap Motion, TTS, dan UI
 * - Menangani cleanup saat user meninggalkan halaman
 * - Mengatur modal bantuan
 */

/**
 * EVENT: Dipicu ketika halaman selesai dimuat
 * TUJUAN: Menginisialisasi semua modul dan komponenkomponen sistem
 * URUTAN:
 *   1. Verifikasi fungsi yang diperlukan sudah ada
 *   2. Check status API backend
 *   3. Load kamus BISINDO dari file
 *   4. Inisialisasi Leap Motion controller
 *   5. Inisialisasi Text-to-Speech
 *   6. Reset tampilan UI ke state awal
 *   7. Inisialisasi kontrol zoom untuk kamus
 */
window.addEventListener('load', () => {
  console.log('🚀 Initializing BISINDO Translator...');
  
  // Verifikasi semua fungsi yang diperlukan sudah terdefinisi
  const requiredFunctions = ['checkAPIStatus', 'initLeap', 'initTTS', 'resetDisplay', 'updateDisplay'];
  const missingFunctions = requiredFunctions.filter(fn => typeof window[fn] !== 'function');
  
  if (missingFunctions.length > 0) {
    console.error('❌ Missing functions:', missingFunctions);
    return;
  }
  console.log('✅ All required functions loaded');

  // Check API status (lihat api-client.js)
  checkAPIStatus();

  // Load kamus BISINDO dari file (lihat api-client.js)
  loadKamusFromDatabase();

  // Initialize modules (lihat leap-motion.js, audio.js)
  initLeap();
  initTTS();

  // Initialize UI (lihat ui-manager.js)
  resetDisplay();

  // Initialize Kamus zoom (lihat kamus-zoom.js)
  initKamusZoom();

  console.log('✅ BISINDO Translator ready!');
});

/**
 * EVENT: Dipicu ketika user meninggalkan atau merefresh halaman
 * TUJUAN: Cleanup resources dan stop active processes
 * LANGKAH:
 *   1. Disconnect Leap Motion controller dari device
 *   2. Stop voice recognition jika sedang aktif
 *   3. Cancel text-to-speech yang sedang diputar
 *   4. Ignore error jika resource sudah ter-cleanup
 */
window.addEventListener('beforeunload', () => {
  try {
    // Disconnect Leap Motion device
    if (leapController) leapController.disconnect();
    // Stop speech recognition jika sedang recording
    if (recognition) recognition.stop();
    // Cancel TTS yang sedang berbicara
    if (speechSynthesis) speechSynthesis.cancel();
  } catch (e) {
    // Ignore cleanup errors - resources mungkin sudah ter-cleanup
  }
});

/**
 * FUNGSI: openHelpModal()
 * DESKRIPSI: Membuka modal dialog petunjuk penggunaan
 * PARAMETER: Tidak ada
 * RETURN: Tidak ada (void)
 * CARA KERJA:
 *   1. Cari element dengan id "helpModal"
 *   2. Jika ditemukan, tambahkan class "show" untuk menampilkan
 *   3. Modal akan terlihat dengan animasi CSS
 * 
 * CONTOH PENGGUNAAN:
 *   <button onclick="openHelpModal()">? Bantuan</button>
 */
function openHelpModal() {
  const modal = document.getElementById('helpModal');
  if (modal) {
    modal.classList.add('show');
  }
}

/**
 * FUNGSI: closeHelpModal()
 * DESKRIPSI: Menutup modal dialog petunjuk penggunaan
 * PARAMETER: Tidak ada
 * RETURN: Tidak ada (void)
 * CARA KERJA:
 *   1. Cari element dengan id "helpModal"
 *   2. Jika ditemukan, hapus class "show" untuk menyembunyikan
 *   3. Modal akan hilang dengan animasi CSS
 * 
 * CONTOH PENGGUNAAN:
 *   <button onclick="closeHelpModal()">Tutup</button>
 */
function closeHelpModal() {
  const modal = document.getElementById('helpModal');
  if (modal) {
    modal.classList.remove('show');
  }
}

/**
 * EVENT: Dipicu ketika DOM selesai dimuat
 * TUJUAN: Setup event listeners untuk modal dialog
 * FITUR:
 *   1. Click di area luar modal untuk menutup
 *   2. Tekan ESC untuk menutup modal
 *   3. Prevent close jika click di dalam modal
 */
document.addEventListener('DOMContentLoaded', () => {
  const modal = document.getElementById('helpModal');
  if (modal) {
    // Click di luar modal untuk menutup
    modal.addEventListener('click', e => {
      if (e.target === modal) closeHelpModal();
    });

    // Tekan ESC untuk menutup
    document.addEventListener('keydown', e => {
      if (e.key === 'Escape') closeHelpModal();
    });
  }
});
