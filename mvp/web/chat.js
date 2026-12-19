'use strict';
const archivoChat='odinia.demo.chat.'+document.body.dataset.usuario;
const flashConfigurado=document.body.dataset.flash==='1';
let localChat=true;
let hilos=[],actual=null,espera=null;
try{hilos=JSON.parse(sessionStorage.getItem(archivoChat)||'[]')}catch{}
const herramientas={DOC:'Vista previa',C01:'Costos',P02:'Dirección',R04:'Terreno',B03:'Bodega',T06:'Administración',S05:'Simulador',GRAIL:'Memoria'};
function guardarChat(){
 try{sessionStorage.setItem(archivoChat,JSON.stringify(hilos))}
 catch{aviso('El historial solo está disponible en esta pestaña.',true)}
}
// Las conversaciones de pestañas anteriores también pueden incluir diagnóstico interno.
const falloChat='No se pudo verificar la respuesta. Revisa el corte y vuelve a intentar.';
function textoAsistido(texto){
 return /\b(deepseek|flash)\b/i.test(texto)?falloChat:texto;
}
function exportarConversacion(hilo){
 return {ensayo:hilo.ensayo,turnos:hilo.turnos.map(t=>{
  const {pregunta,documento,impacto,respuesta:r}=t;
  const eventos=t.eventos.map(({tipo,ms,ronda,version,ensayo,codigo,datos,partida,herramientas,clase,fragmentos,cantidad})=>
   ({tipo:tipo==='proveedor'?'respuesta':tipo,ms,ronda,version,ensayo,codigo,datos,partida,herramientas,clase,fragmentos,cantidad}));
  const turno={pregunta,documento,impacto,eventos};
  if(!r)return {...turno,error:falloChat};
  const {version,ensayo,ms,bloques,fuentes,pasos,citas,discrepancias,operacion:o}=r;
  turno.respuesta={version,ensayo,ms,bloques,fuentes,pasos,citas,discrepancias,
   texto:textoAsistido(r.texto),consultas:r.llamadas?.length||0,
   operacion:o&&{extension:o.extension,refuerzo:o.refuerzo,neto:o.deepseek,motor:o.motor}};
  return turno;
 })};
}
function burbuja(turno){
 const r=turno.respuesta,o=r?.operacion;
 const pregunta=`<div class="mensajeYo">${turno.documento?`<small>${esc(turno.documento)}</small>`:''}<span>${esc(turno.pregunta)}</span></div>`;
 if(r?.origen==='reglas')return pregunta+`<article class="mensajeIA">
 <div class="between"><b>OdinIA · Reglas locales</b><small>v${r.version} · Sin llamadas externas</small></div>
 ${r.bloques.map(b=>`<p>${esc(b.texto)}</p><small>Fuente · ${esc(b.fuente)}</small>`).join('')}</article>`;
 if(!r)return pregunta+`<div class="notice warn">${falloChat} <button class="repetir small">Reintentar</button></div>${actividad(turno.eventos)}`;
 return pregunta+`<article class="mensajeIA"><div class="between"><b>OdinIA · Consulta asistida</b>
 <small>v${r.version} · ${r.llamadas.length} llamadas · ${num(r.ms/1000,1)} s</small></div>
 ${turno.documento?`<div class="sp">${tag(turno.impacto?'Vista previa · sin aplicar al analizar':'Documento · solo lectura',true)}</div>`:''}
 <p>${esc(textoAsistido(r.texto))}</p>
 ${turno.impacto?`<div class="notice ${turno.impacto.utilidad<0?'warn':''}"><b>Impacto del archivo · ${diff(turno.impacto.utilidad)} CLP</b><p>Entrega ${esc(turno.impacto.antes.entrega)} → ${esc(turno.impacto.despues.entrega)} · ${num(turno.impacto.dias)} días de variación</p></div>`:''}
 ${r.discrepancias?.length?`<div class="notice warn sp"><b>Discrepancias documentales · revisar con jefatura</b>
 ${r.discrepancias.map(x=>`<p>${esc(x)}</p>`).join('')}${btn('archivo','Ver fuentes originales','small sp')}</div>`:''}
 ${r.citas?.length?`<details class="traza" open><summary>Referencias del documento</summary>${r.citas.map(x=>`<p><b>${esc(x.id)} · ${esc(x.origen)}</b> · ${esc(x.texto)}</p>`).join('')}</details>`:''}
 ${o?`<div class="cuenta"><div class="between"><b>Beneficio neto proyectado</b>${tag('Cálculo coincidente')}</div>
 <strong>${money(o.deepseek)}</strong>
 <div>Extensión evitada (${money(o.extension)}) − refuerzo adicional (${money(o.refuerzo)})</div>
 <small>Beneficio calculado · ${money(o.deepseek)} &nbsp; / &nbsp; Motor de obra · ${money(o.motor)}</small></div>`:''}
 <div class="actions sp">${r.fuentes.map(k=>tag(esc(k+' · '+herramientas[k]))).join('')}</div>
 ${actividad(turno.eventos)}
 <details class="traza"><summary>Ver ejecución y fuentes</summary>
 ${r.pasos.map(t=>`<div class="sp"><b>Ronda ${t.ronda} · ${esc(t.solicitud.partida)}</b>
 ${Object.entries(t.datos).map(([k,v])=>`<details><summary>${esc(k+' · '+herramientas[k])}</summary>
 ${Object.entries(v).map(([a,b])=>row(esc(a.replaceAll('_',' ')),esc(b))).join('')}</details>`).join('')}</div>`).join('')}
 </details></article>`;
}
function chat(){
 const lista=hilos.filter(h=>h.ensayo===s.ronda);
 if(actual?.ensayo!==s.ronda)actual=lista[0]||null;
 const turnos=actual?.turnos||[],trabajando=espera&&espera.hilo===actual;
 const ejemplos=data.sugerencias;
 const botones=ejemplos.map(q=>`<button class="ejemploChat">${esc(q)}</button>`).join('')||
  '<p>Agrega partidas y fechas al cierre para obtener sugerencias. Puedes escribir una consulta libre.</p>';

 return `<div class="dialogo"><aside><button id="nuevoChat" class="primary">＋ Nueva conversación</button>
 <div class="atajosChat"><div class="over">Obra en curso</div>
 ${btn('archivo','Memoria documental')}${btn('resumen','Resumen del cierre')}${btn('controller','Investigación de obra')}${btn('gemelos','Gemelos digitales')}</div>
 <div class="historialChat"><div class="over sp">Historial del ensayo</div>
 ${lista.map((h,i)=>`<button class="hilo ${h===actual?'elegido':''}" data-hilo="${i}">${esc(h.turnos[0]?.pregunta||'Consulta en curso')}</button>`).join('')||'<small>Las conversaciones se guardan en esta pestaña.</small>'}
 </div>
 <div class="versionServidor">${versionServidor()}</div>
 </aside><section class="conversacion">
 <div class="between cabChat"><div><h2>OdinIA · Chat de obra</h2><small>DEMO-01 · v${data.version}</small></div>
 <div class="actions">${flashConfigurado?`<label><input type="checkbox" id="motorChat" ${localChat?'':'checked'} ${espera?'disabled':''}> Autorizar consultas externas en esta pestaña</label>`:''}

 ${turnos.length?`<button id="exportarChat" class="small">Descargar JSON</button><button class="small" id="borrarChat">Eliminar</button>`:''}</div></div>
 <div id="mensajes" role="log" aria-live="polite">
 ${!turnos.length&&!trabajando?`<div class="bienvenida"><img src="/marca.svg" alt="" width="50">
 <h1>¿Qué investigamos en la obra?</h1>
 <p>Elige una pregunta o escribe la tuya. Podrás ver qué datos de la obra se consultan y qué evidencia respalda la respuesta.</p>
 ${botones}</div>`:''}
 ${turnos.map(burbuja).join('')}
 ${turnos.length&&!trabajando?`<details><summary>Preguntas del corte · v${data.version}</summary>${botones}</details>`:''}
 ${trabajando?`<div class="mensajeYo">${esc(espera.pregunta)}</div><div id="actividadViva">${actividad(espera.eventos,true)||'Conectando con el controller…'}</div>`:''}
 </div>
 <div id="adjuntoChat"></div>
 <form id="escribir">
 <input type="file" hidden id="archivoChat" multiple accept=".csv,.xlsx,.txt,.pdf,.docx">
 <button type="button" id="adjuntar" title="CSV, XLSX, PDF, DOCX o TXT" aria-label="Adjuntar documentos">＋ <span>Adjuntar</span></button>
 <textarea aria-label="Mensaje para OdinIA" placeholder="Pregunta o arrastra un documento…" rows="2" maxlength="800" required></textarea>
 <button class="primary" type="submit" ${espera?'disabled':''}>Enviar ↑</button></form>
 <small class="pieChat">${localChat?'Sin conexión externa · Cada pregunta se consulta por separado. Para cargar planillas usa Importar datos.':'Solo datos sintéticos. El servicio externo recibe tu pregunta, hasta seis preguntas previas autorizadas del mismo cierre y datos de herramientas.'}</small>
 </section></div>`;
}
function prepararChat(){
 const log=$('#mensajes'),form=$('#escribir'),campo=form.querySelector('textarea');
 log.scrollTop=log.scrollHeight;
 if($('#motorChat'))$('#motorChat').onchange=e=>{
  const texto=campo.value;
  if(!e.target.checked&&texto.length>500){
   e.target.checked=true;aviso('Acorta la pregunta a 500 caracteres para usar reglas locales.',true);return;
  }
  localChat=!e.target.checked;
  render();$('#escribir textarea').value=texto;
 };
 prepararAdjunto(form,campo);
 $('#nuevoChat').onclick=()=>{actual={ensayo:s.ronda,turnos:[]};render()};
 document.querySelectorAll('[data-hilo]').forEach(el=>el.onclick=()=>{
  actual=hilos.filter(h=>h.ensayo===s.ronda)[Number(el.dataset.hilo)];render();
 });
 if($('#borrarChat')){
  $('#borrarChat').disabled=espera?.hilo===actual;
  $('#borrarChat').onclick=()=>{
   if(confirm('¿Eliminar esta conversación del navegador?')){
    hilos=hilos.filter(h=>h!==actual);actual=null;guardarChat();render();
   }
  };
  $('#exportarChat').onclick=()=>{
   const a=document.createElement('a');
   a.href=URL.createObjectURL(new Blob([JSON.stringify(exportarConversacion(actual),null,2)],{type:'application/json'}));
   a.download='odinia-ensayo-'+s.ronda+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };
 }
 document.querySelectorAll('.ejemploChat').forEach(el=>el.onclick=()=>{campo.value=el.textContent;campo.focus()});
 document.querySelectorAll('.repetir').forEach(el=>el.onclick=()=>{
  campo.value=el.parentElement.previousElementSibling.querySelector("span").textContent;campo.focus();
 });
 campo.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();form.requestSubmit()}};
 form.onsubmit=async e=>{
  e.preventDefault();
  const adjunto=adjuntos.get(actual);
  if(localChat&&adjunto){aviso('Revisa o quita el adjunto antes de consultar el cierre local.',true);return}
  if(adjunto && (adjunto.error||!adjunto.token||adjunto.version!==data.version||adjunto.tipo==='texto'&&!$('#aceptarTexto')?.checked)){
   aviso('Revisa el adjunto antes de enviarlo.',true);return;
  }
  const pregunta=campo.value.trim()||(adjunto?preguntaDoc:'');
  if(!pregunta||espera)return;
  if(localChat&&pregunta.length>500){aviso('Acorta la pregunta a 500 caracteres.',true);return}
  const hilo=actual||{ensayo:s.ronda,turnos:[]};
  actual=hilo;espera={hilo,pregunta,version:data.version,eventos:[],adjunto};
  hilos=[hilo,...hilos.filter(h=>h!==hilo)];
  const previas=hilo.turnos.filter(t=>t.respuesta?.version===data.version&&t.respuesta.origen!=='reglas').slice(-6).map(t=>t.pregunta);
  render();
  const turno={pregunta,eventos:espera.eventos,documento:adjunto?.nombre,impacto:adjunto?.impacto};
  try{
   if(localChat){
    const r=await api('controller',{pregunta,proveedor:'reglas',version:espera.version});
    if(r.origen!=='reglas'||r.version!==data.version||r.ensayo!==hilo.ensayo)throw Error('El cierre cambió. Vuelve a consultar.');
    turno.respuesta=r;
   }else turno.respuesta=await recibirEventos(espera,previas);
   if(adjunto)adjunto.analizado=true;
  }
  catch{turno.error=falloChat}
  hilo.turnos.push(turno);espera=null;guardarChat();
  if(tab==='chat'){
   if(actual===hilo){
    const borrador=$('#escribir textarea').value;
    render();$('#escribir textarea').value=borrador;$('#escribir textarea').focus();
   }
   else prepararAdjunto($('#escribir'),$('#escribir textarea'));
  }
 };
}
function destacado(e){
 const d=e.datos;
 switch(e.codigo){
  case 'S05':return d.personas+' personas · entrega '+d.entrega;
  case 'P02':return 'Sin holgura · '+(d.criticas||'ninguna partida');
  case 'R04':return d.d0;
  case 'T06':return d.fase;
  case 'B03':return Object.values(d).find(v=>String(v).includes('faltante al corte')&&!/ · 0[.]000 /.test(v))||d.estado;
  case 'C01':return 'Utilidad '+money(d.utilidad);
  case 'GRAIL':return d.estado;
  default:return '';
 }
}
function actividad(eventos,abierta=false){
 if(!eventos?.length)return '';
 const items=eventos.map(e=>{
  const nombres={
   contraste:'Comparación con GRAIL · '+e.cantidad+' diferencias',
   documento:'Adjunto · '+e.fragmentos+' referencias · '+(e.clase==='texto'?'lectura':'simulación sin aplicar'),
   cierre:'Cierre v'+e.version+' · ensayo '+e.ensayo,
   consulta:'Consultando fuentes · ronda '+e.ronda,
   proveedor:'Respuesta recibida',
   plan:'Herramientas elegidas para '+e.partida+' · '+e.herramientas?.join(', '),
   herramienta:e.codigo+' · '+herramientas[e.codigo],
   verificacion:'Comprobando fuentes y cifras',
   correccion:'Respuesta descartada · se pide una corrección',
   fin:'Respuesta verificada'
  };
  const texto=esc(nombres[e.tipo]);
  const contenido=e.datos?`<details><summary>${texto} <small>${esc(destacado(e))}</small></summary>
   ${Object.entries(e.datos).map(([k,v])=>row(esc(k.replaceAll('_',' ')),esc(v))).join('')}</details>`:texto;
  return `<li><div>${contenido}</div><time>+${num(e.ms/1000,2)} s</time></li>`;
 });
 return `<details class="actividad" ${abierta?'open':''}><summary>${abierta?'Ejecución en vivo':'Cronología de la ejecución'}</summary>
 <ol>${items.join('')}</ol></details>`;
}

async function recibirEventos(solicitud,previas){
 const {pregunta,version,eventos}=solicitud;
 const res=await fetch('/api/chat/eventos',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({modo:'chat',version,pregunta,previas,documento:solicitud.adjunto?.token,
    compartir_texto:solicitud.adjunto?.tipo==='texto'})});
 if(!res.ok||!res.body)throw Error('No se pudo iniciar la consulta. Revisa el servidor.');
 const lector=res.body.getReader(),decoder=new TextDecoder();
 let buffer='';
 try{
  while(true){
   const {value,done}=await lector.read();
   if(done)throw Error('La conexión terminó sin una respuesta verificada.');
   buffer+=decoder.decode(value,{stream:true});
   const filas=buffer.split('\n');
   buffer=filas.pop();
   for(const fila of filas){
    const e=JSON.parse(fila);
    if(e.tipo==='error'){
     if(e.codigo===409){
      if(solicitud.adjunto)solicitud.adjunto.error='Vista previa vencida. Vuelve a adjuntar el documento.';
      await cargar();
     }
     throw Error(falloChat);
    }
    if(data.version!==version)throw Error('El cierre cambió. Vuelve a consultar.');
    if(e.tipo==='resultado'){
     if(e.version!==version||e.ensayo!==solicitud.hilo.ensayo)throw Error('La respuesta pertenece a otro cierre.');
     eventos.push({tipo:'fin',ms:e.ms});
     return e;
    }
    eventos.push(e);
    const panel=$('#actividadViva');
    if(panel&&actual===solicitud.hilo){
     const log=$('#mensajes'),seguir=log.scrollHeight-log.clientHeight-log.scrollTop<50;
     const abierto=panel.querySelector('.actividad')?.open??true;
     const abiertos=[...panel.querySelectorAll('li details')].map(d=>d.open);
     panel.innerHTML=actividad(eventos,true);
     panel.querySelector('.actividad').open=abierto;
     panel.querySelectorAll('li details').forEach((d,i)=>d.open=!!abiertos[i]);
     if(seguir)log.scrollTop=log.scrollHeight;
    }
   }
  }
 }finally{await lector.cancel().catch(()=>{})}
}

// Los tokens y el texto íntegro quedan fuera del historial y del JSON exportado.
const adjuntos=new WeakMap();
const preguntaDoc='Analiza el adjunto, contrasta con los gemelos e identifica riesgos y próximos pasos.';
function prepararAdjunto(form,campo){
 const panel=$('#adjuntoChat'),archivo=$('#archivoChat'),zona=$('.conversacion');
 const enviar=form.querySelector('[type=submit]');
 const adjunto=adjuntos.get(actual);
 campo.maxLength=localChat?500:800;
 $('#adjuntar').disabled=!!espera;
 $('#adjuntar').onclick=()=>archivo.click();
 archivo.onchange=()=>cargarAdjunto([...archivo.files],form,campo);
 zona.ondragover=e=>{e.preventDefault();zona.classList.add('arrastre')};
 zona.ondragleave=()=>zona.classList.remove('arrastre');
 zona.ondrop=e=>{
  e.preventDefault();zona.classList.remove('arrastre');
  if(!espera)cargarAdjunto([...e.dataTransfer.files],form,campo);
 };
 campo.required=!adjunto?.token;
 campo.placeholder=adjunto?.token?'Pregunta por el archivo o envía para analizar…':'Pregunta o arrastra un documento…';
 enviar.disabled=!!espera;
 panel.innerHTML='';
 if(!adjunto||espera?.hilo===actual)return;
 const a=adjunto,vencido=a.version!==data.version;
 enviar.disabled=localChat||!!espera||!a.token||!!a.error||vencido||a.tipo==='texto';
 panel.innerHTML=`<div class="bandeja">
 <div class="between"><b>${esc(a.nombre)}</b><button class="small" id="quitarDoc">Quitar</button></div>
 ${vencido?'El cierre cambió. Adjunta de nuevo.':a.error?`<div class="notice warn">${esc(a.error)}</div>`:
 a.cargando?'Leyendo y validando en el servidor local…':
 a.tipo==='texto'?`<details><summary>Revisar texto extraído · ${Object.keys(a.fragmentos).length} referencias</summary>
 ${Object.entries(a.fragmentos).map(([id,f])=>`<p><b>${id} · ${esc(f.origen)}</b> ${esc(f.texto)}</p>`).join('')}</details>
 <div class="line"><label>Fecha de referencia <input id="fechaDoc" type="date" value="${esc(a.propuesta.corte)}"></label>
 <button id="guardarDoc" class="small" type="button">Archivar evidencia</button></div>
 ${a.llamadas?`<small>Extracción · ${a.propuesta.hechos.filter(h=>h.metodo).length} propuestas · ${a.descartados} descartadas. Marca solo los datos respaldados para archivarlos.</small>
 <small>${a.llamadas.length} llamadas de extracción y priorización</small>`:''}
 ${vistaHechos(a.propuesta,a.fragmentos)}
 <small>Archivar conserva el texto local y proyecta hechos en GRAIL. No modifica los cálculos.</small>
 ${localChat?'<small>Vista previa local. Puedes archivar el acta o quitarla para preguntar por el cierre.</small>':`<label><input type="checkbox" id="aceptarTexto"> Enviar el texto al servicio externo para esta operación. Las citas del chat se guardan en esta pestaña.</label>
 <button type="button" class="small" id="extraerDoc" disabled>Extraer e investigar con asistencia externa</button>
 <span id="avanceDoc" role="status"></span>`}`:
 `<div>${a.leidas} ${a.leidas===1?"fila":"filas"} · ${a.filas.length} ${a.filas.length===1?"partida modificada":"partidas modificadas"} · Sin aplicar</div>
 ${a.errores.map(e=>`<p class="bad">${esc(e.archivo)} · fila ${e.fila} · ${esc(e.detalle)}</p>`).join('')}
 ${a.impacto?`<details><summary>Revisar cambios · ${diff(a.impacto.utilidad)} CLP · ${num(a.impacto.dias)} días</summary>
 ${impacto(a.impacto)}${cambios(a.filas)}</details>`:''}
 ${a.avisos.map(x=>`<p>${esc(x)}</p>`).join('')}
 ${localChat?'<small>Vista previa local. Usa Importar datos para aplicar la planilla.</small>':a.analizado?`<button class="small" id="confirmarDoc">Aplicar al cierre…</button>`:'<small>El servicio externo recibe medidas y cambios. Los respaldos libres permanecen en el servidor.</small>'}`}</div>`;
 $('#quitarDoc').onclick=()=>{adjuntos.delete(actual);archivo.value='';prepararAdjunto(form,campo)};
 const guardar=$('#guardarDoc');
 if(guardar){
  $('#fechaDoc').onchange=ev=>{
   if(ev.target.value)cargarAdjunto(a.files,form,campo,ev.target.value);
  };
  guardar.onclick=async()=>{
   const seleccion=[...panel.querySelectorAll('[data-hecho]:checked')].map(el=>Number(el.dataset.hecho));
   if(espera||!confirm('¿Archivar el texto, los hechos locales y '+seleccion.length+' propuestas de la extracción para el '+a.propuesta.corte+'?'))return;
   const hilo=actual;
   guardar.disabled=enviar.disabled=true;
   try{
    const res=await api('accion',{accion:'archivar',token:a.token,version:a.version,corte:a.propuesta.corte,seleccion});
    adjuntos.delete(hilo);
    if(tab==='chat'&&actual===hilo)tab='archivo';
    await cargar(res);aviso('Acta archivada · v'+res.version);
   }catch(e){aviso(e.message,true);guardar.disabled=false}
  };
 }
 const aceptar=$('#aceptarTexto');
 if(aceptar){
  const extraer=$('#extraerDoc'),estado=$('#avanceDoc');
  aceptar.onchange=()=>{extraer.disabled=enviar.disabled=!aceptar.checked||!!espera};
  extraer.onclick=async()=>{
   if(espera||!aceptar.checked||a.procesando)return;
   const hilo=actual;
   a.procesando=true;
   extraer.disabled=aceptar.disabled=enviar.disabled=guardar.disabled=true;
   estado.textContent='El servicio externo está leyendo el acta y contrastando diferencias con los gemelos…';
   try{
    const res=await api('chat/extraer',{version:a.version,token:a.token,compartir_texto:true});
    Object.assign(a,res);
   }catch(e){aviso(e.message,true)}
   finally{
    a.procesando=false;
    if(actual===hilo&&tab==='chat'&&adjuntos.get(hilo)===a){
     prepararAdjunto($('#escribir'),$('#escribir textarea'));
     panel.scrollTop=0;
    }
   }
  };
  if(a.procesando){
   extraer.disabled=aceptar.disabled=enviar.disabled=guardar.disabled=true;
   estado.textContent='Extracción en curso…';
  }
 }

 const aplicar=$('#confirmarDoc');
 if(aplicar)aplicar.onclick=async()=>{
  if(espera||!confirm('¿Aplicar los cambios de '+a.filas.length+' partidas al cierre? Se invalidarán las verificaciones anteriores.'))return;
  const hilo=actual;
  aplicar.disabled=enviar.disabled=true;
  try{
   const res=await api('aplicar',{version:a.version,token:a.token});
   adjuntos.delete(hilo);motivo='';await cargar(res);aviso('Carga confirmada · v'+res.version);
  }catch(e){
   a.error=e.message;
   if(tab==='chat'&&actual===hilo)prepararAdjunto($('#escribir'),$('#escribir textarea'));
   aviso(e.message,true);
  }
 };
}
async function cargarAdjunto(files,form,campo,corte=c.corte){
 if(!files.length||espera)return;
 if(!actual)actual={ensayo:s.ronda,turnos:[]};
 const hilo=actual;
 const a={files,nombre:files.map(f=>f.name).join(' · '),version:data.version,cargando:true};
 adjuntos.set(hilo,a);prepararAdjunto(form,campo);
 try{
  const archivos=await codificarArchivos(files);
  const tabla=files.every(f=>/\.(csv|xlsx)$/i.test(f.name));
  if(!tabla&&(files.length!==1||!(/\.(txt|docx|pdf)$/i.test(files[0].name))))throw Error('Adjunta una sola acta PDF, DOCX o TXT, o un lote de hasta cinco CSV y XLSX.');
  const r=tabla?await api('previsualizar',{archivos,version:a.version}):await api('chat/documentos',{archivo:archivos[0],version:a.version,corte});
  Object.assign(a,r);
 }catch(e){a.error=e.message}
 a.cargando=false;
 if(actual===hilo&&tab==='chat'&&adjuntos.get(hilo)===a)prepararAdjunto($('#escribir'),$('#escribir textarea'));
}

const magnitudes={personal:'Dotación confirmada',avance:'Avance aceptado',placa:'Reposición de placa',
 dias_restantes:'Días restantes',ac_clp:'Costo real',etc_clp:'Costo pendiente'};
function medida(h){
 if(h.campo==='personal')return num(h.valor)+' personas';
 if(h.campo==='avance')return num(h.valor)+' '+(c.partidas.find(p=>p.id===h.partida)?.unidad||'');
 if(h.campo.endsWith('_clp'))return money(h.valor);
 return esc(h.valor);
}
function revisionAutomatica(i){
 if(!i)return '';
 return `<div class="autoDoc"><div class="between"><b>Investigación automática · ${esc(magnitudes[i.campo])}</b>
 ${i.prioritario?tag('Prioridad sugerida'):''}</div>
 <small>Cierre v${i.version} · ${esc(i.corte)} · GRAIL al investigar · ${esc(i.memoria)}</small>
 ${i.evidencias.map(e=>`<div><b>${esc(e.nombre)}</b> · ${esc(e.indicador)} · ${esc(e.valor)}
 <small>${esc(e.fuente)} · ${esc(e.estado)}</small></div>`).join('')}
 <p><b>Para jefatura</b> · ${esc(i.siguiente)}</p></div>`;
}
function vistaHechos(d,fragmentos){
 let indice=0;
 const hechos=d.hechos.map(h=>h.metodo?`<label class="propuestaFlash"><input type="checkbox" data-hecho="${indice++}">
 <b>Extracción · ${esc(h.partida)} · ${esc(magnitudes[h.campo])} · ${medida(h)}</b>
 <small>${esc(h.ref)} · ${esc(fragmentos[h.ref].origen)} · «${esc(fragmentos[h.ref].texto)}»</small></label>`:`<div>${esc(h.ref)} · ${esc(h.partida)} · ${esc(magnitudes[h.campo])} · <b>${medida(h)}</b></div>`).join('');
 const alertas=d.contrastes.map(x=>`<div class="notice warn">Posible contradicción · ${esc(x.partida)} · ${esc(magnitudes[x.campo])} · v${x.anterior} (${medida({...x,valor:x.antes})}) frente a ${esc(x.ref)} (${medida({...x,valor:x.despues})})</div>`).join('');
 return (hechos||'<small>Sin datos comparables. Revisa que cada línea incluya la partida y la medida.</small>')+alertas+(d.investigaciones||[]).map(revisionAutomatica).join('');
}
function archivo(){
 return title('Memoria documental',btn('chat','Adjuntar en el chat','primary'))+
 `<div id="documentos" class="stack" aria-live="polite">Consultando archivo…</div>`;
}
async function leerArchivo(panel,intentos=0){
 try{
  const r=await api('archivo');
  if(!panel.isConnected)return;
  if(r.version!==data.version){await cargar();return}
  const docs=r.documentos;
  const pares=docs.flatMap(d=>d.contrastes.map(x=>({d,x,informe:d.investigaciones?.find(i=>i.partida===x.partida&&i.campo===x.campo)}))
  .sort((a,b)=>Number(!!b.informe?.prioritario)-Number(!!a.informe?.prioritario)));
  function fuente(d,ref,valor){
   const cita=d.fragmentos[ref];
   return `<div class="fuenteDoc"><strong>${valor}</strong><p>«${esc(cita.texto)}»</p>
    <small>v${d.version} · ${esc(d.nombre)} · ${esc(ref)} · ${esc(cita.origen)}</small></div>`;
  }
  const pendientes=docs.filter(d=>!d.verificado).length;
  panel.innerHTML=`<section class="card"><div class="between"><h2>Ensayo ${r.ensayo} · ${docs.length} documentos</h2>
   ${tag(pendientes?'GRAIL · '+pendientes+' por sincronizar':docs.length?'GRAIL · Verificada':'Sin documentos',pendientes>0)}
   <button id="recargarArchivo" class="small">Actualizar</button></div>
   <p>Se comparan datos explícitos de la misma partida y fecha. Las diferencias requieren revisión humana.</p>
   <details><summary>Cómo redactar un acta comparable</summary><p>Incluye el código en cada línea. Por ejemplo, «P165 · Dotación confirmada: 8 personas» o «P165 · Reposición de placa sin confirmar». Comprueba los datos detectados antes de archivar. Para redacción libre, autoriza el envío y elige Extraer e investigar con asistencia externa.</p></details></section>
   ${pares.map(({d,x,informe})=>`<section class="card"><div class="between"><h2>${esc(x.partida)} · ${esc(magnitudes[x.campo])}</h2>
   ${tag('Posible contradicción · '+esc(d.corte),true)}</div><div class="cols sp">
   ${fuente(docs.find(a=>a.version===x.anterior),x.ref_anterior,medida({...x,valor:x.antes}))}
   ${fuente(d,x.ref,medida({...x,valor:x.despues}))}</div>
   ${revisionAutomatica(informe)}
   <button class="small sp" data-contraste="${esc(x.partida)}">Investigar en el chat →</button></section>`).join('')}
   ${docs.map(d=>`<section class="card"><div class="between"><h2>v${d.version} · ${esc(d.nombre)}</h2>${tag(esc(d.corte))}</div>
   ${d.hechos.map(h=>row(esc((h.metodo?'Extracción · ':'')+h.ref+' · '+h.partida+' · '+magnitudes[h.campo]),medida(h))).join('')||'<p>Sin datos comparables.</p>'}
   <details><summary>Ver referencias originales</summary>${Object.entries(d.fragmentos).map(([k,f])=>`<p><b>${esc(k)} · ${esc(f.origen)}</b> · ${esc(f.texto)}</p>`).join('')}</details></section>`).join('')}`;
  $('#recargarArchivo').onclick=()=>leerArchivo(panel);
  panel.querySelectorAll('[data-contraste]').forEach(b=>b.onclick=()=>{
   actual={ensayo:s.ronda,turnos:[]};go('chat');
   const campo=$('#escribir textarea');
   campo.value='Consulta GRAIL. ¿Qué contradicciones documentales hay en '+b.dataset.contraste+' y qué debe verificar jefatura?';
   campo.focus();
  });
  if(pendientes&&intentos<8)setTimeout(()=>{if(panel.isConnected&&!panel.querySelector('details[open]'))leerArchivo(panel,intentos+1)},4000);
 }catch(e){if(panel.isConnected)panel.textContent=e.message}
}
function versionServidor(){
 const sha=document.body.dataset.commit;
 return sha?`Servidor <code title="${esc(sha)}">${esc(sha.slice(0,8))}</code>`:'Versión no disponible';
}
async function actualizarVersionServidor(){
 if(document.hidden||!document.querySelector('.versionServidor'))return;
 try{
  const respuesta=await fetch('/api/version',{cache:'no-store'});
  if(!respuesta.ok)return;
  const {commit}=await respuesta.json();
  if(typeof commit!=='string'||commit===document.body.dataset.commit)return;
  document.body.dataset.commit=commit;
  const pie=document.querySelector('.versionServidor');
  if(pie)pie.innerHTML=versionServidor();
 }catch{/* Conservar la última versión conocida al perder conexión. */}
}
document.addEventListener('visibilitychange',actualizarVersionServidor);
setInterval(actualizarVersionServidor,60000);
