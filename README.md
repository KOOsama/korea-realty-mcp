# korea-realty-mcp

An MCP server that lets AI agents compute **South Korean real-estate and lease-law figures**, each with its statutory basis.
AI 에이전트가 한국 부동산·임대차 법정 계산을 근거 조문과 함께 받아 갈 수 있는 MCP 서버입니다.

Rules as of **2026-12-31** (Bank of Korea base rate default 3.25%, from 2026-11-26). Information only, not legal or tax advice.

## Tools

| Tool | What it answers |
|---|---|
| `korea_brokerage_fee` | Max brokerage fee per party (중개보수 상한): housing, officetel, other; sale or lease incl. ×100/×70 rent conversion; VAT |
| `korea_commercial_lease_threshold` | 환산보증금 vs. regional threshold (서울 9억 / 과밀억제권역·부산 6.9억 / 광역시 등 5.4억 / 그 밖 3.7억) and which tenant protections apply |
| `korea_rent_increase_cap` | 5% increase cap, once-a-year rule, housing vs. commercial |
| `korea_deposit_to_rent_conversion` | Legal cap on deposit→rent conversion: housing min(10%, base+2%p), commercial min(12%, base×4.5) |
| `korea_lease_renewal_window` | Renewal notice window (housing 6→2 months, commercial 6→1 month) and the 10-year commercial limit |
| `korea_commercial_premium_protection` | 상가 권리금 회수기회 보호기간 (6 months before expiry → termination), 3-year damages-claim deadline, exclusions (법 제10조의4·5) |
| `korea_commercial_rent_arrears` | 상가 차임 3기 연체 판정: whether unpaid rent reaches 3 months (cumulative), and the effect on termination, renewal and 권리금 protection (법 제10조의8, 대법원 2024다320215·2020다255429) |
| `korea_commercial_small_tenant_priority` | 상가 소액임차인 최우선변제: small-tenant test on 환산보증금 (서울 6,500만 / 과밀억제권역 5,500만 / 광역시 등 3,800만 / 그 밖 3,000만) and priority amount (2,200만 / 1,900만 / 1,300만 / 1,000만), with the half-building-value cap and proration (법 제14조, 시행령 제6조·제7조) |
| `korea_commercial_lease_term` | 상가 임대차 기간: legal term and end date (minimum 1 year within the threshold, tenant may opt for a shorter term), landlord's 6→1-month notice window, 10-year renewal-request limit, implied renewal (1 year, tenant exit on 3 months' notice, no 10-year cap — 대법원 2009다64307); Civil Code rules above the threshold (법 제9조·제10조, 민법 제635조·제639조) |

Every response includes `legal_basis`, `notes`, `rules_as_of`, `disclaimer`. Money is integer KRW.

## Install

```bash
pip install git+https://github.com/KOOsama/korea-realty-mcp
```

Or with Docker: `docker build -t korea-realty-mcp . && docker run -i korea-realty-mcp`

## Run

```bash
pip install .
korea-realty-mcp          # stdio
korea-realty-mcp http     # streamable HTTP
```

Claude Desktop / Claude Code config:

```json
{ "mcpServers": { "korea-realty": { "command": "korea-realty-mcp" } } }
```

## Example

`korea_commercial_lease_threshold(region="other", deposit=50000000, monthly_rent=3000000)`
→ `converted_deposit: 350000000, threshold: 370000000, within_threshold: true`, plus the list of protections that apply.

`korea_commercial_premium_protection(lease_end_date="2027-06-30", today="2027-02-01")`
→ `protection_start: 2026-12-30, protection_end: 2027-06-30, damages_claim_deadline: 2030-06-30, status: protected_now`.

`korea_commercial_rent_arrears(monthly_rent=2000000, unpaid_rent_now=0, max_unpaid_rent_during_lease=6000000)`
→ `threshold_amount: 6000000, termination_status: met_before_but_below_now, renewal_refusal_ground: true, premium_protection_lost: true`.

`korea_commercial_small_tenant_priority(region="seoul", deposit=10000000, monthly_rent=300000)`
→ `converted_deposit: 40000000, is_small_tenant: true, priority_amount: 10000000`.

`korea_commercial_lease_term(contract_start_date="2027-01-01", agreed_term_months=6, region="seoul", deposit=50000000, monthly_rent=2000000)`
→ `legal_term_months: 12, legal_end_date: 2027-12-31, renewal_notice_window: 2027-06-30 ~ 2027-11-30, last_end_date_by_renewal_request: 2036-12-31`.

## Maintenance

- Bank of Korea base rate default lives in `krealty/calc.py` (`DEFAULT_BASE_RATE_PCT`). Callers should pass the contract-date rate.
- Thresholds and rates change by decree; check law.go.kr when updating and bump `RULES_AS_OF`.
- Tests: `pytest`

## License

MIT
