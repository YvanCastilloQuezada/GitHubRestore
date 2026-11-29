# ARE F1.18 — Protocolo de consolidación basado en evidencia

## Objetivo
Convertir la preselección de F1.17 en decisiones reproducibles, sin permitir que la similitud, el tamaño del archivo, la fecha, la autoridad aparente del repositorio o la preferencia por canonical/backup determinen automáticamente la selección.

## Estado de los candidatos
Todos los candidatos comienzan `PENDING`. No se portará código ni se realizará merge/deploy.

## Estados permitidos
- `PENDING`: pendiente de análisis.
- `KEEP_CANONICAL`: el comportamiento actual es respaldado por evidencia suficiente; no se cambia.
- `RECOVER_FROM_BACKUP`: el respaldo aporta comportamiento validado que falta en canonical y puede portarse aislado.
- `MERGE_REQUIRES_REDESIGN`: hay comportamiento valioso en ambos, pero sus contratos/invariantes son incompatibles.
- `REJECT`: el candidato no es útil, está obsoleto, inseguro o duplica capacidad vigente, con evidencia explícita.
- `INSUFFICIENT_EVIDENCE`: faltan archivos, tests, dependencias, historial o contexto.

## Requisitos de cada ficha de candidato
1. **Identidad:** ID ARE estable, sistema (WEB/CORE), módulo, ruta, fuente, SHA-256.
2. **Genealogía:** copias idénticas, divergencias, fecha/historial disponible y parentesco probable.
3. **Contrato:** API pública, tipos, schema, eventos, inputs/outputs, estado/persistencia.
4. **Capacidad:** descripción funcional comprobada y caso de uso.
5. **Dependencias:** imports directos, dependencias de runtime, motor externo, datos/config.
6. **Pruebas:** tests encontrados, resultados ejecutables, casos adversariales, brechas de cobertura.
7. **Riesgos:** seguridad, secretos, integridad, compatibilidad, geometría, datos, deuda.
8. **Comparación:** tabla por comportamiento, no solo líneas de diff.
9. **Decisión:** estado permitido, razón, evidencia vinculada, revisor y fecha.
10. **Plan de acción:** si se recupera, port mínimo, pruebas previas, aislamiento, reversión y prohibición de merge automático.

## Orden de revisión

### A — CORE: persistencia e integridad
- `src/sicl/repository.py`
- `api/routes/v1.py`
- `api/schemas.py`
- `src/sicl/archi/transaction.py`
- `api/main.py`
- `tests/test_api_v1.py`

La canonical incorpora señales de nuevas funciones de integridad, idempotencia, migración, persistencia Initial Intake y snapshot D2. Por riesgo, esta familia debe analizarse primero. No es recomendación de aceptación hasta revisar invariantes y pruebas.

### B — CORE: Copiloto
- `src/sicl/copilot.py`
- `src/sicl/domain.py`
- `src/sicl/cli.py`
- `api/routes/projects.py`

Comparar parser/validación de respuestas, errores, contratos y límites entre LLM, dominio y API.

### C — WEB: geometría/AGK
- `server/agk/familyCompiler.ts`
- `server/agk/regeneration.ts`
- `server/agk/types.ts`
- `server/arkiGeometryKernel.ts`
- `shared/arkiDynamicFamilies.ts`
- pruebas del compilador/familias y ciclo arquitectónico

No recuperar geometría sin pruebas de topología, validez, transformaciones, tolerancias, determinismo y regresiones.

### D — WEB: funnel y generación
- `client/src/pages/ArkiDesignFunnelPage.tsx`
- `server/routers.ts` (analizar procedures por sección)
- `shared/arkiDesignFunnel.ts`
- `server/arkiIntegratedArchitectCycle.ts`

Comparar transiciones, conteos, autorización, requisitos, generación y evidencia.

### E — WEB: normativa y visualización espacial
- `shared/arkiNormativeEngine.ts`
- `client/src/components/UPAO001MassingViewer3D.tsx`
- `client/src/components/LocationPicker.tsx`
- `client/src/components/ArkiRealityView.tsx`
- `client/src/api/visual-field.ts`
- `client/src/api/sicl-client.ts`

Validar con inputs, tests, CRS, transformaciones, estados de error y compatibilidad de transporte.

### F — seguridad de identidad
- `server/_core/arkiIdentity/auth.ts`
- rutas HTTP/OIDC relacionadas
- `server/_core/arkiIdentityBridge.ts`

Revisión aislada: revocación, expiración, verificación, cookies, sesiones, permisos y secretos. No copiar credenciales ni valores sensibles a informes.

## Gates para recuperar

- G1: source/hash y diff verificados.
- G2: comportamiento descrito con pruebas/reproducción.
- G3: contrato y dependencias entendidos.
- G4: tests del módulo y adversariales aprobados.
- G5: seguridad revisada.
- G6: plan de integración reversible aprobado.

Si un gate no tiene evidencia, no se marca verde. No se permite recuperaciones automáticas.

## Regla de consolidación
Primero una recuperación aislada de un candidato pequeño, luego tests; nunca lote de módulos sin trazabilidad. Canonical no se toca en ARE. Cualquier port futuro debe hacerse en una rama de integración separada, con aprobación expresa.