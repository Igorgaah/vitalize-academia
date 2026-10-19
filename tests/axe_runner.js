'use strict';
async function runAudit(){
 const button=document.getElementById('qa-run');button.disabled=true;
 try{
  const result=await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa']}});
  const dialog=document.querySelector('dialog[open]');
  const view=dialog?dialog.id:document.querySelector('.view:not([hidden])').id;
  const summary={view,engine:result.testEngine,at:result.timestamp,url:result.url,
    violations:result.violations.map(v=>({id:v.id,impact:v.impact,description:v.description,help:v.help,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))})),
    incomplete:result.incomplete.map(v=>({id:v.id,description:v.description,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary,html:n.html}))})),passes:result.passes.map(v=>v.id)};
  await fetch('/__qa/results',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(summary)});
  document.getElementById('qa-results').textContent=JSON.stringify(summary);
 }finally{button.disabled=false;}
}
document.getElementById('qa-run').addEventListener('click',runAudit);
document.addEventListener('keydown',event=>{if(event.ctrlKey&&event.altKey&&event.code==='KeyA'){event.preventDefault();runAudit();}});
