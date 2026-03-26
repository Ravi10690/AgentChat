"""
Export the LangGraph agent graph as a PNG image using draw_mermaid_png().
Run with: python export_graph.py
Output: graph.png
"""

import os
import asyncio
from dotenv import load_dotenv

load_dotenv()

# Minimal LLM for graph construction (no API calls are made)
def create_llm():
    if os.getenv("ANTHROPIC_API_KEY"):
        from langchain_anthropic import ChatAnthropic
        return ChatAnthropic(
            model=os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5"),
            api_key=os.getenv("ANTHROPIC_API_KEY"),
            max_tokens=8096,
        )
    elif os.getenv("OPENAI_API_KEY"):
        from langchain_openai import ChatOpenAI
        return ChatOpenAI(
            model=os.getenv("OPENAI_MODEL", "gpt-4o"),
            api_key=os.getenv("OPENAI_API_KEY"),
        )
    else:
        raise ValueError("Set ANTHROPIC_API_KEY or OPENAI_API_KEY in .env")


def main():
    from agent.graph import build_graph

    llm = create_llm()
    graph, _ = build_graph(llm)

    png_bytes = graph.get_graph().draw_mermaid_png()

    output_path = "graph.png"
    with open(output_path, "wb") as f:
        f.write(png_bytes)

    print(f"Graph exported to {output_path}")


if __name__ == "__main__":
    main()
