# ARE F1.16 — Triage temático de divergencias y candidatos

**Método:** lectura de contenido de archivos adquiridos por streaming del TAR; análisis heurístico de nombres y términos, con límite de lectura por archivo. No se imprimen fragmentos de código. Excluidos entornos virtuales y node_modules. No es una evaluación semántica final ni una selección automática.

## Resumen de conteos
- WEB: 80 rutas divergentes, 49 exclusivas del backup y 940 exclusivas del canónico (comparación anterior).
- CORE: 33 rutas divergentes, 2 exclusivas del backup y 35 exclusivas del canónico.
- Las copias Arki WEB SRC-03/SRC-07 son idénticas; no cuentan como líneas independientes.

## WEB backup/canonical
Active candidate files after excluding backup/archive/generated/lockfile paths: **533** of 1069 analyzed.
### Temas principales (heurístico)
| Tema | Señal acumulada | Archivos con señal fuerte |
|---|---:|---:|
| WEBAR_GEO_VISUALIZATION | 2372 | 359 |
| ARCHITECTURE_DESIGN | 1367 | 146 |
| AI_COPILOT_GENERATION | 1259 | 145 |
| GEOMETRY_KERNEL | 896 | 108 |
| STANDARDS_EVIDENCE | 766 | 89 |
| ENGINES_INTEGRATIONS | 605 | 93 |
| ENERGY_SIMULATION | 587 | 78 |
| URBAN_MULTISCALE | 563 | 46 |
| ARE_RECOVERY_GIT | 549 | 53 |
| BIM_DIGITAL_TWIN | 528 | 63 |

### GEOMETRY_KERNEL — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `server/arkiD63GeometricBridge.ts` | 22 | SRC-04, SRC-08 |
| `client/src/components/UPAO001MassingViewer3D.tsx` | 19 | SRC-04, SRC-08 |
| `shared/arkiDynamicFamilies.ts` | 17 | SRC-04, SRC-08 |
| `client/src/pages/ArkiParametricRuntimePage.tsx` | 16 | SRC-04, SRC-08 |
| `server/routers.ts` | 15 | SRC-04, SRC-08 |
| `client/src/pages/ArkiDesignFunnelPage.tsx` | 14 | SRC-04, SRC-08 |
| `client/src/components/ArkiRealityView.tsx` | 13 | SRC-04, SRC-08 |
| `client/src/components/CommandBar.tsx` | 12 | SRC-04, SRC-08 |
| `server/arkiGeometryKernel.ts` | 12 | SRC-04, SRC-08 |
| `server/arkiIntegratedArchitectCycle.ts` | 12 | SRC-04, SRC-08 |
| `server/arkiSuperpowersPack.ts` | 12 | SRC-04, SRC-08 |
| `server/arkiUnifiedMotor.ts` | 12 | SRC-04, SRC-08 |
| `server/capabilityFabric/e2e001.ts` | 12 | SRC-04, SRC-08 |
| `client/src/components/ProfessionalFamilyViewer.tsx` | 11 | SRC-04, SRC-08 |
| `docs/arki/ARKI-ARQUITECTURA-CONCEPTUAL-JERARQUIA-v1.0.md` | 11 | SRC-08 |
| `server/agk/familyCompiler.ts` | 11 | SRC-04, SRC-08 |
| `server/agk/regeneration.ts` | 11 | SRC-04, SRC-08 |
| `shared/arkiDynamicFamilies.ts.pre-full-20261115-184748` | 11 | SRC-08 |
| `shared/arkiDynamicFamilies.ts.pre-topologias72-20261115-183814` | 11 | SRC-08 |
| `server/arkiGeometryKernel.test.ts` | 10 | SRC-04, SRC-08 |
| `shared/arkiDynamicFamilies.ts.pre-topologias-20261115-183058` | 10 | SRC-08 |
| `client/src/components/ArkiSolidRenderer.tsx` | 9 | SRC-08 |
| `00_ARKI_BRIDGE_FINAL.md` | 8 | SRC-04, SRC-08 |
| `client/src/api/sicl-client.ts` | 8 | SRC-04, SRC-08 |
| `client/src/pages/ArkiCockpitPage.tsx` | 8 | SRC-08 |

### ARCHITECTURE_DESIGN — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `client/src/pages/ArkiDesignFunnelPage.tsx` | 37 | SRC-04, SRC-08 |
| `server/routers.ts` | 35 | SRC-04, SRC-08 |
| `shared/arkiDesignFunnel.ts` | 28 | SRC-04, SRC-08 |
| `client/src/App.tsx` | 22 | SRC-04, SRC-08 |
| `server/arkiDesignFunnel.test.ts` | 20 | SRC-04, SRC-08 |
| `client/src/pages/ArkiDesignFunnelPage.tsx.pre-no-demo-20261114-064239` | 19 | SRC-08 |
| `client/src/pages/ArkiDesignFunnelPage.tsx.pre-no-demo-v2-20261114-064513` | 19 | SRC-08 |
| `docs/_ROOT_KEEP/ARKI_OPERATIONAL_ARCHITECTURE_FREEZE_1_0.md` | 18 | SRC-04, SRC-08 |
| `server/arkiAgentOrchestrator.ts` | 18 | SRC-04, SRC-08 |
| `server/arkiEnterpriseArchitecture.ts` | 18 | SRC-04, SRC-08 |
| `server/arkiProjectLifecycle.ts` | 18 | SRC-04, SRC-08 |
| `client/src/components/ArkiProfessionalBimShell.tsx` | 16 | SRC-04, SRC-08 |
| `client/src/pages/ArkiParametricRuntimePage.tsx` | 16 | SRC-04, SRC-08 |
| `server/arkiD63GeometricBridge.ts` | 16 | SRC-04, SRC-08 |
| `server/routers.ts.bak-f7` | 16 | SRC-04 |
| `server/arkiIntegratedArchitectCycle.test.ts` | 14 | SRC-04, SRC-08 |
| `client/src/components/CommandBar.tsx` | 13 | SRC-04, SRC-08 |
| `docs/arki-master-map/ARKI_GENERATION_AND_FUNNEL_EVALUATION_CONTRACT_V1.md` | 13 | SRC-08 |
| `client/src/components/ArkiRealityView.tsx` | 12 | SRC-04, SRC-08 |
| `client/src/pages/ArkiCockpitPage.tsx.backup-whitespace-20261126-015159` | 12 | SRC-08 |
| `server/arkiIntegratedArchitectCycle.ts` | 12 | SRC-04, SRC-08 |
| `server/arkiSuperpowersPack.ts` | 12 | SRC-04, SRC-08 |
| `client/src/components/ProposalGallery.tsx` | 11 | SRC-08 |
| `client/src/content/commands-catalog.json` | 11 | SRC-04, SRC-08 |
| `client/src/pages/ArkiCockpitPage.tsx` | 11 | SRC-08 |

### AI_COPILOT_GENERATION — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `server/routers.ts` | 24 | SRC-04, SRC-08 |
| `client/src/pages/ArkiDesignFunnelPage.tsx` | 13 | SRC-04, SRC-08 |
| `client/src/components/CommandBar.tsx` | 12 | SRC-04, SRC-08 |
| `client/src/components/PwaInstallPrompt.tsx` | 12 | SRC-04, SRC-08 |
| `client/src/pages/ArkiParametricRuntimePage.tsx` | 12 | SRC-04, SRC-08 |
| `client/src/pages/ArkiCockpitPage.tsx` | 11 | SRC-08 |
| `client/src/pages/ArkiCockpitPage.tsx.backup-install-hover-description-20261126-014441` | 11 | SRC-08 |
| `client/src/pages/ArkiCockpitPage.tsx.backup-install-pwa-transfer-20261126-013648` | 11 | SRC-08 |
| `client/src/pages/ArkiCockpitPage.tsx.backup-whitespace-20261126-015159` | 11 | SRC-08 |
| `server/routers.ts.bak-f7` | 11 | SRC-04 |
| `client/src/api/sicl-client.ts` | 10 | SRC-04, SRC-08 |
| `server/agk/regeneration.ts` | 10 | SRC-04, SRC-08 |
| `server/arkiAgentOrchestrator.ts` | 10 | SRC-04, SRC-08 |
| `server/arkiDynamicFamilies.test.ts` | 10 | SRC-04, SRC-08 |
| `shared/arkiDynamicFamilies.ts` | 10 | SRC-04, SRC-08 |
| `client/src/content/commands-catalog.json` | 9 | SRC-04, SRC-08 |
| `server/agk/familyCompiler.test.ts` | 9 | SRC-04, SRC-08 |
| `client/src/App.tsx` | 8 | SRC-04, SRC-08 |
| `client/src/api/visual-field.ts` | 8 | SRC-04, SRC-08 |
| `client/src/pages/ArkiDesignFunnelPage.tsx.pre-no-demo-20261114-064239` | 8 | SRC-08 |
| `client/src/pages/ArkiDesignFunnelPage.tsx.pre-no-demo-v2-20261114-064513` | 8 | SRC-08 |
| `docs/_ROOT_KEEP/ARKI_OPERATIONAL_ARCHITECTURE_FREEZE_1_0.md` | 8 | SRC-04, SRC-08 |
| `server/_core/index.ts` | 8 | SRC-04, SRC-08 |
| `server/agk/familyCompiler.ts` | 8 | SRC-04, SRC-08 |
| `server/arkiCorporationWaves.ts` | 8 | SRC-04, SRC-08 |

### BIM_DIGITAL_TWIN — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `client/src/components/CommandBar.tsx` | 21 | SRC-04, SRC-08 |
| `client/src/components/ArkiProfessionalBimShell.tsx` | 20 | SRC-04, SRC-08 |
| `client/src/pages/ArkiDesignFunnelPage.tsx` | 16 | SRC-04, SRC-08 |
| `client/src/pages/ArkiCockpitPage.tsx` | 14 | SRC-08 |
| `client/src/pages/ArkiCockpitPage.tsx.backup-install-hover-description-20261126-014441` | 14 | SRC-08 |
| `client/src/pages/ArkiCockpitPage.tsx.backup-install-pwa-transfer-20261126-013648` | 14 | SRC-08 |
| `client/src/pages/ArkiCockpitPage.tsx.backup-whitespace-20261126-015159` | 14 | SRC-08 |
| `server/routers.ts` | 13 | SRC-04, SRC-08 |
| `server/arkiProjectLifecycle.ts` | 12 | SRC-04, SRC-08 |
| `client/src/content/commands-catalog-unified.json` | 11 | SRC-08 |
| `client/src/components/CommandBar.tsx.bak-b3-20261108` | 10 | SRC-04 |
| `client/src/components/CommandBar.tsx.bak-copilot-20261108` | 10 | SRC-04 |
| `client/src/pages/HelpPage.tsx` | 10 | SRC-04, SRC-08 |
| `server/arkiEnterpriseArchitecture.ts` | 10 | SRC-04, SRC-08 |
| `00_ARKI_BRIDGE_FINAL.md` | 9 | SRC-04, SRC-08 |
| `client/src/content/commands-catalog.json` | 9 | SRC-04, SRC-08 |
| `client/src/pages/ArkiDesignFunnelPage.tsx.pre-no-demo-20261114-064239` | 8 | SRC-08 |
| `client/src/pages/ArkiDesignFunnelPage.tsx.pre-no-demo-v2-20261114-064513` | 8 | SRC-08 |
| `shared/arkiBimLifecycle.test.ts` | 7 | SRC-08 |
| `shared/arkiBimLifecycle.ts` | 7 | SRC-08 |
| `client/src/components/FullPipelineRunner.tsx` | 6 | SRC-08 |
| `client/src/pages/ArkiParametricRuntimePage.tsx` | 6 | SRC-04, SRC-08 |
| `data/arki-funnel/pruned-752f6446-ddf1-46d6-9fe9-0ac9353f2427.json` | 6 | SRC-08 |
| `server/agk/familyCompiler.ts` | 6 | SRC-04, SRC-08 |
| `server/arkiDynamicFamilies.test.ts` | 6 | SRC-04, SRC-08 |

### URBAN_MULTISCALE — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `shared/arkiDynamicFamilies.ts` | 17 | SRC-04, SRC-08 |
| `server/routers.ts` | 16 | SRC-04, SRC-08 |
| `server/routers.ts.bak-f7` | 8 | SRC-04 |
| `shared/arkiDynamicFamilies.ts.pre-familias-20261115-171546` | 8 | SRC-08 |
| `shared/arkiDynamicFamilies.ts.pre-full-20261115-184748` | 8 | SRC-08 |
| `shared/arkiDynamicFamilies.ts.pre-mejora1-20261115-165443` | 8 | SRC-08 |
| `shared/arkiDynamicFamilies.ts.pre-topologias-20261115-183058` | 8 | SRC-08 |
| `shared/arkiDynamicFamilies.ts.pre-topologias72-20261115-183814` | 8 | SRC-08 |
| `server/arkiDynamicFamilies.test.ts` | 6 | SRC-04, SRC-08 |
| `server/arkiEnterpriseArchitecture.ts` | 6 | SRC-04, SRC-08 |
| `client/public/fixtures/planificacion-macro-regional.json` | 5 | SRC-08 |
| `client/public/fixtures/planificacion-regional.json` | 5 | SRC-08 |
| `client/public/fixtures/urbanizacion.json` | 5 | SRC-08 |
| `server/gia/fixtures.test.ts` | 5 | SRC-08 |
| `server/gia/fixtures/planificacion-macro-regional.json` | 5 | SRC-08 |
| `server/gia/fixtures/planificacion-regional.json` | 5 | SRC-08 |
| `server/gia/fixtures/urbanizacion.json` | 5 | SRC-08 |
| `client/public/fixtures/planificacion-distrital.json` | 4 | SRC-08 |
| `client/src/components/ArkiRealityView.tsx` | 4 | SRC-04, SRC-08 |
| `client/src/components/AsoleamientoStudio.tsx` | 4 | SRC-08 |
| `client/src/components/ProfessionalFamilyViewer.tsx` | 4 | SRC-04, SRC-08 |
| `client/src/components/UPAO001MassingViewer3D.tsx` | 4 | SRC-04, SRC-08 |
| `client/src/components/UPAO001SpatialViewer.tsx` | 4 | SRC-04, SRC-08 |
| `client/src/lib/fixtures.ts` | 4 | SRC-08 |
| `client/src/pages/ArkiParametricRuntimePage.tsx` | 4 | SRC-04, SRC-08 |

### ENERGY_SIMULATION — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `shared/arkiDynamicFamilies.ts` | 13 | SRC-04, SRC-08 |
| `server/gia/energy/templates/arki_baseline.idf` | 12 | SRC-08 |
| `client/src/components/ArkiProfessionalBimShell.tsx` | 8 | SRC-04, SRC-08 |
| `client/src/components/CommandBar.tsx` | 8 | SRC-04, SRC-08 |
| `docs/gia/MOTORES-DEUDA.md` | 8 | SRC-08 |
| `docs/motores/energy/energyplus/scripts/arki_energy_sim_v14.py` | 8 | SRC-08 |
| `docs/recovery/SICL-WEB-PR184-ESTADO-Y-LOGROS.md` | 8 | SRC-08 |
| `server/arkiCorporationWaves.ts` | 8 | SRC-04, SRC-08 |
| `server/gia/energy/arkiEnergyEngine.test.ts` | 8 | SRC-08 |
| `server/gia/energy/arkiEnergyEngine.ts` | 8 | SRC-08 |
| `shared/arkiClimateUtils.ts` | 8 | SRC-08 |
| `server/gia/energy/temp_sim_1795070696765/eplusout.err` | 7 | SRC-08 |
| `server/gia/energy/temp_sim_1795071107401/eplusout.err` | 7 | SRC-08 |
| `server/gia/energy/temp_sim_1795071411234/eplusout.err` | 7 | SRC-08 |
| `server/gia/energy/temp_sim_1795073110748/eplusout.err` | 7 | SRC-08 |
| `server/gia/energy/temp_sim_1795076394793/eplusout.err` | 7 | SRC-08 |
| `server/gia/energy/temp_sim_1795076539826/eplusout.err` | 7 | SRC-08 |
| `server/gia/energy/temp_sim_1795077718452/eplusout.err` | 7 | SRC-08 |
| `shared/arkiDynamicFamilies.ts.pre-full-20261115-184748` | 7 | SRC-08 |
| `shared/arkiDynamicFamilies.ts.pre-topologias-20261115-183058` | 7 | SRC-08 |
| `shared/arkiDynamicFamilies.ts.pre-topologias72-20261115-183814` | 7 | SRC-08 |
| `docs/motores/energy/energyplus/README.md` | 6 | SRC-08 |
| `server/arkiEnterpriseArchitecture.ts` | 6 | SRC-04, SRC-08 |
| `server/arkiSuperpowersPack.ts` | 6 | SRC-04, SRC-08 |
| `server/gia/arki-stack-check.py` | 6 | SRC-08 |

### ENGINES_INTEGRATIONS — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `server/arkiUnifiedMotor.ts` | 16 | SRC-04, SRC-08 |
| `server/arkiEnterpriseArchitecture.ts` | 14 | SRC-04, SRC-08 |
| `server/capabilityFabric/e2e001.ts` | 14 | SRC-04, SRC-08 |
| `server/routers.ts` | 12 | SRC-04, SRC-08 |
| `tools/arki-cuda-runtime/macro161-20261117-015236/build-release/CMakeFiles/4.2.3/CompilerIdCUDA/tmp/CMakeCUDACompilerId.cpp1.ii` | 10 | SRC-08 |
| `tools/arki-cuda-runtime/macro161-20261117-015236/build-release/CMakeFiles/4.2.3/CompilerIdCUDA/tmp/CMakeCUDACompilerId.cpp4.ii` | 10 | SRC-08 |
| `tools/arki-cuda-runtime/macro161-20261117-015236/build-release/CMakeFiles/4.2.3/CompilerIdCUDA/tmp/CMakeCUDACompilerId.cudafe1.cpp` | 10 | SRC-08 |
| `tools/arki-cuda-runtime/macro161-20261117-015236/build-release/CMakeFiles/CMakeConfigureLog.yaml` | 10 | SRC-08 |
| `docs/_ROOT_KEEP/ARKI_OPERATIONAL_ARCHITECTURE_FREEZE_1_0.md` | 9 | SRC-04, SRC-08 |
| `package.json` | 8 | SRC-04, SRC-08 |
| `tools/arki-cuda-runtime/macro161-20261117-015236/README.md` | 8 | SRC-08 |
| `tools/arki-cuda-runtime/macro161-20261117-015236/build-release/CMakeCache.txt` | 8 | SRC-08 |
| `vite.config.ts` | 8 | SRC-04, SRC-08 |
| `docs/gia/MOTORES-DEUDA.md` | 7 | SRC-08 |
| `tools/arki-cuda-runtime/macro161-20261117-015236/build-release/CMakeFiles/arki_cuda_runtime.dir/dlink.txt` | 7 | SRC-08 |
| `tools/arki-cuda-runtime/macro161-20261117-015236/tests/benchmark.cpp` | 7 | SRC-08 |
| `client/src/pages/ArkiParametricRuntimePage.tsx` | 6 | SRC-04, SRC-08 |
| `server/arkiIntegratedArchitectCycle.ts` | 6 | SRC-04, SRC-08 |
| `server/routers.ts.bak-f7` | 6 | SRC-04 |
| `shared/arkiNormativeEngine.ts` | 6 | SRC-04, SRC-08 |
| `tools/arki-cuda-runtime/macro161-20261117-015236/CMakeLists.txt` | 6 | SRC-08 |
| `tools/arki-cuda-runtime/macro161-20261117-015236/build-release/CMakeFiles/4.2.3/CompilerIdCUDA/tmp/CMakeCUDACompilerId.cudafe1.gpu` | 6 | SRC-08 |
| `tools/arki-cuda-runtime/macro161-20261117-015236/build-release/CMakeFiles/CMakeDirectoryInformation.cmake` | 6 | SRC-08 |
| `tools/arki-cuda-runtime/macro161-20261117-015236/build-release/CMakeFiles/Makefile.cmake` | 6 | SRC-08 |
| `tools/arki-cuda-runtime/macro161-20261117-015236/build-release/CMakeFiles/Makefile2` | 6 | SRC-08 |

### WEBAR_GEO_VISUALIZATION — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `client/src/components/ArkiRealityView.tsx` | 34 | SRC-04, SRC-08 |
| `client/src/components/UPAO001MassingViewer3D.tsx` | 24 | SRC-04, SRC-08 |
| `client/src/components/UPAO001SpatialViewer.tsx` | 24 | SRC-04, SRC-08 |
| `server/routers.ts` | 24 | SRC-04, SRC-08 |
| `client/src/pages/ArkiDesignFunnelPage.tsx` | 22 | SRC-04, SRC-08 |
| `client/src/api/sicl-client.ts` | 20 | SRC-04, SRC-08 |
| `client/src/components/LocationPicker.tsx` | 20 | SRC-04, SRC-08 |
| `server/arkiD63GeometricBridge.ts` | 20 | SRC-04, SRC-08 |
| `client/src/components/ArkiProfessionalBimShell.tsx` | 16 | SRC-04, SRC-08 |
| `client/src/components/ProfessionalFamilyViewer.tsx` | 16 | SRC-04, SRC-08 |
| `client/src/components/UPAO001MassingViewer3D.test.ts` | 16 | SRC-04, SRC-08 |
| `server/arkiEnterpriseArchitecture.ts` | 16 | SRC-04, SRC-08 |
| `server/arkiGeometryKernel.test.ts` | 16 | SRC-04, SRC-08 |
| `server/arkiGeometryKernel.ts` | 16 | SRC-04, SRC-08 |
| `server/arkiIntegratedArchitectCycle.ts` | 16 | SRC-04, SRC-08 |
| `shared/arkiDynamicFamilies.ts` | 16 | SRC-04, SRC-08 |
| `client/src/pages/ArkiParametricRuntimePage.tsx` | 14 | SRC-04, SRC-08 |
| `server/arkiAgentOrchestrator.ts` | 14 | SRC-04, SRC-08 |
| `server/arkiDynamicFamilies.test.ts` | 14 | SRC-04, SRC-08 |
| `server/arkiIntegratedArchitectCycle.test.ts` | 14 | SRC-04, SRC-08 |
| `server/arkiProjectLifecycle.ts` | 14 | SRC-04, SRC-08 |
| `server/arkiSuperpowersPack.ts` | 14 | SRC-04, SRC-08 |
| `server/arkiUnifiedMotor.test.ts` | 14 | SRC-04, SRC-08 |
| `server/arkiUnifiedMotor.ts` | 14 | SRC-04, SRC-08 |
| `client/src/components/CommandBar.tsx` | 13 | SRC-04, SRC-08 |

### STANDARDS_EVIDENCE — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `server/routers.ts` | 21 | SRC-04, SRC-08 |
| `shared/arkiNormativeEngine.ts` | 14 | SRC-04, SRC-08 |
| `client/src/components/CommandBar.tsx` | 12 | SRC-04, SRC-08 |
| `server/arkiAgentOrchestrator.ts` | 12 | SRC-04, SRC-08 |
| `server/arkiCorporationWaves.ts` | 12 | SRC-04, SRC-08 |
| `server/arkiSuperpowersPack.ts` | 12 | SRC-04, SRC-08 |
| `shared/arkiDynamicFamilies.ts` | 12 | SRC-04, SRC-08 |
| `client/src/pages/ArkiParametricRuntimePage.tsx` | 10 | SRC-04, SRC-08 |
| `docs/arki-master-map/ARKI_GENERATION_AND_FUNNEL_EVALUATION_CONTRACT_V1.md` | 10 | SRC-08 |
| `server/arkiProjectLifecycle.ts` | 10 | SRC-04, SRC-08 |
| `server/routers.ts.bak-f7` | 9 | SRC-04 |
| `client/src/components/ArkiProfessionalBimShell.tsx` | 8 | SRC-04, SRC-08 |
| `server/arkiEnterpriseArchitecture.ts` | 8 | SRC-04, SRC-08 |
| `server/arkiGeometryKernel.test.ts` | 8 | SRC-04, SRC-08 |
| `server/arkiGeometryKernel.ts` | 8 | SRC-04, SRC-08 |
| `server/arkiIntegratedArchitectCycle.ts` | 8 | SRC-04, SRC-08 |
| `server/capabilityFabric/e2e001.ts` | 8 | SRC-04, SRC-08 |
| `docs/arki-master-map/ARKI_GENERATION_EVALUATION_API_CONTRACT_V1.md` | 7 | SRC-08 |
| `shared/arkiDynamicFamilies.ts.pre-familias-20261115-171546` | 7 | SRC-08 |
| `shared/arkiDynamicFamilies.ts.pre-full-20261115-184748` | 7 | SRC-08 |
| `shared/arkiDynamicFamilies.ts.pre-topologias-20261115-183058` | 7 | SRC-08 |
| `shared/arkiDynamicFamilies.ts.pre-topologias72-20261115-183814` | 7 | SRC-08 |
| `000-MEMORY-CONTINUIDAD-REVIVIR.md` | 6 | SRC-08 |
| `client/src/App.tsx` | 6 | SRC-04, SRC-08 |
| `client/src/api/sicl-client.ts` | 6 | SRC-04, SRC-08 |

## CORE backup/canonical
Active candidate files after excluding backup/archive/generated/lockfile paths: **69** of 70 analyzed.
### Temas principales (heurístico)
| Tema | Señal acumulada | Archivos con señal fuerte |
|---|---:|---:|
| WEBAR_GEO_VISUALIZATION | 342 | 46 |
| AI_COPILOT_GENERATION | 290 | 36 |
| ARCHITECTURE_DESIGN | 243 | 26 |
| ARE_RECOVERY_GIT | 165 | 21 |
| STANDARDS_EVIDENCE | 142 | 19 |
| ENERGY_SIMULATION | 113 | 13 |
| BIM_DIGITAL_TWIN | 95 | 11 |
| GEOMETRY_KERNEL | 85 | 14 |
| URBAN_MULTISCALE | 49 | 4 |
| ENGINES_INTEGRATIONS | 44 | 7 |

### GEOMETRY_KERNEL — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `ARKI-ARQUITECTURA-CONCEPTUAL-JERARQUIA-v1.0.md` | 11 | SRC-09 |
| `src/sicl/parcel_geometry.py` | 7 | SRC-09 |
| `tests/test_parcel_geometry.py` | 7 | SRC-09 |
| `api/routes/v1.py` | 6 | SRC-05, SRC-09 |
| `src/sicl/expediente/bim_converter.py` | 5 | SRC-09 |
| `api/schemas.py` | 4 | SRC-05, SRC-09 |
| `src/sicl/archi/transaction.py` | 4 | SRC-05, SRC-09 |
| `src/sicl/domain.py` | 4 | SRC-05, SRC-09 |
| `src/sicl/expediente/bim_analyzer.py` | 4 | SRC-09 |
| `src/sicl/expediente/metrados.py` | 4 | SRC-09 |
| `src/sicl/repository.py` | 4 | SRC-05, SRC-09 |
| `tests/test_api_v1.py` | 4 | SRC-05, SRC-09 |
| `tests/test_microcase_dev_001.py` | 4 | SRC-05, SRC-09 |
| `tests/test_regulatory_corpus.py` | 4 | SRC-05, SRC-09 |

### ARCHITECTURE_DESIGN — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `api/routes/v1.py` | 20 | SRC-05, SRC-09 |
| `src/sicl/cli.py` | 20 | SRC-05, SRC-09 |
| `src/sicl/domain.py` | 17 | SRC-05, SRC-09 |
| `tests/test_api_v1.py` | 16 | SRC-05, SRC-09 |
| `tests/test_design_generation.py` | 16 | SRC-05, SRC-09 |
| `api/schemas.py` | 14 | SRC-05, SRC-09 |
| `src/sicl/repository.py` | 12 | SRC-05, SRC-09 |
| `tests/test_multiscale.py` | 8 | SRC-05, SRC-09 |
| `tests/test_multiscale_relations.py` | 8 | SRC-05, SRC-09 |
| `ARKI-ARQUITECTURA-CONCEPTUAL-JERARQUIA-v1.0.md` | 6 | SRC-09 |
| `commands-catalog.json` | 6 | SRC-09 |
| `tests/test_design_intelligence.py` | 6 | SRC-05, SRC-09 |
| `tests/test_microcase_dev_001.py` | 6 | SRC-05, SRC-09 |
| `tests/test_spatial_pareto_transport.py` | 6 | SRC-05, SRC-09 |
| `tests/test_temporal_cycles.py` | 6 | SRC-05, SRC-09 |
| `src/sicl/copilot.py` | 5 | SRC-05, SRC-09 |
| `api/routes/projects.py` | 4 | SRC-05, SRC-09 |
| `generated_design_core.json` | 4 | SRC-09 |
| `src/sicl/archi/transaction.py` | 4 | SRC-05, SRC-09 |
| `src/sicl/commands-catalog.json` | 4 | SRC-09 |
| `tests/test_institutional_memory.py` | 4 | SRC-05, SRC-09 |
| `tests/test_monte_carlo.py` | 4 | SRC-05, SRC-09 |
| `tests/test_multi_actor.py` | 4 | SRC-05, SRC-09 |
| `tests/test_planning_instruments.py` | 4 | SRC-05, SRC-09 |
| `tests/test_regulatory_corpus.py` | 4 | SRC-05, SRC-09 |

### AI_COPILOT_GENERATION — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `src/sicl/cli.py` | 18 | SRC-05, SRC-09 |
| `src/sicl/copilot.py` | 18 | SRC-05, SRC-09 |
| `api/routes/v1.py` | 16 | SRC-05, SRC-09 |
| `api/schemas.py` | 14 | SRC-05, SRC-09 |
| `tests/test_design_generation.py` | 14 | SRC-05, SRC-09 |
| `src/sicl/domain.py` | 12 | SRC-05, SRC-09 |
| `src/sicl/repository.py` | 12 | SRC-05, SRC-09 |
| `api/main.py` | 8 | SRC-05, SRC-09 |
| `src/sicl/archi/transaction.py` | 8 | SRC-05, SRC-09 |
| `src/sicl/command_catalog.py` | 8 | SRC-05, SRC-09 |
| `tests/test_api_v1.py` | 8 | SRC-05, SRC-09 |
| `tests/test_microcase_dev_001.py` | 8 | SRC-05, SRC-09 |
| `tests/test_reasoning_executions.py` | 8 | SRC-05, SRC-09 |
| `src/sicl/copilot.py.bak-20261108` | 6 | SRC-05 |
| `src/sicl/copilot.py.bak-20261108-041747` | 6 | SRC-05 |
| `tests/test_continuity_api.py` | 6 | SRC-05, SRC-09 |
| `tests/test_institutional_memory.py` | 6 | SRC-05, SRC-09 |
| `api/routers/vision.py` | 4 | SRC-09 |
| `api/routes/projects.py` | 4 | SRC-05, SRC-09 |
| `commands-catalog.json` | 4 | SRC-09 |
| `tests/test_design_intelligence.py` | 4 | SRC-05, SRC-09 |
| `tests/test_evidence.py` | 4 | SRC-05, SRC-09 |
| `tests/test_multi_actor.py` | 4 | SRC-05, SRC-09 |
| `tests/test_multiobjective.py` | 4 | SRC-05, SRC-09 |
| `tests/test_multiscale.py` | 4 | SRC-05, SRC-09 |

### BIM_DIGITAL_TWIN — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `api/routes/v1.py` | 12 | SRC-05, SRC-09 |
| `commands-catalog.json` | 11 | SRC-09 |
| `api/schemas.py` | 8 | SRC-05, SRC-09 |
| `src/sicl/repository.py` | 8 | SRC-05, SRC-09 |
| `api/routes/bim.py` | 7 | SRC-09 |
| `src/sicl/expediente/bim_converter.py` | 7 | SRC-09 |
| `src/sicl/expediente/bim_enricher.py` | 7 | SRC-09 |
| `src/sicl/archi/transaction.py` | 6 | SRC-05, SRC-09 |
| `ARKI-ARQUITECTURA-CONCEPTUAL-JERARQUIA-v1.0.md` | 4 | SRC-09 |
| `api/routes/projects.py` | 4 | SRC-05, SRC-09 |
| `src/sicl/copilot.py` | 4 | SRC-05, SRC-09 |

### URBAN_MULTISCALE — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `src/sicl/domain.py` | 12 | SRC-05, SRC-09 |
| `tests/test_multiscale.py` | 10 | SRC-05, SRC-09 |
| `tests/test_multiscale_relations.py` | 10 | SRC-05, SRC-09 |
| `tests/test_planning_instruments.py` | 8 | SRC-05, SRC-09 |

### ENERGY_SIMULATION — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `tests/test_simulation.py` | 14 | SRC-05, SRC-09 |
| `src/sicl/cli.py` | 12 | SRC-05, SRC-09 |
| `tests/test_api_v1.py` | 12 | SRC-05, SRC-09 |
| `tests/test_monte_carlo.py` | 12 | SRC-05, SRC-09 |
| `api/routes/v1.py` | 10 | SRC-05, SRC-09 |
| `tests/test_institutional_memory.py` | 8 | SRC-05, SRC-09 |
| `tests/test_multiobjective.py` | 8 | SRC-05, SRC-09 |
| `tests/test_v1_evaluations_comparisons.py` | 8 | SRC-05, SRC-09 |
| `commands-catalog.json` | 6 | SRC-09 |
| `tests/test_multiscale_relations.py` | 6 | SRC-05, SRC-09 |
| `api/schemas.py` | 4 | SRC-05, SRC-09 |
| `src/sicl/domain.py` | 4 | SRC-05, SRC-09 |
| `src/sicl/repository.py` | 4 | SRC-05, SRC-09 |

### ENGINES_INTEGRATIONS — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `api/routes/v1.py` | 5 | SRC-05, SRC-09 |
| `src/sicl/archi/transaction.py` | 4 | SRC-05, SRC-09 |
| `src/sicl/command_catalog.py` | 4 | SRC-05, SRC-09 |
| `src/sicl/copilot.py` | 4 | SRC-05, SRC-09 |
| `src/sicl/domain.py` | 4 | SRC-05, SRC-09 |
| `src/sicl/repository.py` | 4 | SRC-05, SRC-09 |
| `tests/test_multi_actor.py` | 4 | SRC-05, SRC-09 |

### WEBAR_GEO_VISUALIZATION — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `api/routes/v1.py` | 20 | SRC-05, SRC-09 |
| `src/sicl/repository.py` | 20 | SRC-05, SRC-09 |
| `api/schemas.py` | 18 | SRC-05, SRC-09 |
| `src/sicl/archi/transaction.py` | 14 | SRC-05, SRC-09 |
| `src/sicl/cli.py` | 12 | SRC-05, SRC-09 |
| `tests/test_api_v1.py` | 12 | SRC-05, SRC-09 |
| `tests/test_spatial_pareto_transport.py` | 12 | SRC-05, SRC-09 |
| `src/sicl/domain.py` | 10 | SRC-05, SRC-09 |
| `src/sicl/command_catalog.py` | 8 | SRC-05, SRC-09 |
| `src/sicl/parcel_geometry.py` | 8 | SRC-09 |
| `tests/test_microcase_dev_001.py` | 8 | SRC-05, SRC-09 |
| `tests/test_multiscale.py` | 8 | SRC-05, SRC-09 |
| `tests/test_multiscale_relations.py` | 8 | SRC-05, SRC-09 |
| `tests/test_planning_instruments.py` | 8 | SRC-05, SRC-09 |
| `src/sicl/expediente/bim_analyzer.py` | 6 | SRC-09 |
| `tests/test_monte_carlo.py` | 6 | SRC-05, SRC-09 |
| `tests/test_parcel_geometry.py` | 6 | SRC-09 |
| `tests/test_v1_evaluations_comparisons.py` | 6 | SRC-05, SRC-09 |
| `ARKI-ARQUITECTURA-CONCEPTUAL-JERARQUIA-v1.0.md` | 5 | SRC-09 |
| `src/sicl/arki_scoring.py` | 5 | SRC-09 |
| `src/sicl/copilot.py` | 5 | SRC-05, SRC-09 |
| `src/sicl/expediente/bim_converter.py` | 5 | SRC-09 |
| `api/main.py` | 4 | SRC-05, SRC-09 |
| `api/routers/vision.py` | 4 | SRC-09 |
| `api/routes/projects.py` | 4 | SRC-05, SRC-09 |

### STANDARDS_EVIDENCE — rutas prioritarias para inspección
| Archivo | Score | Origen |
|---|---:|---|
| `src/sicl/repository.py` | 13 | SRC-05, SRC-09 |
| `api/routes/v1.py` | 12 | SRC-05, SRC-09 |
| `api/schemas.py` | 12 | SRC-05, SRC-09 |
| `src/sicl/cli.py` | 12 | SRC-05, SRC-09 |
| `src/sicl/domain.py` | 12 | SRC-05, SRC-09 |
| `tests/test_regulatory_corpus.py` | 8 | SRC-05, SRC-09 |
| `ARKI-ARQUITECTURA-CONCEPTUAL-JERARQUIA-v1.0.md` | 6 | SRC-09 |
| `src/sicl/arki_scoring.py` | 6 | SRC-09 |
| `tests/test_arki_scoring.py` | 6 | SRC-09 |
| `tests/test_evidence.py` | 6 | SRC-05, SRC-09 |
| `tests/test_monte_carlo.py` | 6 | SRC-05, SRC-09 |
| `commands-catalog.json` | 4 | SRC-09 |
| `src/sicl/command_catalog.py` | 4 | SRC-05, SRC-09 |
| `src/sicl/commands-catalog.json` | 4 | SRC-09 |
| `src/sicl/commands-catalog.json.backup-20261127-141454` | 4 | SRC-09 |
| `tests/test_continuity_api.py` | 4 | SRC-05, SRC-09 |
| `tests/test_source_http.py` | 4 | SRC-05, SRC-09 |
| `api/routers/normativa.py` | 3 | SRC-09 |
| `scripts/init_normativa.py` | 3 | SRC-09 |

## Orden de revisión propuesto
1. Divergencias en archivos activos de `src/`, `server/`, `client/`, `shared/`, `api/` (excluyendo backups, artifacts, outputs, locks y resultados).
2. Revisar sus pruebas asociadas y contratos/types/schema del mismo módulo.
3. Comparar funciones y API, no solo hash o coincidencia de palabras.
4. Generar ficha de candidato con fuente, ruta, hashes, capacidades, tests, dependencias, riesgos y decisión `PENDING` hasta evidencia.
5. No portar ni fusionar durante esta fase.

## Limitación de adquisición
SRC-02 y SRC-06 no tienen registros adquiridos. El próximo script debe diagnosticar esas dos raíces (listado de primer nivel, symlink/submodule, permisos, conteos y hashes de archivos) sin copiar contenido ni seguir enlaces.

## Conclusión
Las divergencias funcionales se concentran en superficies de diseño, geometría, copiloto, API y visualización. La señal de ruta+keyword sirve para priorizar, pero no para juzgar calidad. El siguiente paso debe producir comparaciones de función/test para los candidatos concretos.