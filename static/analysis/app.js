const $ = (s, p = document) => p.querySelector(s);
const $$ = (s, p = document) => [...p.querySelectorAll(s)];
let latestAnalysis = null;

function updateClock() {
  const now = new Date();
  $("#liveClock strong").textContent = new Intl.DateTimeFormat(undefined, {
    hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false
  }).format(now);
  $("#liveClock small").textContent = new Intl.DateTimeFormat(undefined, {
    weekday: "short", day: "2-digit", month: "short", year: "numeric"
  }).format(now);
  $("#liveClock").dateTime = now.toISOString();
}

function sizeCanvas(canvas) {
  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  canvas.width = rect.width * dpr;
  canvas.height = rect.height * dpr;
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);
  return { ctx, w: rect.width, h: rect.height };
}

function ecgValue(phase) {
  const pulse = (center, width, height) => height * Math.exp(-Math.pow((phase - center) / width, 2));
  return pulse(.12,.035,-.13)+pulse(.2,.055,.22)+pulse(.365,.012,-.18)+pulse(.39,.009,1.28)+pulse(.415,.015,-.34)+pulse(.64,.085,.32);
}

function drawEcg() {
  const canvas = $("#ecgCanvas");
  const {ctx,w,h} = sizeCanvas(canvas);
  ctx.clearRect(0,0,w,h); ctx.strokeStyle="#176d68"; ctx.lineWidth=2; ctx.lineJoin="round";
  ctx.beginPath();
  for(let x=0;x<w;x++){
    const phase=((x/w)*7.3)%1;
    const drift=Math.sin(x/70)*2;
    const y=h*.58-ecgValue(phase)*70+drift;
    x ? ctx.lineTo(x,y) : ctx.moveTo(x,y);
  }
  ctx.stroke();
}

function drawUploadedSignal(values) {
  const canvas = $("#ecgCanvas"), {ctx,w,h} = sizeCanvas(canvas);
  ctx.clearRect(0,0,w,h); ctx.strokeStyle="#176d68"; ctx.lineWidth=2;
  ctx.beginPath();
  values.forEach((value,i)=>{
    const x=i*w/Math.max(1,values.length-1), y=h*.5-value*h*.34;
    i ? ctx.lineTo(x,y) : ctx.moveTo(x,y);
  });
  ctx.stroke();
}

function drawTrend() {
  const c=$("#trendCanvas"), {ctx,w,h}=sizeCanvas(c), vals=[79,76,77,73,75,71,70];
  const pts=vals.map((v,i)=>[i*w/(vals.length-1),16+(80-v)*6]);
  const grad=ctx.createLinearGradient(0,0,0,h); grad.addColorStop(0,"#dceee9");grad.addColorStop(1,"#ffffff");
  ctx.beginPath();ctx.moveTo(pts[0][0],h);pts.forEach(p=>ctx.lineTo(...p));ctx.lineTo(w,h);ctx.fillStyle=grad;ctx.fill();
  ctx.beginPath();pts.forEach((p,i)=>i?ctx.lineTo(...p):ctx.moveTo(...p));ctx.strokeStyle="#2f9188";ctx.lineWidth=2;ctx.stroke();
  pts.forEach(p=>{ctx.beginPath();ctx.arc(...p,3,0,Math.PI*2);ctx.fillStyle="#fff";ctx.fill();ctx.strokeStyle="#2f9188";ctx.stroke()});
}

function setView(view) {
  $$(".view-switch button").forEach(b=>b.classList.toggle("selected",b.dataset.view===view));
  $$("[data-clinician]").forEach(el=>el.textContent=el.dataset[view==="doctor"?"clinician":"patient"]);
  $(".probability-card").style.display=view==="doctor"?"block":"none";
}

const dialog=$("#analysisDialog");
const feedbackDialog=$("#feedbackDialog");
$("#openAnalysis").addEventListener("click",()=>dialog.showModal());
$("#closeDialog").addEventListener("click",()=>dialog.close());
$("#exportReport").addEventListener("click",()=>window.print());
$("#closeFeedback").addEventListener("click",()=>feedbackDialog.close());
$("#correctFinding").addEventListener("click",()=>feedbackDialog.showModal());
$("#confirmFinding").addEventListener("click",()=>sendFeedback("confirmed"));
$$(".view-switch button").forEach(b=>b.addEventListener("click",()=>setView(b.dataset.view)));
$(".alert button").addEventListener("click",e=>e.currentTarget.closest(".alert").remove());

$("#analysisForm").addEventListener("submit", async e=>{
  e.preventDefault(); const msg=$("#formMessage"), btn=$(".submit");
  msg.textContent="Analyzing signal…";btn.disabled=true;
  try {
    const response=await fetch("/api/analyze/",{method:"POST",body:new FormData(e.currentTarget)});
    const data=await response.json();
    if(!response.ok) throw new Error(data.error);
    latestAnalysis=data;
    $("#confirmFinding").disabled=false;
    $("#correctFinding").disabled=false;
    $(".finding-card h2").textContent=data.rhythm;
    $(".plain-result").textContent=data.notice;
    $(".finding-top span").textContent=`${data.confidence}% confidence`;
    $(".metrics strong").innerHTML=`${data.heart_rate} <small>bpm</small>`;
    $(".risk-row strong").textContent=data.label;
    $(".risk-track i").style.left=`${data.risk}%`;
    $("#riskFactors").innerHTML=data.risk_factors.map(item=>
      `<li><span>${item.factor}: ${item.detail}</span><b>${item.impact}</b></li>`
    ).join("");
    $("#urgencyAdvice").textContent=data.urgency;
    $("#urgencyAdvice").style.color=data.risk_factors.some(item=>item.impact==="urgent")?"#b14332":"";
    drawUploadedSignal(data.signal);
    $$(".prob-list div").forEach((row,i)=>{
      row.querySelector("span").textContent=data.probabilities[i].name;
      row.querySelector("strong").textContent=`${data.probabilities[i].value}%`;
      row.querySelector("b").style.width=`${data.probabilities[i].value}%`;
    });
    msg.textContent=`Processed ${data.features.beat_count} beats at ${data.sampling_rate} Hz. HRV SDNN: ${data.features.sdnn_ms} ms; RMSSD: ${data.features.rmssd_ms} ms. ${data.notice}`;
    setTimeout(()=>dialog.close(),1800);
  } catch(err) { msg.textContent=err.message; }
  finally { btn.disabled=false; }
});

async function sendFeedback(reviewStatus, correctedLabel="", notes="") {
  if(!latestAnalysis) return;
  const csrf=$('#feedbackForm input[name="csrfmiddlewaretoken"]').value;
  const response=await fetch("/api/feedback/",{
    method:"POST",headers:{"Content-Type":"application/json","X-CSRFToken":csrf},
    body:JSON.stringify({
      reviewer:"Dr. Riya",source_filename:latestAnalysis.filename,
      signal_fingerprint:latestAnalysis.signal_fingerprint,
      model_version:latestAnalysis.model_version,predicted_label:latestAnalysis.rhythm,
      review_status:reviewStatus,corrected_label:correctedLabel,notes
    })
  });
  const data=await response.json();
  if(!response.ok) throw new Error(data.error);
  return data;
}

$("#feedbackForm").addEventListener("submit",async e=>{
  e.preventDefault(); const message=$("#feedbackMessage");
  try{
    const form=new FormData(e.currentTarget);
    const saved=await sendFeedback("corrected",form.get("corrected_label"),form.get("notes"));
    message.textContent=`Correction saved to active-learning queue #${saved.feedback_id}.`;
    setTimeout(()=>feedbackDialog.close(),1200);
  }catch(error){message.textContent=error.message}
});

let resizeFrame;
window.addEventListener("resize",()=>{
  cancelAnimationFrame(resizeFrame);
  resizeFrame=requestAnimationFrame(()=>{
    latestAnalysis ? drawUploadedSignal(latestAnalysis.signal) : drawEcg();
    drawTrend();
  });
});
updateClock();
setInterval(updateClock, 1000);
drawEcg();drawTrend();
