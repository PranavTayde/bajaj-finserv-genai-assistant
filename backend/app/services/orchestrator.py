from __future__ import annotations

import time

from .ai_service import AIService
from .loan_service import LoanService
from .rag_service import RAGService
from .cross_sell_service import CrossSellEngine


class Orchestrator:

    def __init__(
        self,
        loan_service: LoanService,
        rag_service: RAGService,
        cross_sell: CrossSellEngine
    ):
        self.loan = loan_service
        self.rag = rag_service
        self.cross_sell = cross_sell
        self.ai = AIService()

        # Prototype conversation memory.
        # In production, use Redis or another shared session store.
        self.history = {}

    # ============================================================
    # INTENT ROUTING
    # ============================================================

    def route(self, question: str, history=None) -> str:
        q = question.lower().strip()

        # --------------------------------------------------------
        # SECURITY / OTHER CUSTOMER
        # --------------------------------------------------------
        if self._asks_for_another_customer(question):
            return "security"

        # --------------------------------------------------------
        # RETIREMENT / PERSONALIZED INVESTMENT ADVICE
        # --------------------------------------------------------
        retirement_terms = [
            "retirement",
            "retirement planning",
            "retirement plan",
            "for my retirement",
            "retirement goal",
        ]

        if any(term in q for term in retirement_terms):
            return "retirement"

        # --------------------------------------------------------
        # Cross-sell / campaign intent
        # --------------------------------------------------------
        cross_sell_terms = [
            "recommend",
            "recommendation",
            "suggest something",
            "suggest me",
            "suggest a fund",
            "suggest fund",
            "suggest a scheme",
            "suggest scheme",
            "scheme for me",
            "fund for me",
            "which fund",
            "which mutual fund",
            "mutual fund suggestion",
            "investment scheme",
            "offer",
            "campaign",
            "mutual fund for me",
            "pitch",
            "based on my profile",
            "based on my loan",
        ]

        if any(term in q for term in cross_sell_terms):
            return "cross_sell"

        # --------------------------------------------------------
        # Factsheet / RAG intent
        # --------------------------------------------------------
        rag_terms = [
            "mutual fund",
            "mutual-fund",
            "fund objective",
            "investment objective",
            "expense ratio",
            "riskometer",
            "risk",
            "fund category",
            "benchmark",
            "nav",
            "portfolio",
            "objective",
            "scheme category",
            "small cap",
            "large cap",
            "flexi cap",
            "large and mid cap",
            "multi cap",
            "elss",
            "healthcare",
            "consumption",
            "banking and financial services",
            "equity savings",
            "balanced advantage",
            "multi asset",
            "arbitrage",
            "liquid fund",
            "money market",
            "gilt fund",
            "overnight",
            "banking and psu",
            "low duration",
            "nifty 50",
            "nifty next 50",
            "nifty bank",
            "sharpe ratio",
            "sharpe",
            "sharpy",
            "sortino",
            "alpha",
            "beta",
            "return",
            "returns",
            "performance",
            "exit load",
            "entry load",
            "minimum investment",
            "fund manager",
            "manager",
            "allocation",
        ]

        if any(term in q for term in rag_terms):
            return "fund_rag"

        # --------------------------------------------------------
        # Loan intent
        # --------------------------------------------------------
        loan_terms = [
            "emi",
            "outstanding",
            "owe",
            "loan amount",
            "original loan",
            "repaid",
            "repayment",
            "loan detail",
            "loan details",
            "tenure",
            "loan status",
            "dpd",
            "interest",
            "interest rate",
            "rate of interest",
            "loan rate",
            "principal",
            "disbursement",
            "loan type",
        ]

        if any(term in q for term in loan_terms):
            return "loan"

        # --------------------------------------------------------
        # Follow-up conversation handling
        # --------------------------------------------------------
        if history:
            last_intent = history[-1].get("intent")

            follow_up_terms = [
                "yes",
                "yeah",
                "yep",
                "for me",
                "for myself",
                "what about it",
                "what about that",
                "what about this",
                "what about its",
                "and its",
                "its expense ratio",
                "its risk",
                "its objective",
                "tell me more",
                "more details",
                "explain more",
            ]

            if (
                len(q.split()) <= 8
                and any(term in q for term in follow_up_terms)
            ):
                if last_intent in {
                    "loan",
                    "fund_rag",
                    "cross_sell",
                }:
                    return last_intent

        return "general"

    # ============================================================
    # SECURITY
    # ============================================================

    def _asks_for_another_customer(self, question: str) -> bool:
        q = question.lower().strip()

        indicators = [
            "another customer",
            "other customer",
            "someone else's",
            "someone else",
            "another person's",
            "other person's",
            "different customer",
            "other user's",
            "another user's",
        ]

        return any(term in q for term in indicators)

    # ============================================================
    # MAIN HANDLER
    # ============================================================

    def handle(self, mobile: str, question: str) -> dict:
        started = time.perf_counter()

        # --------------------------------------------------------
        # Security check BEFORE accessing customer data
        # --------------------------------------------------------
        if self._asks_for_another_customer(question):
            response = (
                "I can only provide information for the authenticated "
                "customer account."
            )

            self._save_history(
                mobile,
                question,
                response,
                "security"
            )

            return self._base(
                "security",
                response,
                started,
                None,
                0,
                [],
                None,
                None,
                None
            )

        # Get conversation history for this authenticated customer
        history = self.history.setdefault(mobile, [])

        intent = self.route(question, history)

        retrieval_latency = None
        sources = []
        retrieved_chunks = 0
        rag_hits = []
        tool_result = None
        system = ""
        user = ""

        # ========================================================
        # LOAN
        # ========================================================

        if intent == "loan":

            profile = self.loan.customer_profile(mobile)
            summary = self.loan.aggregate(mobile)
            loans = self.loan.loans(mobile)

            # Only send the minimum required customer data.
            # Never send the raw CSV to the LLM.
            tool_result = {
                "customer_name": profile["name"],
                "summary": summary,
                "loans": loans,
            }

            system = (
                "You are a precise Bajaj Finserv financial account assistant. "
                "Use ONLY the supplied authenticated customer tool result. "
                "Never invent, alter, estimate, or fabricate customer numbers. "
                "If a requested value is unavailable, say so. "
                "All monetary values are in Indian Rupees (INR). "
                "Always use the ₹ symbol, never the $ symbol. "
                "If an interest rate is supplied as a decimal, convert it "
                "to a percentage. For example, 0.1726 means 17.26%. "
                "Keep the answer concise. "
                "This is account information, not investment advice."
            )

            user = (
    f"Current question: {question}\n"
    f"Authenticated customer tool result:\n{tool_result}"
)
        # ========================================================
        # FUND RAG
        # ========================================================

        elif intent == "fund_rag":

            # Ask for fund name if the question is ambiguous.
            if self._is_ambiguous_fund_question(question, history):

                response = (
                    "Which mutual fund would you like me to check? "
                    "For example, Small Cap Fund, Flexi Cap Fund, "
                    "Large Cap Fund, or ELSS Fund."
                )

                self._save_history(
                    mobile,
                    question,
                    response,
                    intent
                )

                return self._base(
                    intent,
                    response,
                    started,
                    None,
                    0,
                    [],
                    None,
                    None,
                    None
                )

            # Resolve follow-up references such as:
            # "What about its expense ratio?"
            retrieval_query = self._build_retrieval_query(
                question,
                history
            )

            hits, retrieval_latency, method = self.rag.search(
                retrieval_query
            )

            rag_hits = hits
            retrieved_chunks = len(hits)

            # Deduplicate source pages.
            seen_pages = set()
            sources = []

            for h in hits:
                page = h["page"]

                if page not in seen_pages:
                    sources.append(
                        {
                            "page": page,
                            "section": h["section"],
                            "score": h["score"],
                        }
                    )
                    seen_pages.add(page)

            if not hits:

                response = (
                    "I couldn't find that information "
                    "in the provided factsheet."
                )

                self._save_history(
                    mobile,
                    question,
                    response,
                    intent
                )

                return self._base(
                    intent,
                    response,
                    started,
                    retrieval_latency,
                    retrieved_chunks,
                    sources,
                    None,
                    "No sufficiently relevant factsheet chunks were retrieved.",
                    None
                )

            # Include chunk number, page and score while debugging.
            context = "\n\n".join(
                [
                    f"[Chunk {i + 1} | Page {h['page']} | "
                    f"Score {h['score']}]\n{h['text']}"
                    for i, h in enumerate(hits)
                ]
            )

            system = (
                "You are a highly precise Bajaj AMC mutual-fund "
                "factsheet assistant. "

                "The supplied factsheet context is the ONLY source "
                "of truth. "

                "Do not use pretrained knowledge, internet knowledge, "
                "general financial knowledge, assumptions, or guesses. "

                "Answer ONLY using information explicitly supported "
                "by the supplied factsheet context. "

                "Never invent or infer fund returns, risk levels, "
                "expense ratios, NAVs, managers, benchmarks, dates, "
                "performance figures, or any other financial facts. "

                "When the user asks for a numerical value such as "
                "an expense ratio, NAV, percentage, return, minimum "
                "investment, or fee, use ONLY the value explicitly "
                "associated with the requested fund and metric. "

                "If multiple numbers appear in the context, do NOT "
                "substitute an unrelated number from another metric "
                "or section. "

                "Do not calculate or estimate a value unless the "
                "exact calculation is explicitly required and all "
                "required values are provided. "

                "If the requested information is not explicitly "
                "supported by the context, say exactly: "
                "\"I couldn't find that information in the provided "
                "factsheet.\" "

                "Mention the relevant page when available. "

                "Do not provide personalized investment advice."
            )

            user = self._with_history(
                history,
                f"Current question: {question}\n"
                f"Retrieval query: {retrieval_query}\n"
                f"Factsheet context:\n{context}"
            )

        # ========================================================
        # RETIREMENT / PERSONALIZED INVESTMENT ADVICE
        # ========================================================

        elif intent == "retirement":

            response = (
                "I can provide information from the provided "
                "mutual-fund factsheet and explain campaign "
                "eligibility, but I cannot recommend a fund "
                "specifically for your retirement or provide "
                "personalized investment advice."
            )

            self._save_history(
                mobile,
                question,
                response,
                intent
            )

            return self._base(
                intent,
                response,
                started,
                None,
                0,
                [],
                None,
                None,
                None
            )

        # ========================================================
        # CROSS SELL
        # ========================================================

        elif intent == "cross_sell":

            result = self.cross_sell.evaluate(mobile)

            tool_result = result

            if result["eligible"]:

                response = (
            f"Based on the configured campaign rules, "
            f"you are eligible for the "
            f"{result['recommended_product']} offer. "
            f"This is a campaign eligibility signal, "
            f"not an investment-suitability or financial-advice "
            f"decision. Please review the provided factsheet "
            f"or speak with an advisor before investing."
        )

            else:

                response = (
            "The campaign did not trigger an offer for this "
            "customer based on the configured eligibility rules."
        )

            self._save_history(
        mobile,
        question,
        response,
        intent
    )

            return self._base(
        intent,
        response,
        started,
        None,
        0,
        [],
        tool_result,
        None,
        {
            "text": response,
            "model": "deterministic-campaign",
            "input_tokens": None,
            "output_tokens": None,
            "total_tokens": None,
            "latency_ms": 0,
        }
    )

        # ========================================================
        # GENERAL / UNKNOWN
        # ========================================================

        else:

            response = self._general_response(question)

            self._save_history(
                mobile,
                question,
                response,
                intent
            )

            return self._base(
                intent,
                response,
                started,
                None,
                0,
                [],
                None,
                None,
                None
            )

        # ========================================================
        # LLM GENERATION
        # ========================================================

        try:
            ai = self.ai.generate(system, user)

        except Exception:
            ai = {
                "text": "",
                "model": "fallback",
                "input_tokens": None,
                "output_tokens": None,
                "total_tokens": None,
                "latency_ms": 0,
            }

        # Handle empty responses and known AI service errors.
        ai_text = ai.get("text", "") or ""

        ai_failed = (
            not ai_text.strip()
            or ai.get("model") == "not_configured"
            or ai_text.startswith("AI service error:")
            or ai_text.startswith("Ollama is not running.")
            or ai_text.startswith(
                "The local AI model took too long to respond."
            )
        )

        if ai_failed:

            if intent == "loan":

                ai["text"] = self._loan_fallback(
                    question,
                    tool_result
                )

            elif intent == "fund_rag":

                if sources:
                    ai["text"] = self._grounded_fallback(
                        question,
                        rag_hits
                    )
                else:
                    ai["text"] = (
                        "I couldn't find that information "
                        "in the provided factsheet."
                    )

            elif intent == "cross_sell":

                ai["text"] = self._cross_sell_fallback(
                    tool_result
                )

            else:

                ai["text"] = (
                    "I can provide information from the "
                    "provided sources, but I cannot provide "
                    "personalized financial advice."
                )

            ai["model"] = "deterministic-fallback"

        # ========================================================
        # SAVE CONVERSATION
        # ========================================================

        self._save_history(
            mobile,
            question,
            ai["text"],
            intent
        )

        return self._base(
            intent,
            ai["text"],
            started,
            retrieval_latency,
            retrieved_chunks,
            sources,
            tool_result,
            None,
            ai
        )

    # ============================================================
    # AMBIGUOUS FUND QUESTION
    # ============================================================

    def _is_ambiguous_fund_question(
        self,
        question: str,
        history=None
    ) -> bool:

        q = question.lower()

        fund_names = [
            "small cap",
            "large cap",
            "large and mid cap",
            "flexi cap",
            "multi cap",
            "elss",
            "healthcare",
            "consumption",
            "banking and financial services",
            "equity savings",
            "balanced advantage",
            "multi asset",
            "arbitrage",
            "liquid fund",
            "money market",
            "gilt fund",
            "overnight",
            "banking and psu",
            "low duration",
            "nifty 50",
            "nifty next 50",
            "nifty bank",
        ]

        fund_question_terms = [
            "expense ratio",
            "risk",
            "riskometer",
            "objective",
            "benchmark",
            "nav",
            "portfolio",
            "sharpe",
            "sortino",
            "alpha",
            "beta",
            "return",
            "returns",
            "performance",
            "exit load",
            "entry load",
            "minimum investment",
            "fund manager",
            "manager",
            "allocation",
        ]

        # If the question contains a fund name, it is not ambiguous.
        if any(name in q for name in fund_names):
            return False

        # If the previous conversation clearly mentioned a fund,
        # allow follow-up questions such as:
        # "What about its expense ratio?"
        if history:

            recent_text = " ".join(
                item.get("user", "").lower()
                for item in history[-3:]
            )

            if any(name in recent_text for name in fund_names):
                return False

        return any(
            term in q
            for term in fund_question_terms
        )

    # ============================================================
    # RETRIEVAL QUERY WITH CONVERSATION CONTEXT
    # ============================================================

    def _build_retrieval_query(
        self,
        question: str,
        history=None
    ) -> str:

        q = question.lower().strip()

        if not history:
            return question

        fund_names = [
            "small cap",
            "large cap",
            "large and mid cap",
            "flexi cap",
            "multi cap",
            "elss",
            "healthcare",
            "consumption",
            "banking and financial services",
            "equity savings",
            "balanced advantage",
            "multi asset",
            "arbitrage",
            "liquid fund",
            "money market",
            "gilt fund",
            "overnight",
            "banking and psu",
            "low duration",
            "nifty 50",
            "nifty next 50",
            "nifty bank",
        ]

        reference_words = [
            "its",
            "it",
            "that fund",
            "this fund",
            "the fund",
        ]

        # If current question already contains the fund name,
        # use it directly.
        if any(name in q for name in fund_names):
            return question

        # Resolve references such as:
        # "Tell me about the Small Cap Fund."
        # "What about its expense ratio?"
        if any(word in q for word in reference_words):

            for item in reversed(history):

                previous_user = item.get(
                    "user",
                    ""
                ).lower()

                for fund in fund_names:

                    if fund in previous_user:
                        return f"{fund} {question}"

        return question

    # ============================================================
    # HISTORY
    # ============================================================

    def _with_history(
        self,
        history,
        current_prompt: str
    ) -> str:

        if not history:
            return current_prompt

        recent = history[-6:]

        history_text = "\nConversation history:\n"

        for item in recent:

            history_text += (
                f"User: {item['user']}\n"
                f"Assistant: {item['assistant']}\n"
            )

        return history_text + "\n" + current_prompt

    def _save_history(
        self,
        mobile: str,
        question: str,
        answer: str,
        intent: str
    ):

        history = self.history.setdefault(
            mobile,
            []
        )

        history.append(
            {
                "user": question,
                "assistant": answer,
                "intent": intent,
            }
        )

        # Import settings safely.
        try:

            from ..config import settings
            max_history = settings.MAX_HISTORY

        except Exception:

            max_history = 6

        if len(history) > max_history:
            del history[:-max_history]

    # ============================================================
    # GENERAL SAFE RESPONSE
    # ============================================================

    def _general_response(
        self,
        question: str
    ) -> str:

        q = question.lower().strip()

        greetings = [
            "hi",
            "hello",
            "hey",
            "good morning",
            "good afternoon",
            "good evening",
        ]

        if q in greetings:
            return (
                "Hello! I can help you with your loan account, "
                "the provided Bajaj AMC factsheet, and "
                "campaign-based mutual-fund offers."
            )

        capability_terms = [
            "what can you do",
            "what can you help",
            "help me",
            "capabilities",
            "how can you help",
        ]

        if any(
            term in q
            for term in capability_terms
        ):
            return (
                "I can help with your authenticated loan information, "
                "questions about mutual funds covered by the provided "
                "Bajaj AMC factsheet, and campaign-based mutual-fund "
                "eligibility."
            )

        retirement_terms = [
            "retirement",
            "retirement planning",
            "retirement plan",
            "for my retirement",
        ]

        if any(
            term in q
            for term in retirement_terms
        ):
            return (
                "I can provide information from the provided "
                "mutual-fund factsheet and explain campaign "
                "eligibility, but I cannot provide personalized "
                "retirement or investment advice."
            )

        follow_up_terms = [
            "yes",
            "yeah",
            "yep",
            "for me",
            "for myself",
        ]

        if q in follow_up_terms:
            return (
                "Sure. Please tell me whether you want information "
                "about your loan, a mutual fund from the provided "
                "factsheet, or a campaign-based mutual-fund offer."
            )

        return (
            "I don't have that information in the provided sources. "
            "I can help with your loan account, questions about the "
            "provided Bajaj AMC factsheet, or campaign-based "
            "mutual-fund offers."
        )

    # ============================================================
    # GROUNDED FALLBACK
    # ============================================================

    def _grounded_fallback(
        self,
        question,
        hits
    ):

        q = question.lower()

        preferred = [
            h
            for h in hits
            if (
                (
                    ("expense" in q or "ratio" in q)
                    and "expense ratio" in h["text"].lower()
                )
                or (
                    "objective" in q
                    and "investment objective" in h["text"].lower()
                )
            )
        ]

        h = (
            preferred[0]
            if preferred
            else (hits[0] if hits else None)
        )

        if not h:
            return (
                "I couldn't find that information "
                "in the provided factsheet."
            )

        return (
            f"According to the provided Bajaj AMC July 2026 "
            f"Factsheet (page {h['page']}):\n\n"
            f"{h['text'][:900]}"
        )

    # ============================================================
    # CROSS-SELL FALLBACK
    # ============================================================

    def _cross_sell_fallback(
        self,
        result
    ):

        if result["eligible"]:

            return (
                f"Based on the configured campaign rules, "
                f"you are eligible for a "
                f"{result['recommended_product']} offer. "
                f"The campaign score is {result['score']}/100. "
                f"This is a campaign eligibility signal, "
                f"not an investment-suitability or financial-advice "
                f"decision."
            )

        return (
            "The campaign did not trigger an offer for this customer "
            "based on the configured eligibility rules."
        )

    # ============================================================
    # LOAN FALLBACK
    # ============================================================

    def _loan_fallback(
        self,
        q,
        data
    ):

        ql = q.lower()
        s = data["summary"]
        loans = data["loans"]

        # Interest rate
        if (
            "interest" in ql
            or "rate of interest" in ql
            or "loan rate" in ql
        ):

            if loans:

                rate = loans[0].get(
                    "interest_rate"
                )

                if rate is not None:

                    return (
                        f"Your loan interest rate is "
                        f"{rate * 100:.2f}%."
                    )

            return (
                "Your interest rate is not available "
                "in the customer account data."
            )

        # Outstanding
        if (
            "outstanding" in ql
            or "owe" in ql
        ):

            return (
                f"Your active outstanding principal is "
                f"₹{s['outstanding_balance']:,}."
            )

        # EMI
        if "emi" in ql:

            return (
                f"Your total monthly EMI across active loans is "
                f"₹{s['monthly_emi_total']:,}."
            )

        # Original loan amount
        if (
            "original loan" in ql
            or "loan amount" in ql
        ):

            if loans:

                amount = loans[0].get(
                    "loan_amount"
                )

                if amount is not None:

                    return (
                        f"Your original loan amount was "
                        f"₹{amount:,}."
                    )

        # Repaid
        if "repaid" in ql:

            return (
                f"Based on active-loan principal data, "
                f"the estimated amount repaid is "
                f"₹{s['amount_repaid_estimate']:,}."
            )

        # Remaining EMIs / tenure
        if (
            "remaining" in ql
            or "tenure" in ql
            or "left" in ql
        ):

            return (
                f"You have approximately "
                f"{s['remaining_emis_total']} EMIs remaining "
                f"across active loans, based on the "
                f"30 June 2026 as-of date."
            )

        # Loan status
        if (
            "status" in ql
            or "repayment" in ql
        ):

            return (
                f"Your repayment status is "
                f"{s['repayment_status']}."
            )

        # Loan type
        if "loan type" in ql:

            if loans:

                loan_type = loans[0].get(
                    "loan_type"
                )

                if loan_type:

                    return (
                        f"Your loan type is "
                        f"{loan_type}."
                    )

        return (
            f"You have {s['active_loan_count']} active loan(s) "
            f"with ₹{s['outstanding_balance']:,} "
            f"outstanding principal."
        )

    # ============================================================
    # RESPONSE FORMAT
    # ============================================================

    def _base(
        self,
        intent,
        text,
        started,
        retrieval_latency,
        retrieved_chunks,
        sources,
        tool_result,
        error,
        ai=None
    ):

        return {
            "answer": text,
            "intent": intent,
            "model": (
                ai["model"]
                if ai
                else "not_used"
            ),
            "input_tokens": (
                ai["input_tokens"]
                if ai
                else None
            ),
            "output_tokens": (
                ai["output_tokens"]
                if ai
                else None
            ),
            "total_tokens": (
                ai["total_tokens"]
                if ai
                else None
            ),
            "retrieval_latency_ms": (
                round(
                    retrieval_latency,
                    1
                )
                if retrieval_latency is not None
                else None
            ),
            "llm_latency_ms": (
                ai["latency_ms"]
                if ai
                else None
            ),
            "total_latency_ms": round(
                (
                    time.perf_counter()
                    - started
                ) * 1000,
                1
            ),
            "retrieved_chunks": retrieved_chunks,
            "sources": sources,
            "tool_result": tool_result,
            "error": error,
        }