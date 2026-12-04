# Security

Do not post vulnerabilities or health data in public issues. Once the repository is published, use its GitHub **Security → Report a vulnerability** feature. The maintainer must enable private vulnerability reporting before accepting reports. Until that channel exists, do not upload sensitive reproductions.

This release is a local single-user service. Protect the administrator token, use scoped tokens for connectors, keep the API behind HTTPS for remote access, and encrypt/limit backups at the deployment layer. The application does not provide end-to-end encryption or multi-user isolation suitable for a public service.

Supported release line: 0.2.x. Include the affected version, attack prerequisites, minimal synthetic reproduction and expected impact. Never send actual health records or production tokens.
