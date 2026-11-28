"""Rich Module 3 demo data (run AFTER seed & seed_demo):  python -m scripts.seed_module3

Seeds:
  - Additional Dhaka households (customers) across Gulshan-1, Banani, Uttara, Mirpur, Mohammadpur, Bashundhara R/A
  - 2 extra providers (Cleaning & Pest Control / Painting) so all major categories have verified pros
  - Multi-month completed bookings with itemized quotations (realistic 12–135 min response latencies)
  - Multi-criteria Reviews (punctuality, technical skill, professionalism + written feedback + provider replies)
  - Sample Dispute tickets (Open, Under Review, Resolved Refund) with timeline events
  - Engagement logs powering the Scikit-Learn Hybrid Collaborative + Content-Based Recommender
"""
from datetime import datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (
    Address,
    AvailabilityRule,
    Booking,
    BookingStatus,
    BookingStatusEvent,
    Dispute,
    DisputeCategory,
    DisputeEvent,
    DisputePriority,
    DisputeStatus,
    DocumentType,
    ProviderDocument,
    ProviderProfile,
    ProviderServiceArea,
    ProviderSpecialty,
    Quotation,
    QuotationItem,
    QuotationStatus,
    QuoteItemType,
    Review,
    ServiceCategory,
    ServiceEngagementLog,
    User,
    UserRole,
    VerificationStatus,
)
from app.services.booking_service import local_tz, money
from app.services.review_service import recompute_provider_rating

PASSWORD = "Demo12345"

EXTRA_CUSTOMERS = [
    ("tanvir@demo.com", "Tanvir Rahman", "01811000002", "Gulshan-1", "House 14, Road 45"),
    ("nusrat@demo.com", "Nusrat Jahan", "01811000003", "Banani", "Apt 5B, Road 11"),
    ("sajid@demo.com", "Sajid Abdullah", "01811000004", "Uttara", "Sector 7, Road 18"),
    ("rifat@demo.com", "Rifat Karim", "01811000005", "Mirpur", "Section 10, Block C"),
    ("mehedi@demo.com", "Mehedi Hasan", "01811000006", "Bashundhara R/A", "Block D, Road 6"),
]

EXTRA_PROVIDERS = [
    ("salma@demo.com", "Salma Akter", "01711000006", "Sparkle Clean & Pest Care", 7, 750, 450, True,
     ["Deep Home Cleaning", "Kitchen Cleaning", "Sofa & Carpet", "Cockroach & Ant"],
     ["Dhanmondi", "Gulshan-1", "Banani", "Mohammadpur"]),
    ("kamrul@demo.com", "Kamrul Islam", "01711000007", "Kamrul Paint & Waterproofing", 11, 1100, 600, True,
     ["Interior Painting", "Waterproofing", "Water Tank Cleaning"],
     ["Uttara", "Mirpur", "Dhanmondi", "Bashundhara R/A"]),
]


def _get_or_create_user(db, email, name, phone, role):
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, full_name=name, phone=phone, role=role, hashed_password=hash_password(PASSWORD))
        db.add(user)
        db.flush()
    return user


def run() -> None:
    tz = local_tz()
    now = datetime.now(tz)
    pct = Decimal(str(settings.PLATFORM_COMMISSION_PERCENT))

    with SessionLocal() as db:
        cats = {c.name: c.id for c in db.scalars(select(ServiceCategory))}
        if not cats:
            raise SystemExit("Run `python -m scripts.seed` first.")

        # Avoid duplicating Module 3 seed if already seeded
        if db.scalar(select(Dispute.id).where(Dispute.ticket_code == "DSP-2026-0001")):
            print("Module 3 demo data already present.")
            return

        admin = db.scalar(select(User).where(User.role == UserRole.ADMIN))

        # Ensure extra customers exist
        customers = {}
        demo_c = db.scalar(select(User).where(User.email == "customer@demo.com"))
        if demo_c:
            customers["customer@demo.com"] = demo_c
        for email, name, phone, area, street in EXTRA_CUSTOMERS:
            u = _get_or_create_user(db, email, name, phone, UserRole.CUSTOMER)
            if not db.scalar(select(Address.id).where(Address.user_id == u.id)):
                db.add(Address(user_id=u.id, title="Home", area=area, city="Dhaka", street=street, is_default=True))
            customers[email] = u

        # Ensure extra providers exist
        for email, name, phone, headline, years, rate, minr, verified, specs, areas in EXTRA_PROVIDERS:
            u = _get_or_create_user(db, email, name, phone, UserRole.PROVIDER)
            p = db.scalar(select(ProviderProfile).where(ProviderProfile.user_id == u.id))
            if p is None:
                p = ProviderProfile(
                    user_id=u.id, headline=headline, bio=f"{years} years of certified Dhaka home care.",
                    years_experience=years, base_hourly_rate=Decimal(rate), min_fixed_rate=Decimal(minr),
                    is_contact_verified=True, is_credential_verified=verified, completed_jobs=40,
                )
                db.add(p)
                db.flush()
                for s in specs:
                    if s in cats:
                        db.add(ProviderSpecialty(provider_id=p.id, category_id=cats[s]))
                for a in areas:
                    db.add(ProviderServiceArea(provider_id=p.id, area=a, city="Dhaka"))
                for dow in range(7):
                    if dow == 4:
                        continue
                    db.add(AvailabilityRule(provider_id=p.id, day_of_week=dow, start_time=time(9), end_time=time(19), slot_minutes=60))

        db.flush()
        providers = {
            u.email: p
            for p, u in db.execute(select(ProviderProfile, User).join(User, User.id == ProviderProfile.user_id)).all()
        }

        # Historical jobs across 5 months with realistic response latencies (minutes) & cross-service patterns
        # Format: (cust_email, prov_email, cat_name, area, days_ago, latency_min, amount, review_tuple_or_None)
        # review_tuple = (overall, punct, tech, prof, comment, reply_or_None)
        HISTORICAL_JOBS = [
            # Demo customer has AC Servicing 135 days ago (OVERDUE!), Leak Repair 95 days ago, Deep Cleaning 48 days ago
            ("customer@demo.com", "rahim@demo.com", "AC Servicing", "Dhanmondi", 135, 18, 2200,
             (5, 5, 5, 5, "Excellent AC jet-wash and gas top-up. Cooling restored immediately.", "Thank you! Remember to service filters every 4 months.")),
            ("customer@demo.com", "jahid@demo.com", "Leak Repair", "Dhanmondi", 95, 34, 1450,
             (4, 4, 5, 4, "Fixed the concealed bathroom pipe leak neatly without breaking tiles.", None)),
            ("customer@demo.com", "salma@demo.com", "Deep Home Cleaning", "Dhanmondi", 48, 22, 3200,
             (5, 5, 5, 5, "Spotless kitchen and floor sanitization. Very polite crew.", "Glad you loved the clean home!")),
            ("customer@demo.com", "nasir@demo.com", "Wiring & Fittings", "Dhanmondi", 25, 14, 1800,
             (5, 5, 5, 5, "Replaced main DB breaker cleanly and tested voltage load.", "Always happy to help!")),

            # Tanvir (Gulshan-1): AC + Deep Home Cleaning + Cockroach & Ant + Appliance Repair
            ("tanvir@demo.com", "rahim@demo.com", "AC Servicing", "Gulshan-1", 110, 15, 2600,
             (5, 5, 5, 5, "Super fast response and genuine refrigerant used.", None)),
            ("tanvir@demo.com", "salma@demo.com", "Deep Home Cleaning", "Gulshan-1", 72, 26, 3800,
             (5, 4, 5, 5, "Thorough apartment deep clean before Eid.", None)),
            ("tanvir@demo.com", "salma@demo.com", "Cockroach & Ant", "Gulshan-1", 55, 29, 1600,
             (4, 4, 4, 5, "Odorless gel treatment worked within 48 hours.", None)),
            ("tanvir@demo.com", "karim@demo.com", "Wiring & Fittings", "Gulshan-1", 21, 42, 2100,
             (5, 5, 5, 4, "Installed surge protectors and ceiling fans neatly.", None)),

            # Nusrat (Banani): AC + Sofa & Carpet + Kitchen Cleaning + Electrical
            ("nusrat@demo.com", "rahim@demo.com", "AC Servicing", "Banani", 88, 21, 2400,
             (5, 5, 5, 5, "Arrived 5 minutes early and left zero mess.", "Thank you Nusrat apu!")),
            ("nusrat@demo.com", "salma@demo.com", "Sofa & Carpet", "Banani", 62, 31, 2900,
             (5, 5, 5, 5, "Removed tough coffee stains from our 5-seater sofa.", None)),
            ("nusrat@demo.com", "salma@demo.com", "Kitchen Cleaning", "Banani", 33, 19, 2100,
             (4, 5, 4, 5, "Chimney hood looks brand new.", None)),
            ("nusrat@demo.com", "karim@demo.com", "Appliance Repair", "Banani", 14, 52, 2800,
             (4, 4, 5, 4, "Fixed washing machine drain motor on first visit.", None)),

            # Sajid (Uttara): AC + Waterproofing + Water Tank Cleaning + Drain Cleaning
            ("sajid@demo.com", "sumon@demo.com", "AC Servicing", "Uttara", 125, 78, 1900,
             (4, 3, 4, 4, "Good work, arrived slightly late due to traffic.", "Apologies for the delay! We will be sharper next time.")),
            ("sajid@demo.com", "kamrul@demo.com", "Waterproofing", "Uttara", 92, 45, 5400,
             (5, 5, 5, 5, "Roof seepage stopped completely during heavy rain.", None)),
            ("sajid@demo.com", "kamrul@demo.com", "Water Tank Cleaning", "Uttara", 40, 38, 1800,
             (5, 5, 5, 5, "Proper chlorination and pressure wash of rooftop tank.", None)),

            # Rifat (Mirpur): Plumbing + Drain Cleaning + Interior Painting
            ("rifat@demo.com", "jahid@demo.com", "Drain Cleaning", "Mirpur", 80, 48, 1300,
             (4, 4, 4, 4, "Cleared kitchen main line blockage quickly.", None)),
            ("rifat@demo.com", "jahid@demo.com", "Leak Repair", "Mirpur", 45, 65, 1650,
             (3, 3, 4, 4, "Repaired sink trap, took longer than expected.", None)),
            ("rifat@demo.com", "kamrul@demo.com", "Interior Painting", "Mirpur", 18, 28, 6200,
             (5, 5, 5, 5, "Smooth putty and two-coat emulsion finish in bedroom.", None)),

            # Mehedi (Bashundhara R/A): Electrical + Deep Cleaning + Interior Painting + AC
            ("mehedi@demo.com", "nasir@demo.com", "Wiring & Fittings", "Bashundhara R/A", 102, 16, 2500,
             (5, 5, 5, 5, "Professional earthing and smart switchboard setup.", None)),
            ("mehedi@demo.com", "kamrul@demo.com", "Interior Painting", "Bashundhara R/A", 68, 35, 7500,
             (5, 5, 5, 5, "On-time handover and neat floor masking.", None)),
            ("mehedi@demo.com", "salma@demo.com", "Deep Home Cleaning", "Bashundhara R/A", 12, 24, 3500,
             (5, 5, 5, 5, "Post-painting dust removal was top notch.", None)),
        ]

        created_bookings = []
        for cust_email, prov_email, cat_name, area, days_ago, latency_min, amount, rev in HISTORICAL_JOBS:
            cust = customers.get(cust_email)
            prov = providers.get(prov_email)
            cid = cats.get(cat_name)
            if not (cust and prov and cid):
                continue

            created_dt = (now - timedelta(days=days_ago)).replace(hour=9, minute=0, second=0, microsecond=0)
            quote_dt = created_dt + timedelta(minutes=latency_min)
            sched_dt = created_dt + timedelta(hours=3)
            gross = money(amount)
            fee = money(gross * pct / Decimal(100))

            b = Booking(
                customer_id=cust.id,
                provider_id=prov.id,
                category_id=cid,
                scheduled_start=sched_dt,
                scheduled_end=sched_dt + timedelta(hours=2),
                status=BookingStatus.COMPLETED,
                notes=f"Scheduled {cat_name} service in {area}",
                complexity=2,
                service_area=area,
                address_text=f"Residential Flat, {area}, Dhaka",
                quoted_amount=gross,
                final_amount=gross,
                platform_fee=fee,
                net_amount=gross - fee,
                started_at=sched_dt,
                completed_at=sched_dt + timedelta(hours=2),
                created_at=created_dt,
                updated_at=sched_dt + timedelta(hours=2),
            )
            db.add(b)
            db.flush()

            labor_amt = money(gross * Decimal("0.70"))
            mat_amt = gross - labor_amt
            q = Quotation(
                booking_id=b.id,
                provider_id=prov.id,
                version=1,
                status=QuotationStatus.ACCEPTED,
                labor_total=labor_amt,
                material_total=mat_amt,
                total=gross,
                note="Standard diagnostic & completion quote",
                valid_until=quote_dt + timedelta(hours=48),
                responded_at=quote_dt + timedelta(minutes=15),
                created_at=quote_dt,
                updated_at=quote_dt + timedelta(minutes=15),
                items=[
                    QuotationItem(item_type=QuoteItemType.LABOR, description=f"{cat_name} labour", quantity=Decimal("2"), unit="hr", unit_price=money(labor_amt / 2), line_total=labor_amt),
                    QuotationItem(item_type=QuoteItemType.MATERIAL, description="Consumables & parts", quantity=Decimal("1"), unit="set", unit_price=mat_amt, line_total=mat_amt),
                ],
            )
            db.add(q)
            db.add(BookingStatusEvent(booking_id=b.id, from_status=None, to_status=BookingStatus.PENDING, actor_id=cust.id, actor_role="customer", note="Request placed", created_at=created_dt))
            db.add(BookingStatusEvent(booking_id=b.id, from_status=BookingStatus.PENDING, to_status=BookingStatus.QUOTED, actor_id=prov.user_id, actor_role="provider", note=f"Quotation v1 sent: ৳{gross}", created_at=quote_dt))
            db.add(BookingStatusEvent(booking_id=b.id, from_status=BookingStatus.QUOTED, to_status=BookingStatus.COMPLETED, actor_id=prov.user_id, actor_role="provider", note="Job completed", created_at=sched_dt + timedelta(hours=2)))
            db.add(ServiceEngagementLog(customer_id=cust.id, provider_id=prov.id, category_id=cid, booking_id=b.id, event_type="completed", summary=f"{cat_name} settled ৳{gross}", occurred_at=sched_dt + timedelta(hours=2)))

            if rev:
                overall, p_r, t_r, pr_r, comment, reply = rev
                db.add(
                    Review(
                        booking_id=b.id,
                        customer_id=cust.id,
                        provider_id=prov.id,
                        rating=overall,
                        punctuality_rating=p_r,
                        technical_skill_rating=t_r,
                        professionalism_rating=pr_r,
                        comment=comment,
                        provider_reply=reply,
                        provider_replied_at=(sched_dt + timedelta(hours=8)) if reply else None,
                        created_at=sched_dt + timedelta(hours=4),
                    )
                )
            created_bookings.append(b)

        db.flush()

        # Recompute honest ratings for all providers who have reviews
        for p in providers.values():
            has_revs = db.scalar(select(Review.id).where(Review.provider_id == p.id).limit(1))
            if has_revs:
                recompute_provider_rating(db, p.id)

        # Seed 3 realistic Dispute tickets (Open, Under Review, Resolved Refund)
        if demo_c and "sumon@demo.com" in providers and "jahid@demo.com" in providers:
            # 1. Open dispute for Demo Customer (workmanship)
            sumon = providers["sumon@demo.com"]
            b_disp1 = Booking(
                customer_id=demo_c.id, provider_id=sumon.id, category_id=cats["AC Servicing"],
                scheduled_start=now - timedelta(days=3), scheduled_end=now - timedelta(days=3) + timedelta(hours=2),
                status=BookingStatus.DISPUTED, notes="AC indoor unit water dripping after servicing",
                complexity=2, service_area="Dhanmondi", address_text="House 12, Road 8, Dhanmondi, Dhaka",
                quoted_amount=money(1800), final_amount=money(1800), platform_fee=money(180), net_amount=money(1620),
                started_at=now - timedelta(days=3), completed_at=now - timedelta(days=3) + timedelta(hours=2),
                created_at=now - timedelta(days=4),
            )
            db.add(b_disp1)
            db.flush()
            d1 = Dispute(
                ticket_code="DSP-2026-0001", booking_id=b_disp1.id, customer_id=demo_c.id, provider_id=sumon.id,
                category=DisputeCategory.WORKMANSHIP, status=DisputeStatus.UNDER_REVIEW, priority=DisputePriority.HIGH,
                subject="AC indoor unit still leaking water after jet servicing",
                description="Within 4 hours of servicing, water started dripping onto the wall from the indoor drain tray. Technician has not returned for re-inspection.",
                disputed_amount=money(1800),
                provider_response="I cleaned the coil thoroughly; happy to re-visit tomorrow morning to flush the external drain pipe free of charge.",
                provider_responded_at=now - timedelta(days=1),
                created_at=now - timedelta(days=2),
            )
            db.add(d1)
            db.flush()
            db.add(DisputeEvent(dispute_id=d1.id, actor_id=demo_c.id, actor_role="customer", actor_name=demo_c.full_name, from_status=None, to_status="open", message="Ticket DSP-2026-0001 opened (workmanship): AC indoor unit still leaking water after jet servicing", created_at=now - timedelta(days=2)))
            db.add(DisputeEvent(dispute_id=d1.id, actor_id=sumon.user_id, actor_role="provider", actor_name=sumon.user.full_name, from_status="open", to_status="open", message="I cleaned the coil thoroughly; happy to re-visit tomorrow morning to flush the external drain pipe free of charge.", created_at=now - timedelta(days=1)))
            if admin:
                db.add(DisputeEvent(dispute_id=d1.id, actor_id=admin.id, actor_role="admin", actor_name=admin.full_name, from_status="open", to_status="under_review", message="Assigned to Quality Control team for review.", created_at=now - timedelta(hours=12)))

            # 2. Open billing dispute (Rifat vs Jahid)
            rifat = customers["rifat@demo.com"]
            jahid = providers["jahid@demo.com"]
            b_disp2 = Booking(
                customer_id=rifat.id, provider_id=jahid.id, category_id=cats["Leak Repair"],
                scheduled_start=now - timedelta(days=5), scheduled_end=now - timedelta(days=5) + timedelta(hours=2),
                status=BookingStatus.DISPUTED, notes="Kitchen sink elbow pipe replacement",
                complexity=2, service_area="Mirpur", address_text="Section 10, Block C, Mirpur, Dhaka",
                quoted_amount=money(1500), final_amount=money(2100), platform_fee=money(210), net_amount=money(1890),
                started_at=now - timedelta(days=5), completed_at=now - timedelta(days=5) + timedelta(hours=2),
                created_at=now - timedelta(days=6),
            )
            db.add(b_disp2)
            db.flush()
            d2 = Dispute(
                ticket_code="DSP-2026-0002", booking_id=b_disp2.id, customer_id=rifat.id, provider_id=jahid.id,
                category=DisputeCategory.BILLING, status=DisputeStatus.OPEN, priority=DisputePriority.MEDIUM,
                subject="Charged ৳600 extra above approved quotation",
                description="Approved quotation total was ৳1,500 including PVC elbow, but technician collected ৳2,100 citing extra tape and transport.",
                disputed_amount=money(600),
                created_at=now - timedelta(days=1),
            )
            db.add(d2)
            db.flush()
            db.add(DisputeEvent(dispute_id=d2.id, actor_id=rifat.id, actor_role="customer", actor_name=rifat.full_name, from_status=None, to_status="open", message="Ticket DSP-2026-0002 opened (billing): Charged ৳600 extra above approved quotation", created_at=now - timedelta(days=1)))

            # 3. Resolved refund dispute (Tanvir vs Sumon - unfulfilled slot)
            tanvir = customers["tanvir@demo.com"]
            b_disp3 = Booking(
                customer_id=tanvir.id, provider_id=sumon.id, category_id=cats["AC Servicing"],
                scheduled_start=now - timedelta(days=15), scheduled_end=now - timedelta(days=15) + timedelta(hours=1),
                status=BookingStatus.CANCELLED, notes="Morning AC checkup",
                complexity=1, service_area="Gulshan-1", address_text="House 14, Road 45, Gulshan-1, Dhaka",
                quoted_amount=money(1200), cancelled_by="admin", cancel_reason="Resolved unfulfilled slot dispute",
                created_at=now - timedelta(days=16),
            )
            db.add(b_disp3)
            db.flush()
            d3 = Dispute(
                ticket_code="DSP-2026-0003", booking_id=b_disp3.id, customer_id=tanvir.id, provider_id=sumon.id,
                category=DisputeCategory.UNFULFILLED_SLOT, status=DisputeStatus.RESOLVED_REFUND, priority=DisputePriority.HIGH,
                subject="Technician did not arrive during confirmed 10 AM slot",
                description="Waited 2 hours past the confirmed booking window with no call or rescheduling notice.",
                disputed_amount=money(1200),
                resolution_note="Verified missed slot via check-in logs. Full credit refund issued and technician warned.",
                refund_amount=money(1200),
                resolved_by_id=admin.id if admin else None,
                resolved_at=now - timedelta(days=13),
                created_at=now - timedelta(days=14),
            )
            db.add(d3)
            db.flush()
            db.add(DisputeEvent(dispute_id=d3.id, actor_id=tanvir.id, actor_role="customer", actor_name=tanvir.full_name, from_status=None, to_status="open", message="Ticket DSP-2026-0003 opened (unfulfilled slot)", created_at=now - timedelta(days=14)))
            db.add(DisputeEvent(dispute_id=d3.id, actor_id=admin.id if admin else None, actor_role="admin", actor_name=admin.full_name if admin else "Platform Admin", from_status="open", to_status="resolved_refund", message="Resolved with ৳1200 refund — Verified missed slot via check-in logs.", created_at=now - timedelta(days=13)))

        # Seed a pending provider credential document so Admin Verifications has something ready to review
        sumon_p = providers.get("sumon@demo.com")
        if sumon_p and not db.scalar(select(ProviderDocument.id).where(ProviderDocument.provider_id == sumon_p.id)):
            sample_dir = Path(settings.UPLOAD_DIR) / "providers" / str(sumon_p.id)
            sample_dir.mkdir(parents=True, exist_ok=True)
            sample_pdf = sample_dir / "hvac_certificate_demo.pdf"
            if not sample_pdf.exists():
                sample_pdf.write_bytes(b"%PDF-1.4\n% Demo HVAC Trade Certificate for Sumon Ahmed\n%%EOF\n")
            db.add(
                ProviderDocument(
                    provider_id=sumon_p.id,
                    doc_type=DocumentType.TRAINING_CERTIFICATE,
                    title="BTEB HVAC & Refrigeration Trade Certificate",
                    file_path=str(sample_pdf),
                    original_filename="hvac_certificate_demo.pdf",
                    mime_type="application/pdf",
                    status=VerificationStatus.PENDING,
                )
            )

        db.commit()
    print("Module 3 demo data ready (reviews, disputes, latency logs & AI recommender dataset).")


if __name__ == "__main__":
    run()
