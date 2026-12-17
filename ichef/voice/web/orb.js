// A radial mesh of translucent ribbons responds to local audio levels.
(() => {
  const surface = document.querySelector("#orb canvas");
  const brush = surface.getContext("2d");
  const mini = document.querySelector("#mic canvas").getContext("2d");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  const samples = new Float32Array(512);
  const vegetables = [...document.querySelectorAll("#garden .veg")];
  let orbit = .18;
  function revolve(angle) {
    vegetables.forEach((veg,i) => {
      const tilt = (i < 3 ? 23 : -23) * Math.PI / 180;
      const a = angle + (i % 3) * tau / 3 + (i < 3 ? 0 : tau / 8);
      const depth = Math.sin(a);
      const x = 190 * Math.cos(a), y = 95 * depth;
      veg.style.left = (50 + (x*Math.cos(tilt)-y*Math.sin(tilt))/4.5) + "%";
      veg.style.top = (50 + (x*Math.sin(tilt)+y*Math.cos(tilt))/2.9) + "%";
      veg.style.zIndex = depth > 0 ? 2 : 0;
      veg.style.transform = "translate(-50%,-50%) rotate(" + (16*Math.cos(a+i)) +
        "deg) scale(" + (1 + depth*.14) + ")";
    });
  }
  const tau = Math.PI * 2;
  let last = 0, phase = 0, level = 0, previous = "";
  function volume() {
    if (!player || !meter) return stream && !busy ? inputLevel : 0;
    meter.getFloatTimeDomainData(samples);
    return Math.min(1, Math.sqrt(samples.reduce((n,x)=>n+x*x,0)/samples.length)*5);
  }
  function fill(x,y,r,colors) {
    const gradient = brush.createRadialGradient(x,y,0,x,y,r);
    colors.forEach(([pos,color])=>gradient.addColorStop(pos,color));
    brush.fillStyle=gradient;
    brush.fillRect(-1,-1,2,2);
  }
  function draw(t, intensity) {
    const c=brush;
    c.setTransform(210,0,0,210,210,210);
    c.clearRect(-1,-1,2,2);
    c.save();
    c.beginPath(); c.arc(0,0,.985,0,tau); c.clip();
    c.fillStyle="#3020ab"; c.fillRect(-1,-1,2,2);
    fill(-.55,-.4,1.45,[[0,"#00ecff"],[.47,"#0868f9"],[1,"#4105b600"]]);
    fill(.55,.15,1.22,[[0,"#ff4aa2"],[.45,"#b933f4"],[1,"#8500d100"]]);
    fill(-.3,.7,.98,[[0,"#694aff"],[.6,"#3321cd77"],[1,"#225dff00"]]);
    const colors = ["#15edff","#ffe6ff","#70ffcd","#ff6bc8","#faafff","#78b1ff"];
    c.globalCompositeOperation="screen";
    for (let k=0;k<6;k++) {
      c.save();
      c.rotate(k*1.08 + t*.35);
      const grad=c.createLinearGradient(0,-.92,0,.8);
      grad.addColorStop(0,colors[k]+"22");
      grad.addColorStop(.43,colors[k]+"90");
      grad.addColorStop(1,colors[k]+"00");
      c.beginPath();
      for(let j=0;j<=128;j++){
        const a=j*tau/128;
        const radius=.68+(.16+intensity*.11)*Math.sin(2*a+t+k)+.12*Math.cos(3*a-t*1.4+k);
        const x=radius*Math.cos(a);
        const y=radius*Math.sin(a)*.72+.23*Math.sin(t*.97+k);
        if(j===0)c.moveTo(x,y);else c.lineTo(x,y);
      }
      c.closePath();
      c.fillStyle=grad;
      c.fill();
      c.strokeStyle=colors[k]+"99"; c.lineWidth=.008; c.stroke();
      c.restore();
    }
    c.globalCompositeOperation="source-over";
    fill(0,0,1,[[0,"#3429c37a"],[.53,"#391cd146"],[.76,"#0c085e05"],[.91,"#ececff33"],[.96,"#fcffffa8"],[1,"#fff"]]);
    fill(-.34,-.84,.87,[[0,"#ffffffc9"],[.58,"#fffafe14"],[1,"#ffffff00"]]);
    c.restore();
    mini.drawImage(surface,0,0,112,112);
  }
  function animate(now) {
    requestAnimationFrame(animate);
    const mode=document.body.dataset.mode||"idle";
    const idle=mode==="idle";
    if(document.hidden || $("chat").hidden || (mode===previous &&
      (reduce.matches || now-last < 30)))return;
    const delta=Math.min(80,now-last)/1000;
    previous=mode;last=now;
    level+=(volume()-level)*.36;
    if (!$("welcome").hidden) {
      orbit += delta*tau/24;
      revolve(reduce.matches ? .18 : orbit);
    }
    phase+=delta*(idle ? .36 : mode==="thinking" ? 2.6 : 1.1+level*3);
    draw(reduce.matches?0:phase,reduce.matches?0:level);
    document.documentElement.style.setProperty("--pulse",reduce.matches?1:1+level*.14);
  }
  reduce.addEventListener("change",()=>{previous="";});
  requestAnimationFrame(animate);
})();
