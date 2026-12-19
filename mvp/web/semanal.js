'use strict';
const alternativas={
 recuperacion:['Recuperación de plazo','¿Se recupera la fecha cuando llegan los materiales?'],
 ruta:['Cambio de ruta crítica','¿Dónde conviene intervenir esta semana?'],
 margen:['Pérdida de margen','¿Qué ocurre con la utilidad si se cumple el plazo?']
};
function opcionesSemanales(){
 return `<details class="card"><summary>Simular cuatro semanas de obra</summary>
 <p>Centro comunitario · Datos sintéticos. Cada elección crea una obra independiente con el mismo presupuesto y programa inicial.</p>
 <div class="three sp">${Object.entries(alternativas).map(([k,[nombre,pregunta]])=>
 `<div class="stack"><h2>${nombre}</h2><p>${pregunta}</p>${boton('iniciarSemana:'+k,'Crear ensayo','primary')}</div>`).join('')}</div></details>`;
}
function fechaCorta(d){return d.split('-').reverse().join('/')}
function resumenCorte(h,i,anterior,actual,oid){
 const variacion=h.utilidad-anterior.utilidad;
 const cambio=variacion===0?'Sin cambio de utilidad':(variacion>0?'+':'−')+moneda(Math.abs(variacion))+' de utilidad';
 const clave=a=>a.partida+' · '+a.rol;
 const previas=new Set((anterior.alertas||[]).map(clave));
 const activas=new Set(h.alertas.map(clave));
 const retiradas=[...previas].filter(k=>!activas.has(k));
 return `<details class="card" ${actual?'open':''}><summary>Semana ${i+1} · ${fechaCorta(h.fecha)} · ${h.alertas.length} alertas · ${h.atraso?h.atraso+' días de atraso':'En plazo'}</summary>
 <div class="cifras">${cifra('Avance valorizado',h.avance_pct+' %')}${cifra('Entrega',fechaCorta(h.entrega))}${cifra('Costo proyectado',moneda(h.costo))}${cifra('Utilidad',moneda(h.utilidad))}</div>
 <p><b>${cambio}</b> frente a ${i?'la semana anterior':'la línea base'}. Frente crítico antes de recepción · ${h.criticas.join(', ')}.</p>
 ${retiradas.length?`<p>Sin alerta en este corte · ${esc(retiradas.join(' / '))}</p>`:''}
 ${h.alertas.map(a=>`<div class="ledger"><b>${esc(clave(a))}</b> · ${previas.has(clave(a))?'Persiste':'Nueva'}
 <p>${esc(a.detalle)}</p><small>${esc(a.paso)}</small>
 ${actual?boton('frenteSemana:'+oid+':'+a.partida,'Investigar '+a.partida,'small'):''}</div>`).join('')}
 <details><summary>Ver CSV del corte</summary><pre style="overflow:auto">${esc(h.csv)}</pre></details></details>`;
}
async function verSemanas(o){
 const s=await api('/semanal',{accion:'ver',id:o.id});
 const n=s.historial.length+1;
 pantalla(`<div class="between title"><div><div class="over">Ensayo ${o.id} · Enero y febrero de 2030 · Datos sintéticos</div><h1>${esc(o.nombre)}</h1></div>
 ${boton('obras','Mis obras')}</div><div class="stack">
 <section class="card demo stack"><div class="between"><h2>${!s.vigente?'Programa modificado fuera del ensayo':s.siguiente?'Semana '+n+' · '+fechaCorta(s.siguiente):'Cuatro semanas completadas'}</h2>
 ${boton('frenteSemana:'+o.id+':'+(s.historial.at(-1)?.criticas[0]||'EST'),'Consultar Controller')}</div>
 <p>Meta contractual · 07/02/2030 · Utilidad inicial ${moneda(s.base.utilidad)}. Tras estructuras (EST), electricidad (ELE) y red sanitaria (SAN) quedan cuatro días de recepción (REC).</p>
 ${!s.vigente?'<p>El historial se conserva. Crea otro ensayo para volver a cargar cortes.</p>':s.siguiente?
 `<p>Selecciona el archivo semanal de tu equipo. Los ejemplos están en pruebas/cortes-semanales.</p><form id="corteSemanal" class="stack sp">
 <input type="hidden" name="ensayo" value="${o.id}"><input type="hidden" name="semana" value="${n}">
 <label>${s.escenario}-0${n}.example.csv<input type="file" name="archivo" accept=".csv" required></label>
 <button>Aplicar archivo y analizar</button></form>`:'<p>Vuelve a Mis obras para probar otra alternativa.</p>'}</section>
 ${s.cortes.length?`<section class="card"><h2>Evolución por fecha de corte</h2>${evolucionCortes(s.cortes)}</section>`:''}
 ${s.historial.map((h,i)=>resumenCorte(h,i,s.historial[i-1]||s.base,i===n-2,o.id)).reverse().join('')}
 </div>`);
}
async function aplicarSemana(o,semana,csv){
 await api('/semanal',{accion:'cargar',id:o.id,revision:o.revision,semana,csv});
 await cargar();
 await verSemanas(datos.obras.find(x=>x.id===o.id));
}
async function subirSemana(fd){
 const f=fd.get('archivo');
 if(f.size>32000)throw Error('El archivo excede el tamaño de una plantilla semanal.');
 await aplicarSemana(datos.obras.find(x=>x.id===Number(fd.get('ensayo'))),Number(fd.get('semana')),await f.text());
}

function evolucionCortes(cortes){
 if(!cortes.length)return '<p>Sin cortes registrados. Al guardar la obra puedes indicar su fecha de corte.</p>';
 const num=n=>n.toLocaleString('es-CL',{maximumFractionDigits:2});
 const pct=n=>n==null?'Sin base':num(n)+' %';
 const importe=n=>n<0?'−'+moneda(-n):moneda(n);
 const diferencia=(n,unidad='',formato=num)=>{
  if(n==null)return '';
  const signo=n>0?'+':n<0?'−':'';
  return `<small>${signo}${formato(Math.abs(n))}${unidad}</small>`;
 };
 const filas=cortes.map(c=>{
  const d=c.cambio||{};
  const movimiento=[...(d.entran||[]).map(k=>'Entra '+k),...(d.salen||[]).map(k=>'Sale '+k)];
  return `<tr><td><b>${fechaCorta(c.fecha)}</b><small>v${c.revision}</small></td>
  <td>${pct(c.avance)}${diferencia(d.avance,' pp')}</td>
  <td>${importe(c.costo)}${diferencia(d.costo,'',moneda)}</td>
  <td>${importe(c.utilidad)}${diferencia(d.utilidad,'',moneda)}</td>
  <td>${pct(c.margen)}${diferencia(d.margen,' pp')}</td>
  <td>${fechaCorta(c.entrega)}${diferencia(d.dias,Math.abs(d.dias)===1?' día':' días')}</td>
  <td>${esc(c.criticas.join(', ')||'—')}<small>${esc(movimiento.join(' · '))}</small></td></tr>`;
 }).join('');
 return `<div class="stack sp">
 <div class="between"><b>${cortes.length} ${cortes.length===1?'corte':'cortes'} · ${esc(cortes[0].origen)}</b>
 <small>Variación frente al corte anterior · pp = puntos porcentuales · CLP</small></div>
 <div class="scroll serieObra" tabindex="0" role="region" aria-label="Evolución por fecha de corte">
 <table><thead><tr><th>Corte</th><th>Avance</th><th>Costo proyectado</th><th>Utilidad</th><th>Margen</th><th>Entrega</th><th>Críticas</th></tr></thead>
 <tbody>${filas}</tbody></table></div>
 <section class="stack diagnosticos"><div class="between"><h3>Cambios entre cortes</h3><small>Controller · Análisis local</small></div>
 ${[...cortes].reverse().map(c=>diagnosticoCorte(c.analisis)).join('')}</section>
 <details><summary>Fuentes por revisión</summary>${cortes.map(c=>`<div class="ledger"><b>${fechaCorta(c.fecha)} · v${c.revision}</b>
 <p>${c.fuentes.map(f=>esc(f.partida||'Programa')+' #'+f.id+(f.grail?' · GRAIL verificada':' · Local')).join(' / ')||'Sin registros de memoria'}</p></div>`).join('')}</details></div>`;
}

function diagnosticoCorte(a){
 if(!a)return '<p>Diagnóstico pendiente</p>';
 const valor=(tipo,x)=>{
  if(tipo==='margen')return x.toLocaleString('es-CL')+' %';
  if(tipo==='plazo')return x+(x===1?' día de atraso':' días de atraso');
  if(tipo==='ruta')return x.join(', ')||'Ninguna';
  return fechaCorta(x);
 };
 const previo=a.desde?fechaCorta(a.desde)+' · v'+a.revision_anterior+' → ':'';
 return `<article class="parCortes">
 <div class="between"><b>${previo}${fechaCorta(a.fecha)} · v${a.revision}</b><small>Análisis #${a.id}</small></div>
 ${a.alertas.map(h=>{
  const mostrar=x=>esc(valor(h.tipo,x));
  return `<div class="senalCorte ${esc(h.estado)}">
  <div class="between"><strong>${esc(h.titulo)}</strong><b>${mostrar(h.antes)} → ${mostrar(h.despues)}</b></div>
  <p>${esc(h.motivo)}</p>
  ${h.seguidos>1?`<small>${h.seguidos} cambios consecutivos desde el ${fechaCorta(h.inicio)} · ${mostrar(h.base)} → ${mostrar(h.despues)}</small>`:''}</div>`;
 }).join('')}
 ${a.faltantes.map(x=>`<p class="muted">${esc(x)}</p>`).join('')}
 ${!a.faltantes.length&&!a.alertas.length?'<p class="muted">Sin cambios de margen, atraso o partidas críticas.</p>':''}</article>`;
}
