# Smart Home Service Management & Recommendation Platform — Module 3 Complete

**Course:** SE331 — Software Engineering Design Capstone Project (Fall 2026)  
**Department of Software Engineering, Daffodil International University (DIU)**  
**Group 04 (Lab Section C1):**
- **Md Farhan Mahmud Risat** (`241-35-149`) — Ratings & Reviews + Hybrid AI Recommendation Engine (Scikit-Learn)
- **Mahmud Hasan Arafat** (`241-35-093`) — Dispute Resolution Tickets, Media Evidence Uploads & Resolution Tracking
- **Mst. Farzana Akther Nupur** (`241-35-142`) — Admin Macro-Level Analytics Dashboard & Provider Verification Management

---

## Quick Start

### 1. Backend (FastAPI + SQLAlchemy + Scikit-Learn)
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# Option A: Use the pre-seeded SQLite database right away
uvicorn app.main:app --reload

# Option B: Fresh reset & seed (SQLite or PostgreSQL configured in .env)
python -m scripts.setup_dev --yes
uvicorn app.main:app --reload
```
Swagger API Docs: `http://localhost:8000/docs`

### 2. Frontend (React + Vite + Tailwind CSS)
```bash
cd frontend
npm install
npm run dev
```
App URL: `http://localhost:5173`

---

## Demo Accounts (Ready to Test)

| Role | Email | Password | What to Demo |
| :--- | :--- | :--- | :--- |
| **Customer** | `customer@demo.com` | `Demo12345` | AI Picks (`/recommendations` with live Season Simulator), Completed Bookings -> Multi-Criteria Reviews, Open Dispute + Media Upload (`/disputes`) |
| **Provider** | `rahim@demo.com` | `Demo12345` | Received Reviews & Public Replies (`/provider/reviews`), Jobs, Schedule, Revenue |
| **Provider** | `sumon@demo.com` | `Demo12345` | Active Dispute Response (`/provider/disputes`) |
| **Admin** | `admin@smarthome.com` | `Admin12345` | Macro Analytics Dashboard (`/admin/dashboard`), Dispute Resolution Queue (`/admin/disputes`), Provider Document Verifications (`/admin/verifications`) |

---

## Module 3 Feature & File Map

### 1. Multi-Criteria Ratings & Reviews [Farhan]
- **Backend:** `app/models.py` (`Review`), `app/schemas/review.py`, `app/services/review_service.py`, `app/routers/reviews.py`
- **Frontend:** `components/reviews/StarRatingInput.jsx`, `components/reviews/ReviewForm.jsx`, `components/reviews/ProviderReviewsSection.jsx`, `pages/ProviderReviews.jsx`, integrated into `pages/BookingDetail.jsx` & `pages/ProviderPublicProfile.jsx`
- **Capabilities:** 1–5 ratings for Punctuality, Technical Skill, Behavioral Professionalism & Overall score; written reviews; automatic recalculation of `ProviderProfile.avg_rating` & `rating_count`; provider public replies.

### 2. Dispute Resolution & Media Evidence [Arafat]
- **Backend:** `app/models.py` (`Dispute`, `DisputeEvidence`, `DisputeEvent`), `app/schemas/dispute.py`, `app/services/dispute_service.py`, `app/routers/disputes.py`
- **Frontend:** `components/disputes/DisputeStatusBadge.jsx`, `components/disputes/OpenDisputeModal.jsx`, `pages/CustomerDisputes.jsx`, `pages/ProviderDisputes.jsx`, `pages/AdminDisputes.jsx`, `pages/DisputeDetail.jsx`
- **Capabilities:** Ticket filing (`workmanship`, `billing`, `unfulfilled_slot`, `behavior`, `other`), secure validated media upload (`JPG/PNG/WEBP/PDF` with magic-byte verification up to 5 MB), authenticated preview/download, multi-role timeline updates, and Admin resolution (`resolved_refund`, `resolved_rework`, `rejected`).

### 3. Admin Macro-Level Analytics Dashboard [Nupur]
- **Backend:** `app/schemas/analytics.py`, `app/services/analytics_service.py`, `app/routers/admin_analytics.py`
- **Frontend:** `components/admin/AdminTabs.jsx`, `pages/AdminDashboard.jsx`, `pages/AdminVerifications.jsx`
- **Capabilities:** Area-wise Dhaka service demand chart, category order volumes & share percentages, 6-month platform commission earnings vs GMV & payouts, technician response latency SLA (< 60 min) + bucket distribution + per-technician leaderboard, dispute breakdown, and provider credential approval workflow.

### 4. Hybrid AI Recommendation Engine [Farhan]
- **Backend:** `app/schemas/recommendation.py`, `app/services/recommender_service.py`, `app/routers/recommendations.py`
- **Frontend:** `pages/SmartRecommendations.jsx`, `components/recommendations/HomeAIPicks.jsx`
- **Algorithm:** Scikit-Learn hybrid recommender blending:
  - **Collaborative Filtering (30%)**: User-User + Item-Item Cosine Similarity (`sklearn.metrics.pairwise.cosine_similarity`)
  - **Content-Based Filtering (25%)**: TF-IDF Cosine Similarity (`sklearn.feature_extraction.text.TfidfVectorizer`)
  - **Historical Maintenance Frequency (25%)**: Elapsed days vs. service maintenance cycle curve
  - **Seasonal Triggers (20%)**: Dhaka seasonal calendar (Pre-Summer, Monsoon, Post-Monsoon, Winter) with live Season Simulator toggle for defense demos, plus automatic Cross-Service Household Pattern mining.
