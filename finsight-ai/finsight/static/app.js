const $=s=>document.querySelector(s),api=async(u,o)=>{const r=await fetch(u,o),j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(typeof j.detail=="string"?j.detail:"Request failed");return j};
const L={paper_bgcolor:"rgba(0,0,0,0)",plot_bgcolor:"rgba(0,0,0,0)",font:{color:"#cbd5e1"},margin:{t:30,l:55,r:15,b:40},legend:{orientation:"h"},xaxis:{gridcolor:"#1c2742"},yaxis:{gridcolor:"#1c2742"}};
const f=n=>Number(n).toLocaleString(undefined,{maximumFractionDigits:0}),esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
let CATS=[],loaded=false;
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>{document.querySelectorAll("nav button,.view").forEach(e=>e.classList.remove("on"));b.classList.add("on");$("#"+b.dataset.v).classList.add("on");window.dispatchEvent(new Event("resize"))});
const empty=m=>`<p class="note">${m}</p>`;
async function init(){
  const s=await api("/api/status");loaded=s.rows>0;
  $("#banner").innerHTML=!loaded?'<div class="banner">No data yet. Open <b>Data</b> to upload your CSV or load the synthetic demo.</div>':s.synthetic?'<div class="banner">Showing <b>synthetic demo data</b>, not real transactions.</div>':"";
  if(!loaded)return;
  const [o,c,i,fc,h,b]=await Promise.all(["overview","categories","insights","forecast","health","budgets"].map(x=>api("/api/"+x)));
  $("#kpis").innerHTML=[["Income",o.income],["Expenses",o.expenses],["Savings",o.savings],["Net balance",o.balance]].map(([k,v])=>`<div class="card"><small>${k}</small><div class="v ${k=="Savings"||k=="Net balance"?(v>=0?"pos":"neg"):""}">${f(v)}</div></div>`).join("")+`<div class="card"><small>Savings rate</small><div class="v">${(o.savings_rate*100).toFixed(1)}%</div></div>`;
  const m=o.monthly.map(x=>x.month);
  Plotly.newPlot("c1",[{x:m,y:o.monthly.map(x=>x.income),name:"Income",type:"bar",marker:{color:"#5b8def"}},{x:m,y:o.monthly.map(x=>x.expenses),name:"Expenses",type:"bar",marker:{color:"#f87171"}}],{...L,barmode:"group"},{responsive:true});
  Plotly.newPlot("c2",[{labels:c.categories.map(x=>x.category),values:c.categories.map(x=>x.total),type:"pie",hole:.55}],{...L,title:"Expenses by category"},{responsive:true});
  Plotly.newPlot("c3",[{x:["Mon","Tue","Wed","Thu","Fri","Sat","Sun"],y:c.by_weekday,type:"bar",marker:{color:"#5b8def"}}],{...L,title:"Spending by weekday"},{responsive:true});
  $("#cattbl").innerHTML="<tr><th>Category<th>Total<th>Share<th>Transactions<th>Average</tr>"+c.categories.map(x=>`<tr><td>${esc(x.category)}<td>${f(x.total)}<td>${(x.share*100).toFixed(1)}%<td>${x.count}<td>${f(x.avg)}</tr>`).join("");
  CATS=c.categories.map(x=>x.category);$("#fc").innerHTML='<option value="">All categories</option>'+CATS.map(x=>`<option>${esc(x)}</option>`).join("");
  $("#anom").innerHTML=i.anomalies.length?"<tr><th>Date<th>Description<th>Amount<th>Why flagged</tr>"+i.anomalies.map(x=>`<tr><td>${x.date}<td>${esc(x.description)}<td>${f(x.amount)}<td>${esc(x.reason)}</tr>`).join(""):"<tr><td>No unusual transactions found (needs 30+ expenses).</tr>";
  $("#chg").innerHTML=i.changes.length?i.changes.map(x=>`<p>${esc(x.text)}</p>`).join(""):empty("No category moved 30% or more versus its average.");
  if(!fc.available)$("#c4").innerHTML=empty(fc.reason);else{
    Plotly.newPlot("c4",[{x:fc.history.map(x=>x.month),y:fc.history.map(x=>x.expenses),name:"Actual",mode:"lines+markers",line:{color:"#5b8def"}},{x:fc.forecast.map(x=>x.month),y:fc.forecast.map(x=>x.expenses),name:"Forecast",mode:"lines+markers",line:{dash:"dot",color:"#34d399"},error_y:{type:"data",symmetric:false,array:fc.forecast.map(x=>x.high-x.expenses),arrayminus:fc.forecast.map(x=>x.expenses-x.low)}}],L,{responsive:true});
    $("#fcnote").innerHTML=`<p>Model chosen by backtest: <b>${fc.model}</b>. Mean absolute error on the last 3 months: ${Object.entries(fc.backtest_mae).map(([k,v])=>`${k} ${f(v)}`).join(", ")}.</p><ul class="note">${fc.limitations.map(x=>`<li>${esc(x)}</li>`).join("")}</ul>`}
  $("#hs").textContent=h.score+" / 100";$("#hd").textContent=h.disclaimer;
  $("#hc").innerHTML=h.components.map(x=>`<p><b>${x.name}</b>: ${x.score} / ${x.max}<div class="bar"><i style="width:${x.score/x.max*100}%"></i></div><span class="note">${esc(x.detail)}</span></p>`).join("");
  renderBudget(b,c.categories);txLoad();
}
function renderBudget(b,cats){
  $("#bmonth").textContent="Tracking month: "+b.status.month;
  $("#bform").innerHTML='<div class="row">'+cats.filter(x=>x.category!="Income").map(x=>`<label>${esc(x.category)}<br><input type="number" min="0" step="1" data-c="${esc(x.category)}" value="${b.limits[x.category]||""}" placeholder="limit"></label>`).join("")+"</div>";
  $("#btbl").innerHTML=b.status.rows.length?"<tr><th>Category<th>Spent<th>Limit<th>Remaining<th style='width:25%'></tr>"+b.status.rows.map(r=>{const p=r.spent/r.limit*100;return`<tr><td>${esc(r.category)}<td>${f(r.spent)}<td>${f(r.limit)}<td class="${r.remaining<0?"neg":"pos"}">${f(r.remaining)}<td><div class="bar"><i class="${p>100?"over":""}" style="width:${Math.min(p,100)}%"></i></div></tr>`}).join(""):"<tr><td>Set a limit above to start tracking.</tr>"}
$("#bsave").onclick=async()=>{const limits={};document.querySelectorAll("#bform input").forEach(i=>{if(i.value!=="")limits[i.dataset.c]=+i.value});
  try{const b=await api("/api/budgets",{method:"PUT",headers:{"Content-Type":"application/json"},body:JSON.stringify({limits})});renderBudget(b,(await api("/api/categories")).categories);$("#bmsg").textContent="Saved."}catch(e){$("#bmsg").innerHTML=`<span class="err">${esc(e.message)}</span>`}};
async function txLoad(){const p=new URLSearchParams({q:$("#fq").value,category:$("#fc").value,start:$("#fs").value,end:$("#fe").value});
  try{const r=await api("/api/transactions?"+p);$("#txn").textContent=`${r.total} transactions${r.total>r.rows.length?` (showing newest ${r.rows.length})`:""}`;
  $("#txtbl").innerHTML="<tr><th>Date<th>Description<th>Category<th>Amount</tr>"+r.rows.map(x=>`<tr><td>${x.date}<td>${esc(x.description)}<td>${esc(x.category)}<td class="${x.amount<0?"neg":"pos"}">${x.amount.toFixed(2)}</tr>`).join("")}catch(e){$("#txn").innerHTML=`<span class="err">${esc(e.message)}</span>`}}
$("#fgo").onclick=txLoad;
const msg=(t,bad)=>$("#dmsg").innerHTML=`<span class="${bad?"err":"pos"}">${esc(t)}</span>`;
const done=r=>{msg(r.report?`Loaded ${r.report.rows_kept} of ${r.report.rows_in} rows (${r.report.invalid_dropped} invalid, ${r.report.duplicates_dropped} duplicates removed).`:"Done.");return init()};
$("#up").onclick=async()=>{const fl=$("#file").files[0];if(!fl)return msg("Choose a CSV file first.",1);const fd=new FormData();fd.append("file",fl);try{await done(await api("/api/upload",{method:"POST",body:fd}))}catch(e){msg(e.message,1)}};
$("#demo").onclick=async()=>{try{await done(await api("/api/demo",{method:"POST"}))}catch(e){msg(e.message,1)}};
$("#clr").onclick=async()=>{if(confirm("Delete all transactions?")){await api("/api/data",{method:"DELETE"});location.reload()}};
init().catch(e=>msg(e.message,1));
