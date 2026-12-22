# Architecture

```text
[Genie Web / Claude / MCP Inspector]
        |  (Bearer token)
        v
  /mcp (Streamable HTTP) ---> Service Layer ---> PostgreSQL
                                   ^
  /api/* (REST + /api/eval/token) ---+
```

## Key Rules
- Every cart/order is scoped by user_id.
- preview_order creates a single-use, expiring confirmation_id tied to the cart hash.
- Diet, allergen, closed-restaurant, and >INR 2,000 checks run in backend code.
