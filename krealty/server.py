"""Korea Realty MCP — Korean real-estate & lease law calculators for AI agents."""
from __future__ import annotations

import sys

from mcp.server.mcpserver import MCPServer

from . import calc

mcp = MCPServer(
    name="korea-realty",
    title="Korea Realty Calculators",
    version="0.5.0",
    description=(
        "South Korean real-estate and lease-law calculators with statutory citations: "
        "brokerage fee caps, commercial-lease protection thresholds, rent increase caps, "
        "deposit-to-rent conversion caps, renewal notice windows, the commercial key-money "
        "(권리금) recovery protection period and the three-month rent-arrears test (3기 연체), commercial small-tenant priority repayment and the statutory commercial lease term (최단 1년·묵시적 갱신·10년)."
    ),
    instructions=(
        "All money is integer KRW. Each result includes legal_basis, notes, rules_as_of and a "
        "disclaimer; surface them to the user. Results are information, not legal advice. "
        "한국 부동산·임대차 법정 계산 도구입니다. 결과의 근거 조문과 주의사항을 사용자에게 함께 보여 주세요."
    ),
)


def _wrap(fn, **kw):
    try:
        return fn(**kw)
    except calc.InputError as e:
        return {"error": str(e)}


@mcp.tool()
def korea_brokerage_fee(
    deal_type: str,
    property_type: str,
    price: int = 0,
    deposit: int = 0,
    monthly_rent: int = 0,
    vat_rate: float = 0.10,
) -> dict:
    """Maximum legal real-estate brokerage fee in South Korea (중개보수 상한), per party.

    deal_type: "sale" (매매·교환) or "lease" (전세·월세).
    property_type: "housing" (주택), "officetel" (≤85㎡ residential-equipped officetel),
                   or "other" (상가·토지·사무실 — max 0.9%, negotiable).
    For sale give `price`; for lease give `deposit` and `monthly_rent` (KRW).
    Lease amount = deposit + rent×100 (×70 if result < 50,000,000).
    """
    return _wrap(calc.brokerage_fee, deal_type=deal_type, property_type=property_type,
                 price=price, deposit=deposit, monthly_rent=monthly_rent, vat_rate=vat_rate)


@mcp.tool()
def korea_commercial_lease_threshold(region: str, deposit: int, monthly_rent: int) -> dict:
    """Check whether a Korean commercial (상가) lease is within the 상가건물 임대차보호법
    converted-deposit threshold (환산보증금 = deposit + monthly_rent×100) and list which
    tenant protections apply.

    region: "seoul" (9억), "overcrowding_or_busan" (수도권 과밀억제권역 excl. Seoul, Busan: 6.9억),
            "metro_etc" (other metropolitan cities, Sejong, Paju, Hwaseong, Ansan, Yongin, Gimpo,
            Gwangju-Gyeonggi: 5.4억), "other" (everywhere else, e.g. Pohang: 3.7억).
    """
    return _wrap(calc.commercial_converted_deposit, region=region, deposit=deposit,
                 monthly_rent=monthly_rent)


@mcp.tool()
def korea_rent_increase_cap(
    lease_kind: str,
    current_deposit: int,
    current_monthly_rent: int,
    months_since_last_increase: int | None = None,
    commercial_within_threshold: bool = True,
) -> dict:
    """Maximum lawful rent/deposit increase for an existing Korean lease (5% cap, once per year).

    lease_kind: "housing" (주택임대차보호법) or "commercial" (상가건물 임대차보호법).
    For commercial leases above the 환산보증금 threshold, set commercial_within_threshold=false
    (use korea_commercial_lease_threshold first).
    """
    return _wrap(calc.rent_increase_cap, lease_kind=lease_kind, current_deposit=current_deposit,
                 current_monthly_rent=current_monthly_rent,
                 months_since_last_increase=months_since_last_increase,
                 commercial_within_threshold=commercial_within_threshold)


@mcp.tool()
def korea_deposit_to_rent_conversion(
    lease_kind: str,
    deposit_to_convert: int = 0,
    base_rate_pct: float | None = None,
) -> dict:
    """Statutory cap when converting part of a Korean lease deposit into monthly rent (전월세 전환율).

    housing: min(10%, Bank of Korea base rate + 2%p). commercial: min(12%, base rate × 4.5).
    Pass base_rate_pct (Bank of Korea base rate on the contract date) if known; otherwise the
    server default is used and flagged. Returns the cap rate and the max monthly rent for
    deposit_to_convert.
    """
    return _wrap(calc.deposit_to_rent, lease_kind=lease_kind,
                 deposit_to_convert=deposit_to_convert, base_rate_pct=base_rate_pct)


@mcp.tool()
def korea_lease_renewal_window(
    lease_kind: str,
    contract_end_date: str,
    first_contract_start_date: str | None = None,
    today: str | None = None,
) -> dict:
    """Notice window for lease renewal requests in Korea (계약갱신요구 기간).

    housing: 6 to 2 months before expiry. commercial: 6 to 1 month before expiry, total term ≤10 years
    (pass first_contract_start_date to check the 10-year limit). Dates are YYYY-MM-DD.
    """
    return _wrap(calc.renewal_window, lease_kind=lease_kind, contract_end_date=contract_end_date,
                 first_contract_start_date=first_contract_start_date, today=today)


@mcp.tool()
def korea_commercial_premium_protection(
    lease_end_date: str,
    actual_termination_date: str | None = None,
    today: str | None = None,
) -> dict:
    """Key-money (권리금) recovery protection period for a Korean commercial lease (상가임대차법 제10조의4).

    The landlord may not obstruct the tenant from collecting 권리금 from a new tenant the tenant
    introduces, from 6 months before lease expiry until termination. Returns that window, the
    3-year deadline for a damages claim, current status and exclusions. Dates are YYYY-MM-DD.
    Pass actual_termination_date if the lease ended on a different day than the contract end.
    """
    return _wrap(calc.premium_recovery_period, lease_end_date=lease_end_date,
                 actual_termination_date=actual_termination_date, today=today)


@mcp.tool()
def korea_commercial_rent_arrears(
    monthly_rent: int,
    unpaid_rent_now: int,
    max_unpaid_rent_during_lease: int | None = None,
    unpaid_rent_at_notice: int | None = None,
) -> dict:
    """Three-month rent-arrears test (3기 연체) for a Korean commercial lease (상가임대차법 제10조의8).

    Checks whether total unpaid rent reaches 3 months' rent (cumulative, not three consecutive
    missed payments) and what follows: lease termination, refusal of renewal, loss of key-money
    (권리금) protection. Amounts are KRW, rent only (exclude maintenance fees, VAT, and arrears from
    the COVID relief period, the 6 months from 2020-09-29).
    max_unpaid_rent_during_lease: highest unpaid balance at any time in the lease, even if since paid.
    unpaid_rent_at_notice: unpaid balance when the landlord gave termination notice, if given.
    termination_status: met_now | met_when_notice_given | met_before_but_below_now | not_met.
    """
    return _wrap(calc.rent_arrears_check, monthly_rent=monthly_rent, unpaid_rent_now=unpaid_rent_now,
                 max_unpaid_rent_during_lease=max_unpaid_rent_during_lease,
                 unpaid_rent_at_notice=unpaid_rent_at_notice)


@mcp.tool()
def korea_commercial_small_tenant_priority(
    region: str,
    deposit: int,
    monthly_rent: int,
    building_value: int | None = None,
    other_small_tenants_priority_total: int | None = None,
) -> dict:
    """Small-tenant top-priority repayment (소액임차인 최우선변제) for a Korean commercial lease (상가임대차법 제14조).

    Decides whether the tenant is a 'small tenant' (converted deposit = deposit + monthly rent x 100,
    at or under the regional limit) and how much of the deposit is repaid ahead of mortgages in an
    auction. Amounts are KRW.
    region: seoul (limit 65M, up to 22M) | overcrowding (Seoul-area overcrowding control zone
    excl. Seoul; 55M, 19M) | metro_etc (metropolitan cities excl. overcrowding zone and counties,
    plus Ansan, Yongin, Gimpo, Gwangju-Gyeonggi; 38M, 13M) | other (incl. Busan, Sejong; 30M, 10M).
    Note the regions differ from korea_commercial_lease_threshold.
    building_value: optional auction proceeds of the building incl. land, for the half-value cap.
    other_small_tenants_priority_total: optional sum of other small tenants' priority amounts, for proration.
    """
    return _wrap(calc.commercial_small_tenant_priority, region=region, deposit=deposit,
                 monthly_rent=monthly_rent, building_value=building_value,
                 other_small_tenants_priority_total=other_small_tenants_priority_total)


@mcp.tool()
def korea_commercial_lease_term(
    contract_start_date: str,
    agreed_term_months: int | None,
    region: str,
    deposit: int,
    monthly_rent: int,
    first_contract_start_date: str | None = None,
    tenant_claims_shorter_term: bool = False,
    today: str | None = None,
) -> dict:
    """Statutory term of a Korean commercial (상가) lease (상가임대차법 제9조, 제10조).

    Returns the legal term and end date (minimum 1 year if within the 환산보증금 threshold; a tenant
    may still choose a shorter agreed term), the landlord's 6-to-1-month notice window, the 10-year
    renewal-request limit, and what happens on implied renewal (1 year, tenant may end it with
    3 months' notice; no 10-year cap). Above the threshold the Civil Code applies instead
    (민법 제635조·제639조). Dates YYYY-MM-DD; money KRW.
    agreed_term_months: 0 or null = no fixed term.
    region: seoul | overcrowding_or_busan | metro_etc | other (same as korea_commercial_lease_threshold).
    first_contract_start_date: start of the very first contract, if this one is a renewal.
    """
    return _wrap(calc.commercial_lease_term, contract_start_date=contract_start_date,
                 agreed_term_months=agreed_term_months, region=region, deposit=deposit,
                 monthly_rent=monthly_rent, first_contract_start_date=first_contract_start_date,
                 tenant_claims_shorter_term=tenant_claims_shorter_term, today=today)


def main() -> None:
    transport = sys.argv[1] if len(sys.argv) > 1 else "stdio"
    if transport == "http":
        mcp.run(transport="streamable-http")
    else:
        mcp.run()


if __name__ == "__main__":
    main()
