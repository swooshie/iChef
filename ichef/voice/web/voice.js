"use strict";
const $ = id => document.getElementById(id);
const mic = $("mic"), hands = $("hands"), sound = $("sound"), statusLine = $("status");
const say = message => statusLine.textContent = message;
const wake = /^hey[,.! ]+chef\b[,.!?: ]*/i;
let ctx, worklet, stream, input, player, busy = false, opening = false;
let meter, inputLevel = 0;
let generation = 0, armedUntil = 0, historyTurns = [], chunks = [], speech = false, quiet = 0;
let pending = new AbortController();

for (let i = 0; i < 7; i++) {
  const bar = document.createElement("span");
  bar.style.height = [6,12,18,10,20,14,6][i] + "px";
  bar.style.animationDelay = (-.07 * i) + "s";
  $("bars").append(bar);
}

function render() {
  mic.disabled = busy || opening;
  mic.classList.toggle("recording", !!stream);
  mic.setAttribute("aria-label", stream ? "Stop recording" : "Start recording");
  $("orb").setAttribute("aria-label", stream ? "Stop recording" : "Talk to iChef");
  $("orb").disabled = mic.disabled;
  document.body.dataset.mode = player ? "speaking" : busy || opening ? "thinking" : stream ? "listening" : "idle";
  $("stop").hidden = !(stream || busy || opening);
  $("send").disabled = busy || opening;
  $("bars").classList.toggle("live", Boolean(player || (stream && !busy)));
}

function clearBuffer() {
  inputLevel = 0;
  chunks = [];
  speech = false;
  quiet = 0;
}

function release() {
  if (stream) stream.getTracks().forEach(t => t.stop());
  if (input) input.disconnect();
  if (worklet) {
    worklet.port.onmessage = null;
    worklet.disconnect();
  }
  stream = input = worklet = null;
  clearBuffer();
}

function stopAll() {
  generation++;
  pending.abort();
  pending = new AbortController();
  hands.checked = false;
  busy = opening = false;
  armedUntil = 0;
  if (player) player.stop();
  player = null;
  release();
  render();
  say("Microphone off.");
}

async function audioContext() {
  if (!ctx) ctx = new AudioContext();
  await ctx.resume();
  return ctx;
}

function ready() {
  if (stream && hands.checked) {
    say(Date.now() < armedUntil ? "Listening for your question..." : 'Listening for "Hey Chef"...');
  } else say("Tap the mic to start.");
}

async function start() {
  if (busy || opening || stream) return;
  const gen = generation;
  opening = true;
  render();
  say("Waiting for microphone access...");
  try {
    await audioContext();
    if (!ctx.audioWorklet || !navigator.mediaDevices) throw Error("Audio unavailable");
    if (!ctx.captureReady) {
      await ctx.audioWorklet.addModule("capture.js");
      ctx.captureReady = true;
    }
    if (gen !== generation) return;
    const device = await navigator.mediaDevices.getUserMedia({audio:{
      channelCount:1, echoCancellation:true, noiseSuppression:true, autoGainControl:true
    }});
    if (gen !== generation) {
      device.getTracks().forEach(t => t.stop());
      return;
    }
    stream = device;
    stream.getAudioTracks()[0].onended = stopAll;
    input = ctx.createMediaStreamSource(stream);
    worklet = new AudioWorkletNode(ctx, "capture");
    worklet.port.onmessage = e => { if (gen === generation && !busy) listen(e.data); };
    input.connect(worklet).connect(ctx.destination);
    opening = false;
    render();
    if (hands.checked) ready();
    else say("Speak now. Tap again to finish.");
  } catch {
    if (gen === generation) {
      stopAll();
      say("Can't access the microphone. Allow microphone access on localhost or type below.");
    }
  }
}

function listen(samples) {
  const seconds = samples.length / ctx.sampleRate;
  chunks.push(samples);
  const power = samples.reduce((sum,x) => sum + x*x, 0) / samples.length;
  inputLevel = Math.min(1, Math.sqrt(power)*9);
  const loud = power > .0001;
  if (loud) {
    speech = true;
    quiet = 0;
    say("Listening...");
  } else quiet += seconds;
  if (hands.checked && !speech) {
    if (chunks.length * seconds > .36) chunks.shift();
    if (armedUntil && Date.now() >= armedUntil) { armedUntil = 0; ready(); }
    return;
  }
  if (chunks.length * seconds >= 29 || (hands.checked && speech && quiet >= .95)) finish();
}

function pcm(frames, rate) {
  const src = new Float32Array(frames.length * 1024);
  frames.forEach((f,i) => src.set(f, i * 1024));
  const ratio = rate / 16000;
  const dst = new Int16Array(Math.floor(src.length / ratio));
  for (let i=0; i<dst.length; i++) {
    const from = Math.floor(i * ratio), to = Math.max(from+1, Math.floor((i+1)*ratio));
    let sum = 0;
    for (let j=from; j<to; j++) sum += src[j];
    dst[i] = Math.round(Math.max(-1, Math.min(1, sum/(to-from))) * 32767);
  }
  return dst;
}

async function post(url, body, binary=false) {
  const r = await fetch(url, {method:"POST", signal:pending.signal, cache:"no-store",
    headers:{"Content-Type":binary ? "application/octet-stream" : "application/json"},
    body:binary ? body : JSON.stringify(body)});
  if (!r.ok) {
    const reason = await r.json().catch(() => ({}));
    throw Error(typeof reason.detail === "string" ? reason.detail : "Please try a shorter message.");
  }
  return r;
}

function add(role, text) {
  const card = document.createElement("article");
  card.className = role;
  const who = document.createElement("strong");
  who.textContent = role === "user" ? "You" : "iChef";
  card.append(who);
  if (role==="assistant" && /^Top pick - /m.test(text)) {
    for (const line of text.split("\n")) {
      const match = /^(Top pick|Alternative [12]|Plan ahead) - (.+)$/.exec(line);
      const block = document.createElement("div");
      if (match) {
        block.className = match[1]==="Top pick" ? "dish first" : "dish";
        const label = document.createElement("small"), title = document.createElement("b");
        label.textContent = match[1];
        const detail = match[2].indexOf(" (");
        title.textContent = detail < 0 ? match[2] : match[2].slice(0,detail);
        block.append(label,title);
        if (detail >= 0) block.append(document.createTextNode(match[2].slice(detail)));
      } else {
        block.className = "footnote";
        block.textContent = line;
      }
      card.append(block);
    }
  } else card.append(document.createTextNode(text));
  $("thread").append(card);
  $("ideas").hidden = true;
  $("welcome").hidden = true;
  card.scrollIntoView({block:card.offsetHeight > $("thread").clientHeight ? "start" : "nearest"});
}

async function speak(text, gen) {
  if (!sound.checked || !ctx || ctx.state !== "running") return;
  say("Preparing reply...");
  const spoken = text.replace(/Meal #[a-f0-9]{8} - /i, "Meal. ")
    .replace(/Reply 'confirm meal [a-f0-9]{8}'[\s\S]*/i,"Say yes to confirm or cancel to discard.")
    .slice(0,1900);
  const r = await post("/voice/speak", {text:spoken});
  const buffer = await ctx.decodeAudioData(await r.arrayBuffer());
  if (gen !== generation || !sound.checked) return;
  player = ctx.createBufferSource();
  player.buffer = buffer;
  meter = ctx.createAnalyser();
  meter.fftSize = 512;
  player.connect(meter).connect(ctx.destination);
  say("Speaking...");
  render();
  await new Promise(resolve => { player.onended = resolve; player.start(); });
  if (gen !== generation) return;
  player = null;
  await new Promise(resolve => setTimeout(resolve, 350));
}

async function send(text, gen) {
  add("user",text);
  say("Thinking...");
  const messages = [...historyTurns.slice(-8), {role:"user",content:text}];
  const reply = await (await post("/chat",{messages})).json();
  if (gen !== generation) return;
  add("assistant",reply.content);
  historyTurns = [...messages,{role:"assistant",content:reply.content.slice(0,2000)}];
  await speak(reply.content,gen);
}

async function run(action) {
  if (busy || opening) return;
  const gen = generation;
  busy = true;
  clearBuffer();
  render();
  try {
    await action(gen);
    if (gen === generation) ready();
  } catch (err) {
    if (gen === generation) {
      stopAll();
      say(err.message || "Voice unavailable. Please try typing.");
    }
  } finally {
    if (gen === generation) { busy = false; render(); }
  }
}

function finish() {
  const automatic = hands.checked;
  const frames = chunks;
  if (!automatic) release();
  if (!frames.length || frames.length * 1024 / ctx.sampleRate < .12) {
    clearBuffer(); render(); ready(); return;
  }
  const armed = Date.now() < armedUntil;
  run(async gen => {
    say("Transcribing locally...");
    const {text} = await (await post("/voice/listen", pcm(frames, ctx.sampleRate), true)).json();
    if (gen !== generation || !text) return;
    if (automatic && !armed && !wake.test(text)) return;
    const request = text.replace(wake,"").trim();
    armedUntil = 0;
    if (!request) {
      await speak("What can I help you cook?", gen);
      if (gen === generation && automatic) armedUntil = Date.now()+15000;
    } else await send(request,gen);
  });
}

function typed(text) {
  if (!text.trim() || busy || opening) return;
  if (!hands.checked) release();
  armedUntil = 0;
  $("text").value = "";
  run(async gen => {
    if (sound.checked) await audioContext().catch(() => {});
    if (gen === generation) await send(text.trim(),gen);
  });
}

mic.onclick = () => stream ? (hands.checked ? stopAll() : finish()) : start();
$("orb").onclick = () => mic.click();
hands.onchange = () => {
  if (!hands.checked) return stopAll();
  if (stream || busy || opening) { stopAll(); hands.checked = true; }
  start();
};
sound.onchange = () => { if (!sound.checked && player) player.stop(); };
$("stop").onclick = stopAll;
$("clear").onclick = () => {
  stopAll(); historyTurns = []; $("thread").replaceChildren(); $("ideas").hidden=false; $("text").value="";
  $("welcome").hidden=false;
  ready();
};
document.querySelector("form").onsubmit = event => { event.preventDefault(); typed($("text").value); };
document.querySelectorAll("#ideas button").forEach(b => b.onclick=()=>{
  if (!b.dataset.template) return typed(b.textContent);
  $("text").value = b.dataset.template;
  $("text").focus();
});
$("text").onkeydown = e => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
    e.preventDefault();
    e.target.form.requestSubmit();
  }
};
document.addEventListener("visibilitychange", () => { if (document.hidden) stopAll(); });
window.addEventListener("pagehide",stopAll);
