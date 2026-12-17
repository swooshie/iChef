(() => {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const samples = new Float32Array(512);
  let last = 0, level = 0;
  function animate(now) {
    requestAnimationFrame(animate);
    if (document.hidden || reduced.matches || $("chat").hidden || (!stream && !player && level < .001)) return;
    let target = stream && !busy ? inputLevel : 0;
    if (player && meter) {
      meter.getFloatTimeDomainData(samples);
      target = Math.min(1, Math.sqrt(samples.reduce((sum,x) => sum+x*x,0)/samples.length)*5);
    }
    const dt = Math.min(now-last, 80);
    last = now;
    level += (target-level)*(1-Math.exp(-dt/100));
    document.documentElement.style.setProperty("--volume",level.toFixed(3));
  }
  reduced.addEventListener("change",()=>document.documentElement.style.removeProperty("--volume"));
  requestAnimationFrame(animate);
})();
