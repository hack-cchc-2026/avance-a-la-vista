'use strict';
function fichaEjecutiva(o,primera){
 const a=o.principal;
 return `<article class="card stack ${primera?'prioritaria':''}">
 <div class="between"><div><div class="over">Obra ${o.id} · v${o.revision} ${primera?' · Atender primero':''}</div>
 <h2>${esc(o.nombre)}</h2></div><span class="tag ${a?'warn':''}">${a?esc(a.motivo):o.partidas?'Sin casos pendientes en este foco':'Sin programa'}</span></div>
 <div class="line"><small>${o.entrega?'Entrega '+o.entrega+' · '+o.atraso+' días de atraso':'Faltan partidas'}</small>
 <small>Desvío de costo · ${o.desvio>0?'+':''}${moneda(o.desvio)}</small>
 <small>Plazo · ${o.verificadas?o.cumplidas+' de '+o.verificadas+' cumplidas':'Sin resultados verificados'}</small></div>
 ${o.tareas.map(t=>tareaObra(t,o)).join('')}
 ${impactoEjecutivo(o)}
 ${o.tendencia?`<details class="resumenTendencia"><summary>Último corte · ${fechaCorta(o.tendencia.fecha)} · ${esc(o.tendencia.alertas.map(x=>x.titulo).join(' · ')|| (o.tendencia.faltantes.length?'Datos insuficientes':'Sin variaciones detectadas'))}</summary>
 ${diagnosticoCorte(o.tendencia,o)}</details>`:''}
 ${a?`<div><b>${esc(a.partida)} · ${esc(a.actividad)}</b><p>${esc(a.detalle)}</p></div>
 <div class="accionDueno"><div class="over">Intervención recomendada · ${esc(a.partida)}</div>
 <b>${esc(a.paso)}</b>
 ${a.verificar.map(t=>`<p>${esc(t)}</p>`).join('')}
 ${alternativaEjecutiva(o,a)}</div>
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
 pantalla(`<div class="between title"><div><div class="over">${r.sintetico?'Ensayos · Datos sintéticos':'Cartera operativa'} · ${r.fecha}</div><h1>Controller ejecutivo</h1></div>
 <div class="line">${r.otro_origen?boton(r.sintetico?'ejecutivo:cartera':'ejecutivo:ensayos',r.sintetico?'Ver cartera operativa':'Ver ensayos sintéticos'):''}
 ${boton(r.sintetico?'ejecutivo:ensayos':'ejecutivo:cartera','Actualizar cartera')}</div></div>
 <div class="stack">
 <form class="card stack" id="consultaEjecutiva" data-sintetico="${r.sintetico}" data-continuar="${r.continuar||''}">
 <div id="alcanceEjecutivo" ${r.continuar?'':'hidden'}><div class="between"><strong>${r.continuar?'Consulta #'+r.continuar+' · '+esc(r.obras[0].nombre):''}</strong>${boton('todaCartera','Preguntar por toda la cartera','small')}</div></div>
 <label>Filtrar por<select name="foco">${Object.entries(r.filtros).map(([k,v])=>`<option value="${esc(k)}" ${r.foco===v?'selected':''}>${esc(v)}</option>`).join('')}</select></label>
 ${r.flash?campo('pregunta','Pregunta opcional para el agente',r.analisis.texto?r.pregunta:'','text','minlength="3" maxlength="400"'):''}
 <div class="between">${r.flash?'<label><input name="flash" type="checkbox"> Autorizo enviar mi pregunta, indicadores y antecedentes verificados de GRAIL de hasta 16 obras al agente en hasta cinco llamadas. Sin pregunta se aplica solo el filtro.</label>':'<small>Indicadores de obras activas</small>'}
 <button class="primary">Investigar</button></div></form>
 ${memoriaEjecutiva(r)}
 <div class="card"><div class="over">${esc(r.foco)} · ${modoConsulta(r.modo)}</div>
 ${r.analisis.texto?`<p>${esc(r.analisis.texto)}</p>${fuentesInforme(r.analisis)}`:''}
 <h2>${!r.obras.length?'Sin obras activas asignadas':primera?'Comienza por '+esc(primera.nombre):r.pendientes?'Intervenciones pendientes':'Sin intervenciones pendientes en este foco'}</h2>
 <p>${r.pendientes} de ${r.obras.length} obras con alertas pendientes. ${sinPrograma?sinPrograma+' sin programa para evaluar.':''}</p>
 <details><summary>Ejecución · ${r.obras.reduce((s,o)=>s+o.partidas,0)} partidas · ${r.llamadas.length} llamadas externas</summary>
 <p>Se comparan promesas vencidas, plazos críticos, sobrecostos y otras alertas. Se excluyen casos ya revisados sin cambios. Se muestra una intervención por obra. El servicio externo puede elegir entre las primeras 16.</p>
 </details></div>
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
 ${fuentesInforme(t.analisis)}
 ${t.paso?`<p>${esc(t.paso)}</p>`:''}
 <div class="between"><small>${modoConsulta(t.modo)}${t.fuente?' · '+esc(t.partida)+' · Entrada #'+t.fuente:''}</small>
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
 if(f.elements.pregunta)f.elements.pregunta.value='';
 if(f.elements.flash)f.elements.flash.checked=false;
 (f.elements.pregunta||f.elements.foco).focus();
}

function montoImpacto(n){
 return (n<0?'−':n>0?'+':'')+moneda(Math.abs(n));
}
function plazoImpacto(n){
 if(!n)return 'Sin cambio de fecha';
 return Math.abs(n)+(Math.abs(n)===1?' día':' días')+(n<0?' antes':' después');
}
function impactoEjecutivo(o){
 if(!o.partidas)return '';
 const t=o.tendencia,x=o.impacto;
 const posterior=t&&o.revision!==t.revision?`<p>El último corte es v${t.revision}. La ficha vigente v${o.revision} tiene cambios posteriores.</p>`:'';
 if(!x)return `<small>Utilidad proyectada · ${moneda(o.utilidad)}. Se necesitan dos cortes para medir el cambio.</small>${posterior}`;
 const a=x.antes,b=x.despues;
 return `<div class="impactoDueno">
 <div class="over">Cambio calculado en la obra · ${fechaCorta(t.desde)} → ${fechaCorta(t.fecha)}</div>
 <div class="cols">
 <div><strong>${montoImpacto(x.utilidad)}</strong> de utilidad proyectada<small>${moneda(a.utilidad)} → ${moneda(b.utilidad)}</small></div>
 <div><strong>${plazoImpacto(x.dias)}</strong><small>Entrega · ${fechaCorta(a.entrega)} → ${fechaCorta(b.entrega)}</small></div></div>
 <small>Variación de venta ${montoImpacto(x.venta)} · variación de costo ${montoImpacto(x.costo)}. El cambio corresponde a toda la obra.</small>
 ${a.termino!==b.termino?`<p>Cambió la meta contractual de ${fechaCorta(a.termino)} a ${fechaCorta(b.termino)}. El cambio de atraso por sí solo no acredita una recuperación.</p>`:''}
 ${posterior}</div>`;
}

function alternativaEjecutiva(o,a){
 const p=a.alternativa;
 if(o.tareas.some(t=>t.partida===a.partida&&!t.cierre))return '<small>Hay una tarea abierta en esta partida. Revisa su acta antes de aprobar otra intervención.</small>';
 if(!p.saldo)return '<p>Partida terminada. Verifica el costo real y el acta de recepción antes de cerrar el caso.</p>';
 return `<details class="alternativasDueno"><summary>Comparar alternativas · ${a.caso?'Caso #'+a.caso:'Entrada #'+a.fuente} · ${esc(a.partida)}</summary>
 <p><b>Mantener el plan · v${o.revision}</b></p>
 <p>Utilidad ${moneda(o.utilidad)} · entrega ${fechaCorta(o.entrega)} · ${o.atraso} días de atraso.</p>
 <small>Saldo de costo ${moneda(p.pendiente)} · holgura de la partida ${p.holgura} días.</small>
 <form class="simularFrente stack" data-obra="${o.id}" data-revision="${o.revision}" data-partida="${esc(a.partida)}" data-fuente="${a.fuente}" data-caso="${a.caso||''}">
 <b>Simular una intervención</b>
 <div class="cols">${campo('reducir','Días a recortar en '+esc(a.partida),0,'number','required min="0" max="'+p.maximo+'" step="1" '+(p.maximo?'':'readonly'))}
 ${campo('pendiente','Nuevo costo pendiente total (CLP)',p.pendiente,'number','required min="0" max="1000000000000" step="1"')}</div>
 <small>Supuestos · hasta ${p.maximo} días de reducción. Incluye el costo del refuerzo en el saldo. Se mantienen venta, gastos generales, costos reales y demás partidas.</small>
 <div><button class="primary">Simular impacto</button></div>
 <div class="resultadoImpacto" aria-live="polite"></div>
 </form></details>
 <small>La decisión requiere autorización humana. Simular no modifica la obra ni cierra el caso.</small>`;
}

document.addEventListener('input',e=>{
 const form=e.target.closest('.simularFrente');
 if(form){form.querySelector('.resultadoImpacto').replaceChildren();form.parentElement.querySelector('.aprobarDecision')?.remove()}
});
async function simularFrente(form){
 const d=form.dataset,destino=form.querySelector('.resultadoImpacto');
 const supuestos=()=>({reducir:form.elements.reducir.valueAsNumber,pendiente:form.elements.pendiente.valueAsNumber});
 const valores=supuestos();
 form.parentElement.querySelector('.aprobarDecision')?.remove();
 destino.textContent='Recalculando el programa…';
 try{
  const r=await api('/simular',{id:Number(d.obra),revision:Number(d.revision),partida:d.partida,fuente:Number(d.fuente),caso:Number(d.caso)||null,...valores});
  const hoy=supuestos();
  if(hoy.reducir!==r.reducir||hoy.pendiente!==r.pendiente)return;
  destino.innerHTML=`<div class="impactoDueno">
   <div class="over">Simulación · ${esc(r.partida)} · v${r.revision}</div>
   <div class="cols"><div><strong>${montoImpacto(r.utilidad)}</strong> de utilidad<small>Proyección ${moneda(r.proyeccion)}</small></div>
   <div><strong>${plazoImpacto(r.dias)}</strong><small>Entrega ${fechaCorta(r.entrega)} · ${r.atraso} días de atraso</small></div></div>
   ${r.nuevas.length?`<p>Partidas que quedan sin holgura · ${esc(r.nuevas.join(', '))}.</p>`:''}
   ${r.reducir> -r.dias&&r.dias<0?`<p>Recortar ${r.reducir} días en ${esc(r.partida)} adelantaría la obra solo ${-r.dias} día${r.dias===-1?'':'s'}. Revisa los frentes paralelos antes de autorizar el refuerzo.</p>`:''}
   ${r.reducir&&r.dias===0?'<p>Acortar esta partida no adelanta la entrega. Revisa los demás frentes críticos antes de comprometer recursos.</p>':''}
   <small>Resultado hipotético. No acredita ahorros ni incluye beneficios indirectos por adelantar la entrega.</small></div>`;
  prepararDecision(form,{...r,caso:Number(d.caso)||null});
 }catch(e){destino.textContent=e.message}
}

function prepararDecision(form,r){
 if(!admin)return;
 const panel=document.createElement('form');
 panel.className='aprobarDecision stack sp';
 panel.innerHTML=`<b>Autorizar intervención · ${esc(r.partida)}</b>
 <p>Variación de costo ${montoImpacto(r.costo)} · tope total de la partida ${moneda(r.tope)}.</p>
 ${campo('responsable','Responsable del control','','text','required minlength="2" maxlength="100"')}
 <div class="cols">${campo('meta','Meta acumulada ('+esc(r.unidad)+')',r.cantidad,'number','required step="1" min="'+(r.avance+1)+'" max="'+r.cantidad+'"')}
 ${campo('fecha','Fecha de control','','date','required min="'+r.desde+'"')}</div>
 <small>Avance actual ${r.avance} de ${r.cantidad}. El control requiere acta con avance y costo real acumulados.</small>
 <label><input type="checkbox" name="aprobar" required> Apruebo esta alternativa y su costo. Se creará una tarea sin modificar la ficha de obra.</label>
 <div><button class="primary">Aprobar y crear tarea</button></div>`;
 panel.simulacion=r;
 form.after(panel);
}
async function aprobarDecision(form){
 const r=form.simulacion,f=form.elements;
 const x=await api('/decision',{id:r.id,revision:r.revision,fuente:r.fuente,caso:r.caso,partida:r.partida,
  reducir:r.reducir,pendiente:r.pendiente,meta:f.meta.valueAsNumber,fecha:f.fecha.value,
  responsable:f.responsable.value,aprobar:f.aprobar.checked});
 await consultarCartera({});
 document.querySelector('[data-tarea="'+x.tarea+'"]')?.scrollIntoView({block:'center'});
}
function tareaObra(t,o,solo){
 const r=t.decision,d=r.datos,c=t.cierre,x=c?.datos;
 const estado=c?x.estado:t.actas.length?'Validación pendiente':'Acta pendiente';
 return `<section class="card stack" data-tarea="${r.id}">
 <div class="between"><b>Tarea #${r.id} · ${esc(d.partida)}</b><span class="tag ${x?.estado==='cumplida'?'':'warn'}">${estado}</span></div>
 <div><b>${esc(r.responsable)}</b> · ${d.meta} ${esc(d.unidad)} al ${fechaCorta(d.fecha)}
 <p>Recorte aprobado de ${d.reducir} días · variación de costo ${montoImpacto(d.costo)} · tope ${moneda(d.tope)}.</p>
 <small>Aprobó ${esc(r.autor)} · ${r.fecha} UTC · ${r.verificada?'GRAIL verificada':'GRAIL pendiente'}</small></div>
 ${t.corregida?'<p>El acta usada en el cierre fue sustituida. Valida nuevamente la tarea.</p>':''}
 ${c?`<div><b>Acta #${x.acta} · ${fechaCorta(x.fecha)}</b>
 <p>Avance ${x.avance} ${esc(d.unidad)} · costo real ${moneda(x.real)} · ${x.dias>0?x.dias+' días tarde':'en plazo'}.</p>
 <small>Validó ${esc(c.autor)} · ${c.fecha} UTC · ${c.verificada?'GRAIL verificada':'GRAIL pendiente'}</small></div>`:
 o?`<div><button data-accion="frente:${o.id}" data-revision="${o.revision}" data-partida="${esc(d.partida)}">Revisar tarea</button></div>`:
 !t.actas.length?`<p>Registra un acta posterior a la aprobación con ambas líneas, sin discrepancias abiertas. Ejemplo de formato</p>
 <div><code>${esc(d.partida)}. Avance validado ${d.meta} ${esc(d.unidad)}.</code><br><code>${esc(d.partida)}. Costo real ${d.tope} CLP.</code></div>`:
 solo?'':`<form class="stack" data-agente="control" data-decision="${r.id}">
 <label>Acta de control<select name="acta" required>${t.actas.map(a=>`<option value="${a.acta}">#${a.acta} · ${fechaCorta(a.fecha)} · ${a.avance} ${esc(d.unidad)} · ${moneda(a.real)}</option>`).join('')}</select></label>
 <small>Se comprobarán la meta, el plazo y el tope de costo. El resultado quedará registrado.</small>
 <div><button class="primary">Validar y cerrar tarea</button></div></form>`}</section>`;
}

function fuentesInforme(analisis){
 if(!analisis?.evidencias)return '';
 return `<details><summary>Fuentes del agente</summary>${Object.entries(analisis.evidencias).map(([ref,e])=>
   `<p><b>[${esc(ref)}] ${esc(e.clave)}</b> · ${esc(JSON.stringify(e))}</p>`).join('')}</details>`;
}
