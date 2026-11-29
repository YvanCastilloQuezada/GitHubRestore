# ARE F1.14 — Index temático por contenido (sin exponer líneas)

## Objetivo
Crear un índice de candidatos temáticos a partir de los archivos adquiridos y verificados por SHA-256 en F1.12. El análisis inspecciona contenido, pero el reporte no exporta líneas ni fragmentos del contenido.

## Uso
```bash
python3 are-content-themes.py ARE-CONTENT-BUNDLE.tar.gz --json-out ARE-F1.14-THEMES.json --csv-out ARE-F1.14-THEMES.csv
```

## Categorías
- GEOMETRY_KERNEL
- ARCHITECTURE_DESIGN
- AI_COPILOT_GENERATION
- BIM_DIGITAL_TWIN
- URBAN_MULTISCALE
- ENERGY_SIMULATION
- ENGINES_INTEGRATIONS
- WEBAR_GEO_VISUALIZATION
- STANDARDS_EVIDENCE
- ARE_RECOVERY_GIT

Cada archivo puede aparecer en varias categorías. La puntuación es cantidad de términos detectados, **no** relevancia ni calidad. El indexado usa límites de palabra para reducir falsos positivos; sigue siendo una heurística que requiere revisión humana.

## Evidencia y límites
- Solo procesa registros ACQUIRED y verifica SHA-256 antes de analizar.
- No extrae el bundle al disco.
- No exporta texto de archivos; solo ruta, fuente, SHA, extensión/idioma aproximado, términos coincidentes y categorías.
- No toma decisiones sobre fuentes, módulos o consolidación.
- Se recomienda ejecutar F1.13 de integridad antes de usar F1.14.
