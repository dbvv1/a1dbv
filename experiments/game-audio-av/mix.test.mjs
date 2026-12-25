import test from 'node:test';
import assert from 'node:assert/strict';
import {createGameMix} from './mix.mjs';
test('both destinations share the post-mute gain; no parallel bypass', () => {
  const edges = [], changes = [];
  const capture = {stream:{id:'fake'}};
  const speaker = {};
  const gain = {gain:{setValueAtTime:(v,t)=>changes.push([v,t])},
    connect:n=>edges.push(n), disconnect:()=>edges.splice(0)};
  const ctx = {destination:speaker,currentTime:2,
    createGain:()=>gain,createMediaStreamDestination:()=>capture};
  const mix = createGameMix(ctx);
  assert.equal(mix.input,gain);
  assert.equal(mix.audioStream,capture.stream);
  assert.deepEqual(edges,[speaker,capture]);
  mix.setMuted(true,3); mix.setMuted(false,4); mix.setMuted(true);
  assert.deepEqual(changes,[[0,3],[1,4],[0,2]]);
  mix.dispose(); assert.deepEqual(edges,[]);
});
