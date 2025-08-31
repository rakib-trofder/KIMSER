from fastapi import FastAPI, Request, Depends, Form, HTTPException, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text, inspect, select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from typing import Dict, Any, List, Optional
import pandas as pd
import json
import asyncio

from config import Settings
from database import init_db, get_db
import utils.nlp_to_sql as nlp
import utils.visualizer as viz
import utils.faker_gen as faker
import utils.schema_inspector as inspector

app = FastAPI(title="NLQ PostgreSQL Dashboard")
templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")

# Global settings object
current_settings: Optional[Settings] = None

# In-memory store for active DB connection (simplified)
db_initialized = False


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    if not db_initialized:
        return RedirectResponse(url='/settings')
    return RedirectResponse(url='/query')


@app.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request):
    return templates.TemplateResponse("settings.html", {"request": request})


@app.post("/settings")
async def save_settings(
    host: str = Form(...),
    port: int = Form(...),
    dbname: str = Form(...),
    user: str = Form(...),
    password: str = Form(...)
):
    global current_settings, db_initialized
    try:
        current_settings = Settings(
            database_host=host,
            database_port=port,
            database_name=dbname,
            database_user=user,
            database_password=password,
            openai_api_key=current_settings.openai_api_key if current_settings else None
        )
        init_db(current_settings)
        # Test connection
        async with SessionLocal() as session:
            await session.execute(text("SELECT 1"))
        db_initialized = True
        return RedirectResponse(url="/query", status_code=303)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Connection failed: {str(e)}")


# ========================
# PAGE 1: Natural Language Query
# ========================

@app.get("/query", response_class=HTMLResponse)
async def query_page(request: Request, db: AsyncSession = Depends(get_db)):
    if not db_initialized:
        return RedirectResponse(url='/settings')

    schema_info = await inspector.get_schema_summary(db)
    examples = inspector.generate_query_examples(schema_info)

    return templates.TemplateResponse("index.html", {
        "request": request,
        "examples": examples
    })


@app.post("/query/execute")
async def execute_nl_query(
    request: Request,
    question: str = Form(...),
    db: AsyncSession = Depends(get_db)
):
    try:
        sql = await nlp.natural_language_to_sql(question, db)
        if "DELETE" in sql.upper() or ("UPDATE" in sql.upper() and "WHERE" not in sql.upper()):
            return JSONResponse({
                "confirm": True,
                "message": "This query may modify data. Execute anyway?",
                "sql": sql
            })

        result = await db.execute(text(sql))
        columns = result.keys()
        rows = [dict(zip(columns, row)) for row in result.fetchall()]

        df = pd.DataFrame(rows)
        if not df.empty:
            preview = df.head(100).to_html(classes="table table-striped", index=False)
        else:
            preview = "<p>No results.</p>"

        return JSONResponse({
            "success": True,
            "sql": sql,
            "preview": preview,
            "data": rows,
            "columns": list(columns)
        })
    except Exception as e:
        if "clarify" in str(e).lower():
            return JSONResponse({"clarify": True, "message": str(e)})
        return JSONResponse({"error": str(e)})


@app.post("/query/confirm")
async def confirm_query(sql: str = Form(...), db: AsyncSession = Depends(get_db)):
    try:
        result = await db.execute(text(sql))
        await db.commit()
        return JSONResponse({"success": True, "message": "Query executed."})
    except Exception as e:
        await db.rollback()
        return JSONResponse({"error": str(e)})


# ========================
# PAGE 2: Visualization
# ========================

@app.get("/visualize", response_class=HTMLResponse)
async def visualize_page(request: Request, db: AsyncSession = Depends(get_db)):
    schema_info = await inspector.get_schema_summary(db)
    examples = inspector.generate_viz_examples(schema_info)
    return templates.TemplateResponse("visualize.html", {
        "request": request,
        "examples": examples
    })


@app.post("/visualize/chart")
async def generate_chart(
    request: Request,
    prompt: str = Form(...),
    db: AsyncSession = Depends(get_db)
):
    try:
        chart_data = await viz.generate_chart_data(prompt, db)
        return JSONResponse(chart_data)
    except Exception as e:
        return JSONResponse({"error": str(e)})


# ========================
# PAGE 3: Data Generation
# ========================

@app.get("/generate", response_class=HTMLResponse)
async def generate_page(request: Request, db: AsyncSession = Depends(get_db)):
    inspector_resp = await inspector.get_schema_summary(db)
    tables = list(inspector_resp.keys())
    examples = inspector.generate_faker_examples(inspector_resp)
    return templates.TemplateResponse("generate.html", {
        "request": request,
        "tables": tables,
        "examples": examples
    })


@app.post("/generate/preview")
async def preview_faker_data(
    table: str = Form(...),
    count: int = Form(...),
    db: AsyncSession = Depends(get_db)
):
    try:
        data = await faker.generate_fake_data(db, table, count)
        df = pd.DataFrame(data)
        html_table = df.to_html(classes="table table-sm", index=False)
        return JSONResponse({"preview": html_table, "data": data})
    except Exception as e:
        return JSONResponse({"error": str(e)})


@app.post("/generate/insert")
async def insert_faker_data(
    table: str = Form(...),
    data: str = Form(...),
    db: AsyncSession = Depends(get_db)
):
    try:
        records = json.loads(data)
        if not records:
            return JSONResponse({"error": "No data to insert."})

        cols = ", ".join(records[0].keys())
        placeholders = ", ".join([f":{k}" for k in records[0].keys()])
        stmt = text(f"INSERT INTO {table} ({cols}) VALUES ({placeholders})")

        await db.execute(stmt, records)
        await db.commit()
        return JSONResponse({"success": f"Inserted {len(records)} rows into {table}."})
    except Exception as e:
        await db.rollback()
        return JSONResponse({"error": str(e)})