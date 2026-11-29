# ARE F1.17 — Lista priorizada de candidatos de recuperación

**Estado:** preselección técnica; no es autorización para portar, mergear ni reemplazar código.

## Criterios

- Diferencia respaldada por ruta/hash y presencia real en el paquete adquirido.
- Área funcional identificada por path y nombres de símbolos (análisis automatizado, heurístico).
- Se priorizan rutas activas de código y sus pruebas; se excluyen backups internos, artifacts, outputs, lockfiles y entornos instalados.
- La lista requiere inspección semántica, dependencias y pruebas antes de emitir decisión.

## WEB — candidatos de prioridad alta

| Prioridad | Ruta | Motivo de inspección |
|---|---|---|
| P0 | `client/src/pages/ArkiDesignFunnelPage.tsx` | Divergencia importante en el flujo generativo y el estado del funnel; canonical tiene símbolos de generación/contexto geométrico que no aparecen en backup. |
| P0 | `server/routers.ts` | Gran superficie de API; divergencias asociadas a generación, geometría, copiloto, ubicación y evidencia. Debe ser revisado por sub-router/procedure, no como archivo monolítico. |
| P0 | `shared/arkiDesignFunnel.ts` | Reglas de transición y control del funnel; canonical contiene autorizaciones/limits de transición adicionales detectados por firmas. |
| P0 | `server/agk/familyCompiler.ts` | Diferencia de compilación de familias/Shapes y datos de formas. |
| P0 | `server/agk/regeneration.ts` | Regeneración y adaptación de features AGK; canonical expone adaptadores y perfil geométrico adicionales. |
| P0 | `server/agk/types.ts` | Canonical contiene tipos feature-bridge para múltiples familias geométricas. |
| P1 | `server/arkiGeometryKernel.ts` | Adaptadores AGK/operational object presentes en canonical. |
| P1 | `shared/arkiDynamicFamilies.ts` | Tipos y familias geométricas; hay una gran diferencia de superficie de símbolos. Requiere comparación de tipos y tests. |
| P1 | `server/arkiIntegratedArchitectCycle.ts` | Evaluación arquitectónica funcional, regulatoria, topológica y genealogía de proyecto. |
| P1 | `shared/arkiNormativeEngine.ts` | Motores normativos y cumplimiento; revisar standards, inputs y tests. |
| P1 | `client/src/components/UPAO001MassingViewer3D.tsx` | Visualización de masa/volumen y transformaciones espaciales; canonical contiene validación de volumen y transformación de puntos. |
| P1 | `client/src/components/LocationPicker.tsx` | Diferencia de selección/coordenadas y reporte de candidatos; revisar normalización, estado y georreferenciación. |
| P1 | `client/src/components/ArkiRealityView.tsx` | Diferencias de visualización espacial/AR; revisar calibración y transformaciones antes de inferir pérdida o mejora. |
| P1 | `client/src/api/visual-field.ts` | Funciones de observación visual y propuesta detectadas en canonical; inspeccionar contrato/API y flujo de datos. |
| P1 | `client/src/api/sicl-client.ts` | Cambios de generación y API de Core; revisar cache, transporte y compatibilidad. |
| P1 | `client/src/components/CommandBar.tsx` | Comandos e intenciones/propuestas del copiloto. |
| P1 | `server/_core/arkiIdentity/auth.ts` | Canonical incluye funciones de verificación/revocación de JWT de sesión; tratar como seguridad crítica y no portar sin auditoría. |
| P2 | `client/src/App.tsx` | Router y rutas; backup/canonical difieren en páginas y puntos de entrada. |
| P2 | `client/src/components/PwaInstallPrompt.tsx` | Cambio de flujo de instalación PWA. |


## CORE — candidatos de prioridad alta

| Prioridad | Ruta | Motivo de inspección |
|---|---|---|
| P0 | `src/sicl/repository.py` | Canonical contiene persistencia, idempotencia, migración y validación de integridad del Initial Intake; aparecen múltiples funciones nuevas y pruebas asociadas. |
| P0 | `api/routes/v1.py` | Cambios en persistencia HTTP, errores/conflictos y validación del intake. |
| P0 | `api/schemas.py` | Schema de request Initial Intake presente en canonical. |
| P0 | `tests/test_api_v1.py` | Canonical contiene tests de replay, conflicto de versión, corrupción, proyecto inexistente y write/replay del intake. |
| P1 | `src/sicl/archi/transaction.py` | Canonical incluye aplicación de snapshot D2; revisar invariantes y transacción. |
| P1 | `src/sicl/copilot.py` | Parser de respuesta LLM; comparar validación de output, errores y contratos. |
| P1 | `src/sicl/domain.py` | Divergencia en modelo de dominio y capacidad multi-escala. |
| P1 | `api/routes/projects.py` | Cambios en la propagación de errores de comandos/proyectos. |
| P2 | `api/main.py` | Canonical tiene handler específico de integridad para Initial Intake. |


## WEB/CORE repetidos

- `SRC-03` y `SRC-07` son idénticos byte a byte: 46 archivos. Se deduplican como una sola evidencia, conservando ambos orígenes.
- WEB backup/canonical: 80 rutas con contenido distinto, 49 solo backup, 940 solo canonical.
- CORE backup/canonical: 33 rutas con contenido distinto, 2 solo backup, 35 solo canonical.


## Decisión de recuperación

Todos los candidatos permanecen `PENDING`. No se selecciona ganador por ser canonical, backup, tener más funciones o puntuar alto en keywords. Para cada candidato, el siguiente análisis debe incluir:

1. Diff semántico completo del archivo (sin divulgar credenciales ni datos secretos).
2. Dependencias directas e indirectas.
3. Tests de origen y cobertura de comportamiento.
4. Contratos/types/schemas afectados.
5. Riesgos de seguridad, geometría, persistencia y compatibilidad.
6. Evidencia reproducible y decisión: `KEEP_CANONICAL`, `RECOVER_FROM_BACKUP`, `MERGE_REQUIRES_REDESIGN`, `REJECT`, o `INSUFFICIENT_EVIDENCE`.
