# ARE V4.11 — Explorador de cajas temáticas

## Alcance
Esta actualización añade un sector de interfaz llamado **ARE Temas** al cockpit GitHubRestore v4. Es un cascarón de navegación visual para las diez categorías temáticas acordadas en ARE F1.6.

## Incluye
- Acceso **ARE Temas** en navegación superior.
- Diez tarjetas de categorías con descripciones y términos de filtro.
- Filtrado de tarjetas por texto.
- Selección de tarjeta y panel de detalle con estado y próximo paso.
- Estados explícitos **Sin extracción** y **0 candidatos cargados**.
- Ocultamiento/restauración de los sectores de Genealogía mientras ARE Temas está activo.
- Cache-busting de los recursos UI a V4.11.

## No incluye todavía
- Ejecución del extractor F1.6.
- Lectura de los nueve directorios del servidor.
- Carga o consulta de candidatos reales.
- API/backend, persistencia, conteos reales ni revisión de candidatos.
- Copia, modificación, borrado, checkout o pruning de repositorios fuente.

Los estados en pantalla son deliberadamente vacíos. **No se fabrican candidatos ni se simula evidencia.**

## Categorías
1. GEOMETRY_KERNEL
2. ARCHITECTURE_DESIGN
3. AI_COPILOT_GENERATION
4. BIM_DIGITAL_TWIN
5. URBAN_MULTISCALE
6. ENERGY_SIMULATION
7. ENGINES_INTEGRATIONS
8. WEBAR_GEO_VISUALIZATION
9. STANDARDS_EVIDENCE
10. ARE_RECOVERY_GIT

## Integración
Esta rama es un cambio UI independiente sobre `main`, presentado como PR draft. No se despliega en GitHub Pages mientras no se integre a la rama publicada.

## Prueba pendiente
Abrir la URL v4.11 desde un preview/despliegue de rama, comprobar navegación ARE Temas, filtro, selección de tarjetas, retorno a Genealogía y visualización responsive. No se ha ejecutado una prueba browser en este commit.
