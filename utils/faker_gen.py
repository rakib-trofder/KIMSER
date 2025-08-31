from faker import Faker
from sqlalchemy import text
import random

fake = Faker()

TYPE_MAPPINGS = {
    "char": lambda: fake.word(),
    "varchar": lambda: fake.sentence(nb_words=6),
    "text": lambda: fake.text(),
    "integer": lambda: fake.random_int(1, 1000),
    "bigint": lambda: fake.random_int(1, 10000),
    "numeric": lambda: round(fake.random_number(5, 2), 2),
    "timestamp": lambda: fake.date_time_this_year().isoformat(),
    "boolean": lambda: random.choice([True, False]),
    "uuid": lambda: str(fake.uuid4()),
}

async def generate_fake_data(db: AsyncSession, table: str, count: int):
    result = await db.execute(text(f"SELECT * FROM {table} LIMIT 1"))
    columns = result.keys()

    data = []
    for _ in range(count):
        row = {}
        for col in columns:
            ctype = "text"  # Simplified: in real app, query pg_types
            if col.lower() in ["id", "created_at", "updated_at"]:
                continue
            row[col] = TYPE_MAPPINGS.get(ctype.split("(")[0], fake.word)()
        data.append(row)
    return data