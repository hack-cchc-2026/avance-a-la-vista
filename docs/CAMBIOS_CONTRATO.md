# Conciliación contractual por partida

La herramienta de lectura `conciliar_cambios` recibe una partida de la revisión vigente. Usa las actas de esa partida con huella cotejada en GRAIL. El modelo recibe importes, operaciones y localizadores. La vista de la obra permite abrir los folios.

El alcance inicial cubre expedientes como DEMO-04 con contrato original, presupuesto con gastos generales, regla de reconocimiento por orden firmada, número de cambios a ejecutar y confirmación de gastos generales constantes. Reconoce montos enteros en CLP y códigos OC y CC. Una revisión de plano vigente comprueba la cotización y no genera un costo adicional. Una minuta sin firma no incorpora ingresos. El reconocimiento formal del mayor precio con costo comprometido del mismo valor se registra una vez como costo y una vez como ingreso. Un reconocimiento no acredita cobro.

El saldo pendiente se calcula por cambio para evitar que un excedente de uno oculte la falta de cobertura de otro. La recomendación ordena los saldos por monto. La utilidad proyectada descuenta el costo inicial y los adicionales del contrato original ampliado por ingresos reconocidos. La ficha registrada permanece intacta.

El lector admite los formatos documentales explícitos de este ensayo. Puede omitir cambios u órdenes con redacciones distintas. Si faltan costos requeridos, hay importes contradictorios o la proyección está pendiente, no entrega el total. Revisar siempre las órdenes y los folios antes de una decisión.

En `mvp`, ejecutar `python -m unittest test_cambios_contrato`. La prueba de integración usa GRAIL local y respuestas simuladas del proveedor.
