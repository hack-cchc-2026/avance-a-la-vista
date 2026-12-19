# Protección de main · G1

Seguimiento en [#12](https://github.com/hack-cchc-2026/avance-a-la-vista/issues/12). La integración de este documento y del diagnóstico deja intacta la configuración remota.

## Estado observado el 19 de diciembre de 2026

En `f0812edd`, GitHub informa que `main` está sin protección, con cero reglas activas y sin regla clásica. [CODEOWNERS](../.github/CODEOWNERS) asigna todos los archivos a @fsmw. Su rol estándar es `WRITE` y `viewerCanAdminister` es falso. Puede revisar cambios y gestionar PR. Hace falta un administrador o una cuenta con permiso específico para editar las reglas del repositorio.

## Configuración para el administrador

1. Abrir [Settings → Branches](https://github.com/hack-cchc-2026/avance-a-la-vista/settings/branches) en el repositorio oficial. Revisar primero las [reglas vigentes](https://github.com/hack-cchc-2026/avance-a-la-vista/rules?ref=refs%2Fheads%2Fmain). Si hay controles nuevos, conservarlos y comprobar su compatibilidad antes de continuar.
2. Crear una regla clásica con patrón exacto `main`. Si ya existe, editar la vigente. Activar **Require a pull request before merging**, **Require approvals** con una aprobación, **Require review from Code Owners** y **Dismiss stale pull request approvals when new commits are pushed**.
3. Activar **Allow specified actors to bypass required pull requests** y seleccionar únicamente la cuenta personal `fsmw`. Verificar que conserve acceso de escritura. No agregar equipos, aplicaciones ni roles completos a la excepción.
4. Activar **Require conversation resolution before merging** y **Do not allow bypassing the above settings** para que los administradores también estén sujetos a las restricciones. Mantener desactivadas **Allow force pushes** y **Allow deletions**. Dejar la rama operativa para integraciones. Conservar las comprobaciones de CI existentes.
5. Guardar y repetir el diagnóstico. Registrar la fecha, el SHA y las comprobaciones funcionales en #12.

La [excepción de PR de GitHub](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/managing-a-branch-protection-rule) se concede por actor y también permite a @fsmw omitir el PR. Puede usarla para integrar sus propios cambios. Para cambios ajenos, debe registrar su aprobación en el PR. Si se requiere impedir técnicamente el push directo incluso para @fsmw, hace falta una regla adicional de PR obligatorio para todos sin aprobaciones adicionales. Revisar entonces la combinación de reglas y la excepción.

## Diagnóstico reproducible

Desde la raíz, con Python 3 y GitHub CLI autenticado en github.com, ejecutar lo siguiente.

```sh
python3 -m unittest pruebas.test_proteccion_main
python3 pruebas/proteccion_main.py
```

Las pruebas usan datos sintéticos. El segundo comando consulta la rama remota y su CODEOWNERS en el repositorio oficial, independientemente de la rama del clon. Utiliza una consulta GraphQL y lecturas de la API REST. No escribe en GitHub ni muestra credenciales.

| Salida | Interpretación |
| --- | --- |
| 0 | La regla clásica visible coincide con el perfil. Falta confirmar el flujo real. |
| 1 | Falta un requisito o hay reglas adicionales que deben revisarse en conjunto. |
| 2 | La consulta no se completó. Verificar permisos, conexión y sesión de GitHub CLI. |

Las reglas heredadas, reglas adicionales y restricciones de escritura requieren revisión manual, incluso si son más estrictas. Nunca elimines controles para conseguir una salida 0. El diagnóstico comprueba la configuración visible, sin simular identidades ni intentar escribir en `main`.

## Evidencia necesaria para cerrar #12

- [ ] Con un PR real de un colaborador, comprobar que aparece una revisión obligatoria de @fsmw y que una aprobación ajena no basta.
- [ ] Después de aprobar, añadir en la rama del colaborador un cambio de contenido previsto. Comprobar que la aprobación queda invalidada y vuelve a requerirse la de @fsmw.
- [ ] En un PR de @fsmw, comprobar que puede integrar sin autoaprobarse, con las conversaciones resueltas y respetando el resto de controles.
- [ ] Verificar en la regla el bloqueo de eliminación y push forzado, incluidas excepciones. Evitar pruebas destructivas sobre `main`.
- [ ] Registrar el diagnóstico y los enlaces a esos PR, sin credenciales ni datos privados.

Referencias de GitHub para [reglas aplicables a una rama](https://docs.github.com/en/rest/repos/rules#get-rules-for-a-branch), [protección de ramas](https://docs.github.com/en/rest/branches/branch-protection) y [CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).
