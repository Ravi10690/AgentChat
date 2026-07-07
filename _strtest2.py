import asyncio
from dotenv import load_dotenv
load_dotenv(override=True)
from server.core.llm_factory import create_llm
from agent.tools.file_tools import FILE_TOOLS

async def trial(label, stream):
    bound = create_llm("nvidia","minimaxai/minimax-m3").bind_tools(FILE_TOOLS)
    msg=[{"role":"user","content":"Use the read_file tool to read README.md. You must call the tool."}]
    try:
        if stream:
            tc=False; n=0
            async for ch in bound.astream(msg):
                n+=1
                if getattr(ch,"tool_call_chunks",None): tc=True
            print(f"{label}: OK chunks={n} saw_toolcall={tc}", flush=True)
        else:
            r=await bound.ainvoke(msg)
            print(f"{label}: OK tool_calls={len(r.tool_calls)}", flush=True)
    except Exception as e:
        print(f"{label}: {type(e).__name__}: {str(e)[:110]}", flush=True)

async def main():
    for i in range(2):
        await trial(f"INVOKE+toolcall #{i}", False)
    for i in range(3):
        await trial(f"STREAM+toolcall #{i}", True)
asyncio.run(main())
