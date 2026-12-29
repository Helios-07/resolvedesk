"""Wipe and refill the local database with demo data: uv run python -m scripts.seed"""
import asyncio

from sqlalchemy import delete

from app.core.database import SessionLocal, engine
from app.models import (
    Membership, Organization, RefreshToken, Ticket, TicketComment, TicketEvent, User,
)


async def main() -> None:
    async with SessionLocal() as session:
        # Delete children before parents, or the foreign keys will refuse.
        for model in (TicketEvent, TicketComment, Ticket, Membership, RefreshToken, User, Organization):
            await session.execute(delete(model))

        cloudkart = Organization(name="CloudKart", slug="cloudkart")
        booknest = Organization(name="BookNest", slug="booknest")
        session.add_all([cloudkart, booknest])

        u = {
            name: User(email=f"{name}@example.com", password_hash="seed-not-a-real-hash",
                       full_name=name.title())
            for name in ["meera", "arjun", "sana", "riya", "kabir", "tara"]
        }
        session.add_all(u.values())
        await session.flush()  # sends the INSERTs so Postgres generates the ids

        session.add_all([
            Membership(user_id=u["meera"].id, org_id=cloudkart.id, role="admin"),
            Membership(user_id=u["arjun"].id, org_id=cloudkart.id, role="agent"),
            Membership(user_id=u["sana"].id, org_id=cloudkart.id, role="agent"),
            Membership(user_id=u["sana"].id, org_id=booknest.id, role="agent"),  # two orgs
            Membership(user_id=u["riya"].id, org_id=cloudkart.id, role="customer"),
            Membership(user_id=u["kabir"].id, org_id=cloudkart.id, role="customer"),
            Membership(user_id=u["tara"].id, org_id=booknest.id, role="customer"),
        ])

        rows = [
            (cloudkart, "riya", "arjun", "Refund not received for order #4521", "in_progress", "high"),
            (cloudkart, "riya", None, "Cannot change delivery address", "open", "medium"),
            (cloudkart, "kabir", "sana", "Coupon code rejected at checkout", "waiting", "low"),
            (cloudkart, "kabir", "arjun", "Charged twice for one order", "resolved", "urgent"),
            (cloudkart, "riya", None, "App crashes on payment screen", "open", "high"),
            (booknest, "tara", "sana", "E-book download link expired", "open", "medium"),
            (booknest, "tara", None, "Wrong edition delivered", "closed", "low"),
        ]
        tickets = []
        for org, requester, assignee, subject, status, priority in rows:
            t = Ticket(org_id=org.id, requester_id=u[requester].id,
                       assignee_id=u[assignee].id if assignee else None,
                       subject=subject, body=subject, status=status, priority=priority)
            tickets.append(t)
        session.add_all(tickets)
        await session.flush()

        for t in tickets:
            session.add(TicketEvent(ticket_id=t.id, actor_id=t.requester_id,
                                    event_type="created", to_value="open"))
        session.add_all([
            TicketComment(ticket_id=tickets[0].id, author_id=u["arjun"].id,
                          body="Checked with payments, refund stuck", is_internal=True),
            TicketComment(ticket_id=tickets[0].id, author_id=u["arjun"].id,
                          body="Your refund will arrive in 2 days"),
            TicketComment(ticket_id=tickets[2].id, author_id=u["sana"].id,
                          body="Could you share a screenshot of the error?"),
        ])

        await session.commit()
    await engine.dispose()
    print("Seeded 2 orgs, 6 users, 7 tickets.")


if __name__ == "__main__":
    asyncio.run(main())