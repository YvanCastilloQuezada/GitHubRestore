# ============================================================
# ARE Reconciliation — CLI
# ============================================================

import argparse
import sys
from pathlib import Path

from .memory import AREMemory


def main():
    parser = argparse.ArgumentParser(
        prog="are memory",
        description="ARE Memory — Memoria RAG para recuperación de código"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    
    # Comando: index
    index_p = sub.add_parser("index", help="Indexar fragmentos de código en la memoria")
    index_p.add_argument("--repo", required=True, help="Ruta del repositorio")
    index_p.add_argument("--files", nargs="+", required=True, help="Archivos a indexar (relativos)")
    index_p.add_argument("--db", required=True, help="Directorio de la base de datos VecRecall")
    
    # Comando: search
    search_p = sub.add_parser("search", help="Buscar fragmentos relevantes")
    search_p.add_argument("--query", required=True, help="Consulta")
    search_p.add_argument("--n", type=int, default=5, help="Número de resultados")
    search_p.add_argument("--db", required=True, help="Directorio de la base de datos")
    
    # Comando: context
    context_p = sub.add_parser("context", help="Construir contexto con límite de tokens")
    context_p.add_argument("--query", required=True, help="Consulta")
    context_p.add_argument("--max-tokens", type=int, default=16384, help="Límite de tokens (16k por defecto)")
    context_p.add_argument("--db", required=True, help="Directorio de la base de datos")
    context_p.add_argument("--output", help="Archivo de salida (opcional)")
    
    args = parser.parse_args()
    
    if args.command == "index":
        return _cmd_index(args)
    elif args.command == "search":
        return _cmd_search(args)
    elif args.command == "context":
        return _cmd_context(args)


def _cmd_index(args):
    """Indexa archivos de código en la memoria."""
    repo = Path(args.repo)
    sys.path.insert(0, str(repo))
    
    try:
        from are.intelligence.code.python import analyze_python
    except ImportError as e:
        print(f"❌ ERROR: No se pudo importar analyze_python: {e}")
        return 1
    
    mem = AREMemory(base_dir=args.db, wing="are-code")
    
    total = 0
    for archivo in args.files:
        ruta = repo / archivo
        if not ruta.exists():
            print(f"⚠️ No encontrado: {archivo}")
            continue
        
        content = ruta.read_text(encoding="utf-8")
        try:
            analysis = analyze_python(content, archivo)
        except Exception as e:
            print(f"❌ Error analizando {archivo}: {e}")
            continue
        
        lines = content.splitlines()
        file_frags = 0
        for sym in analysis.symbols:
            if sym.kind not in ("function", "class", "async_function"):
                continue
            start = max(0, sym.line_start - 1)
            end = min(len(lines), sym.line_end)
            fragment_code = "\n".join(lines[start:end])
            topic = f"{archivo}::{sym.name} ({sym.kind})"
            mem.add_fragment(fragment_code, topic)
            file_frags += 1
            total += 1
        print(f"  ✅ {archivo}: {file_frags} fragmentos")
    
    print(f"\n✅ Total indexado: {total} fragmentos")
    return 0


def _cmd_search(args):
    """Busca fragmentos relevantes."""
    mem = AREMemory(base_dir=args.db, wing="are-code")
    results = mem.search(args.query, n=args.n)
    
    for i, r in enumerate(results, 1):
        if "error" in r:
            print(f"❌ Error: {r['error']}")
            continue
        print(f"\n[{i}] Score: {r['score']:.4f} | {r['topic']}")
        print(f"    {r['content'][:150]}...")
    return 0


def _cmd_context(args):
    """Construye contexto con límite de tokens."""
    mem = AREMemory(base_dir=args.db, wing="are-code")
    ctx = mem.build_context(args.query, max_tokens=args.max_tokens)
    
    print(f"Fragmentos usados: {ctx['fragments_used']}")
    print(f"Tokens estimados: {ctx['tokens_estimate']} / {args.max_tokens}")
    print("\n--- CONTEXTO ---")
    print(ctx['context'][:2000])
    print("--- FIN DEL CONTEXTO ---")
    
    if args.output:
        Path(args.output).write_text(ctx['context'], encoding="utf-8")
        print(f"\n✅ Contexto guardado en: {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
