'use strict';
async function fichaAPI(datos){
 const r=await fetch('/api/ficha',datos?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(datos)}:{});
 const x=await r.json();
 if(!r.ok)throw Error(x.error);
 return x;
}
function editarFicha(el,ficha,alGuardar){
 el.innerHTML=`<form class="ficha stack">
 <div><h2>Ficha de obra</h2><p class="muted">Estos datos se guardan en este equipo y se mantienen entre ensayos.</p></div>
 <label>Nombre de la obra<input required minlength="2" maxlength="100" name="nombre"></label>
 <label>Ubicación<input maxlength="100" name="ubicacion" placeholder="Comuna o sector"></label>
 <label>Responsable<input maxlength="100" name="responsable" placeholder="Nombre o equipo"></label>
 <div class="line"><button class="primary" type="submit">Guardar ficha</button><small role="status"></small></div>
 </form>`;
 const form=el.querySelector('form'),mensaje=form.querySelector('[role=status]');
 const mostrar=()=>{for(const campo of form.querySelectorAll('input'))campo.value=ficha[campo.name]};
 mostrar();
 form.onsubmit=async ev=>{
  ev.preventDefault();
  const boton=form.querySelector('button');
  boton.disabled=true;
  try{
   ficha=await fichaAPI({...Object.fromEntries(new FormData(form)),revision:ficha.revision});
   mostrar();alGuardar(ficha);mensaje.textContent='Ficha guardada · revisión '+ficha.revision;
  }catch(e){mensaje.textContent=e.message}
  finally{boton.disabled=false}
 };
}
