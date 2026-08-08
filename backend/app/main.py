from __future__ import annotations
import os, time
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from .config import settings
from .services.loan_service import LoanService
from .services.rag_service import RAGService
from .services.cross_sell_service import CrossSellEngine
from .services.orchestrator import Orchestrator
from .security.session import issue, verify, DEMO_PASSCODE

app = FastAPI(title='Bajaj Finserv Controlled GenAI Assistant', version='1.0.0')
app.add_middleware(CORSMiddleware, allow_origins=['http://localhost:5173','http://127.0.0.1:5173'], allow_credentials=True, allow_methods=['*'], allow_headers=['*'])

loan_service = LoanService(os.path.join(settings.DATA_DIR, 'customer_data.csv'))
r = RAGService(os.path.join(settings.DATA_DIR, 'factsheet.pdf'), settings.EMBEDDING_MODEL, settings.TOP_K, settings.RAG_MIN_SCORE)
cross_sell = CrossSellEngine(loan_service.df)
orchestrator = Orchestrator(loan_service, r, cross_sell)

class LoginRequest(BaseModel):
    mobile: str = Field(min_length=10, max_length=10)
    passcode: str = Field(min_length=1, max_length=100)

class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1200)

@app.get('/api/health')
def health():
    return {
        'status': 'ok',
        'llm_configured': settings.LLM_PROVIDER == 'ollama',
        'llm_provider': settings.LLM_PROVIDER,
        'llm_model': settings.LLM_MODEL,
        'factsheet_chunks': len(r.chunks),
        'demo_mobile': settings.DEMO_MOBILE,
        'as_of_date': settings.AS_OF_DATE
    }
@app.post('/api/login')
def login(req: LoginRequest):
    if req.passcode != DEMO_PASSCODE:
        raise HTTPException(401, 'Invalid demo passcode')
    try:
        profile = loan_service.customer_profile(req.mobile)
    except KeyError:
        raise HTTPException(404, 'Customer not found')
    return {'token': issue(req.mobile), 'profile': profile}

@app.get('/api/customer/me')
def customer(authorization: str = Header(default='')):
    mobile = verify(authorization.removeprefix('Bearer ').strip())
    try:
        return {'profile': loan_service.customer_profile(mobile), 'loans': loan_service.loans(mobile), 'cross_sell': cross_sell.evaluate(mobile)}
    except KeyError:
        raise HTTPException(404, 'Customer not found')

@app.post('/api/chat')
def chat(req: ChatRequest, authorization: str = Header(default='')):
    mobile = verify(authorization.removeprefix('Bearer ').strip())
    try:
        return orchestrator.handle(mobile, req.question)
    except KeyError:
        raise HTTPException(404, 'Customer not found')
    except Exception as exc:
        raise HTTPException(500, 'Request failed')
