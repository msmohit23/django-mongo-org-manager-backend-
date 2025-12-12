# Backend Organization Management Service

Hi there!  I'm Mohit, and this is a backend service I built to explore the challenges of **multi-tenant architecture**. The goal was to build a system that can manage organizations, admins, and safely handle data isolation.

I chose **Django** for the robust API structure and **MongoDB** because its flexible schema is perfect for tenancy where different orgs might eventually need different data structures.

![System Architecture](./architecture.svg)

##  Why This Architecture?

Creating a multi-tenant system is always a tradeoff between **isolation** and **complexity**.

I went with the **Collection-per-Tenant** pattern.
- **Why?** It felt like the safest middle ground. If I put everyone in one big collection (`WHERE org_id = X`), a single bad query could leak data. If I made a separate *Database* for each tenant, the overhead would be insane.
- **The Result:** Every time a new org (e.g., "Tesla") signs up, the system automatically spins up a dedicated collection `org_tesla`. It feels cleaner and safer.

## 🛠 Challenges I Faced (Real Talk)

It wasn't all smooth sailing. Here are a few things that tripped me up:

1.  **The "Rename" Problem:**
    I thought renaming an organization would be a simple `UPDATE name='New'` query. Nope. Since the collection name is based on the slug (`org_tesla`), renaming the org to "SpaceX" meant I actually had to *move* all their data to `org_spacex`. I had to implement a migration strategy that handles this atomically so we don't lose data if the server crashes halfway through.

2.  **Authentication Context:**
    Standard Django auth assumes you are just a "User". But here, an Admin belongs to an Org. I had to write a custom JWT middleware that embeds the `org_id` right into the token, so I don't have to hit the DB on every request just to check who they are.

3.  **Mongo & Transactions:**
    MongoDB doesn't support multi-document transactions as easily as SQL unless you have a Replica Set. I had to write "fallback" logic (Copy-Verify-Drop) for the migration to ensure it works even on standalone Mongo instances.

##  Trade-offs

-   **Complexity:** The dynamic collection creation adds a bit of magic. Use `db.list_collection_names()` if you ever get confused about what tenants exist.
-   **No Joins:** Since data is split across collections, we can't easily do "Get all users from ALL orgs" in one query. We'd have to aggregate in code. I think that's a fair price for the isolation we get.

##  How to Run (Beginner Friendly)

I've Dockerized everything so it "just works" (hopefully!).

1.  **Clone the repo:**
    ```bash
    git clone <repo_url>
    cd backend
    ```

2.  **Setup Environment:**
    I included a starter file.
    ```bash
    cp .env.example .env
    ```
    *Note: You can leave the defaults for local testing.*

3.  **Spin it up:**
    ```bash
    docker-compose up --build
    ```
    Wait until you see `"Listening at 0.0.0.0:8000"`.

4.  **Run Tests:**
    I wrote a solid test suite. Please run it inside Docker to avoid path issues:
    ```bash
    docker-compose exec web pytest
    ```

##  Testing Philosophy

I didn't want to just mock everything. The tests actually spin up real Mongo collections (using `mongomock` or the real container) to verify that when I say "create org", a collection *actually* appears.
-   **Critical:** I added a specific test for the "Rename Fallback" logic because that gave me nightmares during development. 

##  Developer Notes

**What surprised me:**
How fast MongoEngine is. I was worried the abstraction would slow things down, but it's snappy.

**What I'd improve with more time:**
-   **Async:** Django is sync by default. For a high-scale IO app, I might look at FastAPI or Django Ninja.
-   **Caching:** Since `org_slug` rarely changes, I could cache the lookups in Redis.

---

**Created by:** Mohit Saxena
**Email:** ms2304saxena@gmail.com
**Institution:** SRM Institute of Science and Technology, Kattankulathur
