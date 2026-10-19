'use strict';
const $=s=>document.querySelector(s), $$=s=>[...document.querySelectorAll(s)];
const state={user:null,csrf:'',classes:[],reservations:[],admin:null,category:'Todas',view:'schedule',register:false,reviewId:null,classId:null,cancelMinutes:60};
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const date=v=>new Date(v).toLocaleString('pt-BR',{dateStyle:'medium',timeStyle:'short'});
const statusLabel={confirmed:'Reserva confirmada',cancelled:'Cancelada',present:'Presença confirmada',absent:'Ausência registrada'};
let toastTimer;
function toast(message){$('#toast').textContent=message;$('#toast').hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('#toast').hidden=true,6500);}
async function api(path,method='GET',body){
 let response;
 try{response=await fetch('/api'+path,{method,headers:{'Content-Type':'application/json','X-CSRF-Token':state.csrf},...(body!==undefined?{body:JSON.stringify(body)}:{})});}
 catch{throw new Error('Sem conexão com o servidor. Seus dados digitados foram preservados. Tente novamente.');}
 let payload;try{payload=await response.json();}catch{throw new Error('Não foi possível concluir a operação. Tente novamente.');}
 if(!response.ok)throw new Error(payload.error||'Não foi possível concluir a operação.');
 return payload;
}
function formData(form){return Object.fromEntries(new FormData(form));}
async function busy(form,task,errorSelector){
 const button=form.querySelector('button[type="submit"],button.primary,button.secondary,button.danger');
 if(button)button.disabled=true;
 try{if(errorSelector)$(errorSelector).textContent='';await task();}
 catch(e){if(errorSelector)$(errorSelector).textContent=e.message;else toast(e.message);}
 finally{if(button)button.disabled=false;}
}
async function sync(){
 const s=await api('/session');state.user=s.user;state.csrf=s.csrf;state.cancelMinutes=s.cancel_minutes;
 $('#demo-banner').hidden=!s.demo;$('#demo-accounts').hidden=!s.demo;
 const u=state.user;$('#nav-reservations').hidden=u?.role!=='student';$('#nav-staff').hidden=!u||u.role==='student';$('#nav-admin').hidden=u?.role!=='owner';
 $('#account').innerHTML=u?`<button data-view="profile" class="secondary">${esc(u.name.split(' ')[0])}</button><button id="logout" class="text-button">Sair</button>`:'<button id="open-login" class="primary">Entrar</button>';
 $('#cancel-help').textContent=`Você pode cancelar até ${state.cancelMinutes} minutos antes do início. A avaliação é liberada após a aula e a confirmação da presença.`;
 state.classes=(await api('/classes')).classes;
 if(u?.role==='student')state.reservations=(await api('/reservations')).reservations;else state.reservations=[];
 renderSchedule();
}
function renderSchedule(){
 const cats=['Todas',...new Set(state.classes.map(c=>c.category))];
 $('#categories').innerHTML=cats.map(c=>`<button data-category="${esc(c)}" class="${c===state.category?'active':''}" aria-pressed="${c===state.category}">${esc(c)}</button>`).join('');
 const term=$('#search').value.trim().toLocaleLowerCase('pt-BR');
 const list=state.classes.filter(c=>c.status==='scheduled'&&new Date(c.starts_at)>new Date()&&(state.category==='Todas'||c.category===state.category)&&`${c.title} ${c.instructor}`.toLocaleLowerCase('pt-BR').includes(term));
 $('#schedule-count').textContent=`${list.length} aula(s) disponível(is) • Horários no fuso deste dispositivo`;
 $('#class-cards').innerHTML=list.map(c=>{
  const free=c.capacity-c.enrolled,booked=state.reservations.some(r=>r.class_id===c.id&&r.status!=='cancelled');
  return `<article class="card"><span class="category">${esc(c.category)}</span><h3>${esc(c.title)}</h3><p class="teacher">Com ${esc(c.instructor)}</p>${c.instructor_rating?`<p class="rating">Instrutor: ${c.instructor_rating} de 5</p>`:''}<p class="date">${date(c.starts_at)}</p><p class="muted">${c.duration} minutos</p><p class="capacity">${free>0?`${free} de ${c.capacity} vagas disponíveis`:'Turma lotada'}</p><button class="${booked?'secondary':'primary'}" data-reserve="${c.id}" ${free<=0||booked||state.user&&state.user.role!=='student'?'disabled':''}>${booked?'Sua vaga está garantida':free<=0?'Turma lotada':state.user&&state.user.role!=='student'?'Reservas disponíveis para alunos':'Reservar minha vaga'}</button></article>`;
 }).join('')||'<p class="empty">Nenhuma aula encontrada. Experimente outra busca ou categoria.</p>';
 const best=state.classes.filter(c=>c.rating!==null).sort((a,b)=>b.rating-a.rating).slice(0,3);
 $('#highlights').hidden=!best.length;
 $('#highlight-cards').innerHTML=best.map(c=>`<article class="card"><span class="category">${esc(c.category)}</span><h3>${esc(c.title)}</h3><p class="teacher">${esc(c.instructor)}</p><p class="rating">Nota da aula: ${c.rating} de 5</p><p class="muted">Avaliações de participantes com presença confirmada</p></article>`).join('');
}
function renderReservations(){
 $('#reservation-cards').innerHTML=state.reservations.map(r=>{
  const future=new Date(r.starts_at)>new Date(),canCancel=r.status==='confirmed'&&Date.now()<=new Date(r.starts_at).getTime()-state.cancelMinutes*60000;
  const canReview=r.status==='present'&&!r.review_id&&Date.now()>=new Date(r.starts_at).getTime()+r.duration*60000;
  return `<article class="card"><span class="status">${statusLabel[r.status]}</span><h3>${esc(r.title)}</h3><p class="teacher">Com ${esc(r.instructor)}</p><p class="date">${date(r.starts_at)}</p>${r.review_id?`<p class="rating">Aula: ${r.class_rating}/5 • Instrutor: ${r.instructor_rating}/5</p>${r.comment?`<p class="comment">${esc(r.comment)}</p>`:''}`:canReview?`<button class="primary" data-review="${r.id}">Avaliar aula e instrutor</button>`:canCancel?`<button class="secondary" data-cancel="${r.id}">Cancelar reserva</button>`:r.status==='confirmed'?`<p class="muted">${future?'Prazo de cancelamento encerrado.':'Aguardando confirmação de presença pela equipe.'}</p>`:''}</article>`;
 }).join('')||'<div class="empty">Você ainda não tem reservas. Explore a grade e escolha uma aula.</div>';
}
async function showView(view){
 if(view!=='schedule'&&!state.user){openLogin();return;}
 if(view==='reservations'&&state.user.role!=='student')return;
 if(view==='staff'&&state.user.role==='student')return;
 if(view==='admin'&&state.user.role!=='owner')return;
 state.view=view;$$('.view').forEach(el=>el.hidden=el.id!==view+'-view');
 $$('nav button').forEach(b=>b.classList.toggle('active',b.dataset.view===view));
 if(view==='reservations')renderReservations();
 if(view==='staff')await renderStaff();
 if(view==='admin')await renderAdmin();
 if(view==='profile'){
  const f=$('#profile-form');f.elements.name.value=state.user.name;f.elements.email.value=state.user.email;f.elements.current_password.value='';f.elements.new_password.value='';
  $('#deletion-section').hidden=state.user.role!=='student';$('#deletion-status').textContent=state.user.deletion_requested?'Solicitação de exclusão pendente.':'';
 }
 window.scrollTo({top:0,behavior:'smooth'});
}
async function renderStaff(){
 const list=(await api('/staff')).reservations;
 $('#staff-list').innerHTML=list.map(r=>`<article class="list-row"><div><b>${esc(r.title)}</b><p>${date(r.starts_at)} • ${esc(r.name)}</p><p class="muted">${statusLabel[r.status]}</p></div><div class="row-actions">${r.status==='confirmed'&&r.class_status==='scheduled'&&new Date(r.starts_at)<=new Date()?`<button class="primary" data-attend="${r.id}" data-status="present">Confirmar presença</button><button class="secondary" data-attend="${r.id}" data-status="absent">Marcar ausência</button>`:''}</div></article>`).join('')||'<p class="empty">Nenhum inscrito nas turmas disponíveis para você.</p>';
}
async function renderAdmin(){
 state.admin=await api('/admin');$('#cancel-minutes').value=state.cancelMinutes;
 $('#admin-classes').innerHTML=state.classes.map(c=>`<article class="list-row"><div><b>${esc(c.title)}</b><p>${date(c.starts_at)} • ${esc(c.instructor)}</p><p class="muted">${c.enrolled}/${c.capacity} inscritos • ${c.status==='cancelled'?'Aula cancelada':'Aula cadastrada'}</p></div><div class="row-actions">${new Date(c.starts_at)>new Date()&&c.status==='scheduled'?`<button class="secondary" data-edit-class="${c.id}">Editar</button><button class="danger" data-cancel-class="${c.id}">Cancelar aula</button>`:''}<button class="secondary" data-delete-class="${c.id}">Excluir</button></div></article>`).join('');
 $('#deletion-list').innerHTML=state.admin.deletions.map(u=>`<article class="list-row"><div><b>${esc(u.name)}</b><p>${esc(u.email)}</p></div><button class="danger" data-delete-user="${u.id}">Executar exclusão solicitada</button></article>`).join('')||'<p class="muted">Nenhuma solicitação pendente.</p>';
}
function openLogin(){state.register=false;updateAuth();$('#auth-dialog').showModal();}
function updateAuth(){const f=$('#auth-form');$('#name-field').hidden=!state.register;f.elements.name.required=state.register;f.elements.password.minLength=state.register?8:1;f.elements.password.autocomplete=state.register?'new-password':'current-password';$('#auth-title').textContent=state.register?'Comece seu movimento.':'Bom ter você aqui.';$('#auth-submit').textContent=state.register?'Criar minha conta':'Entrar';$('#toggle-auth').textContent=state.register?'Já tenho conta. Entrar':'Ainda não tem conta? Cadastre-se';$('#auth-error').textContent='';}
function draftKey(){return `vitalize-review-${state.user.id}-${state.reviewId}`;}
function saveDraft(){if(state.reviewId&&state.user){try{localStorage.setItem(draftKey(),JSON.stringify(formData($('#review-form'))));}catch{/* O formulário permanece preenchido mesmo sem armazenamento local. */}}}
function openReview(id){
 state.reviewId=id;const r=state.reservations.find(r=>r.id===id);$('#review-title').textContent=r.title;$('#review-form').reset();$('#review-error').textContent='';
 try{const draft=JSON.parse(localStorage.getItem(draftKey()));if(draft)for(const [key,val]of Object.entries(draft))if($('#review-form').elements[key])$('#review-form').elements[key].value=val;}catch{/* Rascunho inválido não impede uma nova avaliação. */}
 $('#review-dialog').showModal();
}
function openClass(id=null){
 state.classId=id;const f=$('#class-form');f.reset();$('#class-error').textContent='';$('#class-title').textContent=id?'Editar aula':'Nova aula';
 f.elements.instructor_id.innerHTML=state.admin.instructors.map(i=>`<option value="${i.id}">${esc(i.name)}</option>`).join('');
 if(id){const c=state.classes.find(c=>c.id===id);for(const key of ['title','category','instructor_id','duration','capacity'])f.elements[key].value=c[key];const d=new Date(c.starts_at);const local=new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);f.elements.starts_at.value=local;}
 $('#class-dialog').showModal();
}
async function refresh(){await sync();await showView(state.view);}
document.addEventListener('click',async event=>{
 const b=event.target.closest('button,a.brand');if(!b)return;
 try{
  if(b.matches('a.brand')){event.preventDefault();await showView('schedule');}
  if(b.dataset.close)$('#'+b.dataset.close).close();
  if(b.dataset.view)await showView(b.dataset.view);
  if(b.id==='open-login')openLogin();
  if(b.id==='toggle-auth'){state.register=!state.register;updateAuth();}
  if(b.dataset.demo){const f=$('#auth-form');f.elements.email.value=b.dataset.demo+'@vitalize.local';f.elements.password.value='Vitalize123!';}
  if(b.id==='logout'){saveDraft();await api('/logout','POST',{});state.view='schedule';await refresh();toast('Você saiu da conta.');}
  if(b.dataset.category){state.category=b.dataset.category;renderSchedule();}
  if(b.dataset.reserve){if(!state.user){openLogin();return;}b.disabled=true;const r=await api('/reservations','POST',{class_id:Number(b.dataset.reserve)});await refresh();toast(r.message);}
  if(b.dataset.cancel&&confirm('Cancelar sua reserva e liberar a vaga?')){const r=await api(`/reservations/${b.dataset.cancel}/cancel`,'POST',{});await refresh();toast(r.message);}
  if(b.dataset.review)openReview(Number(b.dataset.review));
  if(b.dataset.attend&&confirm('Confirmar o registro? A presença será finalizada.')){const r=await api(`/staff/${b.dataset.attend}/attendance`,'POST',{status:b.dataset.status});await refresh();toast(r.message);}
  if(b.id==='new-class')openClass();
  if(b.dataset.editClass)openClass(Number(b.dataset.editClass));
  if(b.dataset.cancelClass&&confirm('Cancelar esta aula e todas as reservas confirmadas?')){const r=await api(`/admin/classes/${b.dataset.cancelClass}/cancel`,'POST',{});await refresh();toast(r.message);}
  if(b.dataset.deleteClass&&confirm('Excluir a aula? A operação só será permitida se não houver histórico de reservas.')){const r=await api(`/admin/classes/${b.dataset.deleteClass}`,'DELETE',{});await refresh();toast(r.message);}
  if(b.dataset.deleteUser&&confirm('Excluir definitivamente a conta, reservas e avaliações deste aluno do banco ativo?')){const r=await api(`/admin/users/${b.dataset.deleteUser}`,'DELETE',{});await refresh();toast(r.message);}
 }catch(e){toast(e.message);if(b.dataset.reserve){await sync().catch(()=>{});}}
});
$('#search').addEventListener('input',renderSchedule);
$('#auth-form').addEventListener('submit',event=>{event.preventDefault();busy(event.target,async()=>{await api(state.register?'/register':'/login','POST',formData(event.target));event.target.reset();$('#auth-dialog').close();await refresh();toast('Tudo pronto. Bem-vindo à Vitalize!');},'#auth-error');});
$('#review-form').addEventListener('input',saveDraft);
$('#review-form').addEventListener('change',saveDraft);
$('#review-form').addEventListener('submit',event=>{event.preventDefault();busy(event.target,async()=>{saveDraft();const d=formData(event.target);d.class_rating=Number(d.class_rating);d.instructor_rating=Number(d.instructor_rating);const r=await api(`/reservations/${state.reviewId}/review`,'POST',d);try{localStorage.removeItem(draftKey());}catch{}state.reviewId=null;$('#review-dialog').close();await refresh();toast(r.message);},'#review-error');});
$('#class-form').addEventListener('submit',event=>{event.preventDefault();busy(event.target,async()=>{const d=formData(event.target);for(const key of ['instructor_id','capacity','duration'])d[key]=Number(d[key]);d.starts_at=new Date(d.starts_at).toISOString();const r=await api('/admin/classes'+(state.classId?'/'+state.classId:''),state.classId?'PUT':'POST',d);$('#class-dialog').close();await refresh();toast(r.message);},'#class-error');});
$('#profile-form').addEventListener('submit',event=>{event.preventDefault();busy(event.target,async()=>{const r=await api('/profile','PUT',formData(event.target));await refresh();toast(r.message);});});
$('#deletion-form').addEventListener('submit',event=>{event.preventDefault();busy(event.target,async()=>{const r=await api('/profile/deletion','POST',formData(event.target));event.target.reset();await refresh();toast(r.message);});});
$('#settings-form').addEventListener('submit',event=>{event.preventDefault();busy(event.target,async()=>{const r=await api('/admin/settings','PUT',{cancel_minutes:Number($('#cancel-minutes').value)});await refresh();toast(r.message);});});
sync().then(()=>showView('schedule')).catch(e=>toast(e.message));
