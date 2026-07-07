import asyncio
from dotenv import load_dotenv
load_dotenv(override=True)
from server.core.llm_factory import create_llm
from agent.tools.file_tools import FILE_TOOLS

async def trial(label, with_tools):
    llm = create_llm("nvidia","minimaxai/minimax-m3")
    client = llm.bind_tools(FILE_TOOLS) if with_tools else llm
    try:
        n=0
        async for ch in client.astream([{"role":"user","content":"Say hello in 4 words."}]):
            n+=1
        print(f"{label}: OK chunks={n}", flush=True)
    except Exception as e:
        print(f"{label}: {type(e).__name__}: {str(e)[:90]}", flush=True)

async def main():
    for i in range(3):
        await trial(f"stream-NO-tools #{i}", False)
    for i in range(3):
        await trial(f"stream-WITH-tools #{i}", True)
asyncio.run(main())
