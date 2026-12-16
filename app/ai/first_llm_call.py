
from app.ai.client import client, MODEL

response = client.responses.create(
    model=MODEL,
    instructions="You are a business research analyst. Give clear, factual and concise answers.",
    input="In one paragraph, explain what a solar EPC company does."
)

print("\nAI RESPONSE:\n")
print(response.output_text)

print("\nTOKEN USAGE:")
print("Input tokens:", response.usage.input_tokens)
print("Output tokens:", response.usage.output_tokens)
