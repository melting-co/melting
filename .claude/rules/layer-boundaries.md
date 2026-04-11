Routes import managers, managers import DAOs. Never skip layers.

- Routes must NOT import DAOs or database utilities directly
- Managers must NOT import other managers — use events (`core/events.py` → `core/event_subscriptions.py`) for cross-domain side effects
- DAOs must NOT call other DAOs — if you need data from another domain, the manager coordinates

Pre-commit hooks catch route→DAO imports, but manager→manager imports are on you.
