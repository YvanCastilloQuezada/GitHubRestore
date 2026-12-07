# ============================================================
# ARE Reconciliation — Memoria RAG con VecRecall + Nomic
# ============================================================
# Este módulo usa VecRecall + nomic-embed-text-v1.5 (CPU) para
# almacenar fragmentos de código y recuperar contexto relevante
# para los modelos de IA (Gemma Coder / E2B).
# ============================================================

import os
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional

# Forzar CPU ocultando la GPU a PyTorch (ahorra VRAM para llama.cpp)
os.environ["CUDA_VISIBLE_DEVICES"] = ""

try:
    from vecrecall import VecRecall
    from vecrecall.core.engine import SentenceTransformerBackend
except ImportError as e:
    raise ImportError(
        f"VecRecall no está instalado. Instala con: pip install 'vecrecall[sentence]'\n"
        f"Error original: {e}"
    )

# Modelo de embeddings para código
DEFAULT_MODEL = "nomic-ai/nomic-embed-text-v1.5"
DEFAULT_QUERY_PREFIX = "search_query: "
DEFAULT_DOC_PREFIX = "search_document: "


class AREMemory:
    """Memoria RAG persistente para ARE.
    
    Usa VecRecall con SQLite como backend y Nomic (CPU) como modelo
    de embeddings. No consume VRAM.
    """
    
    def __init__(self, base_dir: str, wing: str = "are-code"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.wing = wing
        
        backend = SentenceTransformerBackend(
            model=DEFAULT_MODEL,
            query_prefix=DEFAULT_QUERY_PREFIX,
            doc_prefix=DEFAULT_DOC_PREFIX,
        )
        
        self.palace = VecRecall(
            base_dir=str(self.base_dir),
            wing=wing,
            embedding_backend=backend,
        )
    
    def add_fragment(self, fragment_code: str, topic: str, importance: float = 0.9):
        """Añade un fragmento de código a la memoria."""
        self.palace.add(fragment_code, topic=topic, importance=importance)
    
    def search(self, query: str, n: int = 5, mode: str = "vector") -> List[Dict[str, Any]]:
        """Busca fragmentos relevantes para una consulta."""
        try:
            results = self.palace.search(query, n=n, mode=mode)
        except Exception as e:
            return [{"error": repr(e)}]
        
        output = []
        for r in results:
            score = getattr(r, 'score', 0.0)
            memory = getattr(r, 'memory', None)
            output.append({
                "score": score,
                "topic": getattr(memory, 'topic', 'unknown') if memory else 'unknown',
                "content": getattr(memory, 'content', '') if memory else '',
            })
        return output
    
    def build_context(self, query: str, max_tokens: int = 16384) -> Dict[str, Any]:
        """Construye un contexto con límite de tokens.
        
        Recupera fragmentos relevantes y los recorta para no exceder
        el presupuesto de tokens.
        
        Args:
            query: Consulta del usuario.
            max_tokens: Límite de tokens (por defecto 16k, configurable a 32k).
        
        Returns:
            Dict con 'context' (texto) y 'tokens_estimate'.
        """
        # Pedir muchos fragmentos candidatos
        candidates = self.search(query, n=20, mode="vector")
        
        context_parts = []
        tokens_used = 0
        # Aproximación: 4 caracteres ≈ 1 token (conservador para código)
        chars_per_token = 4
        
        for cand in candidates:
            if "error" in cand:
                continue
            
            frag = cand["content"]
            frag_tokens = len(frag) // chars_per_token
            
            if tokens_used + frag_tokens > max_tokens:
                continue
            
            context_parts.append(
                f"### {cand['topic']} (score: {cand['score']:.3f})\n{frag}"
            )
            tokens_used += frag_tokens
        
        return {
            "context": "\n\n".join(context_parts),
            "tokens_estimate": tokens_used,
            "fragments_used": len(context_parts),
        }
