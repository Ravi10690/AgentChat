"""
Web search tool using DuckDuckGo (no API key needed) with optional Tavily fallback.
"""

import os
from langchain_core.tools import tool


@tool
def web_search(query: str, max_results: int = 5) -> str:
    """
    Search the web for current information using DuckDuckGo.

    Args:
        query: The search query.
        max_results: Maximum number of results to return (default 5).

    Returns:
        Formatted search results with titles, URLs, and snippets.
    """
    try:
        from duckduckgo_search import DDGS

        results = []
        with DDGS() as ddgs:
            for r in ddgs.text(query, max_results=max_results):
                results.append(r)

        if not results:
            return f"🔍 No results found for: {query}"

        lines = [f"🔍 **Web Search Results for:** {query}\n"]
        for i, r in enumerate(results, 1):
            title = r.get("title", "No title")
            url = r.get("href", "")
            body = r.get("body", "")[:300]
            lines.append(f"**{i}. [{title}]({url})**")
            lines.append(f"   {body}...")
            lines.append("")

        return "\n".join(lines)

    except ImportError:
        # Fallback: try Tavily if configured
        tavily_key = os.getenv("TAVILY_API_KEY")
        if tavily_key:
            try:
                from langchain_community.tools.tavily_search import TavilySearchResults
                tavily = TavilySearchResults(max_results=max_results)
                results = tavily.invoke(query)
                lines = [f"🔍 **Web Search Results for:** {query}\n"]
                for i, r in enumerate(results, 1):
                    lines.append(f"**{i}. [{r['title']}]({r['url']})**")
                    lines.append(f"   {r.get('content', '')[:300]}...")
                    lines.append("")
                return "\n".join(lines)
            except Exception as e:
                return f"❌ Tavily search error: {e}"
        return (
            "❌ Web search unavailable. Install `duckduckgo-search` package:\n"
            "   pip install duckduckgo-search\n"
            "Or set TAVILY_API_KEY in your .env file."
        )
    except Exception as e:
        return f"❌ Search error: {e}"


WEB_TOOLS = [web_search]
