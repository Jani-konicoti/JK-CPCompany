'use strict';
const $=s=>document.querySelector(s), E=(tag,text='',cls='')=>{const el=document.createElement(tag);el.textContent=text;if(cls)el.className=cls;return el};
let csrf='',busy=false,state=null,resumeDate='',profileProject=null,profileAction='',stageURL='';const labels={planning:'Pianificazione',working:'In sviluppo',review:'Da approvare',approved:'Approvato',needs_attention:'Richiede intervento',queued:'In coda',running:'Al lavoro',done:'Completato',blocked:'Bloccato',quota:'Quota esaurita'};
const status=x=>E('span',labels[x]||x,'pill '+(x==='quota'?'quota-state':x));
function button(text,fn){let b=E('button',text,'secondary');b.type='button';b.onclick=fn;return b}
async function request(url,opts){let r=await fetch(url,opts);let data=await r.json();if(!r.ok)throw Error(data.error||'Errore');return data}
async function action(data){if(busy)return;busy=true;$('#notice').textContent='';try{let result=await request('/api/action',{method:'POST',headers:{'Content-Type':'application/json','X-Office-CSRF':csrf},body:JSON.stringify(data)});await load(true);return result}catch(e){$('#notice').textContent=e.message;return false}finally{busy=false}}
const effortLabels={low:"Light",medium:"Medium",high:"High",xhigh:"Extra High",max:"Max",ultra:"Ultra"};
function render(s){state=s;csrf=s.csrf;$('#mode').textContent=s.mode==='demo'?'DEMO · nessuna chiamata AI':'LIVE · Codex';let roving=$('#roving');roving.hidden=!s.office_url;if(s.office_url)roving.href=s.office_url;$('#officehint').textContent=s.mode==='demo'?'Gli stati qui sotto sono dimostrativi. Roving Office non riceve sessioni simulate dal controller.':s.office_url?'Endpoint locale Roving Office rilevato. Seleziona Codex come sorgente.':'Ricevitore Roving Office non rilevato: gli incarichi possono proseguire.';
let ot=$('#officeToggle');ot.hidden=!s.office_url;if(!s.office_url){$('#officeFrame').hidden=true;$('#officeFrame').removeAttribute('src');ot.textContent='Mostra ufficio 3D'}
let stage=$('#stagingPanel');stage.hidden=!s.staging;if(s.staging){$('#stageInfo').textContent='Progetto #'+s.staging.project+' · commit '+s.staging.sha.slice(0,12)+' · scade '+new Date(s.staging.expires*1000).toLocaleTimeString();if(stageURL!==s.staging.url){stageURL=s.staging.url;$('#stageFrame').src=stageURL}}else if(stageURL){stageURL='';$('#stageFrame').removeAttribute('src')}
let agents=$('#agents');agents.replaceChildren();for(let a of s.agents){let active=s.tasks.find(t=>t.agent===a.id&&t.status==='running'), c=E('article'), line=E('div','','line');c.append(E('div',a.id==='alex'?'🧑‍💼':a.id==='max'?'🧑‍💻':'🧑‍🔬','desk'),E('h3',a.name),E('small',a.role));line.append(status(active?'running':a.paused?'In pausa':s.quota?'quota':'Disponibile'),button(a.paused?'Riattiva':'Pausa dopo task',()=>action({action:'pause',agent:a.id,paused:!a.paused})));c.append(E('p',a.model+' \u00b7 '+(effortLabels[a.reasoning_effort]||a.reasoning_effort),'muted'),E('p',active?active.title:'Nessun incarico attivo'),line);agents.append(c)}
let q=$('#quota');q.replaceChildren(E('strong',s.quota?'Coda sospesa per quota condivisa':'Quota condivisa: coda abilitata'),E('p',s.quota>0?'Ripresa programmata: '+new Date(s.quota*1000).toLocaleString():s.quota<0?'Attende conferma o data di reset.':'Non è un contatore di token: la pausa si attiva quando viene rilevato un limite.','muted'));if(s.quota){q.append(button('Quota verificata: riprendi',()=>{if(confirm('Hai verificato che il limite sia stato ripristinato?'))action({action:'quota',until:0})}));let date=document.createElement('input');date.type='datetime-local';date.value=resumeDate;date.oninput=()=>resumeDate=date.value;date.setAttribute('aria-label','Data ripresa');q.append(date,button('Programma ripresa',()=>{let t=new Date(date.value).getTime()/1000;if(Number.isFinite(t))action({action:'quota',until:t})}))}
let ps=$('#projectlist');ps.replaceChildren();$('#count').textContent=s.projects.length+' progetti';for(let p of s.projects){let c=E('article'),l=E('div','','line'),head=E('div');head.append(E('h3',p.name),E('small','#'+p.id+(p.remote?' · GitHub':' · locale')));l.append(head,status(p.status));c.append(l,E('p',p.goal));let controls=E('div','','line');controls.append(button('Commit e anteprima',()=>detail(p)),button('Versioni',()=>versions(p)));let link=E('a','Scarica sorgenti ZIP');link.href='/api/project/'+p.id+'/zip';controls.append(link);let check=s.checks.find(x=>x.project_id===p.id);if(s.mode==='live'&&p.status==='review')c.append(E('p',check?(check.passed?'Collaudo indipendente superato · '+check.sha.slice(0,12):'Collaudo indipendente fallito'):'Collaudo indipendente richiesto: consulta la guida per eseguire il profilo di test.','muted'));if(p.status==='review'&&(s.mode==='demo'||check?.passed))controls.append(button('Approva consegna',()=>{if(confirm('Approvi il commit attuale? Non viene pubblicato nulla.'))action({action:'approve',id:p.id})}));if(s.mode==='live'&&p.status==='review')controls.append(button('Configura collaudo',()=>profile(p,'check')));if(s.mode==='live'&&s.staging_available&&['review','approved'].includes(p.status))controls.append(button('Avvia anteprima web',()=>profile(p,'preview_start')));if(s.mode==='live'&&p.status==='approved'&&p.remote)controls.append(button('Pubblica branch GitHub',async()=>{if(confirm('Pubblicare il commit approvato su un branch dedicato? Nessun merge automatico.')){let result=await action({action:'publish',id:p.id,confirm:true});if(result)$('#notice').textContent='Branch: '+result.branch}}));c.append(controls);ps.append(c)}
let filter=$('#filter'),val=filter.value;filter.replaceChildren(new Option('Tutti i progetti',''));for(let p of s.projects)filter.append(new Option(p.name,String(p.id)));filter.value=val;let ts=$('#tasklist');ts.replaceChildren();for(let t of s.tasks.filter(t=>t.kind!=='chat'&&(!filter.value||String(t.project_id)===filter.value))){let c=E('article'),line=E('div','','line');line.append(E('h3','#'+t.id+' · '+t.title),status(t.status));c.append(line,E('small',t.agent+' · progetto #'+t.project_id+' · tentativi '+t.attempt+(t.deps.length?' · dipende da '+t.deps.join(', '):'')),E('p',t.prompt));if(t.result)c.append(E('pre',t.result));if(t.status==='blocked'){c.append(button('Riprova senza bozza',()=>action({action:'retry',id:t.id,draft:false})));if(t.run_id)c.append(button('Riprova recuperando bozza',()=>action({action:'retry',id:t.id,draft:true})))}ts.append(c)}
let events=$('#events');events.replaceChildren();for(let e of s.events){let row=E('div','','event');row.append(E('time',new Date(e.created*1000).toLocaleString()),E('span',e.message+(e.project_id?' · #'+e.project_id:'')));events.append(row)}renderManagement(s)}
async function detail(p){try{let [d,v]=await Promise.all([request('/api/project/'+p.id+'/diff'),request('/api/project/'+p.id+'/preview')]);$('#detailtitle').textContent=p.name+' — commit e preview HTML semplificata';$('#diff').textContent=d.content;$('#preview').srcdoc='<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:; form-action \'none\'; base-uri \'none\'">'+v.content;$('#detail').hidden=false;$('#detail').scrollIntoView()}catch(e){$('#notice').textContent=e.message}}
function profile(p,actionName){profileProject=p.id;profileAction=actionName;$('#profile').hidden=false;$('#profileTitle').textContent=(actionName==='check'?'Collaudo indipendente':'Anteprima dinamica')+' — '+p.name;$('#profileHint').textContent=actionName==='check'?'Scegli un’immagine attendibile già presente nel motore Docker e il comando di test. Non usare comandi non verificati suggeriti dal modello.':'Scegli un’immagine attendibile con python3 e dipendenze già presenti. L’app deve ascoltare sulla porta indicata e usare link relativi. I dati temporanei vengono eliminati alla chiusura.';$('#internalPortLabel').hidden=actionName==='check';$('#profile').scrollIntoView();}
$('#profile').onsubmit=async e=>{e.preventDefault();let argv;try{argv=JSON.parse($('#argv').value);if(!Array.isArray(argv))throw Error()}catch(_){$('#notice').textContent='Inserisci un array JSON valido.';return}if(!confirm('Confermi il profilo selezionato?'))return;$('#profileRun').disabled=true;$('#operationResult').hidden=false;$('#operationResult').textContent='Operazione in corso…';try{let result=await action({action:profileAction,id:profileProject,image:$('#image').value,argv,port:Number($('#internalPort').value)});$('#operationResult').textContent=result?(profileAction==='check'?(result.passed?'Collaudo superato':'Collaudo fallito')+'\n'+result.log:'Anteprima avviata. Ricarica se il server si sta inizializzando.'):'Operazione non riuscita: '+$('#notice').textContent;if(result){$('#profile').hidden=true;if(profileAction==='preview_start')$('#stagingPanel').scrollIntoView()}}finally{$('#profileRun').disabled=false}};
$('#profileCancel').onclick=()=>$('#profile').hidden=true;
$('#stopPreview').onclick=()=>action({action:'preview_stop'});
$('#reloadPreview').onclick=()=>{if(stageURL)$('#stageFrame').src=stageURL};
$('#officeToggle').onclick=()=>{let f=$('#officeFrame');if(f.hidden&&state?.office_url){f.src=state.office_url;f.hidden=false;$('#officeToggle').textContent='Nascondi ufficio 3D'}else{f.hidden=true;f.removeAttribute('src');$('#officeToggle').textContent='Mostra ufficio 3D'}};
$('#close').onclick=()=>{$('#detail').hidden=true;$('#preview').srcdoc=''};$('#filter').onchange=()=>state&&render(state);$('#new').onsubmit=async e=>{e.preventDefault();if(await action({action:'project',name:$('#name').value,goal:$('#goal').value,remote:$('#remote').value}))e.target.reset()};
async function load(force=false){if(busy&&!force)return;try{render(await request('/api/state'))}catch(e){$('#notice').textContent='Controller non raggiungibile: '+e.message}}
function options(select,items,blank){let old=select.value;select.replaceChildren();if(blank)select.append(new Option(blank,''));for(const [id,name] of items)select.append(new Option(name,id));if([...select.options].some(o=>o.value===old))select.value=old;}
function renderManagement(s){
  options($('#agentEdit'),s.agents.map(a=>[a.id,a.name]),'Nuovo agente');options($('#chatAgent'),s.agents.map(a=>[a.id,a.name]));options($('#chatProject'),s.projects.map(p=>[String(p.id),p.name]));
  let issues=$('#issues');issues.replaceChildren();if(!s.issues.length)issues.append(E('p','Nessun blocco rilevato dal controller.','muted'));for(const i of s.issues)issues.append(E('p','Progetto #'+i.project_id+' · '+i.message));
  let history=$('#chatHistory');history.replaceChildren();for(const t of s.tasks.filter(t=>t.kind==='chat'&&String(t.project_id)===$('#chatProject').value&&t.agent===$('#chatAgent').value)){let c=E('article');c.append(E('small','Tu · '+new Date(t.created*1000).toLocaleString()),E('p',t.prompt),status(t.status));if(t.result)c.append(E('strong',s.agents.find(a=>a.id===t.agent)?.name||t.agent),E('p',t.result));if(t.status==='blocked')c.append(button('Riprova',()=>action({action:'retry',id:t.id,draft:false})));history.append(c)}
  $('#backupAuto').textContent=s.auto_backup?'Disattiva backup automatico':'Attiva backup automatico';$('#backupHint').textContent=(s.auto_backup?'Attivo: una volta al giorno quando la coda è inattiva.':'Backup automatico disattivato.')+' Conservati fino a 7 archivi locali; scaricali su un altro dispositivo.';
  let backups=$('#backupList');backups.replaceChildren();for(const b of s.backups){let l=E('div','','line'),a=E('a','Scarica ZIP');a.href='/api/backup/'+b.id;l.append(E('span',new Date(b.created*1000).toLocaleString()+' · '+Math.ceil(b.size/1024)+' KiB'),a);backups.append(l)}
}
$('#agentEdit').onchange=()=>{
  const agent=state?.agents.find(a=>a.id===$('#agentEdit').value);
  $('#agentName').value=agent?.name||'';
  $('#agentRole').value=agent?.role||'';
  $('#agentModel').value=agent?.model||'gpt-6.2-sol';
  $('#agentEffort').value=agent?.reasoning_effort||'low';
};
$('#agentForm').onsubmit=async e=>{
  e.preventDefault();
  const result=await action({action:'agent_profile',id:$('#agentEdit').value||null,
    name:$('#agentName').value,role:$('#agentRole').value,
    model:$('#agentModel').value,reasoning_effort:$('#agentEffort').value});
  if(result){$('#agentEdit').value=result.id;$('#agentEdit').onchange()}
};
$('#chatProject').onchange=$('#chatAgent').onchange=()=>state&&renderManagement(state);
$('#chatForm').onsubmit=async e=>{e.preventDefault();if(!$('#chatProject').value)return;if(await action({action:'chat',id:Number($('#chatProject').value),agent:$('#chatAgent').value,message:$('#chatMessage').value}))$('#chatMessage').value=''};
$('#backupNow').onclick=()=>action({action:'backup'});$('#backupAuto').onclick=()=>state&&action({action:'backup_auto',enabled:!state.auto_backup});
async function versions(p){try{let v=await request('/api/project/'+p.id+'/versions');$('#versionsTitle').textContent='Versioni — '+p.name;let list=$('#versionList');list.replaceChildren();v.forEach((item,i)=>{let c=E('article');c.append(E('strong',item.sha.slice(0,12)),E('p',item.title));if(i&&['review','approved'].includes(p.status))c.append(button('Ripristina come nuovo commit',async()=>{if(confirm('Ripristinare questa versione? Verrà richiesta una nuova revisione.'))if(await action({action:'restore_version',id:p.id,sha:item.sha,confirm:true}))$('#versions').hidden=true}));list.append(c)});$('#versions').hidden=false;$('#versions').scrollIntoView()}catch(e){$('#notice').textContent=e.message}}
$('#closeVersions').onclick=()=>$('#versions').hidden=true;
const pageLinks=[...document.querySelectorAll('nav a[href^="#"]')];
function showPage(moveFocus=false){
  const selected=pageLinks.find(link=>link.hash===location.hash)||pageLinks[0];
  for(const link of pageLinks){
    const section=document.getElementById(link.hash.slice(1));
    section.hidden=link!==selected;
    if(link===selected)link.setAttribute('aria-current','page');
    else link.removeAttribute('aria-current');
  }
  document.title=selected.textContent+' · AI Software House';
  if(moveFocus){
    const heading=document.getElementById(selected.hash.slice(1)).querySelector('h2');
    heading.tabIndex=-1;
    heading.focus({preventScroll:true});
    window.scrollTo(0,0);
  }
}
window.addEventListener('hashchange',()=>showPage(true));
showPage();
load();setInterval(load,3000);
