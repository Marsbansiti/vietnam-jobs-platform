# Data Sources & Legitimate Access Policy

1. **Compliance Boundaries**:
   - Respects `robots.txt` (`RESPECT_ROBOTS_TXT=true`), rate limits (`RATE_LIMIT_DELAY_SECONDS`), and HTTP `429`/`403` blocks.
   - Never bypasses login walls, LinkedIn authwalls, CAPTCHAs, or Cloudflare WAF protections. Portals returning `403`/WAF are logged honestly as `blocked` until an official partner API/feed token is configured.
2. **Privacy & Anti-Guessing Email Rules**:
   - Never synthesizes or guesses `hr@domain.com` / `careers@domain.com`.
   - Strips consumer freemail domains (`gmail.com`, `yahoo.com`, `hotmail.com`, etc.) so personal email addresses are excluded.
   - Records `email_source_url`, `is_domain_matched`, `mx_valid`, and `verification_status` for every stored email.
3. **63 Historical vs 34 Current Provinces**:
   - Preserves both `historical_province` (e.g., `Bình Dương`, `Quảng Nam`, `Long An`) and `current_province` (`TP. Hồ Chí Minh`, `Đà Nẵng`, `Tây Ninh`) per Vietnam's July 2025 administrative consolidation.
