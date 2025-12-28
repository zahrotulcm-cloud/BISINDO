/**
 * Leap Motion Module - Leap Motion integration
 */

let leapActive = false;
let leapController = null;
let isLeapConnected = false;
let lastSend = 0;
let handFirstDetectedTime = 0; // Track when hand was first detected
const HAND_DETECTION_DELAY = 1000; // 1 second delay before sending prediction

/**
 * Initialize Leap Motion
 */
function initLeap() {
  console.log('[Leap] Checking if Leap SDK is available...');
  if (typeof Leap === 'undefined') {
    console.error('[Leap] SDK not loaded!');
    updateStatus('SDK Missing', false);
    return;
  }

  console.log('[Leap] SDK found, attempting connection...');
  (async () => {
    // Prioritize working config from debug: port 6437, proto 6, secure false
    const attempts = [
      { host: '127.0.0.1', port: 6437, proto: 6, secure: false },
      { host: '127.0.0.1', port: 6437, proto: 6, secure: true },
      { host: '127.0.0.1', port: 6437, proto: 5, secure: false },
      { host: '127.0.0.1', port: 6437, proto: 4, secure: false },
      { host: '127.0.0.1', port: 6438, proto: 6, secure: false },
    ];
    
    for (let i = 0; i < attempts.length; i++) {
      const a = attempts[i];
      console.log(`[Leap] Attempt ${i + 1}/${attempts.length}: port=${a.port}, proto=${a.proto}, secure=${a.secure}`);
      try {
        await tryConnect(a);
        return;
      } catch (e) {
        console.log(`[Leap] Attempt ${i + 1} failed, trying next...`);
      }
    }
    console.error('[Leap] All connection attempts failed');
    updateStatus('Leap Not Found', false);
  })();
}

/**
 * Try to connect with specific options
 */
function tryConnect(opts) {
  return new Promise((resolve, reject) => {
    console.log(`[Leap] Creating controller with: ${JSON.stringify(opts)}`);
    
    const controller = new Leap.Controller({
      host: opts.host,
      port: opts.port,
      requestProtocolVersion: opts.proto,
      secure: !!opts.secure,
      enableGestures: true
    });
    
    let connected = false;
    const to = setTimeout(() => {
      console.log(`[Leap] Timeout waiting for connect event on port ${opts.port}`);
      if (!connected) {
        try {
          controller.disconnect();
        } catch (e) {}
        reject(new Error('Timeout'));
      }
    }, 5000); // 5 second timeout per attempt

    controller.on('connect', () => {
      console.log(`[Leap] CONNECT EVENT fired on port ${opts.port}`);
      clearTimeout(to);
      connected = true;
      leapController = controller;
      isLeapConnected = true;
      updateStatus('Leap Connected', true);
      console.log(`✅ Leap Motion connected on port ${opts.port} with protocol version ${opts.proto}`);
      resolve();
    });
    
    controller.on('deviceConnected', () => {
      console.log(`[Leap] Device connected on port ${opts.port}`);
    });
    
    controller.on('deviceDisconnected', () => {
      console.log(`[Leap] Device disconnected on port ${opts.port}`);
    });
    
    controller.on('error', (error) => {
      console.log(`[Leap] Error event on port ${opts.port}: ${error}`);
    });
    
    console.log(`[Leap] Calling connect() on port ${opts.port}...`);
    controller.connect();
  });
}

/**
 * Toggle Leap Motion tracking
 */
function toggleLeapMotion() {
  const btn = document.getElementById('leapBtn');
  if (!leapActive) {
    if (!isLeapConnected) {
      showError('Leap tidak terhubung');
      return;
    }
    startLeap();
    leapActive = true;
    btn.textContent = '⏹️ Stop Tracking';
    btn.classList.add('active');
  } else {
    stopLeap();
    leapActive = false;
    btn.textContent = '▶️ Start Tracking';
    btn.classList.remove('active');
    resetDisplay();
  }
}

/**
 * Start Leap Motion tracking
 */
function startLeap() {
  if (!leapController) return;
  const canvas = document.getElementById('canvasOutput');
  const ctx = canvas.getContext('2d');
  leapController.on('frame', (frame) => {
    if (leapActive) onFrame(frame, ctx, canvas);
  });
}

/**
 * Stop Leap Motion tracking
 */
function stopLeap() {
  if (leapController) leapController.removeAllListeners('frame');
  const c = document.getElementById('canvasOutput');
  c.getContext('2d').clearRect(0, 0, c.width, c.height);
}

/**
 * Handle frame data from Leap Motion
 */
function onFrame(frame, ctx, canvas) {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (frame.hands.length === 0) {
    handFirstDetectedTime = 0; // Reset timer when no hands
    return;
  }

  // Track when hand is first detected
  if (handFirstDetectedTime === 0) {
    handFirstDetectedTime = Date.now();
    console.log('[Leap] Hand detected, starting 250ms delay...');
  }

  frame.hands.forEach(h => drawHand(ctx, h));

  const features = extractFeatures(frame);
  if (!features || features.length !== 278) return;

  const now = Date.now();
  // Wait HAND_DETECTION_DELAY (250ms) from first hand detection, then throttle at 150ms intervals
  if (now - handFirstDetectedTime >= HAND_DETECTION_DELAY && now - lastSend >= 150) {
    lastSend = now;
    sendFeatures(features);
  }
}

/**
 * Draw hand visualization
 */
function drawHand(ctx, hand) {
  const toCanvas = (p) => ({
    x: (p[0] + 200) * (640 / 400),
    y: 480 - p[1] * (480 / 500)
  });

  // Draw palm
  const palm = toCanvas(hand.palmPosition);
  ctx.fillStyle = hand.type === 'left' ? '#22c55e' : '#3b82f6';
  ctx.beginPath();
  ctx.arc(palm.x, palm.y, 10, 0, Math.PI * 2);
  ctx.fill();

  // Label palm
  ctx.fillStyle = '#fff';
  ctx.font = 'bold 10px sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText(hand.type === 'left' ? 'L' : 'R', palm.x, palm.y + 4);

  // Draw fingers
  const fingerColors = ['#ef4444', '#3b82f6', '#22c55e', '#f59e0b', '#a855f7'];

  hand.fingers?.forEach((finger, i) => {
    const color = fingerColors[i % 5];

    // Draw bone lines
    ctx.strokeStyle = color;
    ctx.lineWidth = 3;
    ctx.beginPath();

    for (let b = 0; b < 4; b++) {
      const bone = finger.bones[b];
      if (!bone) continue;
      const s = toCanvas(bone.prevJoint);
      const e = toCanvas(bone.nextJoint);
      if (b === 0) ctx.moveTo(s.x, s.y);
      else ctx.lineTo(s.x, s.y);
      ctx.lineTo(e.x, e.y);
    }
    ctx.stroke();

    // Draw joint points
    ctx.fillStyle = color;
    for (let b = 0; b < 4; b++) {
      const bone = finger.bones[b];
      if (!bone) continue;

      const pj = toCanvas(bone.prevJoint);
      ctx.beginPath();
      ctx.arc(pj.x, pj.y, 4, 0, Math.PI * 2);
      ctx.fill();

      const nj = toCanvas(bone.nextJoint);
      ctx.beginPath();
      ctx.arc(nj.x, nj.y, 4, 0, Math.PI * 2);
      ctx.fill();
    }
  });

  // Draw palm normal
  const palmNormal = toCanvas([
    hand.palmPosition[0] + hand.palmNormal[0] * 50,
    hand.palmPosition[1] + hand.palmNormal[1] * 50,
    hand.palmPosition[2] + hand.palmNormal[2] * 50
  ]);
  ctx.strokeStyle = 'rgba(255, 255, 255, 0.5)';
  ctx.lineWidth = 2;
  ctx.setLineDash([5, 5]);
  ctx.beginPath();
  ctx.moveTo(palm.x, palm.y);
  ctx.lineTo(palmNormal.x, palmNormal.y);
  ctx.stroke();
  ctx.setLineDash([]);
}

/**
 * Extract features from one hand
 */
function extractOneHandFeatures(hand) {
  if (!hand) return Array(137).fill(0);

  const f = [
    hand.palmPosition[0],
    hand.palmPosition[1],
    hand.palmPosition[2],
    hand.palmNormal[0],
    hand.palmNormal[1],
    hand.palmNormal[2],
    hand.direction[0],
    hand.direction[1],
    hand.direction[2],
    hand.palmVelocity[0],
    hand.palmVelocity[1],
    hand.palmVelocity[2]
  ];

  const fingerProps = ['thumb', 'indexFinger', 'middleFinger', 'ringFinger', 'pinkyFinger'];
  fingerProps.forEach((propName, idx) => {
    let finger = hand[propName] || hand.fingers?.find(f => f.type === idx);
    if (!finger) {
      f.push(0, ...Array(24).fill(0));
      return;
    }
    f.push(finger.extended ? 1 : 0);
    for (let b = 0; b < 4; b++) {
      const bone = finger.bones[b];
      if (!bone) {
        f.push(...Array(6).fill(0));
        continue;
      }
      f.push(
        bone.prevJoint[0],
        bone.prevJoint[1],
        bone.prevJoint[2],
        bone.nextJoint[0],
        bone.nextJoint[1],
        bone.nextJoint[2]
      );
    }
  });
  return f;
}

/**
 * Extract features from frame
 */
function extractFeatures(frame) {
  const right = frame.hands.find(h => h.type === 'right');
  const left = frame.hands.find(h => h.type === 'left');
  const pad = [0, 0, 0, 0];

  const feats = [
    ...(right ? extractOneHandFeatures(right) : Array(137).fill(0)),
    ...(left ? extractOneHandFeatures(left) : Array(137).fill(0)),
    ...pad
  ];

  return feats.slice(0, 278);
}
