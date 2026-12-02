
import asyncio

from openai import AsyncOpenAI
from app.core.config import settings


async def main():

    client = AsyncOpenAI(
        api_key=settings.nvidia_api_key,
        base_url=settings.nvidia_base_url
    )

    response = await client.chat.completions.create(
        model=settings.nvidia_model,
        messages=[
            {
                "role": "user",
                "content": "Explain RAG in 3 sentences."
            }
        ],
        temperature=0.2,
        max_tokens=200
    )

    print(response.choices[0].message.content)


if __name__ == "__main__":
    asyncio.run(main())
