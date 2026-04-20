import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from openai import AsyncOpenAI

from . import classifier, data_loader
from .models import ChatRequest, ChatResponse

load_dotenv()

_state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY environment variable is not set")

    client = AsyncOpenAI(api_key=api_key)

    try:
        products = data_loader.load_products()
    except (FileNotFoundError, ValueError) as exc:
        raise RuntimeError(f"Failed to load products.json: {exc}") from exc

    try:
        customers = data_loader.load_customers()
    except (FileNotFoundError, ValueError) as exc:
        raise RuntimeError(f"Failed to load customers.json: {exc}") from exc

    corpus = data_loader.build_product_corpus(products)
    response = await client.embeddings.create(model="text-embedding-3-small", input=corpus)
    embeddings = [item.embedding for item in response.data]
    product_index = data_loader.build_product_index(embeddings)

    customer_index = data_loader.build_customer_index(customers)

    _state.update({
        "client": client,
        "products": products,
        "product_index": product_index,
        "customer_index": customer_index,
    })
    yield
    _state.clear()


app = FastAPI(title="AI Chatbot", lifespan=lifespan)


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    print(f"[REQUEST]  {request.model_dump()}", flush=True)
    response = await classifier.route(
        query=request.query,
        client=_state["client"],
        products=_state["products"],
        product_index=_state["product_index"],
        customer_index=_state["customer_index"],
    )
    print(f"[RESPONSE] {response.model_dump()}", flush=True)
    return response
