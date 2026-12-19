'use strict';
function fichaEjecutiva(o,primera){
 const a=o.principal;
 return `<article class="card stack ${primera?'prioritaria':''}">
 <div class="between"><div><div class="over">Obra ${o.id} · v${o.revision} ${primera?' · Atender primero':''}</div>
 <h2>${esc(o.nombre)}</h2></div><span class="tag ${a?'warn':''}">${a?esc(a.motivo):o.partidas?'Sin alertas pendientes en este foco':'Sin programa'}</span></div>
 <div class="line"><small>${o.entrega?'Entrega '+o.entrega+' · '+o.atraso+' días de atraso':'Faltan partidas'}</small>
 <small>Desvío de costo · ${o.desvio>0?'+':''}${moneda(o.desvio)}</small>
 <small>Plazo · ${o.verificadas?o.cumplidas+' de '+o.verificadas+' cumplidas':'Sin resultados verificados'}</small></div>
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
 const btn=$('#consultaEjecutiva button');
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
 <form class="card stack" id="consultaEjecutiva">
 ${campo('pregunta','Pregunta por intervenciones, plazos, costos, suministros o terreno',r.pregunta,'text','required minlength="3" maxlength="400"')}
 <div class="between">${r.flash?'<label><input name="flash" type="checkbox"> Autorizar a Flash por esta consulta · pregunta, alertas e indicadores de hasta 16 obras</label>':'<small>Análisis local de obras activas</small>'}
 <button class="primary">Investigar</button></div></form>
 <div class="card"><div class="over">${esc(r.foco)} · ${esc(r.modo)}</div>
 <h2>${!r.obras.length?'Sin obras activas asignadas':primera?'Comienza por '+esc(primera.nombre):'Sin intervenciones pendientes en este foco'}</h2>
 <p>${r.pendientes} de ${r.obras.length} obras con alertas pendientes. ${sinPrograma?sinPrograma+' sin programa para evaluar.':''}</p>
 <details><summary>Ejecución · ${r.obras.reduce((s,o)=>s+o.partidas,0)} partidas · ${r.llamadas.length} llamadas externas</summary>
 <p>Se comparan promesas vencidas, plazos críticos, sobrecostos y otras alertas. Se excluyen casos ya revisados sin cambios. Se muestra una intervención por obra. Flash puede elegir entre las primeras 16.</p>
 ${r.llamadas.map(l=>`<small>${esc(l.modelo)} · ${esc(l.tokens)} tokens · ${esc(l.id)}</small>`).join('')}</details></div>
 ${primera?fichaEjecutiva(primera,true):''}
 ${resto.length?`<div class="cols">${resto.map(o=>fichaEjecutiva(o,false)).join('')}</div>`:''}
 </div>`,'ejecutivo');
}
