# Contributing

Issues and pull requests are welcome.

For code changes:

1. Use Python 3.12.
2. Install `.[dev]` dependencies.
3. Run `ruff check .`.
4. Run `pytest`.
5. Do not commit bot tokens, database credentials or private Telegram data.

Please keep the core project self-hostable. Hosted-only product features should be isolated cleanly rather than making the open-source bot depend on a proprietary service.
