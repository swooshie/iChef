"use strict";
const $ = id => document.getElementById(id);
const mic = $("mic"), hands = $("hands"), sound = $("sound"), statusLine = $("status");
const motionOff = matchMedia("(prefers-reduced-motion: reduce)");
function say(message) {
  if (statusLine.textContent !== message) statusLine.textContent = message;
  const hint = $("listeningHint");
  const working = /^(Transcribing|Thinking|Preparing)/.test(message);
  hint.classList.toggle("working", working);
  hint.firstElementChild.textContent = message.replace(/\.+$/, "");
  statusLine.classList.toggle("working", working);
}
const wake = /^hey[,.! ]+chef\b[,.!?: ]*/i;
let ctx, worklet, stream, input, player, busy = false, opening = false;
let meter, inputLevel = 0;
let generation = 0, conversationActive = false, historyTurns = [], chunks = [], speech = false, quiet = 0;
let segments = [], tentative = null;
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
  segments = [];
  tentative = null;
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
  hands.checked = false;
  conversationActive = false;
  pauseCapture();
}

// Browsing kitchen records suspends capture without ending the hands-free session.
function pauseCapture() {
  generation++;
  $("typing")?.remove();
  pending.abort();
  pending = new AbortController();
  busy = opening = false;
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
    say(conversationActive ? "Listening for a follow-up..." : 'Listening for "Hey Chef"...');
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
    tentative = null;
    speech = true;
    quiet = 0;
    say("Listening...");
  } else quiet += seconds;
  if (hands.checked && !speech) {
    if (chunks.length * seconds > .36) chunks.shift();
    return;
  }
  const length = chunks.length * seconds;
  // Keep capturing during recognition. Prefer a short pause for segment boundaries.
  if (length >= 27 || (length >= 18 && quiet >= .18 && quiet < .5)) {
    segments.push(tentative || transcribe(chunks));
    chunks = [];
    tentative = null;
  }
  if (hands.checked && speech) {
    if (quiet >= 1.2) finish();
    else if (quiet >= .5 && length >= .5 && chunks.length && !tentative) {
      say("Transcribing locally...");
      tentative = transcribe(chunks);
    }
  }
}

async function transcribe(frames) {
  try {
    return await (await post("/voice/listen", pcm(frames, ctx.sampleRate), true)).json();
  } catch (error) {
    return {error};
  }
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

let recipeId = 0;
function enterChat(card) {
  if ($("welcome").hidden) {
    $("thread").append(card);
    return;
  }
  const form = document.querySelector("form");
  const top = form.getBoundingClientRect().top;
  const intro = $("welcome");
  const bounds = intro.getBoundingClientRect();
  $("ideas").hidden = true;
  intro.hidden = true;
  $("thread").append(card);
  if (motionOff.matches) return;
  const ghost = intro.cloneNode(true);
  ghost.removeAttribute("id");
  ghost.querySelectorAll("[id]").forEach(el=>el.removeAttribute("id"));
  ghost.className = "departing";
  ghost.hidden = false;
  ghost.inert = true;
  Object.assign(ghost.style,{top:bounds.top+"px",left:bounds.left+"px",width:bounds.width+"px"});
  document.body.append(ghost);
  ghost.animate([{opacity:1,transform:"none"},{opacity:0,transform:"translateY(-20px) scale(.96)"}],
    {duration:310,easing:"ease-out",fill:"forwards"}).finished.then(()=>ghost.remove());
  form.animate([{transform:"translateY("+(top-form.getBoundingClientRect().top)+"px)"},{transform:"none"}],
    {duration:530,easing:"cubic-bezier(.2,.75,.26,1)"});
  $("thread").animate([{opacity:0,transform:"translateY(15px)"},{opacity:1,transform:"none"}],
    {duration:390,delay:130,fill:"backwards",easing:"ease-out"});
}

function thinking() {
  const line = document.createElement("div");
  line.id = "typing";
  line.setAttribute("aria-hidden","true");
  line.textContent = "iChef is thinking";
  for(let i=0; i<3; i++) line.append(document.createElement("i"));
  $("thread").append(line);
  line.scrollIntoView({block:"nearest"});
}
function recipeBlock(block, label, recipe) {
  const trigger = document.createElement("button");
  const panel = document.createElement("div");
  const inside = document.createElement("div");
  function append(parent, tag, value) {
    const el = document.createElement(tag);
    el.textContent = value;
    parent.append(el);
    return el;
  }
  append(trigger,"small",label);
  append(trigger,"b",recipe.dish);
  append(trigger,"span",recipe.timing);
  panel.id = "recipe-" + (++recipeId);
  panel.className = "method";
  panel.inert = true;
  trigger.setAttribute("aria-controls",panel.id);
  trigger.setAttribute("aria-expanded","false");
  append(inside,"h3","Ingredients");
  append(inside,"p",recipe.ingredients.join(", "));
  append(inside,"h3",recipe.source==="saved recipe" ? "Your method" : "Directions");
  const steps = append(inside,"ol","");
  for (const step of recipe.steps) append(steps,"li",step);
  if (recipe.notes) append(inside,"p",recipe.notes);
  panel.append(inside);
  block.append(trigger,panel);
  trigger.onclick = () => {
    const open = trigger.getAttribute("aria-expanded") !== "true";
    trigger.setAttribute("aria-expanded",String(open));
    panel.inert = !open;
    if (open) {
      const thread = block.closest("#library") || $("thread");
      const gap = block.getBoundingClientRect().top - thread.getBoundingClientRect().top;
      const overflow = gap + trigger.offsetHeight + inside.scrollHeight - thread.clientHeight;
      if (overflow > 0 || gap < 0) thread.scrollBy({top:gap-8});
    }
  };
  panel.addEventListener("transitionend", e => {
    if (e.propertyName==="grid-template-rows" && !panel.inert && document.activeElement===trigger) {
      const parent = block.closest("#library") || $("thread");
      block.scrollIntoView({block:block.offsetHeight > parent.clientHeight ? "start" : "nearest"});
    }
  });
}

function add(role, text, recipes=[]) {
  const card = document.createElement("article");
  card.className = role;
  const who = document.createElement("strong");
  who.textContent = role === "user" ? "You" : "iChef";
  card.append(who);
  if (role==="assistant" && recipes.length) {
    function note(line) {
      const block = document.createElement("div");
      block.className = "footnote";
      block.textContent = line;
      card.append(block);
    }
    const lines = text.split("\n");
    const isRecipe = line => /^(Top pick|Alternative [12]|Plan ahead) - /.test(line);
    const first = lines.findIndex(isRecipe);
    if (first >= 0) lines.slice(0,first).forEach(note);
    recipes.forEach((recipe,index) => {
      const block = document.createElement("div");
      const label = recipe.label || (index ? "Alternative " + index : "Top pick");
      block.className = label==="Top pick" ? "dish first" : "dish";
      recipeBlock(block,label,recipe);
      card.append(block);
    });
    if (first >= 0) lines.slice(first).filter(line => !isRecipe(line)).forEach(note);
  } else card.append(document.createTextNode(text));
  enterChat(card);
  card.scrollIntoView({block:card.offsetHeight > $("thread").clientHeight ? "start" : "nearest"});
}

async function speak(text, gen) {
  if (!sound.checked || !ctx || ctx.state !== "running") return;
  say("Preparing reply...");
  const spoken = text.slice(0,1900);
  const parts = await (await post("/voice/phrases", {text:spoken})).json();
  async function prepare(text) {
    try {
      const response = await post("/voice/speak", {text});
      return {buffer:await ctx.decodeAudioData(await response.arrayBuffer())};
    } catch (error) { return {error}; }
  }
  if (gen !== generation || !sound.checked) return;
  let next = prepare(parts[0]);
  for (let i=0; i<parts.length; i++) {
    const {buffer,error} = await next;
    if (gen !== generation || !sound.checked) return;
    if (error) throw error;
    player = ctx.createBufferSource();
    player.buffer = buffer;
    meter = ctx.createAnalyser();
    meter.fftSize = 512;
    player.connect(meter).connect(ctx.destination);
    say("Speaking...");
    render();
    const done = new Promise(resolve => { player.onended = resolve; player.start(); });
    if (i+1 < parts.length) next = prepare(parts[i+1]);
    await done;
    if (gen !== generation) return;
    player = null;
  }
  await new Promise(resolve => setTimeout(resolve, 150));
}

function farewell(text) {
  const words = text.toLowerCase().replace(/[.,!?\s]+/g," ").trim();
  return /^(?:(?:ok|okay|thanks|thank you) )*(?:bye(?: bye)?|good ?bye|see you(?: later)?|stop listening|end (?:the )?chat)(?: (?:i ?chef|chef))?(?: please)?$/.test(words);
}

async function send(text, gen) {
  add("user",text);
  if (farewell(text)) {
    stopAll();
    historyTurns = [];
    add("assistant","Bye! Talk to you later :)");
    return;
  }
  say("Thinking...");
  thinking();
  const messages = [...historyTurns.slice(-8), {role:"user",content:text}];
  const reply = await (await post("/chat",{messages,request_id:crypto.randomUUID()})).json();
  if (gen !== generation) return;
  $("typing")?.remove();
  add("assistant",reply.content,reply.recipes);
  historyTurns = [...messages,{role:"assistant",content:reply.content.slice(0,2000),draft_id:reply.draft_id,
    meal_context:reply.meal_context}];
  if (!sound.checked) return;
  try {
    await speak(reply.content,gen);
  } catch (error) {
    if (gen !== generation) return;
    player = null;
    sound.checked = false;
    $("thread").lastElementChild.append(document.createElement("small"));
    $("thread").lastElementChild.lastElementChild.textContent = "Audio unavailable. You can continue in text.";
  }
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
  const parts = segments.slice();
  if (chunks.length * 1024 / ctx.sampleRate >= .12) parts.push(tentative || transcribe(chunks));
  if (!automatic) release();
  if (!parts.length) {
    clearBuffer(); render(); ready(); return;
  }
  run(async gen => {
    say("Transcribing locally...");
    const results = await Promise.all(parts);
    const failed = results.find(part => part.error);
    if (failed) throw failed.error;
    const text = results.map(part => part.text).join(" ").trim();
    if (gen !== generation || !text) return;
    if (automatic && !conversationActive && !wake.test(text) && !farewell(text)) return;
    if (automatic) conversationActive = true;
    const request = text.replace(wake,"").trim();
    if (!request) {
      await speak("What can I help you cook?", gen);
    } else await send(request,gen);
  });
}

function typed(text) {
  if (!text.trim() || busy || opening) return;
  if (!hands.checked) release();
  $("text").value = "";
  run(async gen => {
    if (sound.checked) audioContext().catch(() => {});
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
