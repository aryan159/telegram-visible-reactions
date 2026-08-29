# Security

Please do not open public issues containing bot tokens, database credentials, private Telegram IDs, or other secrets.

For development:

- Keep `.env` out of Git; it is ignored by default.
- Give the Telegram bot only the permissions it needs.
- The normal channel workflow requires `can_edit_messages`; it does not require delete/admin-management permissions.
- Treat the bot token as a production credential. Anyone with it can act as the bot within the permissions granted to that bot.
- Use a unique database password in production; do not keep the Docker Compose example password for an Internet-facing deployment.

A hosted deployment should additionally use encrypted backups, secret management, HTTPS webhooks, rate limiting, audit logs, monitoring and a documented incident-response process.
