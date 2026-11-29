# ARE F1.13 — Auditar el bundle adquirido

Este auditor trabaja **solo sobre el bundle .tar.gz F1.12**, sin extraer payloads a disco y sin acceder a las fuentes originales.

## Ejecutar después de recibir el bundle

```bash
python3 are-bundle-audit.py ARE-CONTENT-BUNDLE.tar.gz --out ARE-F1.13-AUDIT.json
```

El reporte valida SHA-256 por archivo y clasifica:
- **verified_files**: payload disponible y SHA coincide con manifest.
- **missing_payload**: ruta de evidencia ausente o inaccesible dentro del tar.
- **hash_mismatches**: payload existe, pero SHA calculado no coincide.
- **shared_hash_groups**: mismo SHA entre distintas fuentes (duplicado exacto).
- **cross_source_path_divergences**: misma ruta relativa entre fuentes, hashes diferentes.

También registra distribución por extensión y raíces de rutas frecuentes como pistas iniciales, no como verdad sobre arquitectura.

## Límites

- No extrae archivos al filesystem.
- Rechaza rutas de payload que sean absolutas o contengan `..`.
- Solo reporta registros con estado ACQUIRED.
- No elige fuente ganadora ni consolida archivos.
- El contenido se considera no confiable. Las heurísticas de lenguaje/estructura serán fase posterior.
