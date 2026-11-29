# ARE F1.15 — Estructura y genealogía inicial de módulos

**Base:** paquete de adquisición del servidor, análisis local de inventario y SHA-256. No se modifica fuente. Filtros: excluir `.venv`, `.venv-compas`, `venv`, `node_modules`. La adquisición original sigue intacta.

## 1. Cobertura adquirida (limpia de entornos)
| Fuente | Archivos |
|---|---:|
| SRC-01 | 8368 |
| SRC-03 | 46 |
| SRC-04 | 1503 |
| SRC-05 | 448 |
| SRC-07 | 46 |
| SRC-08 | 2394 |
| SRC-09 | 481 |

## 2. Estructura superior por fuente
### SRC-01
| Directorio | Archivos |
|---|---:|
| `historical` | 7327 |
| `docs` | 362 |
| `client` | 348 |
| `server` | 179 |
| `shared` | 48 |
| `scripts` | 35 |
| `(root)` | 21 |
| `outputs` | 21 |
| `drizzle` | 14 |
| `tools` | 11 |
| `.github` | 1 |
| `patches` | 1 |

### SRC-03
| Directorio | Archivos |
|---|---:|
| `client` | 40 |
| `(root)` | 5 |
| `.github` | 1 |

### SRC-04
| Directorio | Archivos |
|---|---:|
| `client` | 362 |
| `server` | 348 |
| `docs` | 291 |
| `tools` | 216 |
| `shared` | 58 |
| `scripts` | 44 |
| `(root)` | 37 |
| `drizzle` | 34 |
| `artifacts` | 22 |
| `outputs` | 21 |
| `evidence` | 16 |
| `.github` | 13 |
| `arki-f1-f10-results-20261105-110807` | 12 |
| `arki-e2e-f1-f10-20261105-112623` | 11 |
| `arki-e2e-f1-f10-20261105-154420` | 11 |
| `.githooks` | 2 |
| `deploy` | 2 |
| `00_ARKI_BRIDGE` | 1 |
| `arki-e2e-results-20261105-112510` | 1 |
| `patches` | 1 |

### SRC-05
| Directorio | Archivos |
|---|---:|
| `docs` | 154 |
| `src` | 123 |
| `tests` | 103 |
| `(root)` | 18 |
| `scripts` | 13 |
| `api` | 11 |
| `data` | 8 |
| `demo-kit` | 8 |
| `.github` | 3 |
| `experiments` | 3 |
| `deploy` | 2 |
| `examples` | 1 |
| `tools` | 1 |

### SRC-07
| Directorio | Archivos |
|---|---:|
| `client` | 40 |
| `(root)` | 5 |
| `.github` | 1 |

### SRC-08
| Directorio | Archivos |
|---|---:|
| `server` | 501 |
| `client` | 470 |
| `artifacts` | 456 |
| `docs` | 306 |
| `tools` | 290 |
| `shared` | 77 |
| `scripts` | 46 |
| `(root)` | 38 |
| `drizzle` | 31 |
| `outputs` | 21 |
| `evidence` | 16 |
| `.arki-backups` | 15 |
| `.github` | 14 |
| `arki-f1-f10-results-20261105-110807` | 12 |
| `arki-e2e-f1-f10-20261105-112623` | 11 |
| `arki-e2e-f1-f10-20261105-154420` | 11 |
| `.arki-macro20a-backup-20261114-084311` | 10 |
| `.arki-07d-backup-20261112-041641` | 6 |
| `data` | 6 |
| `.arki-07d-backup-20261112-040928` | 5 |
| `.arki-07d-backup-20261112-041019` | 5 |
| `.arki-07d2-backup-20261112-042223` | 5 |
| `.arki-07d3-backup-20261112-042801` | 5 |
| `.arki-07d31-backup-20261112-094137` | 5 |
| `.arki-07d4-backup-20261112-101730` | 4 |

### SRC-09
| Directorio | Archivos |
|---|---:|
| `docs` | 154 |
| `src` | 132 |
| `tests` | 110 |
| `(root)` | 28 |
| `api` | 17 |
| `scripts` | 14 |
| `data` | 8 |
| `demo-kit` | 8 |
| `.github` | 3 |
| `experiments` | 3 |
| `deploy` | 2 |
| `examples` | 1 |
| `tools` | 1 |

## 3. Marcadores de proyecto y límites candidatos
Los marcadores son indicios de límite, no prueba de módulo autónomo. SRC-01 contiene archivo histórico anidado; debe mantenerse separado del árbol activo.
| Fuente | Ruta | Tipo marcador |
|---|---|---|
| SRC-01 | `package.json` | NODE_PACKAGE |
| SRC-01 | `historical/01_Historia_gobierno_y_documentos_generales/Auto Ensamblaje 001/01_extraido/arki-autoensamblaje/package.json` | NODE_PACKAGE |
| SRC-01 | `historical/01_Historia_gobierno_y_documentos_generales/Auto Ensamblaje 001/01_extraido/arki-autoensamblaje-v02/package.json` | NODE_PACKAGE |
| SRC-01 | `historical/01_Historia_gobierno_y_documentos_generales/Auto Ensamblaje 001/01_extraido/arki-autoensamblaje-v03/package.json` | NODE_PACKAGE |
| SRC-01 | `historical/01_Historia_gobierno_y_documentos_generales/Varios1/01_extraido/package.json` | NODE_PACKAGE |
| SRC-01 | `historical/01_Historia_gobierno_y_documentos_generales/arki-autoensamblaje-20261012(1)/01_extraido/arki-autoensamblaje/package.json` | NODE_PACKAGE |
| SRC-01 | `historical/01_Historia_gobierno_y_documentos_generales/arki-autoensamblaje-v02-20261012(1)/01_extraido/arki-autoensamblaje-v02/package.json` | NODE_PACKAGE |
| SRC-01 | `historical/01_Historia_gobierno_y_documentos_generales/arki-autoensamblaje-v03-guardian-20261012(1)/01_extraido/arki-autoensamblaje-v03/package.json` | NODE_PACKAGE |
| SRC-01 | `historical/01_Historia_gobierno_y_documentos_generales/sicl-web-main (1)(2)/01_extraido/sicl-web-main/package.json` | NODE_PACKAGE |
| SRC-01 | `historical/01_Historia_gobierno_y_documentos_generales/sicl-web-main(4)/01_extraido/sicl-web-main/package.json` | NODE_PACKAGE |
| SRC-01 | `historical/04_Interfaz_BIM_escena_y_expedientes/ARKI_E8B_OM_EVIDENCE/01_extraido/package.json` | NODE_PACKAGE |
| SRC-01 | `historical/05_Auditorias_handoffs_y_evidencias/ARKI_CHATGPT_HANDOFF_2026-09-23 (1)/01_extraido/package.json` | NODE_PACKAGE |
| SRC-01 | `historical/05_Auditorias_handoffs_y_evidencias/ARKI_CHATGPT_HANDOFF_2026-09-23 (3)(1)/01_extraido/package.json` | NODE_PACKAGE |
| SRC-01 | `historical/05_Auditorias_handoffs_y_evidencias/ARKI_DEEPSEEK_PACKAGE/01_extraido/arki-deepseek-package/package.json` | NODE_PACKAGE |
| SRC-01 | `historical/05_Auditorias_handoffs_y_evidencias/Arki-Audit/01_extraido/ARKI_DEEPSEEK_PACKAGE (1)/arki-deepseek-package/package.json` | NODE_PACKAGE |
| SRC-01 | `historical/07_Proyectos_separados_y_referencias/MiLukita 11-09-2026(1)/01_extraido/MiLukita 11-09-2026/package.json` | NODE_PACKAGE |
| SRC-04 | `package.json` | NODE_PACKAGE |
| SRC-05 | `pyproject.toml` | PYTHON_PROJECT |
| SRC-05 | `requirements.txt` | PYTHON_REQUIREMENTS |
| SRC-08 | `package.json` | NODE_PACKAGE |
| SRC-08 | `tools/arki-cuda-runtime/macro161-20261117-015236/CMakeLists.txt` | CMAKE_PROJECT |
| SRC-09 | `pyproject.toml` | PYTHON_PROJECT |
| SRC-09 | `requirements.txt` | PYTHON_REQUIREMENTS |

## 4. Comparaciones por ruta y SHA-256
| Comparación | Archivos A | Archivos B | Rutas compartidas | Iguales | Diferentes | Solo A | Solo B |
|---|---:|---:|---:|---:|---:|---:|---:|
| WEB backup vs canonical | 1503 | 2394 | 1454 | 1374 | 80 | 49 | 940 |
| CORE backup vs canonical | 448 | 481 | 446 | 413 | 33 | 2 | 35 |
| Arki WEB duplicate copy | 46 | 46 | 46 | 46 | 0 | 0 | 0 |
| Historical WEB vs canonical | 8368 | 2394 | 687 | 596 | 91 | 7681 | 1707 |

## 5. Identidad exacta entre fuentes
- SHA compartidos por al menos dos fuentes: **1872**.
- Se contabiliza identidad por hash; una ruta distinta con el mismo hash se considera el mismo contenido, pero no el mismo rol.

## 6. Interpretación
- SRC-03 y SRC-07 son copias exactas de 46 archivos; no son dos líneas genealógicas independientes.
- SRC-04 y SRC-08 mantienen una base común amplia, pero el canonical tiene un volumen sustancial de archivos exclusivos. No debe reconstruirse desde backup sin revisión de exclusivas.
- SRC-05 y SRC-09 comparten casi toda la base CORE, pero existen 33 rutas divergentes y exclusivas en ambos sentidos. Son candidatos a análisis por función y pruebas, no a cherry-pick automático.
- SRC-01 es una publicación histórica con una gran cantidad de material anidado. Debe tratarse como archivo arqueológico y separar proyectos embebidos, no mezclar sus 8,368 archivos como una sola aplicación.
- SRC-02 y SRC-06 no aportaron archivos adquiridos en el bundle. Aunque las raíces aparecen como existentes, el inventario no registra contenido. Se requiere un diagnóstico puntual de sus enlaces, permisos y estructura antes de declararlas vacías.

## 7. Siguiente fase
F1.16: construir mapa de módulos por marcador y estructura (WEB y CORE), registrar imports/dependencias, comparar los módulos divergentes por función y crear fichas de candidatos con hashes, origen, evidencia y estado. Sin selección de ganador.