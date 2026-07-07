import os
from dotenv import load_dotenv
from langchain_nvidia_ai_endpoints import ChatNVIDIA

load_dotenv(override=True)

api_key = os.getenv("NVIDIA_API_KEY", "")
if not api_key:
    raise SystemExit("NVIDIA_API_KEY not set — export it or add to .env")

client = ChatNVIDIA(
    model="nvidia/llama-3.3-nemotron-super-49b-v1",
    api_key=api_key,
    temperature=1,
    top_p=0.95,
    max_completion_tokens=8192,
)

print("Calling NVIDIA NIM...")
response = client.invoke([{"role": "user", "content": "Hello, how are you? Reply in one sentence."}])

if response.additional_kwargs and "reasoning_content" in response.additional_kwargs:
    print("Reasoning:", response.additional_kwargs["reasoning_content"])
print("Response:", response.content)
