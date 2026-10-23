/** Teste de navegador com banco e servidor descartáveis; não usa a instância local principal. */
import assert from 'node:assert/strict';
import { spawn, execFileSync } from 'node:child_process';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { createServer } from 'node:net';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { setTimeout as delay } from 'node:timers/promises';
import { chromium } from '../.qa/node_modules/playwright/index.mjs';

const root=fileURLToPath(new URL('../',import.meta.url));
const python=process.env.VITALIZE_PYTHON||join(root,'.venv',process.platform==='win32'?'Scripts/python.exe':'bin/python');
const output=resolve(process.argv[2]||join(root,'docs'));
const work=join(root,'.qa',`ui-connection-${Date.now()}`);
await mkdir(work,{recursive:true});
await mkdir(output,{recursive:true});
const port=await new Promise((resolvePort,reject)=>{
 const probe=createServer();probe.on('error',reject);
 probe.listen(0,'127.0.0.1',()=>{const port=probe.address().port;probe.close(()=>resolvePort(port));});
});
const base=`http://127.0.0.1:${port}`;
const pidFile=join(work,'server.pid');
let server,browser;
let logs='';
async function startServer(){
 server=spawn(python,[join(root,'tests/ui_server.py'),'--db',join(work,'ui.db'),'--port',String(port),'--results',join(work,'results'),'--pid',pidFile],{cwd:root,windowsHide:true,stdio:['ignore','pipe','pipe']});
 server.stdout.on('data',data=>{logs+=data;});server.stderr.on('data',data=>{logs+=data;});
 for(let attempt=0;attempt<100;attempt++){
  if(server.exitCode!==null)throw new Error(`Servidor de QA encerrou: ${logs}`);
  try{const response=await fetch(base+'/api/session');if(response.ok)return;}catch{}
  await delay(100);
 }
 throw new Error(`Servidor de QA não iniciou: ${logs}`);
}
async function stopServer(){
 if(!server||server.exitCode!==null)return;
 const exited=new Promise(resolveExit=>server.once('exit',resolveExit));
 const actualPid=Number((await readFile(pidFile,'utf8')).trim());
 process.kill(actualPid);
 await exited;
}
async function waitFor(check,message){
 for(let attempt=0;attempt<100;attempt++){if(await check())return;await delay(100);}
 throw new Error(message);
}
try{
 await startServer();
 const edge='C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
 browser=await chromium.launch({headless:true,...(existsSync(edge)?{channel:'msedge'}:{})});
 const context=await browser.newContext({viewport:{width:1440,height:1000},locale:'pt-BR',timezoneId:'America/Sao_Paulo'});
 const page=await context.newPage();
 const pageErrors=[];page.on('pageerror',error=>pageErrors.push(error.message));
 await page.goto(base);
 await page.getByRole('button',{name:'Entrar',exact:true}).click();
 const auth=page.getByRole('dialog',{name:'Bom ter você aqui.'});
 await auth.getByRole('button',{name:'Aluno',exact:true}).click();
 await auth.getByRole('button',{name:'Entrar',exact:true}).click();
 await page.getByRole('button',{name:'Minhas reservas',exact:true}).click();
 await page.getByRole('button',{name:'Avaliar aula e instrutor',exact:true}).click();
 const dialog=page.getByRole('dialog',{name:'Avalie sua experiência'});
 const comment='Teste de conexão: notas e comentário preservados após a parada e o reinício do servidor.';
 await dialog.getByRole('combobox',{name:'Nota da aula',exact:true}).selectOption('5');
 await dialog.getByRole('combobox',{name:'Nota do instrutor',exact:true}).selectOption('4');
 await dialog.getByRole('textbox',{name:'Comentário (opcional)',exact:true}).fill(comment);
 await stopServer();
 await dialog.getByRole('button',{name:'Enviar avaliação',exact:true}).click();
 await waitFor(async()=>await dialog.getByRole('alert').textContent()==='Sem conexão com o servidor. Seus dados digitados foram preservados. Tente novamente.','A interface não apresentou o erro de conexão.');
 assert.equal(await dialog.getByRole('combobox',{name:'Nota da aula',exact:true}).inputValue(),'5');
 assert.equal(await dialog.getByRole('combobox',{name:'Nota do instrutor',exact:true}).inputValue(),'4');
 assert.equal(await dialog.getByRole('textbox',{name:'Comentário (opcional)',exact:true}).inputValue(),comment);
 const draft=await page.evaluate(()=>localStorage.getItem('vitalize-review-1-1'));
 assert.equal(JSON.parse(draft).comment,comment);
 await page.screenshot({path:join(output,'teste-conexao.png')});
 await startServer();
 await dialog.getByRole('button',{name:'Enviar avaliação',exact:true}).click();
 await dialog.waitFor({state:'hidden'});
 await page.getByText(comment,{exact:true}).waitFor();
 await page.screenshot({path:join(output,'teste-reenvio.png')});
 assert.equal(await page.evaluate(()=>localStorage.getItem('vitalize-review-1-1')),null);
 const response=await context.request.get(base+'/api/reservations');
 const saved=(await response.json()).reservations.filter(row=>row.comment===comment);
 assert.equal(saved.length,1);
 assert.equal(saved[0].class_rating,5);assert.equal(saved[0].instructor_rating,4);
 const poll=await page.waitForRequest(request=>request.url()===base+'/api/notifications'&&request.headers()['x-background-poll']==='1');
 assert.equal(poll.method(),'GET');
 // Envelhece apenas o cookie da sessão descartável para verificar a saída visual.
 const cookies=await context.cookies();
 const sessionCookie=cookies.find(cookie=>cookie.name==='session');
 assert.ok(sessionCookie);
 const aged=execFileSync(python,['-c',
  "import sys,time; from flask import Flask; app=Flask(__name__); app.secret_key='isolated-ui-qa-only'; signer=app.session_interface.get_signing_serializer(app); data=signer.loads(sys.argv[1]); data['last_seen']=time.time()-1801; print(signer.dumps(data))",sessionCookie.value],{encoding:'utf8',windowsHide:true}).trim();
 await context.addCookies([{...sessionCookie,value:aged}]);
 await page.getByRole('button',{name:'Entrar',exact:true}).waitFor({timeout:15000});
 assert.equal(await page.getByRole('button',{name:'Minhas reservas',exact:true}).isVisible(),false);
 assert.deepEqual(pageErrors,[]);
 const report={executed_at:new Date().toISOString(),browser:await browser.version(),method:'Navegador headless, servidor Waitress encerrado de fato e reiniciado com o mesmo banco descartável; nenhuma interrupção do localhost principal.',connection_error_visible:true,ratings_preserved:true,comment_preserved:true,draft_preserved:true,resubmission_success:true,saved_reviews:saved.length,draft_removed_after_success:true,background_poll_identified:true,expired_session_returns_to_login:true,screenshots:['teste-conexao.png','teste-reenvio.png']};
 await writeFile(join(output,'teste-conexao.json'),JSON.stringify(report,null,2)+'\n');
 console.log(JSON.stringify(report,null,2));
}finally{
 if(browser)await browser.close();
 await stopServer();
 await writeFile(join(work,'server.log'),logs);
}
