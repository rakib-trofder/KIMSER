import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from utils.schema_inspector import get_schema_summary
import asyncio

OPENAI_SYSTEM_PROMPT = """
You are a PostgreSQL SQL generator from natural language. Use only existing tables and columns.
Never invent column names. Use double quotes for case-sensitive names.
Use 'LIMIT 100' unless user asks for all.
Handle ambiguity by asking for clarification in JSON: {"clarify": "Do you mean X or Y?"}
Protect destructive queries: If DELETE or UPDATE without WHERE, return with "confirm": true.
Return only the SQL string or clarification.
"""

async def natural_language_to_sql(question: str, db: AsyncSession) -> str:
    schema = await get_schema_summary(db)
    schema_str = str(schema)

    async with httpx.AsyncClient() as client:
        resp = await client.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {db.bind.url.password}"},
            json={
                "model": "gpt-3.5-turbo",
                "messages": [
                    {"role": "system", "content": OPENAI_SYSTEM_PROMPT + "\nSchema: " + schema_str},
                    {"role": "user", "content": question}
                ],
                "temperature": 0
            },
            timeout=15.0
        )
        data = resp.json()
        if "error" in data:
            raise Exception(data["error"]["message"])
        sql = data["choices"][0]["message"]["content"].strip()
        if sql.startswith("```sql"):
            sql = sql[5:-3]
        return sql