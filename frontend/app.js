// Maya voice demo: browser client (LiveKit connection, transcript, visualizer).
// ─── State ────────────────────────────────────────────────────────────
let room = null;
let isConnected = false;
let audioContext = null;
let analyser = null;
let animationId = null;
let pendingMicTrack = null;
let userEndedCall = false;
let mayaJoinTimer = null;

// ─── DOM elements ─────────────────────────────────────────────────────
const callBtn = document.getElementById('call-btn');
const callBtnText = document.getElementById('call-btn-text');
const callIconStart = document.getElementById('call-icon-start');
const callIconStop = document.getElementById('call-icon-stop');
const statusText = document.getElementById('status-text');
const transcriptSection = document.getElementById('transcript-section');
const transcript = document.getElementById('transcript');
const canvas = document.getElementById('visualizer');
const canvasCtx = canvas.getContext('2d');
const bookingConfirmation = document.getElementById('booking-confirmation');
const bookingDetails = document.getElementById('booking-details');

// ─── Resize canvas for DPI ────────────────────────────────────────────
function resizeCanvas() {
    const container = document.getElementById('visualizer-container');
    const dpr = window.devicePixelRatio || 1;
    const rect = container.getBoundingClientRect();
    canvas.width = rect.width * dpr;
    canvas.height = 120 * dpr;
    canvas.style.width = rect.width + 'px';
    canvas.style.height = '120px';
    canvasCtx.scale(dpr, dpr);
}
window.addEventListener('resize', resizeCanvas);
resizeCanvas();

// ─── Audio Visualizer ─────────────────────────────────────────────────
function drawVisualizer() {
    const width = canvas.width / (window.devicePixelRatio || 1);
    const height = canvas.height / (window.devicePixelRatio || 1);

    canvasCtx.clearRect(0, 0, width, height);

    if (!analyser || !isConnected) {
        // Draw idle wave
        drawIdleWave(width, height);
        animationId = requestAnimationFrame(drawVisualizer);
        return;
    }

    const bufferLength = analyser.frequencyBinCount;
    const dataArray = new Uint8Array(bufferLength);
    analyser.getByteTimeDomainData(dataArray);

    // Background
    canvasCtx.fillStyle = 'rgba(10, 10, 15, 0)';
    canvasCtx.fillRect(0, 0, width, height);

    // Waveform
    const gradient = canvasCtx.createLinearGradient(0, 0, width, 0);
    gradient.addColorStop(0, '#06b6d4');
    gradient.addColorStop(0.5, '#8b5cf6');
    gradient.addColorStop(1, '#06b6d4');

    canvasCtx.lineWidth = 2.5;
    canvasCtx.strokeStyle = gradient;
    canvasCtx.beginPath();

    const sliceWidth = width / bufferLength;
    let x = 0;

    for (let i = 0; i < bufferLength; i++) {
        const v = dataArray[i] / 128.0;
        const y = (v * height) / 2;

        if (i === 0) {
            canvasCtx.moveTo(x, y);
        } else {
            canvasCtx.lineTo(x, y);
        }
        x += sliceWidth;
    }

    canvasCtx.lineTo(width, height / 2);
    canvasCtx.stroke();

    animationId = requestAnimationFrame(drawVisualizer);
}

function drawIdleWave(width, height) {
    const time = Date.now() / 1000;
    const gradient = canvasCtx.createLinearGradient(0, 0, width, 0);
    gradient.addColorStop(0, 'rgba(6, 182, 212, 0.3)');
    gradient.addColorStop(0.5, 'rgba(139, 92, 246, 0.3)');
    gradient.addColorStop(1, 'rgba(6, 182, 212, 0.3)');

    canvasCtx.lineWidth = 2;
    canvasCtx.strokeStyle = gradient;
    canvasCtx.beginPath();

    for (let x = 0; x < width; x++) {
        const y = height / 2 + Math.sin(x * 0.02 + time * 2) * 5 + Math.sin(x * 0.01 + time) * 3;
        if (x === 0) canvasCtx.moveTo(x, y);
        else canvasCtx.lineTo(x, y);
    }
    canvasCtx.stroke();
}

// Start the idle animation
drawVisualizer();

// ─── Add transcript message ───────────────────────────────────────────
function addTranscript(role, text) {
    if (!text || !text.trim()) return;
    transcriptSection.style.display = 'block';
    const msg = document.createElement('div');
    msg.className = `msg msg-${role}`;
    const roleEl = document.createElement('span');
    roleEl.className = 'msg-role';
    roleEl.textContent = role === 'agent' ? 'Maya' : 'You';
    const textEl = document.createElement('span');
    textEl.className = 'msg-text';
    textEl.textContent = text;
    msg.append(roleEl, textEl);
    transcript.appendChild(msg);
    transcript.scrollTop = transcript.scrollHeight;
}

// Returns the text element for a transcript segment, creating the
// message bubble the first time a segment is seen.
const segmentEls = new Map();
function getTranscriptEl(key, role) {
    let el = segmentEls.get(key);
    if (el && el.isConnected) return el;
    transcriptSection.style.display = 'block';
    const msg = document.createElement('div');
    msg.className = `msg msg-${role}`;
    const roleEl = document.createElement('span');
    roleEl.className = 'msg-role';
    roleEl.textContent = role === 'agent' ? 'Maya' : 'You';
    el = document.createElement('span');
    el.className = 'msg-text';
    msg.append(roleEl, el);
    transcript.appendChild(msg);
    segmentEls.set(key, el);
    return el;
}

// ─── Connect audio analyser ───────────────────────────────────────────
function connectAnalyser(track) {
    try {
        if (!audioContext) {
            audioContext = new (window.AudioContext || window.webkitAudioContext)();
        }
        const stream = new MediaStream([track.mediaStreamTrack]);
        const source = audioContext.createMediaStreamSource(stream);
        analyser = audioContext.createAnalyser();
        analyser.fftSize = 256;
        source.connect(analyser);
    } catch (e) {
        console.warn('Could not connect audio analyser:', e);
    }
}

// ─── Toggle Call ──────────────────────────────────────────────────────
async function toggleCall() {
    if (isConnected) {
        await disconnect();
    } else {
        await connect();
    }
}

// ─── Connect to LiveKit ───────────────────────────────────────────────
async function connect() {
    try {
        setStatus('Connecting...');
        callBtn.disabled = true;

        // 1. In parallel: fetch the token AND open the mic (permission
        //    prompt + device startup used to run after joining the room).
        setStatus('Getting ready...');
        const [tokenRes, micTrack] = await Promise.all([
            fetch('/api/token', { cache: 'no-store' }),
            LivekitClient.createLocalAudioTrack({
                echoCancellation: true,
                noiseSuppression: true,
                autoGainControl: true,
            }),
        ]);
        if (!tokenRes.ok) {
            micTrack.stop();
            throw new Error(tokenRes.status === 429 ? 'RATE_LIMITED' : 'Failed to get token');
        }
        const { token, url } = await tokenRes.json();
        pendingMicTrack = micTrack;

        // 2. Create and connect to LiveKit room
        room = new LivekitClient.Room({
            adaptiveStream: true,
            dynacast: true,
            audioCaptureDefaults: {
                echoCancellation: true,
                noiseSuppression: true,
                autoGainControl: true,
            },
        });

        // 3. Set up event handlers
        room.on(LivekitClient.RoomEvent.TrackSubscribed, (track, publication, participant) => {
            if (track.kind === 'audio') {
                // Play agent's audio (only one agent stream at a time,
                // so a duplicate agent can never produce two voices)
                document.querySelectorAll('#agent-audio').forEach(old => old.remove());
                const el = track.attach();
                el.id = 'agent-audio';
                document.body.appendChild(el);
                // Connect visualizer to agent audio
                connectAnalyser(track);
            }
        });

        room.on(LivekitClient.RoomEvent.TrackUnsubscribed, (track) => {
            track.detach().forEach(el => el.remove());
        });

        room.on(LivekitClient.RoomEvent.Disconnected, () => {
            handleDisconnect(userEndedCall ? 'Call ended' : 'Call ended by the server (time limit or lost connection) — tap Start Call to try again');
        });

        room.on(LivekitClient.RoomEvent.Reconnecting, () => {
            setStatus('Connection unstable — reconnecting...');
        });

        room.on(LivekitClient.RoomEvent.Reconnected, () => {
            setStatus('Reconnected — you can keep talking');
        });

        room.on(LivekitClient.RoomEvent.ParticipantDisconnected, () => {
            if (room && room.remoteParticipants.size === 0) {
                setStatus('Maya disconnected — end the call and start a new one');
            }
        });

        room.on(LivekitClient.RoomEvent.DataReceived, (payload, participant) => {
            try {
                const data = JSON.parse(new TextDecoder().decode(payload));
                if (data.type === 'booking_confirmation') {
                    showBookingConfirmation(data);
                } else if (data.type === 'transcript') {
                    addTranscript(data.role, data.text);
                }
            } catch (e) {
                // Not JSON data, ignore
            }
        });

        // Live transcripts: LiveKit publishes caller + Maya speech as text
        // streams on the "lk.transcription" topic.
        room.registerTextStreamHandler('lk.transcription', async (reader, participantInfo) => {
            try {
                const attrs = reader.info.attributes || {};
                const isUser = participantInfo.identity === room.localParticipant.identity;
                const key = attrs['lk.segment_id'] || reader.info.id;
                const el = getTranscriptEl(key, isUser ? 'user' : 'agent');
                let text = '';
                for await (const chunk of reader) {
                    text += chunk;
                    el.textContent = text;
                    transcript.scrollTop = transcript.scrollHeight;
                }
                if (!text.trim()) el.parentElement.remove();
            } catch (e) {
                console.warn('Transcript stream error:', e);
            }
        });

        room.on(LivekitClient.RoomEvent.ParticipantConnected, (participant) => {
            clearTimeout(mayaJoinTimer);
            setStatus('Maya is here — start speaking!');
        });

        // 4. Connect (warm the connection first, then join)
        setStatus('Connecting...');
        room.prepareConnection(url, token).catch(() => {});
        await room.connect(url, token);
        room.startAudio().catch(() => {}); // unlock autoplay (Safari/iOS)

        // Check if Maya (the agent) is already in the room
        userEndedCall = false;
        if (room.remoteParticipants.size > 0) {
            setStatus('Maya is here — start speaking!');
        } else {
            // If Maya never shows up, tell the user instead of waiting forever
            mayaJoinTimer = setTimeout(() => {
                if (room && room.remoteParticipants.size === 0) {
                    setStatus('Maya is taking too long — end the call and try again');
                }
            }, 20000);
        }

        // 5. Publish the already-open microphone
        await room.localParticipant.publishTrack(pendingMicTrack);
        pendingMicTrack = null;

        // 6. Update UI
        isConnected = true;
        callBtn.disabled = false;
        callBtn.classList.add('active');
        callBtnText.textContent = 'End Call';
        callIconStart.style.display = 'none';
        callIconStop.style.display = 'inline';
        
        if (room.remoteParticipants.size === 0) {
            setStatus('Connected — Maya is joining...');
        }

    } catch (err) {
        console.error('Connection error:', err);
        if (pendingMicTrack) { pendingMicTrack.stop(); pendingMicTrack = null; }
        if (room) { room.disconnect(); room = null; }
        const denied = err && (err.name === 'NotAllowedError' || /permission/i.test(err.message || ''));
        setStatus(denied
            ? 'Microphone blocked — allow mic access and try again'
            : err && err.message === 'RATE_LIMITED'
                ? 'Too many attempts — please wait a minute and try again'
                : 'Connection failed — please try again');
        callBtn.disabled = false;
    }
}

// ─── Disconnect ───────────────────────────────────────────────────────
async function disconnect() {
    userEndedCall = true;
    if (room) {
        await room.disconnect();
    }
    handleDisconnect();
}

function handleDisconnect(message = 'Call ended') {
    clearTimeout(mayaJoinTimer);
    isConnected = false;
    room = null;
    analyser = null;

    // Remove any attached audio elements
    document.querySelectorAll('#agent-audio').forEach(el => el.remove());

    // Update UI
    callBtn.classList.remove('active');
    callBtn.disabled = false;
    callBtnText.textContent = 'Start Call';
    callIconStart.style.display = 'inline';
    callIconStop.style.display = 'none';
    setStatus(message);
}

// ─── Status ───────────────────────────────────────────────────────────
function setStatus(text) {
    statusText.textContent = text;
}

// ─── Booking Confirmation ─────────────────────────────────────────────
function showBookingConfirmation(data) {
    bookingConfirmation.style.display = 'block';
    bookingDetails.textContent = '';
    [['Booking ID', data.booking_id], ['Patient', data.patient_name], ['Time', data.appointment_time]]
        .forEach(([label, value]) => {
            const p = document.createElement('p');
            const strong = document.createElement('strong');
            strong.textContent = label + ': ';
            p.append(strong, document.createTextNode(value || 'N/A'));
            bookingDetails.appendChild(p);
        });
}
