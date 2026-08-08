from __future__ import annotations

import time
import requests

from ..config import settings


class AIService:

    def __init__(self):
        self.base_url = settings.OLLAMA_BASE_URL.rstrip("/")
        self.model = settings.LLM_MODEL

    def generate(self, system: str, user: str) -> dict:
        t0 = time.perf_counter()

        prompt = f"""System instructions:
{system}

User:
{user}
"""

        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {
                        "temperature": 0.1
                    }
                },
                timeout=120
            )

            response.raise_for_status()

            data = response.json()

            latency_ms = round(
                (time.perf_counter() - t0) * 1000,
                1
            )

            input_tokens = data.get("prompt_eval_count")
            output_tokens = data.get("eval_count")

            total_tokens = None
            if input_tokens is not None or output_tokens is not None:
                total_tokens = (
                    (input_tokens or 0) +
                    (output_tokens or 0)
                )

            return {
                "text": data.get("response", ""),
                "model": self.model,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": total_tokens,
                "latency_ms": latency_ms,
            }

        except requests.exceptions.ConnectionError:
            return {
                "text": "Ollama is not running. Please start Ollama.",
                "model": self.model,
                "input_tokens": None,
                "output_tokens": None,
                "total_tokens": None,
                "latency_ms": round(
                    (time.perf_counter() - t0) * 1000,
                    1
                ),
            }

        except requests.exceptions.Timeout:
            return {
                "text": "The local AI model took too long to respond.",
                "model": self.model,
                "input_tokens": None,
                "output_tokens": None,
                "total_tokens": None,
                "latency_ms": round(
                    (time.perf_counter() - t0) * 1000,
                    1
                ),
            }

        except requests.exceptions.RequestException as e:
            return {
                "text": f"AI service error: {str(e)}",
                "model": self.model,
                "input_tokens": None,
                "output_tokens": None,
                "total_tokens": None,
                "latency_ms": round(
                    (time.perf_counter() - t0) * 1000,
                    1
                ),
            }