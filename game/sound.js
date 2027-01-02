const SOUNDS = {
  type: [{ pitch: 300, seconds: 0.05 }],
  erase: [{ pitch: 200, seconds: 0.05 }],
  move: [{ pitch: 260, seconds: 0.05 }],
  nextClue: [{ pitch: 360, seconds: 0.05 }],
  nextPuzzle: [{ pitch: 420, seconds: 0.05 }],
  right: [{ pitch: 600, seconds: 0.2 }],
  wrong: [{ pitch: 120, seconds: 0.2 }],
  solved: [
    { pitch: 520, seconds: 0.25 },
    { pitch: 780, seconds: 0.35, delay: 0.11 },
  ],
};
const LOUDNESS = 0.12;
const SILENCE = 0.001;

let audio;
let isOn = true;

export function toggleSound() {
  isOn = !isOn;
  return isOn;
}

export function playSound(name) {
  if (!isOn) return;
  audio ??= new AudioContext();
  SOUNDS[name].forEach(playTone);
}

function playTone({ pitch, seconds, delay = 0 }) {
  const start = audio.currentTime + delay;
  const end = start + seconds;
  const tone = new OscillatorNode(audio, { type: "triangle", frequency: pitch });
  const volume = new GainNode(audio, { gain: LOUDNESS });
  tone.frequency.setValueAtTime(pitch, start);
  tone.frequency.exponentialRampToValueAtTime(pitch / 2, end);
  volume.gain.setValueAtTime(LOUDNESS, start);
  volume.gain.exponentialRampToValueAtTime(SILENCE, end);
  tone.connect(volume).connect(audio.destination);
  tone.start(start);
  tone.stop(end);
}
