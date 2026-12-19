// Ejecutar con node --test pruebas/consultas-41/historial.test.cjs
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const chat = {
  document: {body: {dataset: {}}, addEventListener() {}},
  setInterval() {},
  esc: String, money: String, num: String, tag: String,
};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../../mvp/web/chat.js'), 'utf8'), chat);

test('El historial conserva evidencia y omite el diagnóstico incluso en conversaciones antiguas', () => {
  const llamada = {modelo: 'servicio-privado-v23', id: 'id-interno', tokens: 123};
  const eventos = [{tipo: 'proveedor', ...llamada}];
  const respuesta = {
    origen: 'servicio-privado', version: 1, ensayo: 1, ms: 100,
    llamadas: [llamada], salida_modelo: llamada, texto: 'Resultado comprobado',
    pasos: [], fuentes: ['P02'], citas: [{id: 'F1', origen: 'Acta', texto: 'Recepción'}],
    operacion: {motor: 800000, deepseek: 800000, extension: 900000, refuerzo: 100000},
  };
  const turnos = [
    {pregunta: '¿Qué cambia?', eventos, respuesta},
    {pregunta: '¿Y el plazo?', eventos, error: 'DeepSeek Flash · id-interno'},
  ];
  const informe = chat.exportarConversacion({ensayo: 1, turnos});
  for (const contenido of [JSON.stringify(informe), ...turnos.map(chat.burbuja)]) {
    assert.doesNotMatch(contenido, /deepseek|flash|proveedor|modelo|servicio-privado|id-interno/i);
  }
  const r = informe.turnos[0].respuesta;
  assert.equal(r.operacion.neto, 800000);
  assert.equal(r.fuentes[0], 'P02');
  assert.equal(r.citas[0].texto, 'Recepción');
  assert.ok(informe.turnos[1].error);
});
