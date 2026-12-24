// Maya voice demo: browser client (LiveKit call, transcript, sound meter, card).
(() => {
    const { Room, RoomEvent, DisconnectReason, createLocalAudioTrack } = LivekitClient;
    const { formatDuration, findDay, problemFor } = CallHelpers;
    const $ = (id) => document.getElementById(id);

    const MAYA_ANSWER_TIMEOUT_MS = 20000;
    const SILENT_MIC_MS = 9000;
    const REPLY_TIMEOUT_MS = 8000;
    const MIC_OPTIONS = { echoCancellation: true, noiseSuppression: true, autoGainControl: true };

    // The current call, or null. Every async step checks `call === current`, so
    // a cancelled or finished call can never change the page afterwards.
    let current = null;
    let audioContext = null;

    // ─── Page state ───────────────────────────────────────────────────────
    function setPhase(phase) {
        document.body.dataset.phase = phase;
        const busy = phase === 'connecting' || phase === 'live';
        const live = phase === 'live';
        $('intro').hidden = phase !== 'idle';
        $('call-panel').hidden = phase === 'idle' || (phase === 'ended' && !$('transcript').childElementCount);
        $('fine-print').hidden = busy;
        $('timer').hidden = !live && phase !== 'ended';
        $('type-form').hidden = !live;
        $('mute-btn').hidden = !(live && current && current.micTrack);
        if (!live) $('audio-btn').hidden = true;
        $('call-btn').classList.toggle('is-end', busy);
        $('call-btn-text').textContent = { idle: 'Call Maya', connecting: 'Cancel', live: 'End call', ended: 'Call again' }[phase];
        $('prompts-title').textContent = live
            ? 'Say one of these, or tap it to ask.'
            : 'Not sure what to say? Tap a question and Maya will answer it.';
    }

    function setStatus(status, hint = '') {
        $('status').textContent = status;
        $('hint').textContent = hint;
    }

    function showProblem(problem) {
        $('notice').hidden = !problem;
        $('notice-title').textContent = problem ? problem.title : '';
        $('notice-text').textContent = problem ? problem.text : '';
        $('no-mic-btn').hidden = !(problem && problem.mic);
    }

    // ─── Transcript ───────────────────────────────────────────────────────
    function addLine(role) {
        const line = document.createElement('p');
        line.className = `said said-${role}`;
        const text = document.createElement('span');
        text.dir = 'auto';
        if (role !== 'note') {
            const who = document.createElement('b');
            who.textContent = role === 'maya' ? 'Maya' : 'You';
            line.append(who);
        }
        line.append(text);
        $('transcript').hidden = false;
        $('transcript').append(line);
        return text;
    }

    function writeLine(el, text) {
        const box = $('transcript');
        // Follow the conversation unless the visitor scrolled up to reread.
        const follow = box.scrollHeight - box.scrollTop - box.clientHeight < 90;
        el.textContent = text;
        if (follow) box.scrollTop = box.scrollHeight;
    }

    async function readTranscription(call, reader, sender) {
        const attributes = reader.info.attributes || {};
        const key = attributes['lk.segment_id'] || reader.info.id;
        const role = sender.identity === call.room.localParticipant.identity ? 'you' : 'maya';
        try {
            let text = '';
            for await (const chunk of reader) {
                if (call !== current) return;
                text += chunk;
                if (!text.trim()) continue;
                if (role === 'you') call.hasSpoken = true;
                if (!call.lines.has(key)) call.lines.set(key, addLine(role));
                writeLine(call.lines.get(key), text);
            }
        } catch (error) {
            console.warn('Transcript stream error:', error);
        }
    }

    // ─── Appointment card ─────────────────────────────────────────────────
    function resetCard() {
        $('card').classList.remove('is-filled');
        ['card-name', 'card-time', 'card-ref'].forEach((id) => { $(id).textContent = ''; });
        [...$('card-days').children].forEach((day) => day.classList.remove('is-circled'));
        $('card-caption').textContent = 'Blank for now. Book a visit and Maya fills it in while you talk.';
    }

    function fillCard(booking) {
        resetCard();
        void $('card').offsetWidth; // restart the writing animation on a second booking
        $('card-name').textContent = booking.patient_name || '';
        $('card-time').textContent = booking.appointment_time || '';
        $('card-ref').textContent = booking.booking_id || '';
        const day = $('card-days').children[findDay(booking.appointment_time)];
        if (day) day.classList.add('is-circled');
        $('card').classList.add('is-filled');
        $('card-caption').textContent = 'Booked. It’s a demo, so nobody is expecting you.';
        const note = addLine('note');
        writeLine(note, `Booked: ${booking.patient_name}, ${booking.appointment_time}`);
        // On small screens the card is further down the page.
        const link = document.createElement('a');
        link.href = '#card';
        link.textContent = 'See your card';
        note.after(link);
    }

    // ─── Sound meter: a row of teeth along a smile ────────────────────────
    // Colours and the depth of the smile come from the stylesheet.
    const meter = $('meter');
    const meterStyle = getComputedStyle(document.documentElement);
    const styleValue = (name, fallback) => meterStyle.getPropertyValue(name).trim() || fallback;
    const TEETH = 9;
    const heights = new Array(TEETH).fill(0);

    function makeAnalyser(mediaStreamTrack) {
        if (!audioContext) return null;
        const analyser = audioContext.createAnalyser();
        analyser.fftSize = 256;
        analyser.smoothingTimeConstant = 0.6;
        audioContext.createMediaStreamSource(new MediaStream([mediaStreamTrack])).connect(analyser);
        return analyser;
    }

    function readLevels(analyser) {
        if (!analyser) return new Array(TEETH).fill(0);
        const bins = new Uint8Array(analyser.frequencyBinCount);
        analyser.getByteFrequencyData(bins);
        // Speech sits in the low bins; mirror them so the smile is symmetrical.
        return heights.map((_, i) => bins[2 + Math.abs(i - (TEETH - 1) / 2) * 3] / 255);
    }

    const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
    const ripple = () => heights.map((_, i) => 0.18 + 0.18 * Math.sin(Date.now() / 160 - i * 0.7));

    function drawMeter(levels, color) {
        const dpr = window.devicePixelRatio || 1;
        const width = meter.clientWidth;
        const height = meter.clientHeight;
        if (!width) return;
        if (meter.width !== Math.round(width * dpr)) {
            meter.width = Math.round(width * dpr);
            meter.height = Math.round(height * dpr);
        }
        const ctx = meter.getContext('2d');
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        ctx.clearRect(0, 0, width, height);
        ctx.fillStyle = color;
        const step = width / TEETH;
        const curve = Number(styleValue('--meter-curve', 0.28));
        levels.forEach((level, i) => {
            heights[i] += (level - heights[i]) * 0.35;
            const t = (i - (TEETH - 1) / 2) / ((TEETH - 1) / 2);
            const tooth = 10 + heights[i] * (height * 0.55);
            const middle = height * (0.5 + curve * 0.43) - t * t * height * curve;
            ctx.beginPath();
            ctx.roundRect(i * step + 1.5, middle - tooth / 2, step - 3, tooth, 4);
            ctx.fill();
        });
    }

    function tick(call) {
        if (call !== current) return;
        const micLevels = readLevels(call.muted ? null : call.micAnalyser);
        const speaking = call.agentState === 'speaking';
        // A slow ripple while the visitor waits, so the page never looks stuck.
        const waiting = !call.liveSince || call.awaitingReply;
        const levels = speaking ? readLevels(call.mayaAnalyser) : waiting && !reducedMotion.matches ? ripple() : micLevels;
        drawMeter(levels, styleValue(speaking ? '--meter-maya' : '--meter-you', '#14284f'));

        if (call.liveSince) $('timer').textContent = formatDuration(Date.now() - call.liveSince);

        // An open but silent microphone is the most confusing failure: say so.
        if (micLevels.some((level) => level > 0.12)) call.heardAt = Date.now();
        if (call.agentState === 'listening' && call.micTrack && !call.muted && !call.hasSpoken
            && Date.now() - Math.max(call.heardAt, call.listeningSince) > SILENT_MIC_MS) {
            $('hint').textContent = 'We can’t hear anything yet. Check your microphone, or tap a question.';
        }
        requestAnimationFrame(() => tick(call));
    }

    // ─── What Maya is doing ───────────────────────────────────────────────
    function showAgentState(call, state) {
        if (call !== current || !call.liveSince) return;
        call.agentState = state;
        if (state === 'speaking') {
            call.mayaHasSpoken = true;
            call.awaitingReply = false;
            clearTimeout(call.replyTimer);
            call.languageHintDone = call.languageHintShown;
        }
        if (state === 'listening') call.listeningSince = Date.now();
        refreshStatus(call);

        // A call that began with a tapped question gets no greeting, so ask as
        // soon as Maya can hear. Otherwise let her greeting begin first.
        if (call.firstQuestion && state === (call.questionFirst ? 'listening' : 'speaking')) {
            const { firstQuestion } = call;
            call.firstQuestion = null;
            send(call, firstQuestion);
        }
    }

    function refreshStatus(call) {
        if (call.awaitingReply || call.agentState === 'thinking') setStatus('Maya is thinking');
        else if (call.agentState === 'speaking') setStatus('Maya is speaking', call.micTrack ? 'You can interrupt her.' : '');
        else if (!call.mayaHasSpoken) setStatus('Maya picked up', call.questionFirst ? '' : 'She’ll say hello first.');
        else showListening(call);
    }

    function showListening(call) {
        if (call.muted) {
            setStatus('You’re muted', 'Unmute to talk, or type a message.');
            return;
        }
        let hint = call.micTrack ? 'Try: “I’d like to book a cleaning.”' : 'Tap a question or type a message.';
        if (call.hasSpoken) {
            // Suggested after the first exchange, until Maya next speaks.
            hint = call.languageHintDone ? '' : 'Now try another language. She’ll switch with you.';
            if (!call.micTrack) hint = 'Your microphone is off. Tap or type, in any language.';
            call.languageHintShown = true;
        }
        setStatus(call.micTrack ? 'Maya is listening' : 'Your turn', hint);
    }

    // Shows the question at once, then sends it as soon as Maya can take it.
    function ask(text) {
        const call = current;
        if (!call) return;
        if (call.awaitingReply && call.lastQuestion && call.lastQuestion.text === text) return; // double tap
        // Before Maya can hear, a newer question replaces the waiting one.
        const line = call.firstQuestion ? call.firstQuestion.line : addLine('you');
        const question = { text, line };
        call.lastQuestion = question;
        call.hasSpoken = true;
        writeLine(line, text);
        // On a phone the questions sit below the conversation: bring it back.
        const panel = $('call-panel').getBoundingClientRect();
        if (panel.top < 0) $('call-panel').scrollIntoView({ behavior: 'smooth', block: 'start' });

        const mayaCanHear = call.liveSince && (call.mayaHasSpoken || (call.questionFirst && call.agentState === 'listening'));
        if (mayaCanHear) send(call, question);
        else call.firstQuestion = question;
    }

    async function send(call, { text, line }) {
        call.awaitingReply = true;
        refreshStatus(call);
        clearTimeout(call.replyTimer);
        call.replyTimer = setTimeout(() => {
            call.awaitingReply = false;
            if (call === current) refreshStatus(call);
        }, REPLY_TIMEOUT_MS);
        try {
            await call.room.localParticipant.sendText(text, { topic: 'lk.chat' });
        } catch (error) {
            console.error('Could not send message:', error);
            call.awaitingReply = false;
            if (call !== current) return;
            writeLine(line, `${text} (not sent, try again)`);
            refreshStatus(call);
        }
    }

    // ─── Starting a call ──────────────────────────────────────────────────
    async function fetchToken(questionFirst) {
        const res = await fetch(questionFirst ? '/api/token?start=question' : '/api/token', { cache: 'no-store' });
        if (!res.ok) throw new Error(res.status === 429 ? 'rateLimited' : 'connection');
        return res.json();
    }

    async function openMic(call) {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) throw new Error('micUnsupported');
        const track = await createLocalAudioTrack(MIC_OPTIONS);
        // The visitor may have cancelled, or the token may have failed, while
        // the permission prompt was open. Never leave the microphone running.
        if (call !== current) track.stop();
        else call.micTrack = track;
    }

    async function publishMic(call) {
        if (call !== current || !call.micTrack) return;
        call.micAnalyser = makeAnalyser(call.micTrack.mediaStreamTrack);
        await call.room.localParticipant.publishTrack(call.micTrack);
        if (call === current && call.liveSince) {
            $('mute-btn').hidden = false;
            refreshStatus(call);
        }
    }

    async function startCall({ useMic = true, question = '' } = {}) {
        if (current) return;
        const call = {
            room: new Room(), micTrack: null, muted: false, lines: new Map(),
            agentState: 'connecting', liveSince: 0, listeningSince: 0, heardAt: 0,
            mayaHasSpoken: false, hasSpoken: false, languageHintShown: false, languageHintDone: false, answerTimer: 0,
            questionFirst: Boolean(question), firstQuestion: null, lastQuestion: null, awaitingReply: false, replyTimer: 0,
        };
        current = call;

        // Created inside the tap, or Safari keeps it suspended.
        try {
            audioContext = audioContext || new (window.AudioContext || window.webkitAudioContext)();
            audioContext.resume();
        } catch (error) {
            console.warn('Sound meter unavailable:', error);
        }

        $('transcript').replaceChildren();
        $('transcript').hidden = true;
        $('timer').textContent = '0:00';
        $('mute-btn').textContent = 'Mute';
        $('mute-btn').setAttribute('aria-pressed', 'false');
        resetCard();
        showProblem(null);
        setPhase('connecting');
        setStatus('Calling Maya', useMic ? 'If your browser asks for your microphone, choose Allow.' : '');
        heights.fill(0);
        listen(call);
        tick(call);
        if (question) ask(question);

        // A tapped question needs no microphone, so that call connects while the
        // browser is still asking. A spoken call waits for the answer.
        const mic = useMic ? openMic(call) : Promise.resolve();
        const waitForMic = call.questionFirst ? null : mic;
        mic.catch(() => {}); // handled below, once the call is connected

        try {
            const [{ token, url }] = await Promise.all([fetchToken(call.questionFirst), waitForMic]);
            if (call !== current) return;
            setStatus('Calling Maya');
            await call.room.connect(url, token);
            if (call !== current) { call.room.disconnect(); return; }
            call.room.startAudio().catch(() => {}); // the button below covers a refusal
            if (call.questionFirst) {
                mic.then(() => publishMic(call)).catch((error) => {
                    console.warn('Continuing without a microphone:', error);
                    if (call === current && call.liveSince) refreshStatus(call);
                });
            } else {
                await publishMic(call);
                if (call !== current) return;
            }
            if (call.room.remoteParticipants.size) goLive(call);
            else call.answerTimer = setTimeout(() => finish(call, 'noAnswer'), MAYA_ANSWER_TIMEOUT_MS);
        } catch (error) {
            if (call !== current) return;
            console.error('Could not start the call:', error);
            finish(call, error);
        }
    }

    function goLive(call) {
        if (call !== current || call.liveSince) return;
        clearTimeout(call.answerTimer);
        call.liveSince = Date.now();
        call.agentState = 'initializing';
        setPhase('live');
        refreshStatus(call);
        const [maya] = call.room.remoteParticipants.values();
        const state = maya && maya.attributes['lk.agent.state'];
        if (state) showAgentState(call, state);
    }

    function listen(call) {
        const { room } = call;
        const on = (event, handler) => room.on(event, (...args) => { if (call === current) handler(...args); });

        on(RoomEvent.ParticipantConnected, () => goLive(call));
        on(RoomEvent.ParticipantAttributesChanged, (changed, participant) => {
            if (participant !== room.localParticipant && changed['lk.agent.state']) {
                showAgentState(call, changed['lk.agent.state']);
            }
        });
        on(RoomEvent.TrackSubscribed, (track) => {
            if (track.kind !== 'audio') return;
            // One voice at a time, even if a second agent ever joins.
            document.querySelectorAll('.maya-audio').forEach((el) => el.remove());
            const el = track.attach();
            el.className = 'maya-audio';
            document.body.append(el);
            call.mayaAnalyser = makeAnalyser(track.mediaStreamTrack);
        });
        on(RoomEvent.AudioPlaybackStatusChanged, () => { $('audio-btn').hidden = room.canPlaybackAudio; });
        on(RoomEvent.Reconnecting, () => setStatus('Reconnecting', 'Your connection dipped. Hold on.'));
        on(RoomEvent.Reconnected, () => refreshStatus(call));
        on(RoomEvent.ParticipantDisconnected, () => { if (!room.remoteParticipants.size) finish(call, 'ended'); });
        on(RoomEvent.Disconnected, (reason) => {
            finish(call, reason === DisconnectReason.ROOM_DELETED ? 'ended' : 'dropped');
        });
        on(RoomEvent.DataReceived, (payload) => {
            let data;
            try { data = JSON.parse(new TextDecoder().decode(payload)); } catch { return; }
            if (data.type === 'booking_confirmation') fillCard(data);
        });
        // LiveKit publishes both sides of the conversation as text streams.
        room.registerTextStreamHandler('lk.transcription', (reader, sender) => readTranscription(call, reader, sender));
    }

    // ─── Ending a call ────────────────────────────────────────────────────
    // The only way out of a call, whatever the reason. `problem` is an error,
    // a problem code, or nothing when the visitor hung up.
    function finish(call, problem) {
        if (call !== current) return;
        current = null;
        clearTimeout(call.answerTimer);
        clearTimeout(call.replyTimer);
        if (call.micTrack) call.micTrack.stop();
        call.room.disconnect();
        document.querySelectorAll('.maya-audio').forEach((el) => el.remove());

        const hadConversation = $('transcript').childElementCount > 0;
        setPhase(call.liveSince && hadConversation ? 'ended' : 'idle');
        setStatus('Call ended', hadConversation ? 'Your conversation stays here until you call again.' : '');
        drawMeter(new Array(TEETH).fill(0), styleValue('--meter-you', '#14284f'));
        showProblem(problem ? problemFor(typeof problem === 'string' ? new Error(problem) : problem) : null);
    }

    // ─── Controls ─────────────────────────────────────────────────────────
    $('call-btn').addEventListener('click', () => (current ? finish(current) : startCall()));
    $('no-mic-btn').addEventListener('click', () => {
        startCall({ useMic: false });
        $('call-btn').focus();
    });
    $('audio-btn').addEventListener('click', () => current && current.room.startAudio());
    $('mute-btn').addEventListener('click', async () => {
        const call = current;
        if (!call || !call.micTrack) return;
        call.muted = !call.muted;
        $('mute-btn').textContent = call.muted ? 'Unmute' : 'Mute';
        $('mute-btn').setAttribute('aria-pressed', String(call.muted));
        refreshStatus(call);
        await (call.muted ? call.micTrack.mute() : call.micTrack.unmute());
    });
    $('type-form').addEventListener('submit', (event) => {
        event.preventDefault();
        const text = $('type-input').value.trim();
        if (!text) return;
        $('type-input').value = '';
        ask(text);
    });
    $('prompts').addEventListener('click', (event) => {
        const button = event.target.closest('button');
        if (!button) return;
        if (current) ask(button.textContent);
        else startCall({ question: button.textContent });
    });
})();
