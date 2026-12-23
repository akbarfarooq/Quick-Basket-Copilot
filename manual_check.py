from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage

from copilot.api import create_app
from copilot.customer_agent import load_customers
from copilot.store import Store
from tests.fakes import HELP_CHUNKS, FakeChatModel, FakeDesk, FakeHelpSearch


def call(name, **args):
    return AIMessage(content="", tool_calls=[
        {"name": name, "args": args, "id": f"call_{name}", "type": "tool_call"}
    ])


app = create_app(
    model=FakeChatModel(replies=[
        call("search_help", query="What is the delivery fee?"),
        "The delivery fee is Rs 150 per order. From: Delivery times and fees",
    ]),
    store=Store(today="2026-12-21"),
    desk=FakeDesk(),
    search=FakeHelpSearch(results=[HELP_CHUNKS["delivery"]]),
    customers=load_customers(),
    log_path="logs/manual.jsonl",
    frontend_origin="http://localhost:3000",
)
client = TestClient(app)

login = client.post("/api/login", json={"customer_id": " c-101 ", "last4": " 4567 "})
print(login.status_code, login.json())
token = login.json()["token"]
headers = {"Authorization": f"Bearer {token}"}

chat = client.post("/api/chat", headers=headers,
                   json={"chat_id": "chat-1", "message": "What is the delivery fee?"})
print(chat.status_code, chat.json())
print(client.get("/api/tickets", headers=headers).json())
print(client.post("/api/logout", headers=headers).json())
print(client.post("/api/chat", headers=headers, json={"chat_id": "chat-1", "message": "hi"}).status_code)  # 401