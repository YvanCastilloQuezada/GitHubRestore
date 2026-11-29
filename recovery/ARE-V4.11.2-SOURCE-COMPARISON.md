# ARE V4.11.2 — Comparación de fuentes

## Disponible en la rama
`are/v4.11-thematic-hub`, dentro del sector **ARE Temas**.

## Qué hace
- Compara registros importados desde el CSV F1.6.
- Agrupa **rutas divergentes**: misma ruta reportada por varias fuentes y al menos dos SHA distintos.
- Agrupa **SHA repetidos**: registros con un mismo SHA en distintas rutas o fuentes (posibles duplicados exactos).
- Presenta fuente, ruta y SHA para permitir inspección.
- No modifica archivos fuente, repositorios, ramas ni Git.

## Criterios
- Ruta: coincidencia literal después de quitar únicamente el prefijo `./`.
- SHA: igualdad literal del campo `blob_sha` suministrado.
- Registros sin SHA no participan en divergencia ni agrupación de SHA.
- El UI no valida si el hash es auténtico, no lee contenido, no determina equivalencia semántica ni recomienda automáticamente qué versión conservar.

## Límites
- Comparación por registros del CSV actualmente importado (memoria del navegador).
- No persistente; exportar CSV conserva los resultados y decisiones.
- La herramienta no calcula SHA por sí misma ni ejecuta pruebas de código.
- La coincidencia de ruta entre copias es una señal de comparación, no evidencia de equivalencia.
- Diferentes rutas con SHA iguales pueden ser duplicados exactos de contenido, pero su contexto/uso debe revisarse antes de consolidar.

## Flujo
1. Ejecutar F1.6 en el servidor.
2. Importar `thematic-candidates.csv` en ARE Temas.
3. Pulsar **Comparar fuentes**.
4. Revisar rutas divergentes y SHA repetidos.
5. Cambiar estados de revisión por candidato.
6. Exportar el CSV de revisión para preservar el trabajo.

**Estado de validación:** cambios hechos en GitHub por inspección de código; no se ha ejecutado el UI en navegador.