/* ============================================================
   sounds.js — Web Audio API synthesized sounds
   ============================================================ */

class SoundManager {
    constructor() {
        this.ctx = null;
        this.muted = false;
    }

    _ensureContext() {
        if (!this.ctx) {
            this.ctx = new (window.AudioContext || window.webkitAudioContext)();
        }
        if (this.ctx.state === "suspended") {
            this.ctx.resume();
        }
    }

    toggleMute() {
        this.muted = !this.muted;
    }

    play(name) {
        if (this.muted) return;
        try {
            this._ensureContext();
            switch (name) {
                case "boop": this._boop(); break;
                case "buzzer": this._buzzer(); break;
                case "whoosh": this._whoosh(); break;
                case "fanfare": this._fanfare(); break;
            }
        } catch (e) {
            // Silently fail — sounds are non-essential
        }
    }

    _boop() {
        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();
        osc.connect(gain);
        gain.connect(this.ctx.destination);
        osc.type = "sine";
        osc.frequency.setValueAtTime(800, this.ctx.currentTime);
        osc.frequency.exponentialRampToValueAtTime(400, this.ctx.currentTime + 0.2);
        gain.gain.setValueAtTime(0.3, this.ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + 0.2);
        osc.start(this.ctx.currentTime);
        osc.stop(this.ctx.currentTime + 0.2);
    }

    _buzzer() {
        const osc = this.ctx.createOscillator();
        const gain = this.ctx.createGain();
        osc.connect(gain);
        gain.connect(this.ctx.destination);
        osc.type = "sine";
        osc.frequency.setValueAtTime(200, this.ctx.currentTime);
        osc.frequency.linearRampToValueAtTime(150, this.ctx.currentTime + 0.4);
        gain.gain.setValueAtTime(0.15, this.ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + 0.4);
        osc.start(this.ctx.currentTime);
        osc.stop(this.ctx.currentTime + 0.4);
    }

    _whoosh() {
        const bufferSize = this.ctx.sampleRate * 0.15;
        const buffer = this.ctx.createBuffer(1, bufferSize, this.ctx.sampleRate);
        const data = buffer.getChannelData(0);
        for (let i = 0; i < bufferSize; i++) {
            data[i] = (Math.random() * 2 - 1) * (1 - i / bufferSize);
        }
        const source = this.ctx.createBufferSource();
        const gain = this.ctx.createGain();
        const filter = this.ctx.createBiquadFilter();
        source.buffer = buffer;
        filter.type = "bandpass";
        filter.frequency.setValueAtTime(2000, this.ctx.currentTime);
        filter.Q.setValueAtTime(0.5, this.ctx.currentTime);
        source.connect(filter);
        filter.connect(gain);
        gain.connect(this.ctx.destination);
        gain.gain.setValueAtTime(0.2, this.ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + 0.15);
        source.start(this.ctx.currentTime);
    }

    _fanfare() {
        const notes = [261.63, 329.63, 392.00, 523.25]; // C4, E4, G4, C5
        const t = this.ctx.currentTime;
        notes.forEach((freq, i) => {
            const osc = this.ctx.createOscillator();
            const gain = this.ctx.createGain();
            osc.connect(gain);
            gain.connect(this.ctx.destination);
            osc.type = "triangle";
            osc.frequency.setValueAtTime(freq, t + i * 0.2);
            gain.gain.setValueAtTime(0, t + i * 0.2);
            gain.gain.linearRampToValueAtTime(0.25, t + i * 0.2 + 0.05);
            gain.gain.setValueAtTime(0.25, t + i * 0.2 + 0.15);
            gain.gain.exponentialRampToValueAtTime(0.001, t + i * 0.2 + (i === 3 ? 0.8 : 0.35));
            osc.start(t + i * 0.2);
            osc.stop(t + i * 0.2 + (i === 3 ? 0.8 : 0.35));
        });
    }
}
