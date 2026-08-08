from __future__ import annotations
import os, json, time, re
import numpy as np
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

class RAGService:
    def __init__(self, pdf_path: str, embedding_model: str, top_k: int = 4, min_score: float = 0.20):
        self.pdf_path = pdf_path
        self.embedding_model = embedding_model
        self.top_k = top_k
        self.min_score = min_score
        self.cache_dir = os.path.join(os.path.dirname(pdf_path), 'rag_cache')
        os.makedirs(self.cache_dir, exist_ok=True)
        self.chunks = self._load_or_create_chunks()
        self.tfidf = TfidfVectorizer(stop_words='english', ngram_range=(1,2), max_features=25000)
        self.tfidf_matrix = self.tfidf.fit_transform([c['text'] for c in self.chunks])
        self.embeddings = self._load_embeddings()

    def _load_or_create_chunks(self):
        path = os.path.join(self.cache_dir, 'chunks.json')
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        reader = PdfReader(self.pdf_path)
        chunks = []
        for page_no, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or '').strip()
            text = re.sub(r'\s+', ' ', text)
            if not text:
                continue
            # Preserve page metadata and keep chunks small enough for query-time context.
            words = text.split()
            size, overlap = 180, 35
            start = 0
            while start < len(words):
                part = ' '.join(words[start:start+size]).strip()
                if part:
                    chunks.append({'id': f'p{page_no}-{start}', 'page': page_no, 'section': self._section(text), 'document': 'Bajaj AMC July 2026 Factsheet', 'text': part})
                if start + size >= len(words):
                    break
                start += size - overlap
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(chunks, f, ensure_ascii=False)
        return chunks

    @staticmethod
    def _section(text: str) -> str:
        for key in ['INVESTMENT OBJECTIVE', 'FUND FEATURES', 'SCHEME DETAILS', 'PORTFOLIO', 'EQUITY FUNDS', 'HYBRID FUNDS', 'FIXED INCOME FUNDS', 'PASSIVE FUNDS']:
            if key.lower() in text.lower():
                return key.title()
        return 'Factsheet'

    def _load_embeddings(self):
        path = os.path.join(self.cache_dir, f'embeddings_{self.embedding_model.replace("/", "_")}.npy')
        if os.path.exists(path):
            arr = np.load(path)
            if arr.shape[0] == len(self.chunks):
                return arr
        return None

    def _create_embeddings(self):
        key = os.getenv('OPENAI_API_KEY')
        if not key:
            return None
        try:
            from openai import OpenAI
            client = OpenAI(api_key=key)
        except ImportError:
            return None
        all_vecs = []
        texts = [c['text'] for c in self.chunks]
        for i in range(0, len(texts), 100):
            resp = client.embeddings.create(model=self.embedding_model, input=texts[i:i+100])
            all_vecs.extend([x.embedding for x in resp.data])
        arr = np.array(all_vecs, dtype=np.float32)
        np.save(os.path.join(self.cache_dir, f'embeddings_{self.embedding_model.replace("/", "_")}.npy'), arr)
        return arr

    def search(self, query: str):
        t0 = time.perf_counter()
        lexical = cosine_similarity(self.tfidf.transform([query]), self.tfidf_matrix)[0]
        scores = lexical.copy()
        method = 'tfidf'
        if self.embeddings is None and os.getenv('OPENAI_API_KEY'):
            try:
                self.embeddings = self._create_embeddings()
            except Exception:
                self.embeddings = None
        if self.embeddings is not None and os.getenv('OPENAI_API_KEY'):
            try:
                from openai import OpenAI
                q = OpenAI(api_key=os.getenv('OPENAI_API_KEY')).embeddings.create(model=self.embedding_model, input=[query]).data[0].embedding
                semantic = cosine_similarity(np.array(q, dtype=np.float32).reshape(1,-1), self.embeddings)[0]
                scores = 0.65 * semantic + 0.35 * lexical
                method = 'hybrid'
            except Exception:
                pass
        # Lightweight source-aware boost: the factsheet index gives stable page anchors for named funds.
        fund_pages = {
            'large cap': 16, 'flexi cap': 18, 'large and mid cap': 20, 'multi cap': 22,
            'small cap': 23, 'elss': 24, 'healthcare': 25, 'consumption': 26,
            'banking and financial services': 28, 'equity savings': 29, 'balanced advantage': 30,
            'multi asset allocation': 32, 'arbitrage': 34, 'liquid fund': 35, 'money market': 36,
            'gilt fund': 37, 'overnight': 38, 'banking and psu': 39, 'low duration': 40,
            'nifty 50 index': 44, 'nifty next 50': 45, 'nifty 50 etf': 41, 'nifty bank etf': 42
        }
        ql = query.lower()
        for phrase, page in fund_pages.items():
            if phrase in ql:
                scores = scores + np.array([0.35 if c['page'] == page else 0.0 for c in self.chunks])
                break
        order = np.argsort(scores)[::-1]
        hits = []
        for idx in order[:self.top_k]:
            if float(scores[idx]) < self.min_score:
                continue
            c = dict(self.chunks[idx])
            c['score'] = round(float(scores[idx]), 4)
            hits.append(c)
        latency_ms = (time.perf_counter() - t0) * 1000
        return hits, latency_ms, method
