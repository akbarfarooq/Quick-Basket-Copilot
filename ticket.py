import os
from dotenv import load_dotenv
load_dotenv()

from copilot.store import Store
from copilot.tickets import TicketDesk

db = os.environ.get("DB_PATH", "db/quickbasket.db")
desk = TicketDesk(db)
Store(db_path=db)
print(desk.create("C-101", "asked_for_human", "Wants to talk to a person", order_id="QB-1001"))
print(desk.create("C-109", "safety", "Kettle sparks and smoke", order_id="QB-1009"))
print(desk.create("C-108", "refund_review", "Refund review: QB-1008 E-403 (damaged)",
                  order_id="QB-1008", refund={"sku": "E-403", "amount": 12500, "refund_reason": "damaged"}))
print(desk.create("C-114", "refund_review", "Refund review: QB-1014 F-103 (expired)",
                  order_id="QB-1014", refund={"sku": "F-103", "amount": 540, "refund_reason": "expired"}))