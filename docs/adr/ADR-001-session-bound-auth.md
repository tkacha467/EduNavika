# ADR-001: Session-Bound JWT & Atomic Refresh Token Rotation

- **Status:** Accepted & Implemented
- **Context:** Stateless JWTs could not be revoked on logout or password reset, and concurrent refresh requests risked race conditions.
- **Decision:** Bind every `15`-minute `HS256` access token to `sid` (`AuthSession.id`) and `v` (`User.token_version`), validate `AuthSession` active state in `get_current_user()`, bind `edunavika_csrf` to `AuthSession`, and use atomic compare-and-swap refresh rotation.
- **Consequences:** Immediate revocation on logout/password change; legacy tests minting bare JWTs without `sid` fail with `401` until updated.
