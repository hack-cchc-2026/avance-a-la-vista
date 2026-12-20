'use strict';
const $=q=>document.querySelector(q),vista=$('#vista');
const tema = window.temaOdinia;
const cambiarTema = $('#cambiar-tema');
function mostrarTema() {
 const accion = tema.actual() === 'dark' ? 'Activar modo claro' : 'Activar modo oscuro';
 cambiarTema.title = accion;
 cambiarTema.setAttribute('aria-label', accion);
 const preferencia = $('#preferencia-tema');
 if (preferencia) preferencia.value = tema.preferencia();
}
if (tema) {
 mostrarTema();
 tema.suscribir(mostrarTema);
 cambiarTema.addEventListener('click', tema.alternar);
} else cambiarTema.remove();
const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
const moneda=v=>'$'+Number(v).toLocaleString('es-CL');
const boton=(accion,titulo,clase='')=>`<button type="button" class="${clase}" data-accion="${accion}">${titulo}</button>`;
const campo=(k,t,v='',tipo='text',attrs='required',cls='')=>`<label class="${cls}">${t}<input type="${tipo}" name="${k}" value="${esc(v)}" ${attrs}></label>`;
const cifra=(nombre,v)=>`<div><small>${nombre}</small><strong>${esc(v)}</strong></div>`;
const clave=(t='Contraseña',opcional=false)=>campo('clave',t,'','password',(opcional?'':'required ')+'autocomplete="new-password" minlength="12" maxlength="128"');
let datos,admin,obra,usuario,ocupado=false;
function mensaje(t=''){$('#mensaje').textContent=t}
async function api(ruta='',obj){
 const r=await fetch('/api/gestion'+ruta,obj?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(obj)}:{});
 if(r.status>=500)throw Error('Servicio no disponible. Intenta nuevamente.');
 const x=await r.json();
 if(!r.ok){
  if(r.status===401&&datos?.yo)location.reload();
  throw Error(x.error||'No se pudo completar la operación.');
 }
 return x;
}
function pantalla(html,tab='obras'){
 mensaje();
 vista.innerHTML=html;
 $('#menu').innerHTML=datos.yo?boton('obras','Mis obras',tab==='obras'?'on':'')+
 boton('ejecutivo','Controller ejecutivo',tab==='ejecutivo'?'on':'')+
 (admin?boton('usuarios','Usuarios',tab==='usuarios'?'on':''):'')+
 boton('perfil','Mi cuenta',tab==='perfil'?'on':''):'';
 window.scrollTo(0,0);
}
function acceso(){
 const alta=datos.inicial;
 pantalla(`<section class="acceso"><div class="portada"><div><div class="over">Gestión de obra</div>
 <h1>Tu cartera de obras</h1><p>Controla avances, costos y plazos. Decide quién puede consultar o editar cada obra.</p></div>
 <svg viewBox="0 0 330 170" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true">
 <path d="M1 160H328M21 160V87H85V160M40 87V61H85M91 160V32H174V160M91 61H174M91 88H174M91 115H174M91 141H174M119 32V160M146 32V160M183 160V102H243V160M183 130H243M212 102V160M264 160V9H279V160M264 16H116V27H324V16H279M264 9L144 16M279 9L308 16M165 28V46L159 52L165 57L171 52M264 37L279 56L264 77L279 98L264 119L279 140M37 111H70M37 135H70"/>
 </svg></div>
 <form class="stack" id="${alta?'registro':'entrar'}"><h2>${alta?'Crear administrador':'Iniciar sesión'}</h2>
 ${alta?'<small>La primera cuenta administra esta instalación. Usa al menos 12 caracteres en la contraseña.</small>'+campo('nombre','Nombre') :''}
 ${campo('usuario','Usuario','','text','required minlength="3" autocomplete="username"')}
 ${alta?clave():campo('clave','Contraseña','','password','required autocomplete="current-password"')}
 <button class="primary">${alta?'Crear cuenta y entrar':'Entrar'}</button></form></section>`);
}
async function cargar(){
 datos=await api();admin=datos.yo?.rol==='administrador';
 $('#cuenta').innerHTML=datos.yo?`<b>${esc(datos.yo.nombre)}</b><span class="tag">${datos.yo.rol}</span>${boton('salir','Salir','small')}`:'';
 if(!datos.yo)acceso();else cartera();
}
function tarjeta(o){
 return `<section class="card panelObra"><div><div class="between"><small>OBRA ${o.id} · v${o.revision}${o.sintetico?" · Datos sintéticos":""}</small>
 <span class="tag ${o.archivada||o.atraso?'warn':''}">${o.archivada?'Archivada':!o.entrega?'Sin programa':o.atraso?o.atraso+' días de atraso':'En plazo'}</span></div>
 <h2>${esc(o.nombre)}</h2><p>${esc(o.ubicacion||'Sin ubicación')} · ${o.partidas.length} partidas</p></div>
 <div>${cifra('Presupuesto',moneda(o.presupuesto))}<small>Término programado · ${o.entrega||'Pendiente'}</small></div>
 <div><b>${o.abiertos.length} investigaciones abiertas</b><small>Plazo · ${o.verificadas?o.cumplidas+' de '+o.verificadas+' promesas cumplidas':'Sin resultados verificados'}</small></div>
 ${admin&&o.semanal&&!o.archivada?boton('semanas:'+o.id,'Ver semanas','primary'):''}
 <div class="between">${boton('obra:'+o.id,'Abrir obra →','small primary')}${o.partidas.length?boton('agentes:'+o.id,'Controller','small'):`<small>Agrega partidas y programa para obtener preguntas de esta obra.</small>${boton('ejecutivo','Consulta libre de cartera','small')}`}${admin&&(!o.semanal||o.archivada)?boton((o.archivada?'restaurar':'archivar')+':'+o.id,o.archivada?'Restaurar':'Archivar','small'):''}</div></section>`;
}
function cartera(){
 const activas=datos.obras.filter(o=>!o.archivada),historicas=datos.obras.filter(o=>o.archivada);
 pantalla(`<div class="between title"><div><div class="over">Cartera · ${activas.length} activas</div><h1>Mis obras</h1></div>${admin?'<div class="line">'+boton('cchc','Importar CChC')+boton('nueva','+ Nueva obra','primary')+'</div>':''}</div>
 <div class="stack">${admin?opcionesSemanales():''}${activas.length?`<div class="three">${activas.map(tarjeta).join('')}</div>`:`<section class="card vacia"><h2>${admin?'Crea tu primera obra':'Sin obras activas'}</h2>
 <p class="muted">${admin?'Define el contrato, crea las partidas y conecta las actividades del programa.':'El administrador puede asignarte obras desde Usuarios.'}</p>${admin?boton('nueva','Crear obra desde cero'):''}</section>`}
 ${admin||datos.demo?`<section class="card between demo"><div><div class="over">Entorno de prueba · DEMO-01</div><h2>Centro de servicios</h2>
 <p>200 partidas sintéticas · Odin Agent, Controller, gemelos y GRAIL</p><small>Los ensayos de la demo se mantienen separados de tus obras.</small></div>
 ${datos.demo?'<a class="btn primary" href="/demo">Abrir demo →</a>':boton('demo','Cargar datos demo','primary')}</section>`:''}
 ${historicas.length?`<h2>Archivadas</h2><div class="three">${historicas.map(tarjeta).join('')}</div>`:''}</div>`);
}
function usuarios(){
 pantalla(`<div class="between title"><div><div class="over">Administración</div><h1>Usuarios</h1></div>${boton('nuevoUsuario','+ Nuevo usuario','primary')}</div>
 <div class="stack">${datos.usuarios.map(u=>`<section class="card between"><div><h2>${esc(u.nombre)} · ${esc(u.usuario)}</h2>
 <p>${u.rol} · ${u.rol==='administrador'?'Todas las obras':u.obras.length+' asignadas'}</p></div>
 <div class="line"><span class="tag ${u.activa?'':'warn'}">${u.activa?'Activa':'Desactivada'}</span>${boton('usuario:'+u.id,'Editar accesos')}</div></section>`).join('')}</div>`,'usuarios');
}
function editarUsuario(u={}){
 usuario=u;
 const lista=[...datos.obras];if(datos.demo)lista.push({id:0,nombre:'DEMO-01'});
 pantalla(`<form id="usuario" class="card stack usuarios"><h1>${u.id?'Editar usuario':'Nuevo usuario'}</h1>
 <div class="cols">${campo('nombre','Nombre',u.nombre)}${campo('usuario','Usuario',u.usuario,'text','required minlength="3"')}</div>
 ${clave(u.id?'Restablecer contraseña · deja en blanco para conservar':'Contraseña inicial · mínimo 12 caracteres',!!u.id)}
 <label>Rol<select name="rol">${['lector','editor','administrador'].map(r=>`<option ${u.rol===r?'selected':''}>${r}</option>`).join('')}</select></label>
 <small>Los lectores consultan y los editores modifican obras asignadas. Los administradores gestionan toda la cartera y los usuarios.</small>
 <fieldset id="permisos"><legend>Obras asignadas</legend>${lista.map(o=>`<label><input type="checkbox" name="obras" value="${o.id}" ${u.obras?.includes(o.id)?'checked':''}> ${esc(o.nombre)} · ${o.id}</label>`).join('')||'Aún no hay obras.'}</fieldset>
 <label><input type="checkbox" name="activa" ${u.activa===false?'':'checked'}> Cuenta activa</label>
 <small>Al editar se cierran las sesiones de esa cuenta.</small>
 <div class="between">${boton('usuarios','Cancelar')}<button class="primary">Guardar usuario</button></div></form>`,'usuarios');
 const rol=$('[name=rol]');rol.onchange=()=>{$('#permisos').hidden=rol.value==='administrador'};rol.onchange();
}
const entero=(k,t,v=0,min=0)=>campo(k,t,v,'number','required step="1" min="'+min+'"');
function fechas(p){
 return p.fin?p.inicio+' → '+p.fin+(p.holgura===0?' · Crítica':' · Holgura '+p.holgura+' d'):'Sin programar';
}
function partida(p={}){
 return `<details class="partida" ${p.codigo?'':'open'}><summary><b>${esc(p.codigo?p.codigo+' · '+p.actividad:'Nueva partida')}</b>
 <span>${esc(fechas(p))}</span></summary>
 <div class="campos">
 ${campo('codigo','Código',p.codigo,'text','required pattern="[A-Za-z0-9_\\-]+" maxlength="20"')}
 ${campo('actividad','Actividad',p.actividad,'text','required','ancho')}${campo('unidad','Unidad',p.unidad||'un')}
 ${entero('cantidad','Cantidad',p.cantidad??1,1)}${entero('precio','Precio unitario · CLP',p.precio)}
 ${entero('avance','Avance en unidades',p.avance)}${entero('real','Costo real · CLP',p.real)}
 ${entero('pendiente','Costo pendiente · CLP',p.pendiente)}${entero('dias','Duración · días',p.dias??1,1)}
 ${campo('pre','Predecesoras separadas por coma',p.pre?.join(', '),'text','placeholder="P01, P02"','ancho')}
 ${p.desfase!=null?entero('desfase','Desfase en días corridos',p.desfase,-36500):''}
 </div>${boton('quitar','Eliminar partida','small')}</details>`;
}
function resumen(o){
 return `<div class="cifras">${cifra('Presupuesto · CLP',moneda(o.presupuesto))}
 ${cifra('Costo proyectado',moneda(o.costo))}${cifra('Utilidad estimada',moneda(o.utilidad))}
 ${cifra('Avance valorizado',o.avance_pct==null?'—':o.avance_pct+' %')}${cifra('Término programado',o.entrega||'Sin partidas')}${cifra('Atraso',o.atraso+' días')}</div>`;
}
function editar(o={}){
 obra=o;
 const solo=o.semanal||o.archivada||datos.yo.rol==='lector';
 pantalla(`<div class="between title"><div><div class="over">${o.id?'Obra '+o.id+' · v'+o.revision+(o.sintetico?' · Datos sintéticos':''):'Cartera'}</div>
 <h1>${esc(o.nombre||'Nueva obra')}</h1></div><div class="line">${o.partidas?.length?boton('agentes:'+o.id,'Controller','primary'):''}${boton('obras','Volver a mis obras')}</div></div>
 ${o.cchc?'<details class="card"><summary>Línea base CChC · datos de origen</summary>'+detalleCChC(o.cchc)+'</details>':''}
 <form id="obra" class="stack ${solo?'solo':''}" novalidate>
 <section class="card"><h2>Ficha y contrato</h2>
 ${o.id?'':'<label><input type="checkbox" name="sintetico"> Obra de prueba con datos sintéticos. Se mantendrá separada de la cartera operativa.</label>'}
 <div class="campos" id="cabecera">
 ${campo('nombre','Nombre de obra',o.nombre,'text','required minlength="2"','ancho')}
 ${campo('ubicacion','Ubicación',o.ubicacion,'text','')}${campo('responsable','Responsable',o.responsable,'text','')}
 ${campo('inicio','Inicio',o.inicio,'date')}${campo('termino','Término contractual',o.termino,'date')}
 ${entero('contrato','Venta neta · CLP',o.contrato)}${entero('generales','Gastos generales · CLP',o.generales)}
 </div><small>Usa cantidades enteras e importes sin IVA. El presupuesto suma cantidades por precio unitario y gastos generales.</small></section>
 <section class="card"><div class="between"><h2>Partidas y programación</h2>${solo?'':boton('agregar','+ Agregar partida')}</div>
 <p>${o.cchc?'La ficha comienza sin ejecución. Se aplican desfases en días corridos desde el fin de la última predecesora. Los hitos ocupan un día.':'Las partidas comienzan al inicio de la obra o al día siguiente de su última predecesora. Se cuentan días corridos.'}</p>
 <div id="lista">${(o.partidas||[]).map(partida).join('')}</div></section>
 <section class="card" id="calculo" ${o.id?'':'hidden'}>${o.id?resumen(o):''}</section>
 ${solo?'':`<div class="between barraGuardar"><span id="estado">${o.id?'Revisión '+o.revision:'Sin guardar'}</span>
 ${o.semanal?'':campo('corte','Fecha de corte (opcional)','','date','')}
 <div class="line">${boton('calcular','Calcular impacto')}<button class="primary">Guardar obra</button></div></div>`}</form>
 ${o.historial?.length?`<section class="card sp"><h2>Últimos cambios</h2>
 ${o.historial.map(h=>`<div class="ledger">v${h.revision} · ${esc(h.autor)} · ${esc(h.accion)} · ${esc(h.fecha)} UTC</div>`).join('')}</section>`:''}`);
 if(solo)document.querySelectorAll('#obra input,#obra button').forEach(x=>x.disabled=true);
 else $('#obra').oninput=modificado;
}
function modificado(){
 $('#estado').textContent='Cambios sin guardar';
 $('#calculo').hidden=true;
 for(const d of document.querySelectorAll('#lista .partida summary span'))d.textContent='Por calcular';
}
function leerObra(){
 const leer=el=>Object.fromEntries([...el.querySelectorAll('input')].map(x=>[x.name,x.type==='number'?x.valueAsNumber:x.value]));
 const invalido=$('#obra input:invalid');
 if(invalido){
  const d=invalido.closest('details');if(d)d.open=true;
  invalido.reportValidity();throw Error('Revisa los campos marcados antes de continuar.');
 }
 return {...leer($('#cabecera')),partidas:[...document.querySelectorAll('#lista .partida')].map(d=>{
  const p=leer(d);p.pre=p.pre.split(',').map(s=>s.trim()).filter(Boolean);return p;
 })};
}
async function accion(a,el){
 const [k,n]=a.split(':'),id=Number(n);
 const o=datos.obras.find(x=>x.id===id);
 if(['salir','obras','ejecutivo','usuarios','perfil'].includes(k)&&$('#estado')?.textContent==='Cambios sin guardar'){
  if(!confirm('¿Descartar cambios sin guardar?'))return;
  $('#estado').textContent='';
 }
 if(k==='salir'){await api('/salir',{});sessionStorage.removeItem('odinia.demo.chat.'+datos.yo.id);location.replace('/')}
 if(k==='perfil'){
 pantalla(`<form id="clave" class="usuarios card stack"><h1>Mi cuenta</h1><p>${esc(datos.yo.usuario)} · ${datos.yo.rol}</p>
 <label>Apariencia en este navegador<select id="preferencia-tema"><option value="system">Seguir al sistema</option><option value="light">Claro</option><option value="dark">Oscuro</option></select></label>
 ${campo('actual','Contraseña actual','','password')}${clave('Contraseña nueva · mínimo 12 caracteres')}
 <button class="primary">Cambiar contraseña y cerrar sesiones</button></form>`,'perfil');
 if (tema) {
  mostrarTema();
  $('#preferencia-tema').addEventListener('change', e => tema.elegir(e.target.value));
 } else $('#preferencia-tema').closest('label').remove();
 }
 if(k==='cchc')importarCChC();
 if(k==='obras')await cargar();
 if(k==='retomar')retomarConsulta(id,el.dataset.obra);
 if(k==='todaCartera')retomarConsulta(null);
 if(k==='borrarConsultas'&&confirm('¿Borrar todas tus consultas ejecutivas, incluidas las que ya no ves?'))await consultarCartera({borrar:true});
 if(k==='causa')return investigarCorte(el,n);
 if(k==='ejecutivo')await consultarCartera(n?{sintetico:n==='ensayos'}:{});
 if(k==='frente'){
  datos=await api();
  const actual=datos.obras.find(x=>x.id===id&&!x.archivada);
  if(!actual||actual.revision!==Number(el.dataset.revision))throw Error('La obra cambió. Actualiza el informe.');
  if(el.dataset.partida)await abrirAgentes(actual,el.dataset.partida);else editar(actual);
 }
 if(k==='usuarios')usuarios();
 if(k==='usuario')editarUsuario(datos.usuarios.find(x=>x.id===id));
 if(k==='nuevoUsuario')editarUsuario();
 if(k==='demo'){el.textContent='Preparando la demo…';try{await api('/demo',{});location.href='/demo'}finally{el.textContent='Cargar datos demo'}}
 if(k==='agentes'){
  if($('#estado')?.textContent==='Cambios sin guardar')throw Error('Guarda la obra antes de consultar al Controller.');
  await abrirAgentes(o,o.partidas.find(p=>!p.holgura&&p.avance<p.cantidad&&o.abiertos.includes(p.codigo))?.codigo||o.abiertos.find(k=>o.partidas.some(p=>p.codigo===k)));
 }
 if(k==='iniciarSemana'){
  const r=await api('/semanal',{accion:'crear',escenario:n});
  await cargar();await verSemanas(datos.obras.find(x=>x.id===r.id));
 }
 if(k==='frenteSemana')await abrirAgentes(o,a.split(':')[2]);
 if(k==='semanas')await verSemanas(o);
 if(k==='nueva')editar();
 if(k==='obra')editar(o);
 if(k==='archivar'||k==='restaurar'){
  if(!confirm('¿Quieres '+k+' la obra '+o.nombre+'?'))return;
  await api('/obra',{accion:k,id,revision:o.revision});await cargar();
 }
 if(k==='agregar'){
  $('#lista').insertAdjacentHTML('beforeend',partida());
  modificado();$('#lista').lastElementChild.querySelector('input').focus();
 }
 if(k==='quitar'&&confirm('¿Quitar esta partida? El cambio se aplicará al guardar la obra.')){
  el.closest('details').remove();modificado();
 }
 if(k==='calcular'){
  const x=await api('/calcular',{obra:leerObra()});
  $('#calculo').hidden=false;$('#calculo').innerHTML='<h2>Vista previa</h2>'+resumen(x);
  document.querySelectorAll('#lista .partida summary').forEach((s,i)=>{
   const p=x.partidas[i];s.querySelector('span').textContent=fechas(p);
   s.querySelector('b').textContent=p.codigo+' · '+p.actividad;
  });
  $('#calculo').scrollIntoView({block:'center'});
 }
}
async function enviar(form){
 if(form.id==='cchc')return revisarCChC(form);
 if(form.matches('.aprobarDecision'))return aprobarDecision(form);
 if(form.matches('.simularFrente'))return simularFrente(form);
 if(form.id==='consultaEjecutiva'){
  const pregunta=form.elements.pregunta?.value.trim();
  const filtro={sintetico:form.dataset.sintetico==="true",foco:form.elements.foco.value,continuar:Number(form.dataset.continuar)||null};
  if(!pregunta)return consultarCartera(filtro);
  if(!form.elements.flash.checked)throw Error('Autoriza la consulta al agente para enviar tu pregunta.');
  return consultarCartera({...filtro,pregunta,flash:true,consentimiento:true});
 }
 if(form.dataset.agente)return enviarAgente(form);
 const fd=new FormData(form),b=Object.fromEntries(fd);
 if(form.id==='corteSemanal')return subirSemana(fd);
 if(form.id==='obra'){
  const x=await api('/obra',{id:obra.id,revision:obra.revision,accion:'guardar',sintetico:obra.id?undefined:fd.has('sintetico'),corte:b.corte,obra:leerObra()});
  await cargar();editar(datos.obras.find(o=>o.id===x.id));$('#estado').textContent='Obra guardada · v'+obra.revision;
 }else if(form.id==='usuario'){
  await api('/usuario',{...b,id:usuario.id,revision:usuario.revision,activa:fd.has('activa'),obras:fd.getAll('obras').map(Number)});
  await cargar();if(datos.yo)usuarios();
 }else{
  await api('/'+form.id,b);await cargar();
 }
}
async function ejecutar(fn){
 if(ocupado)return;
 ocupado=true;mensaje();
 try{await fn()}catch(e){mensaje(e.message)}finally{ocupado=false}
}
document.addEventListener('submit',e=>{e.preventDefault();ejecutar(()=>enviar(e.target))});
document.addEventListener('click',e=>{
 const el=e.target.closest('[data-accion]');if(el)ejecutar(()=>accion(el.dataset.accion,el));
});
window.addEventListener('beforeunload',e=>{
 if($('#estado')?.textContent==='Cambios sin guardar'){e.preventDefault();e.returnValue=''}
});
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
ejecutar(async () => {
 await cargar();
 const id = new URLSearchParams(location.search).get('ensayo');
 if (!id || !admin) return;
 const ensayo = datos.obras.find(o => String(o.id) === id && o.semanal && !o.archivada);
 history.replaceState(null, '', location.pathname);
 if (ensayo) await verSemanas(ensayo);
 else mensaje('El ensayo ya no está disponible. Revisa la cartera.');
});

function modoConsulta(modo){
 if(modo==='Indicadores')return modo;
 if(modo==='Reglas locales')return 'Análisis local';
 return modo?.includes('reglas locales')?'Sin respuesta válida · análisis local':'Consulta asistida';
}
