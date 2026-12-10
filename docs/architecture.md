# System Architecture & Matching Specification

## 1. Design Principles

1. **Extreme Simplicity & Low-Literacy Accessibility**
   - Icon-driven menus and card layouts highlighting **Pay (INR/day)**, **Location (locality + km)**, **Work Date & Hours**, and **Skill Badges** with minimal text density.
2. **Privacy & Fairness by Default**
   - Matching uses **approximate locality centroids** (e.g., Bhatkal Main Circle, Shamsuddin Circle, Ranginkatte), never exact street/home addresses.
   - Worker and employer phone numbers remain masked until an application or invitation is **accepted** (consent-based contact sharing).
   - Matching excludes sensitive personal traits (caste, religion, gender, age) and bases recommendations strictly on skills, distance, availability, experience, and wage compatibility.
3. **Explainable Matching First**
   - Every recommendation shows a transparent score breakdown and plain-English reasons rather than an opaque percentage.

---

## 2. End-to-End System Workflow

```mermaid
flowchart LR
    A["01 Register / Switch Role\n(Worker or Employer)"] --> B["02 Add Details\n(Skills, Wage, Radius / Job Needs)"]
    B --> C["03 Filter\n(Mandatory Eligibility Checks)"]
    C --> D["04 Rank\n(Weighted Match Score)"]
    D --> E["05 Notify\n(Job Suggestions / Invites)"]
    E --> F["06 Respond\n(Apply / Accept / Decline)"]
    F --> G["Track Status\npending -> accepted / declined -> completed"]
```

### Dual Discovery Modes
- **Workers browse & apply:** Workers see open jobs ranked by match score, apply with optional wage proposal, or accept/decline employer invitations.
- **Employers search & invite:** Employers post jobs, inspect ranked eligible workers with score breakdowns, send direct invitations, and respond to incoming worker applications.

---

## 3. Three-Stage Matching Engine Specification

### Step 1: Hard Eligibility Filtering
A worker-job pair is **excluded** (or separated into an "Ineligible / Missing Requirements" diagnostic bucket) if any mandatory requirement fails:
1. **Mandatory Skill Check:** Worker possesses all skills marked `is_mandatory = true` on the job (or exact match when only one primary skill is required).
2. **Proximity / Travel Radius Check:** Distance between worker's approximate `locality` and job's `locality` is `<= worker.travel_radius_km`.
3. **Date & Availability Check:** Worker `availability_status == 'available'` and the worker is available on the job's `work_date` (matching weekday/availability window and not already committed to an overlapping `accepted` job on that date).

### Step 2: Weighted Ranking Score
Eligible candidates (and jobs) are scored on a `[0.0, 1.0]` scale (displayed as `0–100%`):

$$\text{Match Score} = 0.35 S + 0.25 L + 0.20 A + 0.10 E + 0.10 W$$

| Factor | Weight | How It Is Computed (`0.0` to `1.0`) |
| --- | --- | --- |
| **S — Skill Fit** | `0.35` | Exact match ratio on required skills + bonus for optional/related same-sector skills + primary-skill emphasis |
| **L — Location Proximity** | `0.25` | `max(0.0, 1.0 - (distance_km / max(travel_radius_km, 1.0)))` using Haversine distance between approximate localities |
| **A — Availability Fit** | `0.20` | `1.0` if available for full duration & preferred shift with zero conflicts; `0.6` for partial/flexible shift match |
| **E — Experience & Track Record** | `0.10` | Normalized years of relevant experience (`min(years / 5.0, 1.0)`) blended with completed-job reputation if available |
| **W — Wage Compatibility** | `0.10` | `1.0` if `job.daily_wage >= worker.expected_daily_wage`; tapered (`0.5–0.9`) if within negotiable range (`<= 15%` gap); lower if larger gap |

> **Important Note (per Slide 7):** These weights are a transparent starting hypothesis, not a probability of job success. Users make the final decision.

### Step 3: Explainability Output
Each match returns:
- `total_score` (0–100)
- `component_scores` (`S`, `L`, `A`, `E`, `W`)
- `reasons` (human-readable bullet points, e.g., `"Exact skill match: Masonry (primary skill)"`, `"2.4 km away (within 10 km radius)"`, `"Available on 2026-12-15 (full day)"`, `"Wage INR 850/day meets expected INR 800/day"`)

---

## 4. Evaluation Strategy (Baseline vs. Ranked Engine)

To validate whether weighted matching improves relevance over naive lookup:
- **Baseline:** Simple mandatory-skill filter sorted purely by ascending distance (`distance_km`).
- **Proposed Engine:** Eligibility filter + weighted explainable ranking (`0.35S + 0.25L + 0.20A + 0.10E + 0.10W`).
- **Metrics measured on curated test scenarios (`seed_data.json`):**
  - Top-3 candidate relevance (`Precision@3` / `NDCG@3` against domain-expected rankings)
  - Number of unsuitable wage/experience mismatches surfaced in Top-3
  - Average score separation between ideal and marginal candidates
