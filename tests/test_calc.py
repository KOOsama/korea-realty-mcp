import pytest

from krealty import calc


# --- 중개보수 ---------------------------------------------------------------
def test_housing_sale_5eok():  # 5억 × 0.4% = 200만
    r = calc.brokerage_fee("sale", "housing", price=500_000_000)
    assert r["max_fee_per_party"] == 2_000_000
    assert r["vat"] == 200_000


def test_housing_sale_limit():  # 1억5천 × 0.5% = 75만 (<80만)
    assert calc.brokerage_fee("sale", "housing", price=150_000_000)["max_fee_per_party"] == 750_000
    # 4천만 × 0.6% = 24만 (<25만)
    assert calc.brokerage_fee("sale", "housing", price=40_000_000)["max_fee_per_party"] == 240_000


def test_housing_sale_brackets_edges():
    assert calc.brokerage_fee("sale", "housing", price=900_000_000)["max_rate_pct"] == 0.5
    assert calc.brokerage_fee("sale", "housing", price=899_999_999)["max_rate_pct"] == 0.4
    assert calc.brokerage_fee("sale", "housing", price=1_500_000_000)["max_rate_pct"] == 0.7


def test_lease_x70_rule():
    # 보증금 1천만 + 월 30만: 1천만+3천만=4천만 <5천만 → 1천만+2100만=3100만 × 0.5% = 155,000
    r = calc.brokerage_fee("lease", "housing", deposit=10_000_000, monthly_rent=300_000)
    assert r["transaction_amount"] == 31_000_000
    assert r["max_fee_per_party"] == 155_000


def test_lease_limit_30man():
    # 전세 8천만 × 0.4% = 32만 → 한도 30만
    r = calc.brokerage_fee("lease", "housing", deposit=80_000_000)
    assert r["max_fee_per_party"] == 300_000


def test_other_and_officetel():
    assert calc.brokerage_fee("sale", "other", price=1_000_000_000)["max_fee_per_party"] == 9_000_000
    assert calc.brokerage_fee("lease", "officetel", deposit=200_000_000)["max_fee_per_party"] == 800_000


# --- 환산보증금 --------------------------------------------------------------
def test_commercial_threshold_other_region():
    r = calc.commercial_converted_deposit("other", 50_000_000, 3_000_000)
    assert r["converted_deposit"] == 350_000_000
    assert r["within_threshold"] is True
    r2 = calc.commercial_converted_deposit("other", 100_000_000, 3_000_000)
    assert r2["within_threshold"] is False
    assert any("갱신요구권" in p for p in r2["protections_applying"])
    assert any("5%" in p for p in r2["protections_not_applying"])


def test_seoul_boundary_inclusive():
    assert calc.commercial_converted_deposit("seoul", 900_000_000, 0)["within_threshold"] is True


# --- 증액 상한 ---------------------------------------------------------------
def test_increase_cap():
    r = calc.rent_increase_cap("commercial", 50_000_000, 2_000_000, months_since_last_increase=24)
    assert r["max_new_deposit"] == 52_500_000
    assert r["max_new_monthly_rent"] == 2_100_000


def test_increase_blocked_within_year():
    r = calc.rent_increase_cap("housing", 100_000_000, 500_000, months_since_last_increase=6)
    assert r["increase_allowed_now"] is False
    assert r["max_new_monthly_rent"] == 500_000


def test_increase_over_threshold_commercial():
    assert calc.rent_increase_cap("commercial", 1, 1, commercial_within_threshold=False)["cap_applies"] is False


# --- 전환율 ------------------------------------------------------------------
def test_conversion_housing():
    r = calc.deposit_to_rent("housing", 100_000_000, base_rate_pct=3.0)
    assert r["cap_rate_pct"] == 5.0
    assert r["max_monthly_rent_from_conversion"] == 416_666


def test_conversion_commercial_caps_at_12():
    assert calc.conversion_rate_cap("commercial", 3.0)["cap_rate_pct"] == 12.0
    assert calc.conversion_rate_cap("commercial", 2.0)["cap_rate_pct"] == 9.0


def test_conversion_default_rate_flagged():
    r = calc.conversion_rate_cap("housing")
    assert "server default" in r["base_rate_source"]


# --- 갱신 기간 ---------------------------------------------------------------
def test_housing_window():
    r = calc.renewal_window("housing", "2027-08-31", today="2027-03-15")
    assert r["window_start"] == "2027-02-28"
    assert r["window_end"] == "2027-06-30"
    assert r["status"] == "open"


def test_commercial_ten_year():
    r = calc.renewal_window("commercial", "2027-05-01", first_contract_start_date="2017-05-01", today="2027-01-01")
    assert r["renewal_right_remaining"] is False
    assert r["window_end"] == "2027-04-01"


def test_bad_input():
    with pytest.raises(calc.InputError):
        calc.brokerage_fee("rent", "housing", price=1)
    with pytest.raises(calc.InputError):
        calc.renewal_window("housing", "2027/01/01")


# --- 기준금리 기본값 / 권리금 보호기간 ---------------------------------------
def test_default_base_rate_2026_11():
    assert calc.DEFAULT_BASE_RATE_PCT == 3.25
    assert calc.conversion_rate_cap("housing")["cap_rate_pct"] == 5.25
    assert calc.conversion_rate_cap("commercial")["cap_rate_pct"] == 12.0


def test_premium_period_basic():
    r = calc.premium_recovery_period("2027-06-30", today="2027-02-01")
    assert r["protection_start"] == "2026-12-30"
    assert r["protection_end"] == "2027-06-30"
    assert r["damages_claim_deadline"] == "2030-06-30"
    assert r["status"] == "protected_now"
    assert "제10조의4" in r["legal_basis"]


def test_premium_period_status_transitions():
    assert calc.premium_recovery_period("2027-06-30", today="2026-12-29")["status"] == "before_period"
    assert calc.premium_recovery_period("2027-06-30", today="2028-01-01")["status"] == "ended_claim_possible"
    assert calc.premium_recovery_period("2027-06-30", today="2030-07-01")["status"] == "claim_time_barred"


def test_premium_period_early_termination_and_month_end():
    r = calc.premium_recovery_period("2027-08-31", actual_termination_date="2027-05-15", today="2027-05-20")
    assert r["protection_start"] == "2027-02-28"
    assert r["protection_end"] == "2027-05-15"
    assert r["damages_claim_deadline"] == "2030-05-15"
    assert r["status"] == "ended_claim_possible"


def test_premium_bad_date():
    with pytest.raises(calc.InputError):
        calc.premium_recovery_period("2027.06.30")


# --- 상가 차임 3기 연체 -------------------------------------------------------
def test_arrears_boundary():
    r = calc.rent_arrears_check(2_000_000, 6_000_000)  # 정확히 3기분 = '달하는 때'
    assert r["threshold_amount"] == 6_000_000
    assert r["termination_status"] == "met_now"
    assert r["renewal_refusal_ground"] is True
    r = calc.rent_arrears_check(2_000_000, 5_999_999)
    assert r["termination_status"] == "not_met"
    assert r["remaining_until_threshold"] == 1
    assert r["renewal_refusal_ground"] is False
    assert r["premium_protection_lost"] is False


def test_arrears_paid_down_before_notice():  # 2020다255429: 과거 사실만으로 갱신거절 가능
    r = calc.rent_arrears_check(1_000_000, 0, max_unpaid_rent_during_lease=3_000_000)
    assert r["termination_status"] == "met_before_but_below_now"
    assert r["renewal_refusal_ground"] is True
    assert r["premium_protection_lost"] is True


def test_arrears_paid_down_after_notice():  # 2024다320215: 행사 당시 3기면 일부 변제해도 유지
    r = calc.rent_arrears_check(1_000_000, 1_500_000, unpaid_rent_at_notice=3_200_000)
    assert r["termination_status"] == "met_when_notice_given"
    assert r["peak_unpaid_rent"] == 3_200_000
    assert any("2024다320215" in n for n in r["notes"])


def test_arrears_notice_below_threshold():
    r = calc.rent_arrears_check(1_000_000, 1_000_000, unpaid_rent_at_notice=2_900_000)
    assert r["termination_status"] == "not_met"


def test_arrears_bad_input():
    with pytest.raises(calc.InputError):
        calc.rent_arrears_check(0, 100)
    with pytest.raises(calc.InputError):
        calc.rent_arrears_check(1_000_000, -1)


def test_small_tenant_seoul_example():  # 찾기쉬운생활법령 예시: 1,000만 + 30만 → 환산 4,000만
    r = calc.commercial_small_tenant_priority("seoul", 10_000_000, 300_000)
    assert r["converted_deposit"] == 40_000_000
    assert r["is_small_tenant"] is True
    assert r["priority_amount"] == 10_000_000  # 실제 보증금이 상한(2,200만)보다 작음


def test_small_tenant_cap_and_boundary():
    r = calc.commercial_small_tenant_priority("overcrowding", 55_000_000, 0)
    assert r["is_small_tenant"] is True and r["priority_amount"] == 19_000_000
    r = calc.commercial_small_tenant_priority("overcrowding", 55_000_001, 0)
    assert r["is_small_tenant"] is False and r["priority_amount"] == 0


def test_small_tenant_rent_pushes_over_limit():
    r = calc.commercial_small_tenant_priority("other", 20_000_000, 100_001)
    assert r["converted_deposit"] == 30_000_100
    assert r["is_small_tenant"] is False


def test_small_tenant_half_value_and_proration():
    r = calc.commercial_small_tenant_priority("metro_etc", 30_000_000, 0, building_value=20_000_000)
    assert r["priority_amount"] == 10_000_000 and r["half_building_value_cap_applied"] is True
    r = calc.commercial_small_tenant_priority("seoul", 30_000_000, 0, building_value=60_000_000,
                                              other_small_tenants_priority_total=22_000_000)
    # 합계 4,400만 > 3,000만 → 2,200만 × 3,000/4,400
    assert r["prorated_among_tenants"] is True
    assert r["priority_amount"] == 15_000_000


def test_small_tenant_bad_input():
    with pytest.raises(calc.InputError):
        calc.commercial_small_tenant_priority("busan", 1, 0)
    with pytest.raises(calc.InputError):
        calc.commercial_small_tenant_priority("seoul", 1, 0, other_small_tenants_priority_total=5)


def _term(**kw):
    base = dict(contract_start_date="2027-01-01", agreed_term_months=24, region="seoul",
                deposit=50_000_000, monthly_rent=2_000_000, today="2027-06-01")
    base.update(kw)
    return calc.commercial_lease_term(**base)


def test_term_as_agreed_and_window():
    r = _term()
    assert r["within_threshold"] is True
    assert r["legal_end_date"] == "2028-12-31"
    assert r["renewal_notice_window"] == {"start": "2028-06-30", "end": "2028-11-30"}
    assert r["status"] == "in_term"
    assert r["ten_year_limit_date"] == "2037-01-01"
    assert r["last_end_date_by_renewal_request"] == "2036-12-31"
    assert r["renewal_right_remaining"] is True
    assert r["implied_renewal"]["renewed_term_months"] == 12


def test_term_short_or_none_becomes_one_year():
    r = _term(agreed_term_months=6)
    assert r["legal_term_months"] == 12 and r["legal_end_date"] == "2027-12-31"
    r = _term(agreed_term_months=6, tenant_claims_shorter_term=True)
    assert r["legal_term_months"] == 6 and r["legal_end_date"] == "2027-06-30"
    r = _term(agreed_term_months=None)
    assert r["term_rule"] == "no_fixed_term_deemed_1_year" and r["legal_term_months"] == 12


def test_term_over_threshold_civil_code():
    r = _term(region="other", deposit=300_000_000, monthly_rent=1_000_000, agreed_term_months=6)
    assert r["within_threshold"] is False
    assert r["legal_term_months"] == 6  # 제9조 미적용
    assert r["implied_renewal"]["applies"] is False
    assert "민법 제639조" in r["legal_basis"]
    r = _term(region="other", deposit=300_000_000, monthly_rent=1_000_000, agreed_term_months=0)
    assert r["legal_term_months"] is None and r["status"] == "no_fixed_term"


def test_term_ten_year_reached():
    r = _term(contract_start_date="2035-01-01", agreed_term_months=24,
              first_contract_start_date="2027-01-01", today="2036-08-01")
    assert r["legal_end_date"] == "2036-12-31"
    assert r["renewal_right_remaining"] is False
    assert r["status"] == "renewal_notice_window_open"
    assert r["implied_renewal"]["ten_year_limit_applies"] is False


def test_term_bad_input():
    with pytest.raises(calc.InputError):
        _term(first_contract_start_date="2028-01-01")
    with pytest.raises(calc.InputError):
        _term(agreed_term_months=-1)
    with pytest.raises(calc.InputError):
        _term(region="busan")
