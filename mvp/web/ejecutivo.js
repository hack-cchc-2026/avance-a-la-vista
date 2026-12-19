'use strict';
function fichaEjecutiva(o,primera){
 const a=o.principal;
 return `<article class="card stack ${primera?'prioritaria':''}">
 <div class="between"><div><div class="over">Obra ${o.id} · v${o.revision} ${primera?' · Atender primero':''}</div>
 <h2>${esc(o.nombre)}</h2></div><span class="tag ${a?'warn':''}">${a?esc(a.motivo):o.partidas?'Sin casos pendientes en este foco':'Sin programa'}</span></div>
 <div class="line"><small>${o.entrega?'Entrega '+o.entrega+' · '+o.atraso+' días de atraso':'Faltan partidas'}</small>
 <small>Desvío de costo · ${o.desvio>0?'+':''}${moneda(o.desvio)}</small>
 <small>Plazo · ${o.verificadas?o.cumplidas+' de '+o.verificadas+' cumplidas':'Sin resultados verificados'}</small></div>
 ${o.tendencia?`<details class="resumenTendencia"><summary>Último corte · ${fechaCorta(o.tendencia.fecha)} · ${esc(o.tendencia.alertas.map(x=>x.titulo).join(' · ')|| (o.tendencia.faltantes.length?'Datos insuficientes':'Sin variaciones detectadas'))}</summary>
 ${diagnosticoCorte(o.tendencia,o)}</details>`:''}
 ${a?`<div><b>${esc(a.partida)} · ${esc(a.actividad)}</b><p>${esc(a.detalle)}</p></div>
 <div class="ledger"><b>Siguiente acción</b><p>${esc(a.paso)}</p></div>
 <details><summary>Evidencia · ${Object.keys(a.gemelos).length} gemelos · ${a.caso?'Caso #'+a.caso:'Detección al consultar'}</summary>
 ${Object.entries(a.gemelos).map(([k,v])=>`<p><b>${esc(k)}</b> · ${esc(v)}</p>`).join('')}
 <small>Última entrada #${a.fuente} · ${a.grail?'Verificada en GRAIL':'Pendiente en GRAIL'}</small></details>
 <div class="between"><small>${o.alertas} ${o.alertas===1?'alerta':'alertas'} en este foco</small><button class="small primary" data-accion="frente:${o.id}" data-revision="${o.revision}" data-partida="${esc(a.partida)}">Investigar ${esc(a.partida)} →</button></div>`:
 `<div class="between"><small>${o.revisadas} partidas con revisión registrada</small><button class="small" data-accion="frente:${o.id}" data-revision="${o.revision}">Abrir obra</button></div>`}
 </article>`;
}
async function consultarCartera(b){
 const btn=$('#consultaEjecutiva button.primary');
 if(btn){btn.disabled=true;btn.textContent='Contrastando obras…'}
 let r;
 try{r=await api('/ejecutivo',b)}
 finally{if(btn){btn.disabled=false;btn.textContent='Investigar'}}
 const primera=r.obras.find(o=>o.id===r.prioridad);
 const resto=r.obras.filter(o=>o!==primera);
 const sinPrograma=r.obras.filter(o=>!o.partidas).length;
 pantalla(`<div class="between title"><div><div class="over">Cartera · ${r.fecha}</div><h1>Controller ejecutivo</h1></div>
 ${boton('ejecutivo','Actualizar cartera')}</div>
 <div class="stack">
 <form class="card stack" id="consultaEjecutiva" data-continuar="${r.continuar||''}">
 <div id="alcanceEjecutivo" ${r.continuar?'':'hidden'}><div class="between"><strong>${r.continuar?'Consulta #'+r.continuar+' · '+esc(r.obras[0].nombre):''}</strong>${boton('todaCartera','Preguntar por toda la cartera','small')}</div></div>
 ${campo('pregunta','Pregunta por intervenciones, plazos, costos, suministros o terreno',r.pregunta,'text','required minlength="3" maxlength="400"')}
 <div class="between">${r.flash?'<label><input name="flash" type="checkbox"> Autorizar a Flash por esta consulta · pregunta, alertas e indicadores de hasta 16 obras</label>':'<small>Análisis local de obras activas</small>'}
 <button class="primary">Investigar</button></div></form>
 ${memoriaEjecutiva(r)}
 <div class="card"><div class="over">${esc(r.foco)} · ${esc(r.modo)}</div>
 <h2>${!r.obras.length?'Sin obras activas asignadas':primera?'Comienza por '+esc(primera.nombre):'Sin intervenciones pendientes en este foco'}</h2>
 <p>${r.pendientes} de ${r.obras.length} obras con alertas pendientes. ${sinPrograma?sinPrograma+' sin programa para evaluar.':''}</p>
 <details><summary>Ejecución · ${r.obras.reduce((s,o)=>s+o.partidas,0)} partidas · ${r.llamadas.length} llamadas externas</summary>
 <p>Se comparan promesas vencidas, plazos críticos, sobrecostos y otras alertas. Se excluyen casos ya revisados sin cambios. Se muestra una intervención por obra. Flash puede elegir entre las primeras 16.</p>
 ${r.llamadas.map(l=>`<small>${esc(l.modelo)} · ${esc(l.tokens)} tokens · ${esc(l.id)}</small>`).join('')}</details></div>
 ${primera?fichaEjecutiva(primera,true):''}
 ${resto.length?`<div class="cols">${resto.map(o=>fichaEjecutiva(o,false)).join('')}</div>`:''}
 </div>`,'ejecutivo');
 const panel=$('#evolucionCartera');
 if(panel){
  const selector=$('#obraCorte'),destino=$('#serieCartera');
  let solicitud=0;
  async function cargarSerie(){
   const numero=++solicitud;
   const o=r.obras[selector.selectedIndex];
   destino.textContent='Consultando cortes…';
   try{
    const serie=await api('/evolucion',{id:o.id,revision:o.revision});
    if(numero===solicitud)destino.innerHTML=evolucionCortes(serie.cortes,o);
   }catch(e){if(numero===solicitud)destino.textContent=e.message}
  }
  panel.ontoggle=()=>{if(panel.open)cargarSerie()};
  selector.onchange=cargarSerie;
 }
 const dia=$('#diaCartera');
 if(dia)dia.onchange=()=>{$('#detalleDia').innerHTML=mostrarDia(r.diarios[Number(dia.value)])};
}

function memoriaEjecutiva(r){
 const turnos=r.historial.map(t=>`<article class="ledger">
 <small>#${t.id} · ${esc(t.fecha)} UTC · ${esc(t.foco)}${t.origen?' · Sigue a #'+t.origen:''}</small>
 <b>${esc(t.pregunta)}</b>
 <p>${t.nombre?esc(t.nombre)+' · ':''}${esc(t.respuesta)}</p>
 ${t.paso?`<p>${esc(t.paso)}</p>`:''}
 <div class="between"><small>${esc(t.modo)}${t.fuente?' · '+esc(t.partida)+' · Entrada #'+t.fuente:''}</small>
 ${t.obra?`<button class="small" data-accion="retomar:${t.id}" data-obra="${esc(t.nombre)}">Continuar en esta obra</button>`:''}</div>
 </article>`).join('');
 return `<div class="stack">
 <details class="card" id="memoriaCartera"><summary>Historial privado · ${r.historial.length} de 20 consultas</summary>
 ${turnos?`<div class="stack sp">${turnos}${boton('borrarConsultas','Borrar mi historial','small')}</div>`:'<p>Al investigar se guardará tu pregunta y un resumen de la respuesta.</p>'}</details>
 ${r.obras.length?`<details class="card" id="evolucionCartera"><summary>Evolución por fecha de corte</summary>
 <label class="sp">Obra<select id="obraCorte">${r.obras.map(o=>`<option value="${o.id}" ${o.id===r.prioridad?'selected':''}>${esc(o.nombre)} · #${o.id}</option>`).join('')}</select></label>
 <div id="serieCartera" aria-live="polite"></div></details>`:''}
 <details class="card" id="informesCartera"><summary>Informes diarios · ${r.diarios.length} ${r.diarios.length===1?'día disponible':'días disponibles'}</summary>
 <p>Resumen general de las obras de esta vista. Cada cierre se compara con el último día registrado de la misma obra.</p>
 ${r.diarios.length?`<label>Fecha del informe<select id="diaCartera">${r.diarios.map((d,i)=>`<option value="${i}">${d.dia} · ${d.pendientes} de ${d.obras.length} con alertas</option>`).join('')}</select></label>
 <div id="detalleDia" aria-live="polite">${mostrarDia(r.diarios[0])}</div>`:'<p>Sin cortes disponibles. Actualiza la cartera después del ciclo automático.</p>'}</details></div>`;
}
function mostrarDia(d){
 const delta=(n,importe=false)=>(n>0?'+':'')+(importe?moneda(n):n);
 return d.obras.map(o=>`<div class="ledger">
 <div class="between"><b>${esc(o.nombre)} · v${o.revision}</b><small>${esc(o.actualizado)} UTC</small></div>
 <p>${o.alertas} ${o.alertas===1?'alerta':'alertas'} · ${o.atraso} días de atraso · Desvío ${moneda(o.desvio)}</p>
 ${o.cambio?`<small>Desde ${o.desde} · Alertas ${delta(o.cambio.alertas)} · Atraso ${delta(o.cambio.atraso)} días · Desvío ${delta(o.cambio.desvio,true)}</small>`:'<small>Primer corte disponible</small>'}
 ${o.principal?`<p><b>${esc(o.principal.partida)} · ${esc(o.principal.motivo)}</b> · Entrada #${o.principal.fuente}</p><p>${esc(o.principal.detalle)} ${esc(o.principal.paso)}</p>`:!o.partidas?'<p>Sin programa</p>':''}
 </div>`).join('');
}
function retomarConsulta(id,nombre){
 const f=$('#consultaEjecutiva');
 f.dataset.continuar=id||'';
 $('#alcanceEjecutivo').hidden=!id;
 $('#alcanceEjecutivo strong').textContent=id?'Consulta #'+id+' · '+nombre:'';
 f.elements.pregunta.value='';
 if(f.elements.flash)f.elements.flash.checked=false;
 f.elements.pregunta.focus();
}
