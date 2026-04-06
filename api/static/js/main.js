document.addEventListener('DOMContentLoaded', () => {
    const searchForm = document.getElementById('search-form');
    const searchInput = document.getElementById('search-input');
    const llmContainer = document.getElementById('llm-container');
    const recipeGrid = document.getElementById('recipe-grid');
    const llmContent = document.getElementById('llm-content');

    searchForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const query = searchInput.value.trim();
        if (!query) return;

        // Reset UI
        llmContent.innerText = '';
        llmContainer.style.display = 'block';
        recipeGrid.innerHTML = '';
        
        // Streaming SSE
        const eventSource = new EventSource(`/search/stream?query=${encodeURIComponent(query)}&top_k=3`);
        
        let hasTokens = false;

        eventSource.onmessage = (event) => {
            const data = JSON.parse(event.data);
            
            if (data.type === 'token') {
                if (!hasTokens) {
                    llmContent.innerText = '';
                    hasTokens = true;
                }
                llmContent.innerText += data.content;
            } else if (data.type === 'recipes') {
                renderRecipes(data.content);
            } else if (data.type === 'done') {
                eventSource.close();
            } else if (data.type === 'error') {
                llmContent.innerHTML = `<div class="error">Erro: ${data.content}</div>`;
                eventSource.close();
            }
        };

        eventSource.onerror = (err) => {
            console.error("SSE Error:", err);
            // Se falhou imediatamente (ex: Forbidden ou 404), avisar o usuário
            if (!hasTokens) {
                llmContent.innerHTML = `<div class="error">Falha ao conectar ao servidor. Verifique se o API Gateway ou a Function URL estão acessíveis.</div>`;
            }
            eventSource.close();
        };
    });

    function renderRecipes(recipes) {
        recipeGrid.innerHTML = recipes.map((recipe, idx) => `
            <div class="recipe-card">
                <img class="recipe-img" src="${recipe.image_s3_url || 'https://images.unsplash.com/photo-1546069901-ba9599a7e63c?q=80&w=1000'}" alt="${recipe.title}">
                <div class="recipe-info">
                    <div class="recipe-meta">#${idx + 1} • ${Math.round(recipe.similarity * 100)}% match</div>
                    <div class="recipe-title">${recipe.title}</div>
                    <div style="font-size: 0.8rem; color: #9ca3af; margin-top: 10px;">
                        ${recipe.ingredients.substring(0, 100)}...
                    </div>
                </div>
            </div>
        `).join('');
    }
});
