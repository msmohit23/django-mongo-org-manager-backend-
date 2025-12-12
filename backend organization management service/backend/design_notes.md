# 📓 Engineering Design Notes

This document isn't a formal spec—it's more of a log of my thinking process while building this. I wanted to capture *why* I made certain decisions, not just *what* they are.

## 1. The Multi-Tenancy Conundrum

When I started, I debated three approaches:
1.  **Shared Schema:** Just adding `org_id` to every document.
    *   *Thought:* Easiest to start.
    *   *Problem:* Data leakage risks are high. One forgotten filter and Customer A sees Customer B's data. 😱
2.  **Database per Tenant:**
    *   *Thought:* Ultimate isolation.
    *   *Problem:* Too heavy. Managing 1000 DB connections for 1000 users seemed excessive.
3.  **Collection per Tenant:** (My Choice)
    *   *Why:* It hits the sweet spot. MongoDB handles thousands of collections easily, and the code logic is clean (`db['org_xyz'].find()`).

## 2. Authentication & The "Context" Problem

I initially thought standard JWTs were enough. But then I realized: identifying the *Admin* isn't enough. I need to know which *Organization* they are acting on behalf of right now.

**The Fix:**
I added custom claims (`org_id`, `org_slug`) to the JWT payload.
*   **Pro:** The backend is stateless. I don't need to look up the user in the DB for every API call.
*   **Con:** If an admin is removed from an org, their token is still valid until it expires. I accepted this tradeoff for performance (set expiry to 60m).

## 3. The Migration Headache (Renaming Orgs)

This was technically the hardest part.
If a user renames "Alpha Corp" to "Beta Inc", my architecture requires renaming the collection `org_alpha` -> `org_beta`.

**My first attempt:**
`db.rename_collection()`
*   *Result:* Works great locally!
*   *Reality Check:* I read that on some MongoDB setups (like sharded clusters or some Atlas tiers), rename isn't atomic or supported.

**The Robust Solution:**
I implemented a "Fallback Strategy":
1.  Try the fast atomic rename.
2.  If it fails, catch the error and do a "Copy-Verify-Drop".
    -   Copy docs in batches.
    -   **CRITICAL:** Verify the counts match exactly.
    -   Only then drop the old one.

It was more code, but I sleep better knowing data won't vanish.

## 4. Why No SQL?

I love SQL, but for this—where we might want "Wedding A" to have completely different fields than "Wedding B"—MongoDB's JSON nature just felt natural. We don't need rigid schema migrations for user data.

## 5. Deployment Thoughts

I used `docker-compose` because "It works on my machine" is the worst phrase in engineering. Docker ensures that if it runs for me, it runs for you. I also locked down the `settings.py` to read everything from `.env`—never committing secrets!

---
*Self-Correction during build:*
I forgot to add indexes on the slug initially and got duplicates. Fixed that by adding `unique=True` and a compounding index in the meta class. Lesson learned: Always index your lookups.
