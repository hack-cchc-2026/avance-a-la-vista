'use strict';
let expediente;
async function abrirAgentes(o,codigo=o.partidas[0].codigo){
 const v=await api('/agentes',{accion:'ver',id:o.id,revision:o.revision,partida:codigo});
 expediente={o,v};
 mostrarAgentes();
}
function turnoAgente(t,roles){
 return `<article class="turnoAgente stack"><div class="burbuja">${esc(t.pregunta)}</div>
 <div><div class="over">Controller · v${t.revision} · memoria #${t.cursor}</div>
 <p>${esc(t.conclusion)}</p>
 <details><summary>Indicadores consultados</summary>
 ${t.pasos.map(x=>`<p><b>${x.referencia?'['+esc(x.referencia)+'] ':''}${esc(roles[x.rol]||x.rol)}</b> · ${esc(x.dato)}</p>`).join('')}
 </details>
 ${t.siguiente?`<p><b>Próxima comprobación</b> · ${esc(t.siguiente)}</p>`:''}</div>
 <details><summary>Ejecución · ${t.pasos.length} fuentes · ${t.llamadas.length} llamadas externas</summary>
 ${t.llamadas.map(l=>`<p>${esc(l.modelo)} · ${esc(l.tokens)} tokens</p>`).join('')}
 </details></article>`;
}
function registroAgente(r){
 let desc='';
 if(r.tipo==='acta'){
  const anulada=expediente.v.registros.some(x=>x.id===expediente.v.reemplazos[r.id]&&x.tipo==='anulacion');
  desc=`<b>${esc(r.nombre)} · ${r.datos.corte}</b><p>${r.datos.hechos.length} datos comparables · ${r.datos.diferencias.length} diferencias</p>
  ${r.datos.sustituye?'<p>Sustituye al documento #'+r.datos.sustituye+'</p>':''}
  ${expediente.v.reemplazos[r.id]?'<p>'+(anulada?'Acta anulada por #':'Versión anterior · sustituida por #')+expediente.v.reemplazos[r.id]+'</p>':''}
  ${r.datos.hechos.filter(h=>h.metodo).map(h=>`<small>Extracción · ${esc(h.ref)} · ${esc(h.campo)} · ${esc(h.valor)}</small>`).join('')}
  <details><summary>Ver citas originales</summary>${Object.entries(r.fragmentos).map(([k,f])=>`<p><b>${esc(k)} · ${esc(f.origen)}</b> ${esc(f.texto)}</p>`).join('')}</details>`;
 }else if(r.tipo==='anulacion'){
  desc='<b>Acta #'+esc(r.datos.sustituye)+' anulada · '+esc(r.datos.corte)+'</b>';
 }else if(['solicitud','resolucion'].includes(r.tipo)){
  desc=`<b>${r.tipo==='solicitud'?'Solicitud de evidencia':'Resolución humana'} · #${r.datos.fuentes.join(' y #')}</b><p>${esc(r.motivo)}</p>`;
 }else if(r.tipo==='decision'){
  desc=`Decisión aprobada · ${esc(r.responsable)} · meta ${r.datos.meta} ${esc(r.datos.unidad)} al ${r.datos.fecha}`;
 }else if(r.tipo==='control'){
  desc=`Tarea #${r.datos.decision} · ${r.datos.estado} · acta #${r.datos.acta}`;
 }else if(r.tipo==='investigacion'){
  desc=`Investigación #${r.datos.caso} · ${esc(r.datos.estado)}<p>${esc(r.evidencia)}</p>`;
 }else if(r.tipo==='promesa'){
  desc=`<b>${esc(r.responsable)} · meta ${r.datos.meta}</b><p>${esc(r.evidencia)}</p>
  ${r.humano_plazo!=null?`<small>Pronóstico humano · ${r.humano_plazo} % · ${esc(r.fecha)} UTC</small>`:''}`;
  const prod=r.datos.productividad;
  if(prod)desc+=`<p>${esc(prod.tipo)} · meta ${prod.meta} ${esc(prod.unidad)}/HH · ${prod.indice==null?'sin estimación':prod.indice+' % de probabilidad de cumplir'}</p>`;
  const costo=r.datos.costo;
  if(costo)desc+=`<p>Presupuesto ${moneda(costo.presupuesto)} · costo previsto ${moneda(costo.previsto)} · ${costo.indice==null?'sin estimación':costo.indice+' % de probabilidad de cumplir'}</p>`;
  const d=r.datos.decision;
  if(d)desc+=`<p>Tarea #${r.id} · ${esc(d.tipo)} · ${moneda(d.costo_base)} → ${moneda(d.costo_previsto)} · ${d.fin_base} → ${d.fin_previsto}</p><small>${esc(r.recomendacion)}</small>`;
 }else if(r.tipo==='suministro'){
  desc=`<b>Suministro · promesa #${r.datos.promesa}</b><p>${esc(r.datos.estado)} · ${r.datos.fecha} · ${esc(r.evidencia)}</p>`;
 }else if(r.tipo==='productividad'){
  desc=`<b>Rendimiento · promesa #${r.datos.promesa} · ${esc(r.datos.tipo)}</b><p>${r.datos.real.toLocaleString('es-CL',{maximumFractionDigits:4})} ${esc(r.datos.unidad)}/HH · ${esc(r.datos.estado)} · ${esc(r.evidencia)}</p>`;
 }else if(r.tipo==='costo_final'){
  desc=`<b>Costo final · promesa #${r.datos.promesa} · ${moneda(r.datos.real)}</b><p>${esc(r.datos.estado)} · ${esc(r.datos.corte)} · ${esc(r.evidencia)}</p>`;
 }else if(r.tipo==='resultado'){
  desc=`<b>Promesa #${r.datos.promesa} · ${r.datos.estado} · ${r.datos.fecha}</b><p>${esc(r.evidencia)}</p>`;
  if(r.datos.ejecutada!=null)desc+=`<p>Medida ${r.datos.ejecutada?'ejecutada':'sin ejecutar'}</p>`;
 }else desc=`Programa · ${r.datos.partidas} partidas · Entrega ${r.datos.entrega||'pendiente'}`;
 return `<div class="ledger"><small>#${r.id} · v${r.revision} · ${esc(r.autor)} · ${r.verificada?'GRAIL verificada':'Local · pendiente'}</small>${desc}</div>`;
}
function solicitudesObra(v,solo){
 if(!v.conflictos.length)return '';
 const eventos=new Map(v.registros.map(r=>[r.id,r]));
 function cita(id,ref){
  const r=eventos.get(id),f=r.fragmentos[ref];
  return `<div class="notice"><b>#${id} · ${esc(r.nombre)}</b>
   <p>«${esc(f.texto)}»</p><small>${esc(ref)} · ${esc(f.origen)}</small></div>`;
 }
 function caso(c){
  const x=c.dato, pedir=c.estado==='pendiente';
  const campos=pedir?campo('destinatario','Responsable del respaldo','','text','required minlength="2" maxlength="100"'):
    campo('respaldo','Respaldo revisado · folio o referencia','','text','required minlength="3" maxlength="300"');
  return `<article class="stack" data-conflicto="${esc(c.clave)}"><div class="between"><b>${esc(c.corte)} · ${esc(x.campo)} · ${esc(x.antes)} frente a ${esc(x.valor)}</b>
   <span class="tag ${pedir||c.estado==='solicitada'?'warn':''}">${esc(c.estado)}</span></div>
   <div class="cols">${cita(x.anterior,x.ref_anterior)}${cita(c.actual,x.ref)}</div>
   ${c.historial.map(r=>`<div><b>${r.tipo==='solicitud'?'Solicitud para '+esc(r.destinatario):'Resolución humana'}</b>
   <p>${esc(r.motivo)}</p>${r.respaldo?`<p>Respaldo · ${esc(r.respaldo)}</p>`:''}
   <small>#${r.id} · ${esc(r.autor)} · ${esc(r.fecha)} UTC</small></div>`).join('')}
   ${c.sustituta?`<p>Recalculada con el documento #${c.sustituta}.</p>`:''}
   ${solo||(!pedir&&c.estado!=='solicitada')?'':`<form class="stack" data-agente="${pedir?'solicitud':'resolucion'}">
   <input type="hidden" name="clave" value="${esc(c.clave)}">${campos}
   ${campo('motivo',pedir?'¿Qué evidencia falta?':'Decisión y fundamento','','text','required minlength="5" maxlength="300"')}
   <div><button class="primary">${pedir?'Solicitar evidencia':'Registrar resolución'}</button></div></form>`}
   </article>`;
 }
 const activos=v.conflictos.filter(c=>['pendiente','solicitada'].includes(c.estado));
 const anteriores=v.conflictos.filter(c=>!activos.includes(c));
 return `<section class="card stack" id="solicitudes"><div class="between"><h2>Solicitudes de evidencia</h2>
 <span class="tag">${activos.length} ${activos.length===1?"abierta":"abiertas"}</span></div>
 <small>Registro interno de la partida. Las solicitudes quedan visibles en la obra. La resolución no modifica el avance ni los costos.</small>
 ${activos.map(caso).join('')}
 ${anteriores.length?`<details><summary>Historial de diferencias · ${anteriores.length}</summary>
 <div class="stack sp">${anteriores.map(caso).join('')}</div></details>`:''}</section>`;
}
function documentosAgente(v){
 const actas=v.registros.filter(r=>r.tipo==='acta'&&!v.reemplazos[r.id]&&r.datos.dotacion_plan==null);
 return `<details class="card"><summary>Registrar documento</summary><form data-agente="acta" class="stack sp">
 <small>El acta completa será visible para los usuarios de esta obra. Se extraen líneas explícitas de la partida seleccionada, por ejemplo «${esc(v.partida)}. Terreno confirma 8 personas.» y «${esc(v.partida)}. Despacho pendiente.»</small>
 ${campo('corte','Fecha del acta','','date')}
 ${actas.length?`<label>Versión del documento<select name="sustituye"><option value="">Nuevo documento independiente</option>
 ${actas.map(r=>`<option value="${r.id}">Sustituir #${r.id} · ${esc(r.nombre)} · ${esc(r.datos.corte)}</option>`).join('')}</select></label>`:''}
 <label>TXT, DOCX o PDF · hasta 2 MB<input name="archivo" type="file" required accept=".txt,.docx,.pdf"></label>
 <label><input name="autorizaActa" type="checkbox"> Autorizo enviar al servicio externo los fragmentos que mencionan esta partida y su fecha de corte.</label>
 <button id="extraerObra" type="button" disabled>Extraer con asistencia externa</button>
 <div class="stack" id="propuestas" aria-live="polite"></div>
 <button class="primary">Archivar y contrastar</button></form></details>`;
}
function decisionAgente(v){
 if(v.abierta?.datos.decision){
  return `<label>¿Se ejecutó la medida aprobada?<select name="ejecutada" required>
  <option value="">Elige</option><option value="si">Sí</option><option value="no">No</option></select></label>`;
 }
 if(v.abierta||!admin||!v.corte)return '';
 const p=expediente.o.partidas.find(x=>x.codigo===v.partida);
 return `<fieldset><legend>Decisión de jefatura · opcional</legend>
 <p>Plan actual al ${v.corte} · fin ${p.fin} · costo total de partida ${moneda(p.real+p.pendiente)}</p>
 <label>Alternativa<select name="tipo"><option value="">Solo registrar promesa</option>
 <option value="mantener">Mantener plan</option><option value="refuerzo">Reforzar cuadrilla</option>
 <option value="suministro">Asegurar suministro</option><option value="secuencia">Cambiar secuencia</option></select></label>
 <div id="opcionMedida" hidden>
 ${campo('recomendacion','Recomendación y motivo','','text','minlength="3" maxlength="300"')}
 ${campo('costo_previsto','Costo total previsto de la partida (CLP)',p.real+p.pendiente,'number','min="'+p.real+'" step="1"')}
 <p>La fecha comprometida será el fin previsto de la medida.</p>
 <label><input type="checkbox" name="aprobada"> Apruebo esta medida y su seguimiento</label></div></fieldset>`;
}
function coberturaAgente(s){
 return `<section class="card stack"><h2>Muestras entre cortes</h2>
 <p>${s.sintetico?'Ensayo sintético':'Ficha de obra'} · ${s.muestras.length} cierres con respaldo en la obra</p>
 ${Object.entries(s.exclusiones).map(([motivo,n])=>`<small>${n} · ${esc(motivo.replaceAll('_',' '))}</small>`).join('')}
 <small>Solo se incluyen promesas emitidas en un corte y verificadas en otro posterior.</small></section>`;
}
function compromisoRendimiento(v){
 const g=v.indice.productividad;
 if(!g.unidad)return '<small>La medición de productividad requiere una unidad física compatible.</small>';
 return `<fieldset class="stack"><legend>Productividad · opcional</legend>
 <label>Especialidad<select name="especialidad"><option value="">Sin meta de rendimiento</option>
 ${g.tipos.map(t=>`<option>${esc(t)}</option>`).join('')}</select></label>
 <div class="stack" id="metasRendimiento" hidden>
 <small>Expresa ambos valores en ${esc(g.unidad)} por hora-persona productiva (HH). Usa solo antecedentes disponibles al emitir.</small>
 ${campo('previo','Rendimiento previo','','number','required min="0.0001" step="0.0001"')}
 ${campo('objetivo','Rendimiento prometido','','number','required min="0.0001" step="0.0001"')}
 </div></fieldset>`;
}
function productividadAgente(v,p,solo){
 const g=v.indice.productividad,r=g.pendiente,d=r?.datos.productividad;
 const medida=v.registros.find(x=>x.tipo==='productividad'),m=medida?.datos;
 const formato=n=>n.toLocaleString('es-CL',{maximumFractionDigits:4});
 const listo=r&&v.corte>r.datos.corte;
 const grupo=x=>`<div class="ledger"><b>${esc(x.tipo)} · ${esc(x.unidad)}/HH</b>
 <p>${x.medidas} de ${x.total} con medición${x.error==null?'':' · error absoluto medio '+formato(x.error)+' '+esc(x.unidad)+'/HH'}</p>
 <small>${esc(x.aviso)}</small>
 ${x.emitidos?`<p>Brier al emitir · ${x.comparables} casos · índice ${x.emitidos.modelo} frente a frecuencia ${x.emitidos.frecuencia}.</p>`:''}
 ${x.brier!=null?`<small>Prueba temporal · ${x.prueba} casos · Brier ${x.brier} frente a ${x.referencia} de la frecuencia histórica.</small>`:''}</div>`;
 return `<section class="card stack" id="indiceProductividad">
 <div class="between"><h2>Productividad</h2><span class="tag warn">Experimental</span></div>
 <small>${v.muestras.sintetico?'Simulación':'Cartera sin validación independiente'} · HH = hora-persona productiva</small>
 ${d?`<div><b>Promesa #${r.id} · ${esc(d.tipo)}</b>
 <p>Meta ${formato(d.meta)} ${esc(d.unidad)}/HH · previo ${formato(d.previo)} ${esc(d.unidad)}/HH</p>
 <small>${d.indice==null?esc(d.aviso):'Probabilidad al emitir · '+d.indice+' %'}</small></div>
 ${listo&&!solo?`<form data-agente="productividad" class="stack">
 <p>${esc(r.datos.corte)} → ${esc(v.corte)} · avance de ${d.avance} a ${p.avance} ${esc(d.unidad)}</p>
 ${campo('produccion','Producción del período ('+esc(d.unidad)+')','','number','required min="0" step="1"')}
 ${campo('horas','Horas-persona productivas del período','','number','required min="0.0001" step="0.0001"')}
 ${campo('evidencia','Folio del parte de terreno','','text','required minlength="3" maxlength="300"')}
 <div><button class="primary">Verificar rendimiento</button></div></form>`:
 '<p>Medición pendiente. Requiere un corte posterior al compromiso.</p>'}`:
 !m?'<p>Sin mediciones de esta partida. Registra la meta y la especialidad al emitir una promesa en un corte fechado.</p>':''}
 ${m?`<div class="notice ${m.cumple?'':'warn'}"><b>Promesa #${m.promesa} · ${esc(m.tipo)} · ${esc(m.estado)}</b>
 <p>${m.produccion} ${esc(m.unidad)} ÷ ${formato(m.horas)} HH = ${formato(m.real)} ${esc(m.unidad)}/HH</p>
 <p>Meta ${formato(m.meta)} · error absoluto ${formato(m.error)} ${esc(m.unidad)}/HH</p>
 <small>${m.desde} → ${m.corte} · ${esc(medida.autor)} · ${esc(medida.evidencia)}</small></div>`:''}
 ${g.grupos.length?`<details><summary>Especialidades de la obra · ${g.grupos.length}</summary>${g.grupos.map(grupo).join('')}</details>`:''}
 </section>`;
}
function abastecimientoAgente(v,solo){
 const filas=v.indice.abastecimiento;
 if(!filas.length)return '';
 const nombres={despacho:'Despacho',recepcion_parcial:'Recepción parcial',disponible:'Disponible para uso'};
 function tarjeta(f){
  const ultimo=f.hitos.at(-1);
  return `<div class="ledger stack"><b>${esc(f.material)} · promesa #${f.promesa}</b>
  <small>Necesario el ${f.necesidad} · pedido ${f.pedido_confirmado?'confirmado':'sin confirmar'} al ${f.emision}</small>
  ${f.hitos.map(h=>`<small>${h.fecha} · ${nombres[h.hito]}</small>`).join('')}
  <strong>${f.cumple===null?'Disponibilidad total pendiente':esc(f.estado)}</strong>
  ${f.cumple!==null||solo?'':v.corte>f.emision?`<form data-agente="suministro" data-promesa="${f.promesa}" class="stack">
  <label>Hito<select name="hito" required><option value="">Selecciona un hito</option>
  ${f.siguientes.map(k=>`<option value="${k}">${nombres[k]}</option>`).join('')}</select></label>
  ${campo('fecha_hito','Fecha del hito','','date',`required max="${v.corte}" min="${ultimo?.fecha||f.emision}"`)}
  ${campo('folio','Respaldo del hito','','text','required minlength="3" maxlength="300"')}
  <label style="display:none"><input type="checkbox" name="total"> Confirmo que todo el material requerido está disponible para uso.</label>
  <button class="primary">Registrar hito</button></form>`:'<small>Avanza a un corte posterior para registrar hitos.</small>'}</div>`;
 }
 return `<section id="abastecimiento" class="card stack"><h2>Abastecimiento</h2>
 <p>Disponibilidad acreditada en ${filas.filter(f=>f.cumple!==null).length} de ${filas.length} compromisos de esta partida.</p>
 ${filas.map(tarjeta).join('')}<small>Índice deshabilitado hasta la validación independiente en terreno.</small></section>`;
}
function promesaAgente(v){
 const p=v.abierta;
 return `<details class="card"><summary>${p?'Verificar promesa #'+p.id:'Registrar promesa de término'}</summary>
 <form data-agente="${p?'resultado':'promesa'}" class="stack sp">
 ${p?`<p>${esc(p.responsable)} · Meta ${p.datos.meta}</p>
 <label>Resultado<select name="estado"><option value="cumplida">Cumplida</option><option value="incumplida">Incumplida</option></select></label>
 ${campo('fecha','Fecha de verificación','','date')}`:`
 ${campo('responsable','Responsable')}${campo('meta','Fecha comprometida','','date')}`}
 ${!p&&v.corte?`${campo('humano_plazo','Probabilidad de cumplir el plazo (%)','','number','min="0" max="100" step="1" placeholder="Opcional · 0 a 100"')}
 <small>Registra tu estimación antes de consultar el índice. Quedará fija al emitir. Déjala vacía si no hay pronóstico.</small>`:''}
 ${p?.humano_plazo!=null?`<small>Pronóstico humano al emitir · ${p.humano_plazo} % · ${esc(p.autor)} · ${esc(p.fecha)} UTC</small>`:''}
 ${!p&&v.corte?compromisoRendimiento(v):''}
 ${!p&&v.corte?`<fieldset class="stack"><legend>Material crítico · opcional</legend>
 ${campo('material','Material y cantidad requerida','','text','maxlength="120"')}
 ${campo('necesidad','Fecha necesaria en obra','','date','')}
 <label><input type="checkbox" name="pedido_confirmado"> Pedido confirmado al emitir</label></fieldset>`:''}
 ${decisionAgente(v)}
 ${campo('evidencia','Respaldo','','text','required minlength="3" maxlength="300"')}
 <button class="primary">${p?'Registrar resultado':'Guardar compromiso'}</button></form></details>`;
}
function mostrarAgentes(){
 const {o,v}=expediente,solo=o.archivada||datos.yo.rol==='lector';
 const p=o.partidas.find(x=>x.codigo===v.partida);
 pantalla(`<div class="between title"><div><div class="over">Obra ${o.id} · v${o.revision} · ${esc(o.nombre)}</div>
 <h1>Controller de obra</h1></div><div class="line">${boton('obra:'+o.id,'Ficha de obra')}${boton('obras','Mis obras')}</div></div>
 <section class="card between alcance"><label>Partida activa<select id="frente">${o.partidas.map(x=>`<option value="${esc(x.codigo)}" ${p.codigo===x.codigo?'selected':''}>${esc(x.codigo+' · '+x.actividad)}</option>`).join('')}</select></label>
 <div><small>Avance validado</small><b>${p.avance} / ${p.cantidad} ${esc(p.unidad)}</b></div>
 <div><small>Fin programado</small><b>${p.fin}</b></div>
 <div><small>Memoria del frente</small><span class="tag ${v.pendientes?'warn':''}">${v.pendientes?'GRAIL · '+v.pendientes+' pendientes':'GRAIL · Verificada'}</span></div>
 <button type="button" id="sincronizar" class="small">Actualizar</button></section>
 <div class="split sp agentes"><div class="stack">
 ${v.tareas.map(t=>tareaObra(t,null,solo)).join('')}
 ${solicitudesObra(v,solo)}
 ${seguimientoAgente(v,solo)}
 <section class="card stack"><div class="between"><h2>Investigación automática</h2><span class="tag ${v.alertas.length?'warn':''}">${v.alertas.length} alertas</span></div>
 ${v.alertas.map(a=>`<div class="notice warn"><b>${esc(v.roles[a.rol])}</b><p>${esc(a.detalle)}</p><p>${esc(a.paso)}</p></div>`).join('')||'<p>Sin alertas con la evidencia disponible.</p>'}
 ${v.abierta?`<p>Compromiso de ${esc(v.abierta.responsable)} para ${v.abierta.datos.meta}</p>`:''}</section>
 <section class="card stack"><h2>Chat de la partida</h2><small>Historial privado · últimos 20 turnos de esta partida</small>
 <div id="turnos">${v.chat.map(t=>turnoAgente(t,v.roles)).join('')||'<p class="muted">Consulta el plazo, el avance, los costos o los respaldos de suministro.</p>'}</div>
 ${solo?'<small>Solo lectura</small>':`<form class="stack" data-agente="chat">
 <small>Preguntas ${v.corte?`del corte ${esc(v.corte)}`:'de la partida'} · v${v.revision}</small>
 ${v.sugerencias.map(q=>`<button type="button" class="preguntaPartida">${esc(q)}</button>`).join('')||'<small>Agrega avance, costos o fechas para obtener sugerencias.</small>'}
 <label>Pregunta al Controller<textarea name="pregunta" rows="2" minlength="2" maxlength="500" required placeholder="¿Qué pone en riesgo el término de esta partida?"></textarea></label>
 ${v.proveedores.length?`<label><input name="consentimiento" type="checkbox" required> Autorizo enviar la pregunta, hasta cuatro turnos anteriores, indicadores, simulaciones y resúmenes de memoria de esta obra a ${esc(v.proveedores[0].modelo)} en hasta siete llamadas.</label>
 <button class="primary">Investigar</button>`:'<small>Sin proveedor de IA. Puedes revisar la memoria y los gemelos.</small>'}
 </form>`}</section></div>
 <aside class="stack">${indiceAgente(v.indice)}${costoAgente(v,p,solo)}${abastecimientoAgente(v,solo)}${productividadAgente(v,p,solo)}${validacionPlazo(v.indice.validacion)}${coberturaAgente(v.muestras)}<section class="card stack"><h2>Gemelos digitales</h2>
 ${Object.entries(v.gemelos).map(([k,d])=>`<div><b>${esc(v.roles[k])}</b><p>${esc(d)}</p></div>`).join('')}</section>
 ${solo?'':documentosAgente(v)+promesaAgente(v)}
 ${historialIntervenciones(v.intervenciones)}
 <section class="card"><h2>Evidencia compartida</h2>${v.registros.map(registroAgente).join('')}</section></aside></div>`);
 const especialidad=$('[name=especialidad]');
 if(especialidad){
  especialidad.onchange=()=>{
   const campos=$('#metasRendimiento');
   campos.hidden=!especialidad.value;
   campos.querySelectorAll('input').forEach(x=>x.disabled=campos.hidden);
  };
  especialidad.onchange();
 }
 const tipo=$('[data-agente=promesa] [name=tipo]');
 if(tipo)tipo.onchange=()=>{
  const medida=$('#opcionMedida');
  medida.hidden=!tipo.value;
  medida.querySelectorAll('input').forEach(x=>{x.disabled=!tipo.value;x.required=!!tipo.value});
 };
 if(tipo)tipo.onchange();
 const acta=$('[data-agente=acta]');
 if(acta){
  const limpiar=()=>{$('#propuestas').replaceChildren();delete acta.dataset.token};
  acta.elements.corte.onchange=acta.elements.archivo.onchange=limpiar;
  acta.elements.autorizaActa.onchange=()=>{
   $('#extraerObra').disabled=!acta.elements.autorizaActa.checked;
  };
  $('#extraerObra').onclick=()=>{if(acta.reportValidity())ejecutar(()=>enviarAgente(acta,true))};
 }
 document.querySelectorAll("#abastecimiento select").forEach(s=>s.onchange=()=>{
  const check=s.form.elements.total;
  check.checked=false;
  check.required=s.value==="disponible";
  check.parentElement.style.display=check.required?"":"none";
 });
 const selector=$('#frente');
 selector.onchange=()=>ejecutar(async()=>{
  const elegido=selector.value;selector.value=p.codigo;
  await abrirAgentes(o,elegido);
 });
 $('#sincronizar').onclick=()=>ejecutar(()=>abrirAgentes(o,p.codigo));
 document.querySelectorAll('.preguntaPartida').forEach(el=>el.onclick=()=>{
  const campo=el.form.elements.pregunta;
  campo.value=el.textContent;
  campo.focus();
 });
 $('#turnos').scrollTop=$('#turnos').scrollHeight;
}
async function enviarAgente(form,extraer=false){
 const {o,v}=expediente,boton=extraer?$('#extraerObra'):form.querySelector('button:not([type=button])'),texto=boton.textContent;
 const b=Object.fromEntries(new FormData(form));
 const accion=extraer?'extraer':form.dataset.agente;
 if(accion==='seguimiento'){
  b.flash=b.flash==='on';
  b.consentimiento=b.flash;
  b.ciclo_agente=b.flash;
  b.consultar_grail=b.flash;
  if(b.flash&&!confirm('¿Activar un ciclo diario de hasta cinco llamadas al servicio externo para priorizar alertas con antecedentes verificados de GRAIL de esta obra?'))return;
 }
 if(accion==='control'){b.decision=Number(form.dataset.decision);b.acta=Number(b.acta)}
 if(accion==='cerrar')b.caso=Number(form.dataset.caso);
 if(form.dataset.agente==='acta'){
  if(b.sustituye)b.sustituye=Number(b.sustituye);else delete b.sustituye;
  if(form.dataset.token&&!extraer){
   b.token=form.dataset.token;
   b.seleccion=new FormData(form).getAll('aceptar').map(Number);
  }
  if(b.archivo.size>2000000)throw Error('El documento supera 2 MB.');
  const archivo=b.archivo,lector=new FileReader();
  const url=await new Promise((ok,error)=>{
   lector.onload=()=>ok(lector.result);lector.onerror=()=>error(Error('No se pudo leer el archivo.'));
   lector.readAsDataURL(archivo);
  });
  b.archivo={nombre:archivo.name,base64:url.split(',')[1]};
 }
 if(accion==='chat'){
  b.consentimiento=b.consentimiento==='on';
  if(!b.consentimiento||!v.proveedores.length)return;
  b.proveedor=v.proveedores[0].id;
 }
 if(extraer)b.consentimiento=b.autorizaActa==='on';
 if(accion==='promesa'&&'humano_plazo' in b){
  if(b.humano_plazo==='')delete b.humano_plazo;else b.humano_plazo=Number(b.humano_plazo);
 }
 if(accion==='promesa'&&(b.material||b.necesidad||b.pedido_confirmado)){
  b.abastecimiento={material:b.material,necesidad:b.necesidad,pedido_confirmado:b.pedido_confirmado==='on'};
 }
 if(accion==='suministro'){b.promesa=Number(form.dataset.promesa);b.total=b.total==='on'}
 if(accion==='promesa'&&b.especialidad){
  b.productividad={tipo:b.especialidad,meta:b.objetivo,previo:b.previo};
 }
 if(accion==='productividad'){b.promesa=v.indice.productividad.pendiente.id;b.produccion=Number(b.produccion)}
 if(accion==='promesa'&&b.tipo){
  b.decision={tipo:b.tipo,costo_previsto:Number(b.costo_previsto),recomendacion:b.recomendacion,aprobada:b.aprobada==='on'};
 }
 if(accion==='costo_final'){b.real=Number(b.real);b.promesa=v.costo_pendiente.id}
 if(accion==='resultado'){
  b.promesa=v.abierta.id;
  if(v.abierta.datos.decision)b.ejecutada=b.ejecutada==='si';
 }
 const botones=[...form.querySelectorAll('button,input')];
 const previos=botones.map(x=>x.disabled);
 botones.forEach(x=>x.disabled=true);
 $('#frente').disabled=true;
 boton.textContent=extraer?'Extrayendo…':accion==='chat'?'Consultando fuentes…':'Registrando…';
 try{
  const resultado=await api('/agentes',{...b,accion,id:o.id,revision:o.revision,cursor:v.cursor,partida:v.partida});
  if(extraer){
   form.dataset.token=resultado.token;
   $('#propuestas').innerHTML=`<small>${resultado.propuestas.length} propuestas · ${resultado.descartados} descartadas. Marca los hechos respaldados. Al archivar se conserva el acta completa, los datos locales y la selección.</small>
    ${resultado.propuestas.map((h,i)=>`<label class="notice"><input name="aceptar" type="checkbox" value="${i}"> ${esc(h.campo)} · ${esc(h.valor)}<small>${esc(h.ref)} · ${esc(h.cita.origen)} · «${esc(h.cita.texto)}»</small></label>`).join('')}`;
   return;
  }
  expediente.v=resultado;
  mostrarAgentes();
  if(['acta','solicitud','resolucion'].includes(accion))$('#solicitudes')?.scrollIntoView({block:'center'});
  if(accion==='suministro')$('#abastecimiento').scrollIntoView({block:'center'});
  if(accion==='productividad')$('#indiceProductividad').scrollIntoView({block:'center'});
  if(accion==='costo_final')$('#indiceCosto').scrollIntoView({block:'center'});
  if(accion==='control')document.querySelector('[data-tarea="'+b.decision+'"]')?.scrollIntoView({block:'center'});
  if(accion==='chat')$('#turnos').scrollIntoView({block:'center'});
 }finally{
  botones.forEach((x,i)=>x.disabled=previos[i]);
  $('#frente').disabled=false;boton.textContent=texto;
  if(extraer){form.elements.autorizaActa.checked=false;boton.disabled=true}
 }
}

function costoAgente(v,p,solo){
 const i=v.indice.costo,pendiente=v.costo_pendiente;
 const cierre=v.registros.find(r=>r.tipo==='costo_final');
 const emision=pendiente||v.registros.find(r=>r.id===cierre?.datos.promesa);
 const c=emision?.datos.costo;
 const listo=pendiente&&v.corte>emision.datos.corte&&p.avance===p.cantidad&&!p.pendiente;
 const x=cierre?.datos;
 return `<section id="indiceCosto" class="card stack">
 <div class="between"><h2>Confiabilidad de costo</h2><span class="tag warn">Experimental</span></div>
 <small>${v.muestras.sintetico?'Simulación':'Cartera sin validación independiente'}</small>
 ${c?`<div><b>Promesa #${emision.id} · ${esc(emision.datos.corte)}</b>
 <p>Presupuesto de partida ${moneda(c.presupuesto)} · proyección al emitir ${moneda(c.previsto)}</p>
 <p>Probabilidad de cumplir el presupuesto · ${c.indice==null?'Sin estimación':c.indice+' %'}</p>
 <small>${esc(c.aviso?.replace(/modelo/i,'índice'))}</small></div>`:'<p>Registra una promesa con corte fechado y presupuesto positivo para fijar la estimación.</p>'}
 ${pendiente?listo&&!solo?`<form class="stack" data-agente="costo_final">
 <b>Verificación financiera · ${esc(v.corte)}</b>
 <p>Avance completo y saldo cero. Costo real en ficha · ${moneda(p.real)}</p>
 ${campo('real','Confirma el total del comprobante (CLP)','','number','min="0" step="1" required')}
 ${campo('evidencia','Folio o respaldo del costo final','','text','required minlength="3" maxlength="300"')}
 <div><button class="primary">Verificar costo final</button></div></form>`:
 '<p>Verificación pendiente. Se requiere un corte posterior, avance completo y saldo cero.</p>':''}
 ${x?`<div class="notice ${x.desvio>0?'warn':''}"><b>Promesa #${x.promesa} · ${esc(x.estado)}</b>
 <p>Final ${moneda(x.real)} frente a ${moneda(x.presupuesto)} · diferencia ${montoImpacto(x.desvio)}</p>
 <small>Corte ${esc(x.corte)} · ${esc(cierre.autor)} · ${esc(cierre.evidencia)}</small></div>`:''}
 <details><summary>Evaluación de la obra · ${i.verificadas} ${i.verificadas===1?"verificación":"verificaciones"}</summary>
 <p>${i.comparables} pronósticos comparables · frecuencia histórica ${i.historico==null?'sin datos':i.historico+' %'}</p>
 ${i.emitidos?`<p>Brier al emitir · índice ${i.emitidos.indice.brier} · frecuencia ${i.emitidos.frecuencia.brier}</p>`:''}
 ${i.aviso!==c?.aviso?`<small>${esc(i.aviso)}</small>`:""}
 ${i.brier!=null?`<p>Prueba temporal · ${i.entrenamiento} de entrenamiento y ${i.prueba} de prueba. Brier ${i.brier} frente a ${i.referencia}. Menor es mejor.</p>
 ${i.bandas.map(b=>`<small>${b.desde}–${b.desde+20} % · ${b.casos} casos · previsto ${b.prevista} % · observado ${b.observada} %</small>`).join('')}`:''}
 </details></section>`;
}
function validacionPlazo(v){
 const nombres={modelo:'Índice',frecuencia:'Frecuencia histórica',humano:'Pronóstico humano'};
 const cobertura=n=>v.cierres?`${n} de ${v.cierres} · ${Math.round(100*n/v.cierres)} %`:'Sin cierres';
 const filas=Object.entries(nombres).map(([k,nombre])=>`<div class="between"><b>${nombre}</b><span>${cobertura(v.cobertura[k])}</span></div>`).join('');
 const resultados=Object.entries(v.comparacion||{}).map(([k,r])=>`<details class="ledger">
 <summary>${nombres[k]} · Brier ${r.brier.toLocaleString('es-CL',{maximumFractionDigits:5})}</summary>
 ${r.bandas.map(b=>`<p>${b.desde}–${b.desde+20} % · ${b.casos} casos · previsto ${b.prevista} % · observado ${b.observada} %</p>`).join('')}</details>`).join('');
 return `<section class="card stack" id="validacionPlazo">
 <div class="between"><h2>Validación de plazo</h2><span class="tag warn">Experimental</span></div>
 <p>${esc(v.origen)} · ${v.cierres} ${v.cierres===1?'cierre':'cierres'} con respaldo entre cortes</p>
 <small>Cobertura al emitir</small>${filas}
 <div class="notice"><b>${v.comunes} ${v.comunes===1?'cierre comparable':'cierres comparables'}</b><p>${esc(v.aviso)}</p></div>
 ${resultados?'<small>Menor Brier indica menor error. Abre cada fuente para comparar las probabilidades con el cumplimiento observado en los mismos casos.</small>'+resultados:''}
 </section>`;
}
function indiceAgente(i){
 const e=i.emision;
 return `<section class="card stack"><h2>Confiabilidad del plazo</h2>
 <div class="between"><div><small>Cumplimiento histórico de la obra</small><strong class="big">${i.historico==null?'Sin historial':i.historico+' %'}</strong></div>
 <span>${i.cumplidas} de ${i.verificadas} verificadas</span></div>
 <div><b>Índice supervisado experimental · ${e?.indice!=null?e.indice+'/100':'Sin estimación'}</b>
 <p>${e?.indice!=null?'Estimación experimental fijada al emitir la promesa.':esc((e?.aviso||i.aviso).replace(/modelo/i,'índice'))}</p></div>
 <details><summary>Historial de entrenamiento</summary>
 <p>${i.elegibles} compromisos con variables de emisión</p>
 <small>${esc(i.aviso)}</small>
 ${i.prueba?`<p>Entrenamiento · ${i.entrenamiento} · Prueba temporal · ${i.prueba}</p>`:''}
 ${i.brier!=null?`<small>Error de Brier · índice ${i.brier} · referencia ${i.referencia}. Menor es mejor.</small>`:''}
 </details></section>`;
}
function seguimientoAgente(v,solo){
 const s=v.seguimiento, c=s.casos[0],d=c?.detalle;
 const foco=d?.alertas[d.prioridad];
 return `<section class="card stack"><div class="between"><h2>Seguimiento autónomo</h2>
 <span class="tag ${c?.estado==='abierto'?'warn':''}">${c?'Caso #'+c.id+' · '+esc(c.estado):s.actualizado?'Sin casos':'En espera'}</span></div>
 <small>${s.actualizado?'Última revisión · '+esc(s.actualizado)+' UTC · '+esc(s.estado.replace(/^Flash priorizó /,'Se priorizó ').replace('de Flash','del servicio externo')):'Las obras activas se revisan en segundo plano. Pulsa Actualizar para ver los resultados.'}</small>
 ${c?.estado==='abierto'?`<div><b>Prioridad · ${esc(v.roles[foco.rol])}</b>
 ${d.analisis?`<p>${esc(d.analisis.texto)}</p>${fuentesInforme(d.analisis)}`:''}
 <p>${esc(foco.detalle)}</p><p>${esc(foco.paso)}</p>
 <details><summary>Evidencia · ${Object.keys(d.fuentes).length} gemelos consultados</summary>
 ${Object.entries(d.fuentes).map(([k,x])=>`<p><b>${esc(v.roles[k])}</b> · ${esc(x)}</p>`).join('')}
 </details></div>
 ${solo?'':`<details><summary>Registrar revisión de jefatura</summary>
 <form data-agente="cerrar" data-caso="${c.id}" class="stack sp">${campo('evidencia','Conclusión y respaldo','','text','required minlength="5" maxlength="300"')}
 <button>Marcar caso revisado</button></form></details>`}`:''}
 ${c?.evidencia?`<p>${esc(c.autor)} · ${esc(c.evidencia)}</p>`:''}
 ${admin&&!solo?`<details><summary>Configuración de la obra · ${s.flash?'Servicio externo autorizado':'Solo local'}</summary>
 <form data-agente="seguimiento" class="stack sp">
 <label><input type="checkbox" name="flash" ${s.flash?'checked':''}> Autorizar el servicio externo para priorizar alertas automáticamente</label>
 <small>Un ciclo diario de hasta cinco llamadas por obra con un máximo de 16 alertas estructuradas y consultas a GRAIL. Las comprobaciones locales continúan sin autorización externa.</small>
 <button>Guardar configuración</button></form></details>`:''}
 </section>`;
}

function historialIntervenciones(h){
 if(!h || !h.cierres)return '';
 const tipos={refuerzo:'Refuerzo',suministro:'Suministro',secuencia:'Cambio de secuencia',mantener:'Mantener el plan'};
 const delta=(n,formato)=>n===null?'sin dato':(n>0?'+':'')+formato(n);
 const dias=n=>n+(Math.abs(n)===1?' día':' días');
 const fila=x=>`<details class="ledger"><summary>Promesa #${x.promesa} · ${x.cumplida?'Cumplida':'Incumplida'} · ${esc(x.verificacion)}</summary>
 <p>${esc(x.recomendacion)}</p>
 <small>Plan al ${esc(x.corte)} · ${esc(x.fin_base)} · ${moneda(x.costo_base)}</small>
 <p>Previsión aprobada · ${esc(x.fin_previsto)} · ${moneda(x.costo_previsto)}</p>
 <p>Aceptación · ${esc(x.fin_real||'Fecha sin confirmar')} · ${x.costo_real===null?'Costo abierto':moneda(x.costo_real)}</p>
 <small>Respecto al plan · ${delta(x.dias_vs_base,dias)} · ${delta(x.costo_vs_base,moneda)}</small>
 <p>Respecto a la previsión · ${delta(x.dias_vs_prevision,dias)} · ${delta(x.costo_vs_prevision,moneda)}</p>
 <p>Respaldo #${x.resultado} · ${esc(x.evidencia)}</p></details>`;
 return `<section class="card stack"><h2>Intervenciones de la partida</h2>
 <small>${h.sintetico?'Ensayo sintético':'Cartera'} · Cierres con cortes fechados · ${h.cierres}</small>
 ${h.grupos.map(g=>`<div><b>${esc(tipos[g.tipo])} · ${g.cumplidas} de ${g.n} en plazo</b>
 <p>${g.tasa===null?'Frecuencia pendiente':g.tasa+' % en plazo'} · Costos cerrados · ${g.costos}</p>
 ${g.mediana_desvio===null?'':'<p>Desvío mediano de costo frente a la previsión · '+delta(g.mediana_desvio,moneda)+'</p>'}
 ${g.casos.map(fila).join('')}</div>`).join('')}
 ${Object.entries(h.excluidas).map(([k,n])=>`<small>Excluidos · ${n} · ${esc(k)}</small>`).join('')}
 <small>Se requieren ${h.minimo} observaciones por indicador y alternativa para calcular porcentajes o medianas. Los valores positivos indican más tiempo o costo. Las diferencias observadas no demuestran causalidad.</small></section>`;
}
