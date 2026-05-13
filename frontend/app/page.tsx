"use client";

import { useState, useEffect, useRef } from "react";
import { Search as SearchIcon, ArrowRight, ChevronLeft, ChevronRight, Sparkles, Loader2 } from "lucide-react";

interface Recipe {
  title: string;
  ingredients: string;
  instructions: string;
  image_s3_url: string;
  similarity: number;
}

interface StreamEvent {
  type: 'recipes' | 'token' | 'done' | 'error';
  content?: any;
  detail?: string;
}

export default function Home() {
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [recipes, setRecipes] = useState<Recipe[]>([]);
  const [llmText, setLlmText] = useState("");
  const [currentPage, setCurrentPage] = useState(0);
  const [topK, setTopK] = useState(3);
  const [hasSearched, setHasSearched] = useState(false);

  const abortControllerRef = useRef<AbortController | null>(null);

  const handleSearch = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!query.trim()) return;

    // Reset state
    setLoading(true);
    setRecipes([]);
    setLlmText("");
    setCurrentPage(0);
    setHasSearched(true);

    if (abortControllerRef.current) {
      abortControllerRef.current.abort();
    }
    abortControllerRef.current = new AbortController();

    try {
      const response = await fetch("/api/proxy/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, top_k: topK }),
        signal: abortControllerRef.current.signal,
      });

      if (!response.body) throw new Error("No response body");

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("data: ")) {
            try {
              const data: StreamEvent = JSON.parse(line.slice(6));
              
              if (data.type === "recipes") {
                setRecipes(data.content);
              } else if (data.type === "token") {
                setLlmText((prev) => prev + data.content);
              } else if (data.type === "done") {
                setLoading(false);
              } else if (data.type === "error") {
                console.error("Stream error:", data.detail);
                setLoading(false);
              }
            } catch (err) {
              console.error("Error parsing stream line:", err);
            }
          }
        }
      }
    } catch (err: any) {
      if (err.name !== "AbortError") {
        console.error("Search failed:", err);
      }
      setLoading(false);
    }
  };

  const currentRecipe = recipes[currentPage];

  return (
    <main className="container">
      {/* Hero Section */}
      <div className="hero">
        <h1 className="hero-title">duFood</h1>
        <p className="hero-sub">Busca semântica de receitas com IA de última geração.</p>
      </div>

      {/* Search Bar */}
      <form onSubmit={handleSearch} className="search-form">
        <div className="search-input-wrapper">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="O que você quer cozinhar?"
            className="search-input"
          />
          <button type="submit" className="search-button" disabled={loading}>
            {loading ? <Loader2 className="animate-spin" /> : <>Buscar <ArrowRight size={18} /></>}
          </button>
        </div>
      </form>

      {/* Results Section */}
      {hasSearched && (
        <div className="results-grid">
          {/* Recipes Column */}
          <div className="recipes-column">
            {recipes.length > 0 ? (
              <>
                <div className="section-header">
                  Receita {currentPage + 1} de {recipes.length}
                </div>
                <RecipeCard recipe={currentRecipe} rank={currentPage + 1} />
                <div className="pagination">
                  <button
                    onClick={() => setCurrentPage(prev => Math.max(0, prev - 1))}
                    disabled={currentPage === 0}
                    className="nav-button"
                  >
                    <ChevronLeft size={20} /> Anterior
                  </button>
                  <button
                    onClick={() => setCurrentPage(prev => Math.min(recipes.length - 1, prev + 1))}
                    disabled={currentPage === recipes.length - 1}
                    className="nav-button"
                  >
                    Próximo <ChevronRight size={20} />
                  </button>
                </div>
              </>
            ) : (
              loading && <div className="loading-state">Buscando as melhores receitas...</div>
            )}
          </div>

          {/* AI Response Column */}
          <div className="llm-column">
            <div className="llm-header">
              <Sparkles size={14} className="text-primary" />
              <span>Resposta gerada com Claude Haiku 4.5</span>
            </div>
            <div className="llm-container">
              {llmText || (loading ? "Pensando..." : "")}
              {loading && <span className="cursor-blink">|</span>}
            </div>
          </div>
        </div>
      )}
    </main>
  );
}

function RecipeCard({ recipe, rank }: { recipe: Recipe; rank: number }) {
  if (!recipe) return null;

  const pct = Math.max(0, Math.min(100, Math.round(recipe.similarity * 100)));
  const simClass = pct >= 70 ? "high" : pct >= 40 ? "mid" : "low";
  
  // In a real app, we'd fetch the presigned URL or use an API route to proxy S3
  // For now, I'll use a placeholder or assume the backend provides a usable URL if it's already presigned
  // Actually, the backend in main.py doesn't seem to presign, but streamlit_app.py did it on the frontend.
  // I'll need a way to presign images or just use placeholders for now.
  // Wait, I can implement a proxy in Next.js to presign.
  
  const rankLabel = rank === 1 ? "#1 Melhor resultado" : rank === 2 ? "#2 Segunda opção" : `#${rank}`;

  const parseIngredients = (raw: string) => {
    if (!raw) return [];
    return raw.replace(/[\[\]'"]/g, "").split(/[,;\n]+/).map(i => i.trim()).filter(Boolean).slice(0, 15);
  };

  const parseSteps = (raw: string) => {
    if (!raw) return [];
    const lines = raw.split("\n").map(l => l.trim()).filter(Boolean);
    if (lines.length > 1) return lines;
    return raw.split(/\.\s+(?=[A-Z])/).map(s => s.trim().replace(/\.$/, "") + ".").filter(Boolean);
  };

  return (
    <div className="recipe-card">
      <div className="recipe-hero">
        <img 
          src={recipe.image_s3_url?.startsWith("s3://") ? "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?q=80&w=1000" : (recipe.image_s3_url || "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?q=80&w=1000")} 
          alt={recipe.title} 
        />
        <div className="recipe-hero-overlay"></div>
        <div className={`sim-pill ${simClass}`}>{pct}% match</div>
        <div className="recipe-hero-meta">
          <div className="recipe-title">{recipe.title}</div>
          <div className="recipe-rank">{rankLabel}</div>
        </div>
      </div>
      <div className="recipe-content">
        <div className="ingredients-section">
          <div className="section-label">Ingredientes</div>
          <ul className="item-list">
            {parseIngredients(recipe.ingredients).map((ing, i) => (
              <li key={i}><span className="bullet">•</span> {ing}</li>
            ))}
          </ul>
        </div>
        <div className="steps-section">
          <div className="section-label">Preparo da Receita</div>
          <ul className="item-list">
            {parseSteps(recipe.instructions).map((step, i) => (
              <li key={i}><span className="bullet">•</span> {step}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
