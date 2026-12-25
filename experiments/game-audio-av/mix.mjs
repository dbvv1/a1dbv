// One audible bus, one recording tap. No mic, no network.
export function createGameMix(context) {
  const input = context.createGain();
  const capture = context.createMediaStreamDestination();
  input.connect(context.destination);
  input.connect(capture);
  return {
    input,
    audioStream: capture.stream,
    setMuted(muted, at = context.currentTime) {
      input.gain.setValueAtTime(muted ? 0 : 1, at);
    },
    dispose() { input.disconnect(); },
  };
}
