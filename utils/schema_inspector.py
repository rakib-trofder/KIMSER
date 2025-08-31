from sqlalchemy import text, inspect
from typing import Dict, Any
import random

async def get_schema_summary(db):
    result = await db.execute(text("""
        SELECT table_name, column_name, data_type 
        FROM information_schema.columns 
        WHERE table_schema = 'public'
        ORDER BY table_name, ordinal_position
    """))
    rows = result.fetchall()

    schema = {}
    for row in rows:
        t, c, d = row
        if t not in schema:
            schema[t] = []
        schema[t].append({"column": c, "type": d})

    return schema


def generate_query_examples(schema: Dict[str, Any]) -> list:
    examples = []
    tables = list(schema.keys())
    if not tables: return ["Tell me all customers", "Show total sales"]

    t1 = random.choice(tables)
    c1 = schema[t1][0]["column"] if schema[t1] else "id"
    examples.append(f"What are all the {t1}?")

    if len(schema[t1]) > 1:
        agg_col = schema[t1][1]["column"]
        examples.append(f"Count how many {t1} there are")
        examples.append(f"Average value of {agg_col} in {t1}")

    if len(tables) > 1:
        t2 = random.choice([t for t in tables if t != t1])
        examples.append(f"Join {t1} and {t2} on their common field")
        examples.append(f"Show {t1} ordered by {c1} descending")

    return examples[:5]


def generate_viz_examples(schema: Dict[str, Any]) -> list:
    examples = [
        "Bar chart of count per category",
        "Line chart of sales over time",
        "Pie chart of distribution by status",
        "Scatter plot of price vs quantity",
        "Histogram of order values"
    ]
    return examples[:5]


def generate_faker_examples(schema: Dict[str, Any]) -> list:
    tables = list(schema.keys())
    if not tables: return ["Add 10 fake users", "Insert 50 orders"]
    t = random.choice(tables)
    return [
        f"Add 10 fake entries to {t}",
        f"Insert 50 random records into {t}",
        f"Generate 20 sample {t} with realistic data",
        f"Create 100 fake {t} linked to existing IDs",
        f"Make 25 dummy {t} records"
    ]