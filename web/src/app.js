import { PipecatClient, RTVIEvent } from '@pipecat-ai/client-js';
import { SmallWebRTCTransport } from '@pipecat-ai/small-webrtc-transport';

const BOT_START_URL =
  import.meta.env.VITE_BOT_START_URL || 'http://localhost:7860/start';

if (!import.meta.env.VITE_BOT_START_URL) {
  console.warn(
    'VITE_BOT_START_URL not configured, using default: http://localhost:7860/start',
  );
}

class VoiceDemoClient {
  constructor() {
    this.client = null;
    this.isConnected = false;
    this.turnStartedAt = null;

    this.setupDOM();
    this.setupEventListeners();
    this.addEvent('initialized', 'Client ready');
  }

  setupDOM() {
    this.statusPill = document.getElementById('status-pill');
    this.connectBtn = document.getElementById('connect-btn');
    this.micBtn = document.getElementById('mic-btn');
    this.micStatus = document.getElementById('mic-status');
    this.conversationLog = document.getElementById('conversation-log');
    this.eventsLog = document.getElementById('events-log');
    this.latencyBadge = document.getElementById('latency-badge');
    this.toolBadge = document.getElementById('tool-badge');
  }

  setupEventListeners() {
    this.connectBtn.addEventListener('click', () => {
      if (this.isConnected) {
        this.disconnect();
      } else {
        this.connect();
      }
    });

    this.micBtn.addEventListener('click', () => {
      if (this.client) {
        const newState = !this.client.isMicEnabled;
        this.client.enableMic(newState);
        this.updateMicButton(newState);
      }
    });
  }

  async connect() {
    try {
      this.setStatus('connecting', 'Connecting…');
      this.addEvent('connecting', 'Using SmallWebRTC transport');

      this.client = new PipecatClient({
        transport: new SmallWebRTCTransport(),
        enableMic: true,
        enableCam: false,
        callbacks: {
          onConnected: () => this.onConnected(),
          onDisconnected: () => this.onDisconnected(),
          onTransportStateChanged: (state) =>
            this.addEvent('transport-state', state),
          onBotReady: () => this.addEvent('bot-ready', 'Bot is ready to talk'),
          onError: (message) =>
            this.addEvent('error', message?.data?.error ?? String(message)),

          // Turn-latency measurement: the clock starts the moment VAD detects
          // the caller stopped talking, and stops at the bot's first audible
          // word - that's the number the demo build plan calls "mouth-to-ear
          // latency" (docs/demo-build-plan.md Day 10).
          onUserStoppedSpeaking: () => {
            this.turnStartedAt = performance.now();
            this.addEvent('user-stopped-speaking', '');
          },
          onBotTtsStarted: () => {
            if (this.turnStartedAt !== null) {
              const elapsedMs = Math.round(
                performance.now() - this.turnStartedAt,
              );
              this.setLatency(elapsedMs);
              this.turnStartedAt = null;
            }
          },

          onUserTranscript: (data) => {
            if (data.final) {
              this.addConversationMessage(data.text, 'user');
              this.addEvent('user-transcript', data.text);
            }
          },
          onBotLlmText: (data) => {
            this.addConversationMessage(data.text, 'bot');
          },

          // Surfaces which CargoWise (mocked) lookup is running, so the
          // pipeline reads as a system doing real work rather than a black
          // box - see docs/demo-build-plan.md Day 11.
          onLLMFunctionCallStarted: (data) => {
            this.setActiveTool(data.function_name);
            this.addEvent('function-call-started', data.function_name);
          },
          onLLMFunctionCallStopped: (data) => {
            this.clearActiveTool();
            this.addEvent('function-call-stopped', data.function_name);
          },

          onMetrics: (data) => {
            for (const m of data.ttfb ?? []) {
              this.addEvent('ttfb', `${m.processor}: ${Math.round(m.value * 1000)}ms`);
            }
          },
        },
      });

      this.setupAudio();

      await this.client.startBotAndConnect({
        endpoint: BOT_START_URL,
        requestData: {
          createDailyRoom: false,
          enableDefaultIceServers: true,
          transport: 'webrtc',
        },
      });
    } catch (error) {
      this.setStatus('disconnected', 'Disconnected');
      this.addEvent('error', error.message);
      console.error('Connection error:', error);
    }
  }

  async disconnect() {
    if (this.client) {
      await this.client.disconnect();
    }
  }

  setupAudio() {
    this.client.on(RTVIEvent.TrackStarted, (track, participant) => {
      if (!participant?.local && track.kind === 'audio') {
        this.addEvent('track-started', 'Bot audio track');
        const audio = document.createElement('audio');
        audio.autoplay = true;
        audio.srcObject = new MediaStream([track]);
        document.body.appendChild(audio);
      }
    });
  }

  onConnected() {
    this.isConnected = true;
    this.setStatus('connected', 'Connected');
    this.connectBtn.textContent = 'Disconnect';
    this.connectBtn.classList.add('disconnect');
    this.micBtn.disabled = false;
    this.updateMicButton(this.client.isMicEnabled);
    this.addEvent('connected', 'Successfully connected to bot');

    if (this.conversationLog.querySelector('.placeholder')) {
      this.conversationLog.innerHTML = '';
    }
  }

  onDisconnected() {
    this.isConnected = false;
    this.setStatus('disconnected', 'Disconnected');
    this.connectBtn.textContent = 'Connect';
    this.connectBtn.classList.remove('disconnect');
    this.micBtn.disabled = true;
    this.updateMicButton(false);
    this.clearActiveTool();
    this.addEvent('disconnected', 'Disconnected from bot');
  }

  setStatus(kind, label) {
    this.statusPill.className = `status-pill status-${kind}`;
    this.statusPill.textContent = label;
  }

  updateMicButton(enabled) {
    this.micStatus.textContent = enabled ? 'Mic on' : 'Mic off';
  }

  setLatency(ms) {
    this.latencyBadge.textContent = `${ms} ms`;
    this.latencyBadge.classList.remove('stat-empty');
  }

  setActiveTool(name) {
    this.toolBadge.textContent = name || 'unknown';
    this.toolBadge.classList.add('active');
    this.toolBadge.classList.remove('stat-empty');
  }

  clearActiveTool() {
    this.toolBadge.textContent = 'none';
    this.toolBadge.classList.remove('active');
    this.toolBadge.classList.add('stat-empty');
  }

  addConversationMessage(text, role) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `conversation-message ${role}`;

    const roleSpan = document.createElement('div');
    roleSpan.className = 'role';
    roleSpan.textContent = role === 'user' ? 'Caller' : 'Agent';

    const textDiv = document.createElement('div');
    textDiv.textContent = text;

    messageDiv.appendChild(roleSpan);
    messageDiv.appendChild(textDiv);

    this.conversationLog.appendChild(messageDiv);
    this.conversationLog.scrollTop = this.conversationLog.scrollHeight;
  }

  addEvent(eventName, data) {
    const eventDiv = document.createElement('div');
    eventDiv.className = 'event-entry';

    const timestampSpan = document.createElement('span');
    timestampSpan.className = 'timestamp';
    timestampSpan.textContent = new Date().toLocaleTimeString();

    const nameSpan = document.createElement('span');
    nameSpan.className = 'event-name';
    nameSpan.textContent = eventName;

    const dataSpan = document.createElement('span');
    dataSpan.className = 'event-data';
    dataSpan.textContent = typeof data === 'string' ? data : JSON.stringify(data);

    eventDiv.appendChild(timestampSpan);
    eventDiv.appendChild(nameSpan);
    eventDiv.appendChild(dataSpan);

    this.eventsLog.appendChild(eventDiv);
    this.eventsLog.scrollTop = this.eventsLog.scrollHeight;
  }
}

window.addEventListener('DOMContentLoaded', () => {
  new VoiceDemoClient();
});
