'use strict';
function importarCChC(){
 pantalla(`<div class="between title"><div><div class="over">Nueva obra · CChC</div>
 <h1>Importar presupuesto y programa</h1></div>${boton('obras','Volver a mis obras')}</div>
 <form class="card stack" id="cchc">
 <p>Selecciona los dos archivos de una misma obra. Podrás revisar los montos antes de crearla.</p>
 <div class="cols">
 <label>01 · Presupuesto de construcción<input name="presupuesto" type="file" accept=".xlsx" required></label>
 <label>02 · Carta Gantt<input name="programa" type="file" accept=".xlsx,.xml" required></label>
 </div><small>Presupuesto en Excel y programa en Excel o XML de MS Project. Usa las plantillas CChC con las fórmulas recalculadas.</small>
 <div><button class="primary">Ver vista previa</button></div></form>`);
}
function detalleCChC(x){
 const uf=v=>Number(v).toLocaleString('es-CL',{maximumFractionDigits:4})+' UF';
 const tabla=(titulo,encabezado,filas)=>`<details class="partida"><summary><b>${filas.length} ${titulo}</b></summary>
 <div style="overflow:auto;max-height:380px"><table style="white-space:nowrap">
 <thead><tr>${encabezado.map(t=>`<th>${t}</th>`).join('')}</tr></thead>
 <tbody>${filas.map(f=>`<tr>${f.map(v=>`<td>${esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;
 return `<div class="cifras">${cifra('Costo directo',moneda(x.directo))}${cifra('Gastos generales',moneda(x.generales))}
 ${cifra('Venta neta',moneda(x.contrato))}${cifra('Total con IVA',moneda(x.bruto))}</div>
 <div class="card demo"><h3>Conciliación del costo directo</h3>
 <div class="cifras">${cifra('Presupuesto',uf(x.uf))}${cifra('Carta Gantt',uf(x.programa))}${cifra('Gantt menos presupuesto',uf(x.programa-x.uf))}</div>
 <p>El detalle suma el costo directo. La ficha distribuye ${moneda(x.directo)} entre las actividades según su peso en la Gantt.
 Este reparto es estimado. Hay ${x.tareas.filter(t=>!t.uf).length} actividades o hitos sin costo asignado. Las unidades y cantidades originales se conservan en el itemizado.</p></div>
 ${tabla('partidas del presupuesto',['Ítem','Descripción','Unidad','Cantidad','P. unitario','Total','CLP'],
 x.items.map(p=>[p.item,p.nombre,p.unidad,p.cantidad,uf(p.precio),uf(p.uf),moneda(p.pesos)]))}
 ${tabla('actividades del programa',['ID','EDT','Actividad','Predecesoras','Inicio','Fin','Días hábiles','Origen','CLP asignados'],
 x.tareas.map(t=>[t.id,t.edt,t.actividad,t.pre||'—',t.inicio,t.fin,t.dias,uf(t.uf),moneda(t.pesos)]))}`;
}
async function revisarCChC(form){
 async function leer(f){
  if(f.size>2000000)throw Error('Cada archivo debe pesar hasta 2 MB.');
  const bytes=new Uint8Array(await f.arrayBuffer());
  let s='';
  for(let i=0;i<bytes.length;i+=8192)s+=String.fromCharCode(...bytes.subarray(i,i+8192));
  return btoa(s);
 }
 const fd=new FormData(form);
 const archivos={presupuesto:await leer(fd.get('presupuesto')),programa:await leer(fd.get('programa'))};
 const x=await api('/cchc',{...archivos,accion:'vista'});
 pantalla(`<div class="between title"><div><div class="over">Vista previa · Sin guardar</div><h1>${esc(x.nombre)}</h1>
 <p>${esc(x.ubicacion)} · ${esc(x.inicio)} → ${esc(x.termino)}</p></div>${boton('cchc','Cambiar archivos')}</div>
 <section class="card">${detalleCChC(x)}</section>
 <div class="between barraGuardar"><p>Se creará una obra nueva sin avance ni costos ejecutados.</p>
 <div class="line">${boton('obras','Descartar')}<button class="primary" id="crearCChC">Confirmar importación</button></div></div>`);
 $('#crearCChC').onclick=()=>ejecutar(async()=>{
  const r=await api('/cchc',{...archivos,accion:'confirmar'});
  await cargar();editar(datos.obras.find(o=>o.id===r.id));
 });
}
