'use strict';
const $=q=>document.querySelector(q), num=(n,d=0)=>n==null?'Auto':Number(n).toLocaleString('es-CL',{minimumFractionDigits:d,maximumFractionDigits:d}),
money=n=>n==null?'—':(n<0?'−':'')+'$'+num(Math.abs(n)),diff=n=>(n>0?'+':'')+money(n),
date=s=>s?new Date(s+'T12:00:00').toLocaleDateString('es-CL',{day:'numeric',month:'short'}).replaceAll('.',''):'—',
esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;'),
tag=(s,a=false)=>`<span class="tag ${a?'warn':''}">${s}</span>`,
row=(a,b)=>`<div class="row"><span>${a}</span><b>${b}</b></div>`,
card=(t,v,n,d='')=>`<div class="card stat ${d}"><div class="over">${t}</div><strong class="big">${v}</strong><small>${n}</small></div>`,
title=(t,action='')=>`<div class="between title"><div><div class="over">${c.obra} &nbsp; / &nbsp; Corte simulado · 15 abr 2030</div><h1>${t}</h1></div>${action}</div>`,
btn=(k,name,cls='')=>`<button class="${cls}" data-go="${k}">${name}</button>`,
links=p=>['xlsx','csv'].map(f=>`<a class="btn small" download href="/api/plantilla?partida=${p}&formato=${f}">↓ ${f.toUpperCase()}</a>`).join(' '),
mk=(k,n)=>`<button class="mini" data-p="${k}">${n||k}</button>`,
grupo=()=>`<div class="actions"><span class="muted">P165 · personas</span>${[6,8,12].map(n=>`<button data-n="${n}" class="${n===s.personas?'active':''}" ${s.decision?'disabled':''}>${n}</button>`).join('')}</div>`,
gap=n=>n===0?'A tiempo':n+' día'+(n===1?'':'s')+' de atraso',
label={avance:'Avance',etc_clp:'Costo pendiente',ac_clp:'Costo real',dias_restantes:'Duración restante'},
pages={chat:'Chat',obra:'Obra',archivo:'Archivo',resumen:'Resumen',controller:'Controller',gemelos:'Gemelos',partidas:'Partidas',importar:'Importar',escenarios:'Decisión',promesas:'Promesas',registro:'Bitácora'};
let data,c,s,tab=paginaActual(),sel='P165',find='',filter='todas',files=[],prev=null,stress=null,busy=false,rol='consulta',motivo='',timer;
function aviso(x,warning=false){
 clearTimeout(timer);$('#ms').innerHTML=x?`<div class="notice ${warning?'warn':''}">${esc(x)}</div>`:'';
 if(x)timer=setTimeout(()=>aviso(''),8500);
}
async function api(path,body){
 const opt=body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({version:data.version,...body})}:{};
 const r=await fetch('/api/'+path,opt);
 if(r.status===413)throw Error('El lote excede el límite de tamaño.');
 if(r.status===401){location.replace('/');throw Error('Inicia sesión.')}
 const res=await r.json();
 if(!r.ok){
  if(r.status===409){motivo='';rol='consulta';await cargar()}
  throw Error(res.error||'Revisa los datos.');
 }
 return res;
}
async function cargar(res){
 data=res||await api('estado');s=data.estado;c=data.calculo;prev=null;stress=null;render();
}
async function action(accion,args={}){
 const res=await api('accion',{accion,...args});
 if(accion==='reiniciar'){sel='P165';find='';filter='todas';files=[];rol='consulta';motivo='';tab=tab==='promesas'?'promesas':'chat'}
 if(accion==='dotacion')motivo='';
 await cargar(res);
 aviso(res.repetida && res.recibo
  ? 'Decisión recuperada · '+(res.recibo.tarea_id||res.recibo.propuesta_id)+' · Sin duplicar el registro'
  : data.historial[0].tipo+' · versión '+data.version);
}
const lecturaDemo=document.body.dataset.rol==='lector';
if(lecturaDemo){
 for(const k of ['chat','controller','importar','promesas','escenarios'])delete pages[k];
 tab=paginaActual();
 $('#reset').hidden=true;
 $('#reset').nextElementSibling.hidden=true;
}
function paginaActual(){
 const key=location.hash.slice(1);
 return Object.hasOwn(pages,key)?key:(document.body.dataset.rol==='lector'?'resumen':'chat');
}
function go(key){
 if(!Object.hasOwn(pages,key))return;
 if(key!==paginaActual())history.pushState(null,'','#'+key);
 tab=key;aviso('');render();window.scrollTo(0,0);
}
window.addEventListener('hashchange',()=>{
 const key=paginaActual();
 if(!data){tab=key;return}
 if(tab!==key)go(key);
});
function render(){
 if(tab!==paginaActual())history.replaceState(null,'','#'+tab);
 $('#nav').innerHTML=Object.entries(pages).map(([k,v])=>btn(k,v+(k==='partidas'?' · '+c.partidas.length:''),k===tab?'on':'')).join('');
 $('#v').textContent=(lecturaDemo?'Solo lectura · ':'')+'Ensayo '+s.ronda+' · v'+data.version;
 $('#content').innerHTML=({resumen,chat,obra,archivo,controller,gemelos,partidas,importar,escenarios,promesas,registro})[tab]();
 if(tab==='obra')prepararObra()
 if(tab==='chat')prepararChat()
 if(tab==='archivo')leerArchivo($('#documentos'))
 if(tab==='controller'){prepararController();prepararCaso();prepararAutonomia()}
 if(tab==='gemelos')prepararGemelos();
 if(tab==='promesas')prepararPromesa();
 if(tab==='registro')leerMemoria($('#memoria'));
 if(tab==='partidas'){listado();$('#buscar').oninput=e=>{find=e.target.value;listado()};$('#filtro').onchange=e=>{filter=e.target.value;listado()}}
 if(tab==='importar'&&$('#archivos')){
  $('#archivos').onchange=e=>elegir(e.target.files);
  const box=$('.drop');box.ondragover=e=>{e.preventDefault();box.classList.add('hover')};box.ondragleave=()=>box.classList.remove('hover');
  box.ondrop=e=>{e.preventDefault();e.stopPropagation();elegir(e.dataTransfer.files)};
 }
 if($('#motivo'))$('#motivo').oninput=e=>motivo=e.target.value;
}
function curva(){
 const a=c.curva,series=[['pv_clp','Plan','%2353667a'],['ev_clp','Valor ganado','%23008778'],['ac_clp','Costo real','%23ca642e']].map(([k,v,h])=>[k,v,h.replace('%23','#')]);
 const x=t=>52+590*(Date.parse(t)-Date.parse('2030-01-01'))/(Date.parse('2030-08-31')-Date.parse('2030-01-01'));
 const top=Math.ceil(Math.max(c.ac,c.ev,...a.map(t=>t.pv_clp))/4e8)*4e8,y=v=>217-v/top*192;
 return `<div class="between"><h2>Curva S</h2><span class="muted">Costos directos · millones de CLP</span></div>
 <div class="line compact muted">${series.map(([k,v,h])=>`<span><i class="dot" style="background:${h}"></i> ${v}</span>`).join('')}</div>
 <div class="scroll"><svg class="chart" viewBox="0 0 678 247" role="img" aria-label="Plan acumulado hasta agosto. Valor ganado y costo real hasta el corte.">
 ${[0,1,2,3,4].map(i=>`<path d="M52 ${y(top*i/4)}H650" stroke="#dfe8e8"/><text x="45" y="${y(top*i/4)+4}" font-size="12" fill="#496578" text-anchor="end">${num(top*i/4e6)}</text>`).join('')}
 <path d="M${x(c.corte)} 20V217" stroke="#648692" stroke-dasharray="4 4"/><text x="${x(c.corte)}" y="13" font-size="12" text-anchor="middle" fill="#2d5266">15 abr</text>
 ${series.map(([k,v,h])=>{
 const pts=a.filter(t=>t[k]!=null);
 return `<polyline fill="none" stroke-width="3" stroke="${h}" points="${pts.map(t=>x(t.fecha)+','+y(t[k])).join(' ')}"/>${pts.map(t=>`<circle r="4.3" cx="${x(t.fecha)}" cy="${y(t[k])}" stroke="white" stroke-width="1.3" fill="${h}"><title>${date(t.fecha)} · ${v} · ${money(t[k])}</title></circle>`).join('')}`
 }).join('')}
 ${a.filter(t=>t.fecha!==c.corte).map(t=>`<text x="${x(t.fecha)}" y="239" font-size="13" text-anchor="middle" fill="#526f7e">${date(t.fecha)}</text>`).join('')}</svg></div>
 <div class="between txt">${series.map(([k,v,h])=>`<div><small>${v}</small><b>${money(c[k.split('_')[0]])}</b></div>`).join('')}</div>
 <details class="sp"><summary>Ver los nueve cortes del plan</summary><div class="scroll"><table><tr><th>Fecha</th><th>Plan</th><th>Ganado</th><th>Real</th></tr>${a.map(r=>`<tr><td>${date(r.fecha)}</td>${series.map(([k])=>`<td>${money(r[k])}</td>`).join('')}</tr>`).join('')}</table></div></details>`
}
function ruta(){
 return `<section class="card"><div class="between"><h2>Ruta que fija la entrega</h2>${tag(gap(c.atraso),c.atraso>0)}</div><div class="rail">${c.ruta.map(t=>`<div class="step"><b>${t.id.startsWith('P')&&!t.id.startsWith('PRU')?mk(t.id):({FAB123:'Fabricación',PRU123:'Pruebas',RECEP:'Recepción'})[t.id]||t.id}</b><small>${date(t.desde)} – ${date(t.hasta)} · ${t.dias} d</small></div>`).join('')}</div><small class="sp">Calendario corrido · 203 actividades · 319 dependencias. ${c.criticas.length?'Partidas abiertas sin holgura · '+c.criticas.join(', '):'Revisa las actividades de recepción.'}</small></section>`
}
function resumen(){
 const best=c.escenarios.find(r=>r.id===c.optima),costos=c.partidas.slice().sort((a,b)=>b.desvio-a.desvio).filter(r=>r.desvio>0).slice(0,3);
 const caso=data.investigacion;
 const ult=data.historial.find(e=>e.tipo.startsWith('Importación')||e.tipo==='Nuevo ensayo');
 return title('Control de obra',grupo())+`<div class="stack">
 ${s.decision?`<div class="notice">${s.decision.resultado==='aprobar'?'Propuesta aprobada · ADM-01 · '+(s.control?'Acta de '+s.control.avance+' m²':s.reloj==='sin_acta'?'Alerta sin acta':'Meta '+s.decision.meta+' m²'):'Propuesta rechazada'} &nbsp; ${btn('escenarios','Ver decisión','small')}</div>`:''}
 <div class="grid">
 ${card('Utilidad proyectada',money(c.utilidad),num(c.conservada,1)+' % de la utilidad inicial','dark')}
 ${card('Margen de obra',num(c.margen,2)+' %','Venta neta '+money(c.venta))}
 ${card('Entrega estimada',date(c.entrega)+' '+c.entrega.slice(0,4),gap(c.atraso)+' · Meta 31 ago')}
 ${card('Costo al término',money(c.costo),'Medida y extensión '+money(c.extra))}
 </div>
 <section class="card"><div class="between"><b>Presupuesto con gastos generales · ${money(c.presupuesto)}</b><span>Índice de utilidad conservada · ${num(c.conservada,1)} / 100</span></div>
 <details id="fuentesCierre" class="sp"><summary>Origen de las cifras y alcance del ensayo</summary>
 <p>Fecha contractual · obras.example.csv, termino_plan. Entrega calculada con dependencias_cpm.csv y supuestos_ruta.csv.</p>
 <p>Dotación de P165 · ofertas_refuerzo.csv y supuestos_ruta.csv, RC-04 y RC-05. La dotación elegida y las respuestas de cada rol son simuladas.</p>
 <p>Costo proyectado · cierres_directos.example.csv, costos_por_terminar.csv, gastos generales, ofertas_refuerzo.csv y tarifas_extension.csv. Los cambios del ensayo se pueden revisar en Bitácora.</p>
 <p>OdinIA integra el cálculo de la ruta, la comparación, la decisión y el seguimiento sobre datos sintéticos. El historial Git documenta las contribuciones del equipo. La utilidad proyectada no acredita ahorro real.</p></details></section>
 <section class="card between alerta-caso"><div><div class="over">Controller · Investigación de H05 · ${esc(caso.fase)}</div>
 <h3>${esc(caso.recomendacion)}</h3>
 ${caso.tareas.length?`<small>${esc(caso.tareas[0].nombre)} · ${esc(caso.tareas[0].pregunta)}</small>`:''}</div>
 ${btn('controller','Ver investigación →','primary')}</section>
 ${ult?.detalle.impacto?`<div class="notice">Última carga · ${ult.detalle.filas.map(r=>r.id).join(', ')} &nbsp; | &nbsp; Utilidad ${diff(ult.detalle.impacto.utilidad)} · plazo ${ult.detalle.impacto.dias} d respecto al cierre anterior &nbsp; ${btn('registro','Ver cambios','small')}</div>`:''}
 <div class="split"><div class="card">${curva()}</div>
 <div class="card"><div class="between"><h2>Revisión del controller</h2>${tag(c.promesa,c.promesa!=='Respaldada')}</div>
 <h3 class="sp">${c.atraso?'La proyección supera el 31 de agosto.':'La proyección alcanza la fecha objetivo.'}</h3>
 <p class="txt">${c.dias?(c.optima!==c.id?'Con '+best.personas+' personas se conservarían '+money(best.utilidad-c.utilidad)+' adicionales frente a la selección actual.':'La opción '+best.id+' tiene el menor costo entre las dotaciones disponibles.'):'P165 terminada. La dotación ya no afecta el cierre.'} ${!c.criticas.includes('P165')?'Verifica el frente que ahora determina la entrega.':''}</p>
 <div class="sp">${btn('escenarios','Revisar alternativas →','primary')}</div><div class="sep"></div>
 <div class="between"><h3>Mayores sobrecostos previstos</h3>${btn('partidas','Ver todas','link')}</div>
 ${costos.map(r=>`<button class="task" data-p="${r.id}"><span class="between"><span>${r.id} · ${r.zona}</span><span class="bad">${diff(r.desvio)}</span></span><small>${r.nombre}</small></button>`).join('')}</div></div>
 ${ruta()}
 <div class="cols"><div class="card"><h2>Desempeño a la fecha</h2>${row('Variación de costo · EV − AC',money(c.cv))}${row('Variación de avance · EV − PV',money(c.sv))}${row('Índice de costo · CPI',num(c.cpi,3))}${row('Índice de avance · SPI',num(c.spi,3))}<small class="sp">Las brechas de valor ganado se expresan en pesos. Los días de atraso provienen de la red de precedencias.</small></div>
 <div class="card"><h2>Composición del costo</h2>${row('Real acumulado',money(c.ac))}${row('Pendiente estimado',money(c.etc))}${row('Gastos generales base',money(c.gg))}${row('Refuerzo + extensión',money(c.refuerzo)+' + '+money(c.extension))}${row('Costo final previsto',money(c.costo))}</div></div></div>`
}

function partidas(){
 const r=c.partidas.find(i=>i.id===sel),un=r.unidad.replace('m2','m²');
 return title('Partidas de obra',`<div class="actions">Plantilla completa ${links('todas')}</div>`)+`<div class="split">
 <section class="card"><div class="between"><input type="search" placeholder="Código, actividad o zona" id="buscar" value="${esc(find)}"><select aria-label="Filtrar partidas" id="filtro">${Object.entries({todas:'Todas',parcial:'En ejecución',ruta:'Sin holgura',mod:'Modificadas',cost:'Con sobrecosto'}).map(([k,t])=>`<option value="${k}" ${k===filter?'selected':''}>${t}</option>`).join('')}</select></div><p class="muted compact" id="num"></p><div class="scroll" id="lista"></div></section>
 <article class="card"><div class="between"><span class="code">${r.id} · ${r.zona} · ${r.equipo}</span>${tag(r.critica?'Crítica':r.duracion?'Abierta':'Terminada',r.critica)}</div>
 <h2 class="sp">${r.nombre}</h2>
 ${row('Validado / plan al corte',r.avance+' / '+r.plan+' '+un)}${row('Cantidad total',r.total+' '+un)}
 ${row('Valor ganado',money(r.ev))}${row('Costo acumulado',money(r.ac))}${row('Costo por terminar',money(r.etc))}${row('Costo final directo',money(r.eac))}${row('Desvío vs. presupuesto',diff(r.desvio))}
 ${row('Fin estimado',date(r.proyectado)+' · '+r.proyectado.slice(0,4))}${row('Duración pendiente',r.duracion+' d'+(r.dias?' · informada':''))}${row('Holgura',r.duracion?r.holgura+' d':'—')}
 <details ${r.modificado?'open':''}><summary>Origen y dependencias</summary>
 <p class="txt">Cierre base · ${r.cierre} · ${r.evidencia||'Sin acta de avance'}</p>
 ${Object.entries(r.fuentes||{}).map(([k,v])=>`<p class="txt">${k} · ${esc(v.archivo)} · fila ${v.fila} · ${esc(v.respaldo)}</p>`).join('')}
 <p class="txt">Predecesoras · ${r.predecesoras.join(', ')||'—'}<br>Sucesoras · ${r.sucesoras.join(', ')||'—'}</p></details>
 <div class="notice sp"><b>Pregunta de control</b><p>${r.critica?'¿Qué recurso o entrega permite acortar esta actividad? Compara el costo de la medida con la extensión que se puede evitar.':!r.duracion?'¿El costo de cierre coincide con las facturas y los consumos conciliados?':r.desvio>0?'¿Qué parte del sobrecosto está comprometida y qué parte se puede evitar?':'¿Hay restricciones que puedan consumir los '+r.holgura+' días de holgura?'}</p></div>
 ${s.decision?'':formulario(r)}
 <div class="notice sp"><b>Editar con Excel o CSV · ${r.id}</b><p>Edita los valores y carga tu archivo en Importar.</p><div class="actions sp">${links(sel)} ${btn('importar','Importar','small primary')}</div></div>
 </article></div>`
}
function listado(){
 const rows=c.partidas.filter(r=>[r.id,r.nombre,r.zona].join(' ').toLowerCase().includes(find.trim().toLowerCase())&&({todas:true,parcial:r.avance>0&&r.avance<r.total,ruta:r.critica,mod:r.modificado,cost:r.desvio>0})[filter]);
 $('#num').textContent=rows.length+' de '+c.partidas.length+' partidas · elige una fila para ver el detalle';
 $('#lista').innerHTML=`<table><thead><tr><th>Partida</th><th>Actividad</th><th>Avance</th><th class="right">Desvío final</th></tr></thead><tbody>${rows.map(r=>`<tr data-p="${r.id}" class="selectable ${r.id===sel?'selected':''}"><td>${mk(r.id)}</td><td>${r.nombre}<small>${r.zona} ${r.critica?' · Crítica':''} ${r.modificado?' · Editada':''}</small></td><td>${num(100*r.avance/r.total,1)} %</td><td class="right ${r.desvio>0?'bad':'green'}">${diff(r.desvio)}</td></tr>`).join('')}</tbody></table>`+(rows.length?'':'<p>Modifica la búsqueda o el filtro.</p>')
}
const samples=[['01_avance.csv','P160 · nueva medición de avance'],['02_costo.xlsx','P138 · cambio de costo pendiente'],['03_plazo.csv','P123 · nueva duración de montaje'],['04_ruta.xlsx','P040 · restricción extrema de frente'],['05_cierre.xlsx','P160, P138 y P123 · cierre combinado'],['06_recuperar.xlsx','P123 · oferta para recuperar cuatro días'],['99_errores.csv','Una fila válida y cuatro errores']];
function impacto(d){
 const a=d.antes,b=d.despues;
 const value=k=>['entrega','optima','criticas'].includes(k)?(v=>Array.isArray(v)?v.join(' · '):v):money;
 return `<div class="notice ${d.utilidad<0?'warn':''}"><b>Utilidad ${diff(d.utilidad)} &nbsp; · &nbsp; Plazo ${d.dias>0?'+':''}${d.dias} días</b> &nbsp; · &nbsp; ${a.id} → ${b.id}<p>Cambio en costos · directos ${diff(d.directo)} · refuerzo ${diff(d.refuerzo)} · extensión ${diff(d.extension)}</p></div><div class="scroll sp"><table><thead><tr><th>Indicador</th><th class="right">Antes</th><th class="right">Después</th></tr></thead><tbody>${Object.entries({utilidad:'Utilidad',costo:'Costo final',entrega:'Entrega',criticas:'Partidas críticas',optima:'Alternativa sugerida',ev:'Valor ganado',ac:'Costo real',etc:'Costo pendiente'}).map(([k,name])=>`<tr><td>${name}</td><td class="right">${value(k)(a[k])}</td><td class="right ${String(a[k])!==String(b[k])?'green':''}"><b>${value(k)(b[k])}</b></td></tr>`).join('')}</tbody></table></div>`
}
function cambios(rows){
 return `<div class="scroll">${rows.map(f=>`<div class="ledger"><b>${f.id}</b> · ${esc(f.archivo)} · fila ${f.fila}<small>${esc(f.respaldo)}</small>${f.cambios.map(i=>row(label[i.campo],num(i.antes)+' → '+num(i.despues))).join('')}</div>`).join('')}</div>`
}
function vista(){
 if(!prev)return '';
 return `<div id="preview" class="card stack"><div class="between"><h2>Vista previa · ${prev.leidas} filas</h2>${tag('Sin aplicar',true)}</div>
 ${prev.errores.length?`<div class="notice warn"><b>Lote bloqueado · ${prev.errores.length} errores</b><p>El cierre completo se conserva. Corrige y vuelve a cargar.</p><ul>${prev.errores.map(e=>`<li>${esc(e.archivo)} ${e.fila?' · fila '+e.fila:''} — ${esc(e.detalle)}</li>`).join('')}</ul></div>`:''}
 ${prev.impacto?impacto(prev.impacto):''}
 ${prev.avisos.length?`<div class="notice warn"><ul>${prev.avisos.map(n=>`<li>${esc(n)}</li>`).join('')}</ul></div>`:''}
 ${prev.token?`<div class="line"><button id="aplicar" class="primary">Confirmar carga · ${prev.filas.length} partidas</button><button id="cancelar">Descartar</button></div><small>Al confirmar se invalidan las verificaciones anteriores.</small>${cambios(prev.filas)}`:''}</div>`
}
function importar(){
 return title('Importar cierre',`<div class="actions">Plantilla de esta versión ${links('todas')}</div>`)+(s.decision?'<div class="notice warn">Esta decisión está cerrada. Usa Nuevo ensayo para volver a importar.</div>':`<div class="split"><div class="stack">
 <section class="card"><h2>Actualizar una o varias partidas</h2><p>Usa cantidades y costos acumulados al 15 de abril. La vista previa permite revisar el efecto en toda la obra antes de guardar.</p>
 <label class="drop"><b>Arrastra archivos o selecciónalos aquí</b><small>CSV o XLSX · hasta 5 archivos y 200 filas por lote</small><span>Elegir archivos</span><input type="file" id="archivos" multiple accept=".csv,.xlsx"></label>
 <div class="between"><span class="muted">${files.length?files.map(f=>esc(f.name)).join(' · '):'Esperando archivos'}</span><button id="validar" class="primary" ${files.length?'':'disabled'}>Validar y calcular →</button></div>
 </section>${vista()}
 <section class="card"><h3>Cómo preparar el archivo</h3><p class="txt">Incluye <b>partida_id</b> y al menos una medida. Cada partida aparece una sola vez en el lote. Los nuevos valores reemplazan a los vigentes. Una celda vacía conserva el valor anterior.</p>
 ${row('avance','Cantidad acumulada validada') }${row('ac_clp','Costo directo real acumulado') }${row('etc_clp','Costo directo pendiente') }${row('dias_restantes','Días corridos · 0 vuelve a automático') }
 <p class="muted">Opcionales · corte (2030-04-15), unidad y respaldo. Usa enteros sin separadores. Una hoja de Excel con valores, sin fórmulas. CSV con coma o punto y coma. Hasta 2 MB por archivo y 4 MB por lote. P165 se programa con la dotación.</p></section>
 </div><section class="card"><h2>Archivos de prueba</h2><p class="txt">Descarga, edita y vuelve a subir. Los tres primeros archivos también se pueden cargar juntos.</p>
 ${samples.map(([n,t])=>`<a class="sample" download href="/ejemplos/${n}"><b>↓ ${n}</b><small>${t}</small></a>`).join('')}
 <div class="notice sp">¿Otra partida? Ve al catálogo y descarga solo la que elija el jurado.<div class="sp">${btn('partidas','Elegir partida','small')}</div></div>
 </section></div>`)
}
function elegir(list){files=Array.from(list);prev=null;render()}
async function codificarArchivos(files){
 if(!files.length||files.length>5||files.some(f=>f.size>2000000)||files.reduce((a,b)=>a+b.size,0)>4000000)throw Error('Selecciona hasta cinco archivos, máximo 2 MB por archivo y 4 MB por lote.');
 return Promise.all(files.map(f=>new Promise((ok,bad)=>{const rd=new FileReader();rd.onerror=()=>bad(Error('Error de lectura.'));rd.onload=()=>ok({nombre:f.name,base64:rd.result.split(',')[1]});rd.readAsDataURL(f)})));
}
async function analizar(){
 const archivos=await codificarArchivos(files);
 prev=await api('previsualizar',{archivos});render();$('#preview').scrollIntoView({block:'start'})
}

function escenarios(){
 const d=s.decision,t=s.reloj,ok=t==='inicio'&&rol==='jefatura'&&Object.keys(s.checks).length===4&&c.optima===c.id&&c.dias>0;
 const q={personal:'¿Están disponibles las personas y los frentes paralelos?',material:'¿Se verificó la disponibilidad de placa en bodega?',fabrica:'¿Siguen vigentes la fabricación y el precio ofrecido?',facultad:'¿Hay presupuesto y autorización para comprometer el gasto?'};
 const best=c.escenarios.find(e=>e.id===c.optima);
 return title('Decisión de refuerzo',grupo())+`<div class="stack">
 <div class="between"><b>${s.personas} personas disponibles en P165 · ${num(s.horas,1)} h/m²</b><span class="muted">Oferta simulada · vence el 16 abr a las 06:45</span></div>
 <div class="three">${c.escenarios.map(e=>`<section class="card ${e.id===c.id?'bound':''}">
 <div class="between"><h2>${e.id} · ${e.personas} personas</h2>${tag(e.disponible?(e.id===c.optima?'Menor costo':'Disponible'):'Falta dotación',!e.disponible)}</div>
 <strong class="big">${money(e.utilidad)}</strong><small>Utilidad prevista · ${gap(e.atraso)}</small>
 <div class="sp">${row('Entrega',date(e.entrega))}${row('Refuerzo',money(e.refuerzo))}${row('Extensión',money(e.extension))}${row('Meta al 18 abr',e.meta+' m²')}</div>
 <div class="sp"><button data-n="${e.personas}" ${d||e.id===c.id?'disabled':''}>${e.id===c.id?'Selección actual':'Simular '+e.personas+' personas'}</button></div></section>`).join('')}</div>
 ${c.optima!==c.id?`<div class="notice warn">Con la dotación indicada, ${best.id} cuesta ${money(best.utilidad-c.utilidad)} menos. La nueva ruta obliga a revisar el refuerzo antes de aprobar.</div>`:''}
 ${ruta()}
 <div class="cols"><section class="card"><div class="between"><h2>¿Se cumple la promesa?</h2>${tag(c.promesa,c.promesa!=='Respaldada')}</div>
 <p>El compromiso es entregar el 31 de agosto. ${c.atraso?'El plazo calculado lo supera en '+c.atraso+' días.':'La proyección lo cumple bajo los supuestos seleccionados.'}</p>
 ${row('Horas aprobadas de P165',num(c.hh,1))}${row('Rendimiento observado',num(c.obs,3)+' h/m²')}${row('Meta en tres turnos',c.meta+' m²')}${row('Al ritmo observado',num(c.revision,2)+' m²')}
 <p class="txt">${c.revision<c.meta?'¿Qué cambiará en terreno para alcanzar la meta?':'Revisar el ritmo al próximo corte.'} El respaldo refleja condiciones verificadas en el ejercicio. No estima una probabilidad estadística.</p>
 <button class="sp" id="tension">${stress?'Cerrar prueba':'Probar 8,5 h/m² sin guardar'}</button>
 ${stress?`<div class="notice sp"><b>Prueba independiente · 8,5 h/m²</b>${stress.escenarios.map(e=>row(e.id+' · '+date(e.entrega),money(e.utilidad))).join('')}</div>`:''}</section>
 <section class="card"><div class="between"><h2>Verificación de condiciones</h2>${btn('gemelos','Ver respuestas por rol','small sp')}${tag(Object.keys(s.checks).length+' de 4')}</div><p class="muted">Respuestas simuladas. Bodega informa un faltante base de ${num(c.placa,3)} m² de placa. La reposición está incluida en el costo pendiente inicial.</p>
 ${!s.checks.material&&!d?'<p class="notice warn">Falta el comprobante de recepción o reposición de placa de Bodega.</p>':''}
 ${Object.entries(data.condiciones).map(([k,n])=>`<label class="task"><input type="checkbox" data-check="${k}" ${d||t!=='inicio'||Object.values(s.reportes||{}).some(r=>r.clave===k)?'disabled':''} ${s.checks[k]?'checked':''}>${n}<small>${q[k]}</small></label>`).join('')}
 </section></div>
 <section class="card"><div class="between"><h2>Decisión de jefatura · ${c.id}</h2><small>${d?'Decisión registrada':'Propuesta'} · ${esc(d?.propuesta_id||data.propuesta_id)}</small>${tag(t==='inicio'?'16 abr · 06:15':t==='vencida'?'Oferta vencida':'18 abr · 15:01',t!=='inicio')}</div>
 ${d?`<p><b>${d.resultado==='aprobar'?'Aprobada':'Rechazada'}.</b> ${esc(d.motivo)}</p>
 ${d.resultado==='aprobar'?`<div class="notice sp ${t==='sin_acta'?'warn':''}"><b>${s.control?'Acta registrada · '+s.control.avance+' m². ':t==='sin_acta'?'Alerta · falta el acta de avance. ':''}ADM-01 · verificar ${d.meta} m² el 18 abr a las 15:00.</b><p>Ahorro real por conciliar.</p>${d.tarea_id?`<small>Tarea · ${esc(d.tarea_id)}</small>`:''}${!s.control&&t==='inicio'?'<button class="sp" data-action="sin_acta">Avanzar sin acta</button>':''}</div>`:'<p>Sin tarea asignada.</p>'}`:
 `<div class="line sp"><label>Rol de prueba &nbsp;<select id="rol"><option value="consulta">Consulta</option><option value="jefatura" ${rol==='jefatura'?'selected':''}>Jefatura</option></select></label><small>Simulación local de permisos</small></div>
 <textarea id="motivo" placeholder="Motivo de la decisión" maxlength="300" rows="2">${esc(motivo)}</textarea>
 <div class="actions"><button data-action="aprobar" class="primary" ${ok?'':'disabled'}>Aprobar y asignar</button><button data-action="rechazar" ${rol==='jefatura'?'':'disabled'}>Rechazar</button><button data-action="vencer" ${t!=='inicio'?'disabled':''}>Simular vencimiento</button></div>
 <p class="muted">Aprobación disponible para jefatura con motivo, cuatro verificaciones, oferta vigente y alternativa de menor costo para P165 abierta. Cambiar la dotación o el cierre invalida las verificaciones.</p>`}</section></div>`
}
async function leerMemoria(panel){
 try{
  const memoria=await api('memoria');
  if(!panel.isConnected)return;
  if(memoria.version!==data.version||memoria.ensayo!==s.ronda){
   panel.textContent='El cierre cambió. Recarga la página para consultar la versión vigente.';return;
  }
  if(memoria.pendientes){
   panel.innerHTML=tag('Pendiente',true)+' <span class="muted">Eventos por sincronizar · '+memoria.pendientes+
    '. El cálculo sigue disponible. Comprueba que proyector.py esté activo.</span>';
   setTimeout(()=>{if(panel.isConnected)leerMemoria(panel)},3000);return;
  }
  const [actual,...previos]=memoria.antecedentes;
  const resumen=e=>`<div class="ledger sp"><b>v${e.version} · ${esc(e.evento)}</b>
   ${row('Utilidad proyectada',money(e.utilidad))}${row('Entrega',date(e.entrega))}
   ${row('Partidas críticas',esc(e.criticas.join(', ')||'Sin partidas críticas'))}
   ${e.promesa?row('Promesa · '+esc(e.promesa.partida),e.promesa.aceptacion?
    (e.promesa.plazo?'En plazo':'Fuera de plazo')+' · '+esc(e.promesa.aceptacion):'Meta '+esc(e.promesa.meta)):''}
   <small>Fuente · ${esc(e.categoria)} · ${esc(e.observacion)}</small></div>`;
  panel.innerHTML=tag('Verificada · v'+memoria.version)+resumen(actual)+
   (previos.length?`<details><summary>Antecedentes del ensayo (${previos.length})</summary>${previos.map(resumen).join('')}</details>`:'');
 }catch{panel.textContent='Memoria no disponible. Los eventos del cierre siguen en la bitácora.'}
}
function registro(){
 return title('Bitácora de ensayos',tag('Versión '+data.version))+`<section class="card"><h2>Memoria GRAIL · Ensayo ${s.ronda}</h2><div id="memoria" aria-live="polite">Consultando observaciones…</div></section>
 <section class="card sp"><h2>Últimos eventos</h2><p class="muted">Hasta 30 registros · hora del servidor en UTC · el nuevo ensayo conserva el historial.</p>
 ${data.historial.map(e=>`<div class="ledger sp"><div class="between"><b>v${e.version} · ${e.tipo}</b><small>${e.fecha} UTC</small></div>
 ${e.detalle.investigacion?`<details><summary>Investigación · ${esc(e.detalle.investigacion.fase)}</summary>
 <p>${esc(e.detalle.investigacion.recomendacion)}</p>
 ${e.detalle.investigacion.tareas.map(t=>`<small>${esc(t.nombre)} · ${esc(t.pregunta)}</small>`).join('')}</details>`:''}
 ${e.detalle.gemelo?`<small>Respaldo · ${esc(e.detalle.referencia)}</small>`:''}
 ${e.detalle.motivo?`<p>${esc(e.detalle.motivo)}</p>`:''}
 ${e.detalle.impacto?`<details><summary>Utilidad ${diff(e.detalle.impacto.utilidad)} · ${e.detalle.impacto.dias} días · ver detalle</summary>${impacto(e.detalle.impacto)}${e.detalle.filas?cambios(e.detalle.filas):''}</details>`:''}</div>`).join('')}</section>`
}
async function correr(f){
 if(busy)return;
 busy=true;
 try{await f()}catch(e){aviso(e.message,true);if(data)render()}finally{busy=false}
}
document.addEventListener('click',ev=>{
 const el=ev.target.closest('button,[data-p]');
 if(!el||!data||el.disabled||el.type==='submit'&&el.form)return;
 correr(async()=>{
  const {go:key,p,n,action:a}=el.dataset;
  if(key){
   if(key==='gemelos'&&tab==='escenarios')sel='P165';
   if(key==='gemelos'&&tab==='controller'){sel=data.investigacion.partida||'P165';perfilGemelo=''}
   return go(key)
  }
  if(p){
   const same=tab==='partidas',y=same?$('#lista').scrollTop:0;
   sel=p;if(!same){find='';filter='todas';go('partidas')}else render();
   $('#lista').scrollTop=y;
   if(window.innerWidth<1011)$('article').scrollIntoView();return
  }
  if(n&&+n!==s.personas)return action('dotacion',{personas:+n});
  if(el.id==='validar')return analizar();
  if(el.id==='ensayar'){
   const fields=Array.from(document.querySelectorAll('.ajuste input'));
   const cod=el.dataset.id;
   const chosen=fields.filter(t=>t.value.trim()!=='');
   if(!chosen.length)throw Error('Escribe al menos un valor para simular.');
   if(chosen.some(t=>!/^[0-9]{1,12}$/.test(t.value.trim())))throw Error('Usa enteros sin separadores.');
   const csv=['partida_id',...chosen.map(t=>t.name),'respaldo'].join(';')+'\n'+[cod,...chosen.map(t=>t.value.trim()),'Escenario manual del jurado'].join(';');
   files=[new File([csv],'Prueba_'+cod+'.csv',{type:'text/csv'})];prev=null;go('importar');await analizar();return
  }
  if(el.id==='cancelar')return elegir([]);
  if(el.id==='aplicar'&&prev?.token){
   const res=await api('aplicar',{token:prev.token});files=[];motivo='';tab=tab==='promesas'?'promesas':'chat';await cargar(res);window.scrollTo(0,0);aviso('Carga aplicada. Verifica la utilidad, el plazo y la ruta.');return
  }
  if(el.id==='reset'&&confirm('¿Volver al cierre original con 8 personas? El historial de ensayos se conserva.'))return action('reiniciar',{confirmar:'NUEVO_ENSAYO'});
  if(el.id==='tension'){stress=stress?null:await api('tension');if(stress&&stress.version!==data.version){await cargar();throw Error('El cierre cambió. Vuelve a probar.')}render();return}
  if(a==='aprobar'||a==='rechazar')return action(a,{motivo,rol,propuesta_id:data.propuesta_id,id_decision:'web-'+data.propuesta_id});
  if(a)return action(a,{motivo,rol});
 })
});
document.addEventListener('change',ev=>{
 const el=ev.target;
 if(el.id==='rol'){rol=el.value;render()}
 if(el.dataset.check)correr(()=>action('validar',{clave:el.dataset.check,valor:el.checked}));
});
for(const e of ['dragover','drop'])document.addEventListener(e,ev=>ev.preventDefault());
if(lecturaDemo){
 new MutationObserver(()=>{
  document.querySelectorAll('#content [data-go],#content [data-n],#content .ajuste,#content .ficha button,#content [data-contraste],#content form button').forEach(x=>{
   if(!x.dataset.go||!Object.hasOwn(pages,x.dataset.go))x.hidden=true;
  });
  document.querySelectorAll('#content .ficha input').forEach(x=>x.disabled=true);
 }).observe($('#content'),{childList:true,subtree:true});
}
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
correr(()=>cargar());
if(tab!=='obra')fichaAPI().then(nombreFicha).catch(e=>aviso(e.message,true));
function formulario(r){
 const field=(k,n,v)=>`<label>${n}<input type="text" inputmode="numeric" name="${k}" placeholder="${v}"></label>`;
 return `<details class="ajuste" open><summary>Simular en pantalla</summary><small>Indica los nuevos totales. Deja en blanco lo que mantienes.</small>
 <div class="cols">${r.duracion?field('avance','Avance',r.avance):''}${field('ac_clp','Costo real',r.ac)}${r.duracion?field('etc_clp','Costo pendiente',r.etc):''}${r.duracion&&r.id!=='P165'?field('dias_restantes','Días restantes',r.duracion):''}</div>
 <button class="primary sp" id="ensayar" data-id="${r.id}">Calcular impacto →</button></details>`
}

function promesas(){
 const abiertas=c.partidas.filter(r=>r.avance<r.total&&!data.promesas.some(p=>p.partida===r.id&&!p.resultado));
 const opcion=r=>`<option value="${r.id}" ${r.id===sel?'selected':''}>${r.id} · ${esc(r.nombre)}</option>`;
 const condicion=(k,t)=>`<label>${t}<select name="${k}" required><option value="">Seleccionar</option><option value="si">Sí</option><option value="no">No</option></select></label>`;
 return title('Promesas de obra',tag('Ensayo '+s.ronda))+`<div class="cols compromisos">
 <section class="card"><h2>Registrar compromiso</h2>
 <p class="muted">Compromete el saldo completo de una partida. El pronóstico se muestra después de registrar la promesa.</p>
 ${abiertas.length?`<form data-operacion="prometer" class="sp">
 <label>Partida<select name="partida">${abiertas.map(opcion).join('')}</select></label>
 <p class="notice" id="saldo"></p>
 <div class="cols">
 <label>Responsable<input name="responsable" placeholder="Código del responsable" required minlength="2" maxlength="120"></label>
 <label>Rol<select name="rol"><option>Administración</option><option>Terreno</option><option>Dirección</option><option>Bodega</option></select></label>
 <label>Inicio previsto<input type="date" name="necesidad" min="2030-04-16" value="2030-04-16" required></label>
 <label>Fecha comprometida<input type="date" name="meta" min="2030-04-17" required></label>
 <label>Personas previstas<input type="number" name="equipo_plan" min="1" max="500" required></label>
 <label>Personas confirmadas<input type="number" name="equipo_confirmado" min="1" max="500" required></label>
 <label>Rendimiento previo por HH<input type="number" name="rendimiento_previo" min="0.000001" step="any" required></label>
 <label>Tope de costo (CLP)<input type="number" name="presupuesto_clp" min="1" required></label>
 ${condicion('pedido_confirmado','¿Pedido confirmado?')}${condicion('bloqueo','¿Hay restricciones?')}
 </div><label>Referencia de evidencia<input name="evidencia" required minlength="2" maxlength="120"></label>
 <button class="primary sp" type="submit">Registrar y evaluar</button></form>`:'<p>No quedan partidas disponibles.</p>'}
 </section>
 <div><h2>Seguimiento del ensayo</h2><p class="muted">El índice estima el cumplimiento del plazo de la partida con datos sintéticos. No autoriza decisiones.</p>
 ${data.promesas.map(fichaPromesa).join('')||'<p class="notice">Aún no se registran compromisos.</p>'}
 <a class="btn sp" href="/api/promesas/ejemplos" download="ejemplos-simulados.json">Descargar casos verificados en m²</a>
 </div></div>`;
}
function prepararPromesa(){
 const f=$('form[data-operacion="prometer"]');
 if(!f)return;
 function partida(){
  const r=c.partidas.find(x=>x.id===f.elements.partida.value);
  $('#saldo').textContent='Saldo · '+num(r.total-r.avance)+' '+r.unidad+' · '+r.zona;
  f.elements.presupuesto_clp.value=r.etc||'';
  f.elements.rendimiento_previo.value=r.id==='P165'&&c.hh?(r.avance/c.hh).toFixed(4):'';
  f.elements.equipo_plan.value=r.id==='P165'?s.personas:'';
  f.elements.equipo_confirmado.value='';
  for(const k of ['pedido_confirmado','bloqueo','evidencia','meta'])f.elements[k].value='';
 }
 f.elements.partida.onchange=partida;
 partida();
}
function fichaPromesa(p){
 const r=p.resultado;
 return `<section class="card sp"><div class="between"><h2>${p.partida} · ${num(p.cantidad)} ${esc(p.unidad)}</h2>
 ${tag(!r?'Pendiente':r.plazo?'En plazo':'Fuera de plazo',r&&!r.plazo)}</div>
 <p>${esc(p.responsable)} · ${esc(p.rol)} · v${p.version_emision}</p>
 ${row('Fecha prometida',p.meta)}${row('Fin según motor al emitir',p.fin_motor)}
 ${row('Índice experimental de plazo',p.indice==null?'No disponible':num(p.indice,1)+' / 100')}
 <small>${esc(p.aviso||p.modelo)} · Simulación</small>
 <details class="sp"><summary>Condiciones originales</summary>
 ${row('Inicio',p.necesidad)}${row('Dotación confirmada',p.equipo_confirmado+' de '+p.equipo_plan)}
 ${row('Rendimiento previo',num(p.rendimiento_previo,4)+' '+esc(p.unidad)+'/HH')}
 ${row('Tope de costo',money(p.presupuesto_clp))}${row('Pedido confirmado',p.pedido_confirmado?'Sí':'No')}
 ${row('Restricciones',p.bloqueo?'Sí':'No')}${row('Evidencia',esc(p.evidencia))}</details>
 ${r?`<p class="notice">Aceptación · ${r.aceptacion} · ${r.atraso>0?r.atraso+' días tarde':r.atraso<0?-r.atraso+' días antes':'En la fecha prometida'}</p>
 <small>${esc(r.acta)} · ${esc(r.verificador)} · v${p.version_cierre}</small>`:
 `<details class="sp"><summary>Verificar con acta</summary><form data-operacion="verificar_promesa">
 <input type="hidden" name="id" value="${p.id}">
 <label>Fecha de aceptación del saldo completo<input type="date" name="aceptacion" min="${p.necesidad}" required></label>
 <label>Referencia del acta<input name="acta" minlength="2" maxlength="120" required></label>
 <label>Verificado por<input name="verificador" minlength="2" maxlength="120" required></label>
 <button type="submit" class="primary sp">Confirmar resultado definitivo</button></form></details>`}
 </section>`;
}
document.addEventListener('submit',ev=>{
 const f=ev.target;
 if(!f.dataset.operacion)return;
 ev.preventDefault();
 const b=Object.fromEntries(new FormData(f));
 for(const campo of f.querySelectorAll('input[type=number]'))b[campo.name]=campo.valueAsNumber;
 for(const k of ['pedido_confirmado','bloqueo'])if(k in b)b[k]=b[k]==='si';
 correr(async()=>{
  try{await action(f.dataset.operacion,b);window.scrollTo(0,0)}
  catch(e){aviso(e.message,true)}
 });
});

function controller(){
 const ejemplos=['¿Qué alertas hay en la investigación?', '¿Qué utilidad y fecha de entrega proyectamos?','¿Qué reportan los cuatro gemelos de P165?','¿Cuánta placa falta según bodega en P165?','¿Qué partidas controlan el atraso?',
  '¿Conviene reforzar P165 con 12 personas?','¿Qué falta para aprobar la decisión?',
  '¿Se cumplieron las promesas de P165?','¿Qué cambios registró GRAIL?'];
 return title('Controller de obra',btn('chat','Conversar con OdinIA →','primary'))+panelCaso()+panelAutonomo()+`
 <div class="split consulta">
 <div class="stack">
 <form class="card" id="consulta">
 <h2><label for="pregunta">¿Qué necesitas revisar?</label></h2>
 <textarea class="sp" required minlength="3" maxlength="500" rows="3" id="pregunta" placeholder="Pregunta por la obra o indica una partida, por ejemplo P165"></textarea>
 <div class="between sp"><label>Motor de consulta <select id="proveedor"><option value="reglas">Reglas locales</option></select></label>
 <button type="submit" class="primary">Consultar</button></div>
 <small class="sp" id="privacidad">Las reglas locales funcionan sin conexión.</small>
 </form>
 <div id="respuesta" class="stack" aria-live="polite"></div></div>
 <section class="card"><h2>Consultas sugeridas</h2>
 ${ejemplos.map(q=>`<button type="button" class="sp small sugerencia">${q}</button>`).join('')}
 <p class="muted sp">Cada consulta utiliza la versión vigente del ensayo. El modelo selecciona temas y el servidor obtiene las cifras y fuentes. La decisión sigue en manos de jefatura.</p></section></div>`;
}
async function prepararController(){
 const form=$('#consulta'),selector=$('#proveedor'),campo=$('#pregunta'),panel=$('#respuesta'),nota=$('#privacidad');
 const nombres={investigacion:'Investigación de H05',gemelos:'Gemelos de obra',cierre:'Resultado proyectado',ruta:'Ruta crítica',alternativas:'Alternativas de P165',
 partida:'Detalle de partida',decision:'Decisión de jefatura',promesas:'Compromisos',memoria:'Memoria verificada'};
 document.querySelectorAll('.sugerencia').forEach(el=>el.onclick=()=>{campo.value=el.textContent;campo.focus()});
 selector.onchange=()=>{
  nota.textContent=selector.value==='reglas'?'Las reglas locales funcionan sin conexión.':
   (selector.selectedOptions[0].dataset.externo==='true'?'Proveedor externo. ':'Modelo local. ')+
   'Se envían tu pregunta, versión, ensayo y código de partida. Evita datos personales o confidenciales.';
 };
 form.onsubmit=async ev=>{
  ev.preventDefault();
  if(form.querySelector('button').disabled)return;
  const pregunta=campo.value.trim(),proveedor=selector.value;
  form.querySelector('button').disabled=true;
  panel.textContent='Consultando el cierre y verificando fuentes…';
  try{
   const r=await api('controller',{pregunta,proveedor});
   if(!form.isConnected||r.version!==data.version||r.ensayo!==s.ronda)return;
   panel.innerHTML=`<div class="between"><b>${esc(pregunta)}</b>${tag(esc(r.origen)+' · v'+r.version)}</div>
    ${r.aviso?`<div class="notice warn">${esc(r.aviso)}</div>`:''}
    ${r.bloques.map(b=>`<section class="card"><h2>${esc(nombres[b.tema])}</h2><p>${esc(b.texto)}</p><small class="sp">Fuente · ${esc(b.fuente)}</small></section>`).join('')}`;
  }catch(e){if(form.isConnected)panel.textContent=e.message;else aviso(e.message,true)}
  finally{form.querySelector('button').disabled=false}
 };
 try{
  const r=await api('proveedores');
  for(const p of r.proveedores){
   const opcion=new Option(p.id+' · '+p.modelo+(p.externo?' (externo)':''),p.id);
   opcion.dataset.externo=String(p.externo);selector.add(opcion);
  }
 }catch{nota.textContent='No se pudieron cargar proveedores. Puedes usar las reglas locales.'}
}

function gemelos(){
 const opciones=c.partidas.map(p=>`<option value="${p.id}" ${p.id===sel?'selected':''}>${p.id} · ${esc(p.nombre)}</option>`).join('');
 return title('Gemelos de obra',tag('Roles simulados · v'+data.version))+`
 <div class="stack">
 <section class="card between filtros-rol">
 <label>Partida <select id="frente">${opciones}</select></label>
 <label>Vista <select id="perfil"><option value="">Los cuatro roles</option>
 <option value="direccion">Dirección de obra</option><option value="administracion">Administración</option>
 <option value="terreno">Jefatura de terreno</option><option value="bodega">Bodega</option></select></label>
 ${btn('escenarios','Decisión de P165 →','small')}</section>
 ${data.investigacion.tareas.length?`<div class="notice">Investigación activa · ${esc(data.investigacion.fase)} · ${data.investigacion.tareas.length} pendiente${data.investigacion.tareas.length===1?'':'s'} ${btn('controller','Revisar solicitudes','small')}</div>`:''}
 <div class="between"><div id="cobertura" class="line" aria-live="polite"></div>
 <button class="small" id="refrescarGemelos" type="button">Actualizar memoria</button></div>
 <div class="cols" id="fichas"></div></div>`;
}
let perfilGemelo='';
function prepararGemelos(){
 const frente=$('#frente'),perfil=$('#perfil'),fichas=$('#fichas'),estado=$('#cobertura');
 perfil.value=perfilGemelo;
 let secuencia=0;
 async function actualizar(){
  const turno=++secuencia;
  sel=frente.value;perfilGemelo=perfil.value;
  const filtro=perfil.value?'&rol='+perfil.value:'';
  estado.textContent='Consultando el cierre…';fichas.replaceChildren();
  try{
   const r=await api('gemelos?partida='+sel+filtro);
   if(!fichas.isConnected||turno!==secuencia)return;
   if(r.version!==data.version||r.ensayo!==s.ronda){estado.textContent='El cierre cambió. Recarga la página.';return}
   const resumen=r.partida==='P165'?Object.keys(s.checks).length+' de 4 respaldos del refuerzo confirmados':'Consulta de partida · los respaldos del refuerzo corresponden a P165';
   estado.innerHTML=`<b>${resumen}</b>${tag('GRAIL · '+esc(r.memoria),r.memoria!=='Verificada')}`;
   fichas.innerHTML=r.fichas.map(f=>`<section class="card gemelo">
    <div class="between"><h2>${esc(f.nombre)}</h2>${tag(esc(f.estado),['Bloqueado','Por verificar','Oferta vencida'].includes(f.estado))}</div>
    <p class="sp">${esc(f.tarea)}</p>
    <div class="sp">${f.datos.map(([k,v])=>row(esc(k),esc(v))).join('')}</div>
    <small class="sp">${esc(f.fuente)}</small>
    ${f.historial.length?`<details class="sp"><summary>Historial de GRAIL</summary>
    <small>Los antecedentes no sustituyen la verificación vigente.</small>
    ${f.historial.map(h=>`<small>v${h.version} · ${esc(h.estado)} · ${esc(h.observacion)}</small>`).join('')}</details>`:''}
    ${f.control?`<details class="sp"><summary>Registrar respuesta</summary>
    <form data-gemelo="${f.rol}" data-clave="${f.control.clave}">
    <label>${esc(f.control.pregunta)}<select name="respuesta" required>
    <option value="">Selecciona una respuesta</option><option value="si">Sí, confirmado</option>
    <option value="no">No, hay un bloqueo</option><option value="desconocido">Por verificar</option></select></label>
    <label>Referencia o motivo<input name="referencia" required minlength="2" maxlength="120" placeholder="Folio, vale o antecedente pendiente"></label>
    <button type="submit" class="primary sp">Guardar respuesta</button></form></details>`:''}
    </section>`).join('');
  }catch(e){if(turno===secuencia)estado.textContent=e.message}
 }
 frente.onchange=perfil.onchange=actualizar;
 $('#refrescarGemelos').onclick=actualizar;
 fichas.onsubmit=ev=>{
  ev.preventDefault();
  const f=ev.target;
  const b={...f.dataset,partida:frente.value,...Object.fromEntries(new FormData(f))};
  correr(()=>action('responder_gemelo',b));
 };
 actualizar();
}

function panelCaso(){
 const caso=data.investigacion,idx=caso.indice,delta=caso.comparacion;
 const indice=x=>x==null?'Sin estimación':num(x,1)+'/100';
 const tareas=caso.tareas.map((t,i)=>{
  const acta=t.clave==='acta',cap=t.clave==='capacidad';
  const confirmar=cap?'Sí, confirmar y simular '+caso.propuesta+' personas':'Sí, confirmado';
  const nota={no:'Bloqueo informado',desconocido:'Falta evidencia',pendiente:'Pendiente'}[t.estado];
  return `<details class="solicitud" ${i===0?'open':''}><summary>${esc(t.nombre)} · ${nota}</summary>
  <form data-solicitud="${i}">
  <p>${esc(t.pregunta)}</p>
  ${acta?`<label>Avance aceptado acumulado (m²)<input name="avance" type="number" required step="1" min="0"></label>`:
  `<label>Respuesta simulada<select name="respuesta" required>
  <option value="">Selecciona una respuesta</option><option value="si">${confirmar}</option>
  <option value="no">No</option><option value="desconocido">Por verificar</option></select></label>`}
  <label>${acta?'Referencia del acta':'Referencia o motivo'}<input name="referencia" required minlength="2" maxlength="120"></label>
  <button type="submit" class="primary sp">${acta?'Registrar control':'Guardar respuesta'}</button>
  </form></details>`;
 }).join('');
 return `<section class="card caso">
 <div class="between"><h2>Investigación de H05</h2>${tag(esc(caso.fase),['Bloqueada','Oferta vencida','Falta acta'].includes(caso.fase))}</div>
 <div class="cols sp"><div><div class="over">Escenario ${esc(caso.escenario)} · ${esc(caso.partida||'Recepción')}</div>
 <h3>${esc(caso.recomendacion)}</h3>
 ${caso.alertas.map(m=>`<p>${esc(m)}</p>`).join('')}
 ${row('Recepción prevista',caso.entrega)}${row('Utilidad proyectada',money(caso.utilidad))}
 ${delta?`<details class="sp"><summary>Mejora proyectada frente a ${delta.base} · ${diff(delta.utilidad)}</summary>
 ${row('Extensión evitada',money(delta.extension))}${row('Refuerzo adicional',money(delta.refuerzo))}
 <small>Estimación del cierre, pendiente de conciliación.</small></details>`:''}
 ${s.control?'<small>La fecha y la utilidad corresponden al cierre del 15 de abril. El acta no modifica ese cierre.</small>':''}
 ${idx?`<div class="notice sp">Índice sintético de P165 · promesa v${idx.emision}
 ${row('Al emitir',indice(idx.inicial))}${row('Revisión',indice(idx.actual))}<small>${esc(idx.motivo)}</small></div>`:''}
 <div class="actions sp">${caso.fase==='Cambiar escenario'?`<button class="primary" data-n="${caso.propuesta}">Simular ${caso.propuesta} personas</button>`:''}
 ${btn('gemelos','Ver gemelos','small')}${btn(caso.fase==='Cambio de ruta'?'importar':'escenarios',caso.fase==='Cambio de ruta'?'Rectificar datos':'Ver decisión','small')}</div>
 </div><div><div class="over">Solicitudes internas · ${caso.tareas.length} pendiente${caso.tareas.length===1?'':'s'}</div>
 ${tareas||'<p>Sin consultas pendientes para los gemelos.</p>'}
 <small class="sp">Simulación local. Solo jefatura puede resolver la propuesta.</small>
 </div></div></section>`;
}
function prepararCaso(){
 const caso=data.investigacion;
 document.querySelectorAll('form[data-solicitud]').forEach(f=>{
  f.onsubmit=ev=>{
   ev.preventDefault();
   const t=caso.tareas[Number(f.dataset.solicitud)];
   const campos=Object.fromEntries(new FormData(f));
   if(t.clave==='acta')campos.avance=Number(campos.avance);
   const accion=['acta','ruta','capacidad'].includes(t.clave)?'investigar':'responder_gemelo';
   correr(()=>action(accion,{...campos,gemelo:t.rol,clave:t.clave,partida:caso.partida}));
  };
 });
}

let seguimiento=null, ultimaRevision=null;
function panelAutonomo(){
 if(!data.investigacion.partida)return '';
 return `<section class="card caso"><div class="between"><h2>Investigación autónoma</h2>
 <div class="actions"><button id="localAuto">Revisar localmente</button>
 <button class="primary" id="flashAuto" disabled>Investigar con DeepSeek Flash</button></div></div>
 <p class="muted">Flash recibe alertas, indicadores y estados de los cuatro gemelos sintéticos. Hasta dos consultas externas por ciclo. Solo lectura.</p>
 <label><input type="checkbox" id="seguirAuto"> Repetir con Flash al ver nuevas versiones de este ensayo en Controller</label>
 <div id="informeAuto" aria-live="polite" class="sp"></div></section>`;
}

function informeAutonomo(r){
 const pruebas={ritmo:'Productividad observada',dotacion:'Comparación de equipos',ruta:'Ruta crítica'};
 return `<div class="between"><h3>Informe para jefatura · ${esc(r.partida)}</h3>
 ${tag(esc(r.origen)+' · v'+r.version)} ${tag('GRAIL · '+esc(r.memoria),r.memoria!=='Verificada')}</div>
 ${r.aviso?`<div class="notice warn">${esc(r.aviso)}</div>`:''}
 <p>${esc(r.conclusion)}</p>
 <div class="notice"><b>${pruebas[r.prueba]} · Simulación del motor</b><p>${esc(r.simulacion)}</p></div>
 <div class="cols sp"><div><div class="over">Consultas en orden de prioridad</div>
 ${r.consultas.map((f,i)=>`<details class="sp"><summary>${i+1}. ${esc(f.nombre)} · ${esc(f.estado)}</summary>
 <p>${esc(f.dato)} · ${esc(f.valor)}</p><small>Fuente · ${esc(f.fuente)}</small>
 ${f.historial.map(h=>`<p>GRAIL v${h.version} · ${esc(h.estado)}</p>`).join('')}</details>`).join('')}
 </div><div><div class="over">Contrastes y seguimiento</div>
 ${r.contrastes.map((x,i)=>`<details class="sp" ${i?'':'open'}><summary>${esc(x.roles)}</summary>
 <p>${esc(x.hecho)}</p><b>${esc(x.pregunta)}</b></details>`).join('')||'<p>Sin contrastes adicionales.</p>'}
 </div></div>`;
}

async function prepararAutonomia(){
 const salida=$('#informeAuto');
 if(!salida)return;
 const local=$('#localAuto'),flash=$('#flashAuto'),seguir=$('#seguirAuto');
 const version=data.version,ensayo=s.ronda;
 if(seguimiento!==ensayo)seguimiento=null;
 seguir.checked=seguimiento===ensayo;
 let disponible=false;
 async function ejecutar(proveedor){
  if(ultimaRevision?.version===version && ultimaRevision.enCurso)return;
  const revision={version,enCurso:true,html:'Consultando a los gemelos y contrastando evidencias…'};
  ultimaRevision=revision;
  salida.textContent=revision.html;
  local.disabled=flash.disabled=true;
  try{
   const r=await api('controller',{modo:'investigar',proveedor});
   if(r.version!==data.version||r.ensayo!==s.ronda)return;
   revision.html=informeAutonomo(r);
  }catch(e){revision.html=esc(e.message)}
  finally{
   revision.enCurso=false;
   if(ultimaRevision===revision && data.version===version && $('#informeAuto')){
    $('#informeAuto').innerHTML=revision.html;
    $('#localAuto').disabled=false;
    $('#flashAuto').disabled=!$('#flashAuto').dataset.disponible;
   }
  }
 }
 local.onclick=()=>ejecutar('reglas');
 flash.onclick=()=>ejecutar('deepseek');
 seguir.disabled=true;
 seguir.onchange=()=>{
  seguimiento=seguir.checked?ensayo:null;
  if(seguir.checked)ejecutar('deepseek');
 };
 if(ultimaRevision?.version===version){
  salida.innerHTML=ultimaRevision.html;
  local.disabled=ultimaRevision.enCurso;
 }
 try{
  const r=await api('proveedores');
  if(!salida.isConnected)return;
  disponible=r.proveedores.some(p=>p.id==='deepseek'&&p.modelo==='deepseek-flash');
 }catch{ /* La revisión local sigue disponible. */ }
 if(!disponible){flash.textContent='Flash sin configurar';return}
 flash.dataset.disponible='si';
 flash.disabled=local.disabled;
 seguir.disabled=false;
 if(seguir.checked && ultimaRevision?.version!==version)ejecutar('deepseek');
}

function obra(){
 return title('Configurar obra',tag('Línea base · '+esc(c.obra)))+`<div class="cols editorObra">
 <div class="stack"><section class="card" id="ficha">Abriendo la ficha…</section>
 <section class="card"><h2>Base de cálculo</h2>
 ${row('Corte',esc(c.corte))}${row('Término contractual',esc(c.objetivo))}
 ${row('Presupuesto con gastos generales',money(c.presupuesto))}
 ${row('Venta neta',money(c.venta))}
 <small>La línea base se conserva para comparar ensayos. El nombre de la ficha se usa solo en pantalla.</small></section></div>
 <div class="stack"><div id="editarCierre">${editorCierre()}</div><section class="card"><h2>Actualizar varias partidas</h2>
 <p>Descarga la plantilla del cierre actual y revisa las diferencias en Importar.</p>
 <div class="actions sp">${links('todas')} ${btn('importar','Importar cambios','small')}</div></section></div></div>`;
}
function editorCierre(){
 const r=c.partidas.find(p=>p.id===sel);
 return `<section class="card"><div class="between"><h2>Editar el cierre</h2>${tag(c.partidas.length+' partidas')}</div>
 <p class="muted">Revisa el impacto en costo y plazo antes de aplicar los cambios al ensayo.</p>
 <label class="sp">Partida<select id="partidaObra">${c.partidas.map(p=>`<option value="${esc(p.id)}" ${p.id===sel?'selected':''}>${esc(p.id)} · ${esc(p.nombre)}</option>`).join('')}</select></label>
 ${row('Avance aceptado',num(r.avance)+' / '+num(r.total)+' '+esc(r.unidad))}
 ${row('Costo real',money(r.ac))}${row('Costo pendiente',money(r.etc))}
 ${row('Duración restante',r.duracion+' días')}
 ${s.decision?'<p class="notice warn">Decisión cerrada. Inicia otro ensayo para editar.</p>':formulario(r)}
 </section>`;
}
function nombreFicha(f){$('#nombreObra').textContent=f.nombre}
async function prepararObra(){
 const contenedor=$('#ficha');
 $('#editarCierre').onchange=ev=>{
  if(ev.target.id!=='partidaObra')return;
  if([...document.querySelectorAll('.ajuste input')].some(x=>x.value)&&!confirm('¿Descartar los cambios de esta partida?')){ev.target.value=sel;return}
  sel=ev.target.value;
  $('#editarCierre').innerHTML=editorCierre();
  $('#partidaObra').focus();
 };
 try{
  const f=await fichaAPI();
  if(contenedor.isConnected){nombreFicha(f);editarFicha(contenedor,f,nombreFicha)}
 }catch(e){contenedor.textContent=e.message}
}
