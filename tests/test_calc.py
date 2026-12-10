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
