import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession
import json

CHART_SYSTEM_PROMPT = """
You are a data visualization assistant. Given a request, return:
{
  "type": "bar|line|pie|scatter|histogram",
  "title": "...",
  "x": "column", "y": "column",
  "data_query": "SQL to fetch data",
  "insight": "One-sentence plain English insight"
}
Only use existing columns. Keep insight concise.
"""

async def generate_chart_data(prompt: str, db: AsyncSession):
    schema = await get_schema_summary(db)
    schema_str = str(schema)

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {db.bind.url.password}"},
            json={
                "model": "gpt-3.5-turbo",
                "messages": [
                    {"role": "system", "content": CHART_SYSTEM_PROMPT + "\nSchema: " + schema_str},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0
            },
            timeout=15.0
        )
        data = resp.json()
        response = data["choices"][0]["message"]["content"].strip()
        try:
            parsed = json.loads(response)
        except:
            parsed = {"error": "Could not parse visualization response."}

    if "error" in parsed:
        raise Exception(parsed["error"])

    result = await db.execute(text(parsed["data_query"]))
    df = pd.DataFrame(result.fetchall(), columns=result.keys())

    return {
        "chart": parsed,
        "data": df.to_dict(orient="records"),
        "insight": parsed["insight"]
    }