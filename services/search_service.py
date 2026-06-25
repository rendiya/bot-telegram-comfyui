import urllib.request
import urllib.parse
import re
import logging
import asyncio

logger = logging.getLogger(__name__)

async def search_web(query: str) -> str:
    """Performs a web search using DuckDuckGo Lite without external dependencies."""
    logger.info(f"Mencari informasi di internet: {query}")
    try:
        query_encoded = urllib.parse.quote(query)
        url = f"https://html.duckduckgo.com/html/?q={query_encoded}"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
        }
        
        req = urllib.request.Request(url, headers=headers)
        
        loop = asyncio.get_event_loop()
        
        def _fetch():
            with urllib.request.urlopen(req, timeout=10) as response:
                return response.read().decode('utf-8')
                
        html = await loop.run_in_executor(None, _fetch)
        
        # Extract result snippets from DuckDuckGo HTML
        # DuckDuckGo HTML uses class="result__snippet" on anchor tags
        snippets = re.findall(r'class=[\'"]?result__snippet[^>]*>(.*?)</a>', html, re.IGNORECASE | re.DOTALL)
        
        if not snippets:
            # Fallback 1: Coba tangkap teks di dalam div class "snippet"
            snippets = re.findall(r'class=[\'"]?snippet[\'"]?[^>]*>(.*?)</div>', html, re.IGNORECASE | re.DOTALL)
            
        if not snippets:
            return "Tidak ditemukan hasil di internet."
            
        # Clean HTML tags
        clean_snippets = []
        for s in snippets[:3]: # Ambil 3 hasil teratas
            clean_text = re.sub(r'<[^>]+>', '', s).strip()
            clean_snippets.append(clean_text)
            
        result = " ".join(clean_snippets)
        return result[:1000] # Batasi max 1000 karakter agar VRAM aman
    except Exception as e:
        logger.error(f"Web search failed: {e}")
        return "Gagal mengakses internet."
