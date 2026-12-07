# ARE — Recovery & Evolution Engine
# Plan Maestro de las 12 Etapas

## Objetivo
Recuperar, consolidar y reconstruir software fragmentado, preservando
procedencia y evidencia, para luego integrar IAs como asesores (no autoridades).

---

## 🔵 FASE I: SANEAMIENTO Y RECONCILIACIÓN (Etapas 0-2)
*El objetivo es tener un "tronco" único y verificado.*

### Etapa 0 — RECONCILIACIÓN FORENSE (NUEVA)
- **Qué hace:** Escanear todas las ramas, worktrees y commits sueltos
  para localizar el código perdido (SQLite, poda, UI, etc.).
- **Entregable:** Mapa de "qué código está en qué rama" + unificación
  en rama base (`bonsai-base`).
- **Estado:** 🔴 No implementado (es el primer paso real).

### Etapa 1 — INVENTARIO Y GENEALOGÍA
- **Qué hace:** Identificar qué existe, dónde está, de qué commit
  procede, cómo evolucionó.
- **Entregable:** Inventario JSON/Markdown (ARE Scan).
- **Estado:** 🟢 Implementado (ARE Scan 0.1.1).

### Etapa 2 — VALIDACIÓN DE PROCEDENCIA
- **Qué hace:** Verificar commits reales, no manipulados, ascendencia
  válida.
- **Entregable:** Evidencia de procedencia verificada.
- **Estado:** 🟢 Implementado (GitProvenanceValidator).

---

## 🟡 FASE II: COMPRENSIÓN Y ESTRUCTURACIÓN (Etapas 3-5)
*El objetivo es entender el código y guardarlo en una base de datos relacional.*

### Etapa 3 — ANÁLISIS SEMÁNTICO
- **Qué hace:** Extraer estructura (funciones, clases, imports, llamadas).
- **Entregable:** Grafo semántico de dependencias.
- **Estado:** 🟡 Parcial (analyze_python OK, build_semantic_graph roto
  por contrato de `provenance_validator`).

### Etapa 4 — DESCOMPOSICIÓN TEMÁTICA (Asistida por IA)
- **Qué hace:** Extraer unidades semánticas. IA propone temas. ARE decide.
- **Entregable:** Fragmentos clasificados con evidencia.
- **Estado:** 🔴 No implementado.

### Etapa 4.5 — ENRIQUECIMIENTO SEMÁNTICO ASISTIDO (NUEVA)
- **Qué hace:** Una vez que ARE tiene fragmentos y dependencias en SQLite,
  la IA (Gemma) entra a **nombrar los temas, sugerir agrupaciones y
  proponer reconstrucciones**. La IA interpreta los datos que ARE ya
  estructuró; no hace el trabajo de base de datos.
- **Entregable:** Cajas temáticas con nombres significativos, agrupaciones
  sugeridas y propuestas de reconstrucción.
- **Estado:** 🔴 No implementado.

### Etapa 5 — CAJAS TEMÁTICAS (Persistencia SQLite)
- **Qué hace:** Guardar en SQLite fragmentos, temas y relaciones.
- **Entregable:** DB relacional (Repositorios, Ramas, Fragmentos,
  Dependencias, Cajas, MiembrosCaja).
- **Estado:** 🔴 No implementado (hay esqueleto en `are_experiment_store.py`).

---

## 🔴 FASE III: CONSOLIDACIÓN Y RECONSTRUCCIÓN (Etapas 6-9)
*El objetivo es unir fragmentos de varias ramas y reconstruir un árbol funcional.*

### Etapa 6 — AGREGACIÓN Y COMPARACIÓN
- **Qué hace:** Incorporar fragmentos de otras ramas a las cajas.
  Comparar versiones, duplicidades, conflictos.
- **Estado:** 🔴 No implementado.

### Etapa 7 — EVALUACIÓN
- **Qué hace:** Determinar qué conservar, recuperar, consolidar, obsoleto.
- **Estado:** 🔴 No implementado.

### Etapa 8 — TRASPLANTE Y RECONSTRUCCIÓN
- **Qué hace:** Recuperar componentes, resolver dependencias, reconstruir.
- **Estado:** 🔴 No implementado.

### Etapa 9 — PODA CONTROLADA
- **Qué hace:** Retirar del clon solo lo extraído, preservado y verificado.
- **Estado:** 🔴 No implementado.

---

## 🟢 FASE IV: VALIDACIÓN E INTEGRACIÓN (Etapas 10-11)
*El objetivo es validar y documentar el proceso.*

### Etapa 10 — VALIDACIÓN INDEPENDIENTE
- **Qué hace:** Ejecutar tests, revisar diferencias, registrar evidencia.
- **Estado:** 🟡 Parcial (tests existen, 69 fallan por `provenance_validator`).

### Etapa 11 — INTEGRACIÓN Y APROBACIÓN HUMANA
- **Qué hace:** Solicitar aprobación explícita para integrar cambios.
- **Estado:** 🔴 No implementado.

---

## Reglas Inquebrantables
1. ARE es la autoridad; la IA es asesora.
2. Ninguna operación de poda sin evidencia.
3. Toda extracción preserva: repo, rama, commit, blob SHA, ruta,
   líneas, hash del fragmento, dependencias.
4. La IA no inventa procedencia ni decide eliminación.
5. Cero deuda: **NO EVIDENCE = NO GREEN**.
