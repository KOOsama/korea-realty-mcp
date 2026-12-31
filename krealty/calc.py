"""Korean real-estate / lease calculators with statutory citations.

All money values are integer KRW (원). Every result carries `legal_basis`
and `notes` so a calling agent can show its work to a human.

Reference date of the rules below: 2026-12-31.
This is an information tool, not legal or tax advice.
"""
from __future__ import annotations

import calendar
from datetime import date

RULES_AS_OF = "2026-12-31"

# 한국은행 기준금리 (2026-11-26 금통위 3.00%→3.25% 인상). 호출 시 덮어쓸 수 있음.
DEFAULT_BASE_RATE_PCT = 3.25
DEFAULT_BASE_RATE_AS_OF = "2026-11-26"

DISCLAIMER = (
    "정보 제공용 계산이며 법률·세무 자문이 아닙니다. "
    "계약 전 최신 법령과 지자체 조례, 전문가 확인을 권장합니다."
)

MAN = 10_000
EOK = 100_000_000


class InputError(ValueError):
    pass


def _nonneg(name: str, v: int | float) -> int:
    if v is None or v < 0:
        raise InputError(f"{name} must be >= 0")
    return int(v)


# ---------------------------------------------------------------------------
# 1. 중개보수 상한 (공인중개사법 시행규칙 제20조, 시·도 주택중개보수 조례 별표1)
# ---------------------------------------------------------------------------
# (상한 미만 금액, 요율, 한도액 or None)
_HOUSING_SALE = [
    (50_000_000, 0.006, 250_000),
    (200_000_000, 0.005, 800_000),
    (900_000_000, 0.004, None),
    (1_200_000_000, 0.005, None),
    (1_500_000_000, 0.006, None),
    (None, 0.007, None),
]
_HOUSING_LEASE = [
    (50_000_000, 0.005, 200_000),
    (100_000_000, 0.004, 300_000),
    (600_000_000, 0.003, None),
    (1_200_000_000, 0.004, None),
    (1_500_000_000, 0.005, None),
    (None, 0.006, None),
]


def lease_transaction_amount(deposit: int, monthly_rent: int) -> dict:
    """임대차 거래금액 환산: 보증금 + 월차임×100, 5천만원 미만이면 ×70으로 재계산."""
    deposit = _nonneg("deposit", deposit)
    monthly_rent = _nonneg("monthly_rent", monthly_rent)
    amt = deposit + monthly_rent * 100
    multiplier = 100
    if monthly_rent > 0 and amt < 50_000_000:
        amt = deposit + monthly_rent * 70
        multiplier = 70
    return {"amount": amt, "rent_multiplier": multiplier}


def brokerage_fee(
    deal_type: str,
    property_type: str,
    price: int = 0,
    deposit: int = 0,
    monthly_rent: int = 0,
    vat_rate: float = 0.10,
) -> dict:
    """중개보수 상한 계산 (의뢰인 한쪽 기준).

    deal_type: "sale"(매매·교환) | "lease"(전세·월세 등 임대차)
    property_type: "housing"(주택·부속토지·분양권)
                   | "officetel"(전용 85㎡ 이하 + 부엌·욕실 등 설비 갖춘 오피스텔)
                   | "other"(상가·토지·사무실·그 밖)
    """
    if deal_type not in ("sale", "lease"):
        raise InputError("deal_type must be 'sale' or 'lease'")
    if property_type not in ("housing", "officetel", "other"):
        raise InputError("property_type must be 'housing', 'officetel' or 'other'")
    if not (0 <= vat_rate <= 0.10):
        raise InputError("vat_rate must be between 0 and 0.10")

    notes: list[str] = []
    if deal_type == "sale":
        amount = _nonneg("price", price)
        conv = None
    else:
        conv = lease_transaction_amount(deposit, monthly_rent)
        amount = conv["amount"]
        if conv["rent_multiplier"] == 70:
            notes.append("환산액이 5천만원 미만이라 월차임×70으로 재계산했습니다.")

    cap = None
    if property_type == "housing":
        table = _HOUSING_SALE if deal_type == "sale" else _HOUSING_LEASE
        for upper, rate, limit in table:
            if upper is None or amount < upper:
                cap = limit
                break
        basis = "공인중개사법 시행규칙 제20조, 시·도 주택 중개보수 조례 별표1(2021.10.19 개편 요율)"
        negotiable = "상한요율 이내에서 협의"
    elif property_type == "officetel":
        rate = 0.005 if deal_type == "sale" else 0.004
        basis = "공인중개사법 시행규칙 제20조 제4항 제1호"
        negotiable = "상한요율 이내에서 협의"
        notes.append("전용 85㎡ 이하이고 부엌·화장실·욕실 등을 갖춘 오피스텔에만 적용됩니다. 아니면 property_type='other'를 쓰세요.")
    else:
        rate = 0.009
        basis = "공인중개사법 시행규칙 제20조 제4항 제2호"
        negotiable = "거래금액의 0.9% 이내에서 중개의뢰인과 개업공인중개사가 협의하여 결정"

    fee = int(amount * rate)
    if cap is not None and fee > cap:
        fee = cap
        notes.append(f"한도액 {cap:,}원이 적용됐습니다.")
    vat = int(fee * vat_rate)
    notes.append("중개보수는 거래 당사자 각각(매도·매수 / 임대·임차)이 따로 부담합니다.")
    notes.append("부가가치세는 별도입니다. 일반과세 중개사무소는 10%, 간이과세자는 더 낮은 세율일 수 있어 vat_rate로 조정하세요.")

    return {
        "transaction_amount": amount,
        "lease_conversion": conv,
        "max_rate_pct": round(rate * 100, 3),
        "limit_amount": cap,
        "max_fee_per_party": fee,
        "vat": vat,
        "max_total_per_party_incl_vat": fee + vat,
        "negotiable": negotiable,
        "legal_basis": basis,
        "notes": notes,
        "rules_as_of": RULES_AS_OF,
        "disclaimer": DISCLAIMER,
    }


# ---------------------------------------------------------------------------
# 2. 상가 환산보증금 & 상가임대차보호법 적용범위 (법 제2조, 시행령 제2조)
# ---------------------------------------------------------------------------
COMMERCIAL_REGIONS = {
    "seoul": ("서울특별시", 900_000_000),
    "overcrowding_or_busan": (
        "수도권정비계획법상 과밀억제권역(서울 제외) 및 부산광역시",
        690_000_000,
    ),
    "metro_etc": (
        "광역시(과밀억제권역·군 지역·부산 제외), 세종특별자치시, 파주·화성·안산·용인·김포·광주(경기)시",
        540_000_000,
    ),
    "other": ("그 밖의 지역", 370_000_000),
}


def commercial_converted_deposit(region: str, deposit: int, monthly_rent: int) -> dict:
    if region not in COMMERCIAL_REGIONS:
        raise InputError(f"region must be one of {list(COMMERCIAL_REGIONS)}")
    deposit = _nonneg("deposit", deposit)
    monthly_rent = _nonneg("monthly_rent", monthly_rent)
    converted = deposit + monthly_rent * 100
    label, threshold = COMMERCIAL_REGIONS[region]
    within = converted <= threshold
    always = [
        "대항력(건물 인도 + 사업자등록 신청) — 법 제3조",
        "계약갱신요구권(전체 임대차기간 10년 이내) — 법 제10조 제1항~제3항",
        "권리금 회수기회 보호 — 법 제10조의3~제10조의7",
        "3기 차임 연체 시 해지 규정 — 법 제10조의8",
    ]
    only_within = [
        "확정일자에 의한 우선변제권 — 법 제5조",
        "최단 존속기간 1년 — 법 제9조",
        "차임·보증금 증액 상한 5%, 증액 후 1년 내 재증액 금지 — 법 제11조, 시행령 제4조",
        "월차임 전환 시 산정률 상한 — 법 제12조",
        "소액임차인 최우선변제(별도 소액 기준 충족 시) — 법 제14조",
    ]
    return {
        "region": label,
        "converted_deposit": converted,
        "threshold": threshold,
        "within_threshold": within,
        "margin": threshold - converted,
        "protections_applying": always + (only_within if within else []),
        "protections_not_applying": [] if within else only_within,
        "legal_basis": "상가건물 임대차보호법 제2조 제1항·제3항, 시행령 제2조(2019.4.2 개정 기준금액, 2026.7.1 시행본에서 변동 없음)",
        "notes": [
            "환산보증금 = 보증금 + 월차임×100",
            "기준 초과 임대차도 법 제2조 제3항에 따라 대항력·갱신요구권·권리금 보호 등 일부 규정은 적용됩니다.",
            "region 구분(과밀억제권역 해당 여부 등)은 호출하는 쪽에서 판단해 넣어야 합니다.",
        ],
        "rules_as_of": RULES_AS_OF,
        "disclaimer": DISCLAIMER,
    }


# ---------------------------------------------------------------------------
# 3. 차임·보증금 증액 상한
# ---------------------------------------------------------------------------
def rent_increase_cap(
    lease_kind: str,
    current_deposit: int,
    current_monthly_rent: int,
    months_since_last_increase: int | None = None,
    commercial_within_threshold: bool = True,
) -> dict:
    """주택: 주택임대차보호법 제7조, 시행령 제8조 / 상가: 상가임대차법 제11조, 시행령 제4조."""
    if lease_kind not in ("housing", "commercial"):
        raise InputError("lease_kind must be 'housing' or 'commercial'")
    dep = _nonneg("current_deposit", current_deposit)
    rent = _nonneg("current_monthly_rent", current_monthly_rent)
    notes: list[str] = []
    if lease_kind == "commercial" and not commercial_within_threshold:
        return {
            "cap_applies": False,
            "legal_basis": "상가건물 임대차보호법 제2조 제1항, 제10조의2",
            "notes": [
                "환산보증금 기준을 넘는 상가 임대차는 5% 상한이 적용되지 않습니다.",
                "다만 계약갱신 시 조세·공과금, 주변 시세 등을 고려한 차임 증감청구는 가능합니다(법 제10조의2).",
            ],
            "rules_as_of": RULES_AS_OF,
            "disclaimer": DISCLAIMER,
        }
    blocked = months_since_last_increase is not None and months_since_last_increase < 12
    if blocked:
        notes.append("직전 증액(또는 계약) 후 1년이 지나지 않아 증액을 청구할 수 없습니다.")
    notes.append("상한은 약정 차임이나 보증금의 20분의 1(5%)입니다. 합의로 이보다 낮게 정할 수 있습니다.")
    if lease_kind == "housing":
        notes.append("주택은 특별시·광역시 등이 조례로 5% 범위에서 더 낮은 상한을 정할 수 있습니다.")
        notes.append("신규 계약에는 적용되지 않고, 존속 중 증액청구와 계약갱신요구권 행사 시 적용됩니다.")
        basis = "주택임대차보호법 제7조, 제7조 제2항, 시행령 제8조"
    else:
        basis = "상가건물 임대차보호법 제11조, 시행령 제4조"
    return {
        "cap_applies": True,
        "increase_allowed_now": not blocked,
        "max_new_deposit": dep if blocked else dep + dep * 5 // 100,
        "max_new_monthly_rent": rent if blocked else rent + rent * 5 // 100,
        "cap_pct": 5,
        "legal_basis": basis,
        "notes": notes,
        "rules_as_of": RULES_AS_OF,
        "disclaimer": DISCLAIMER,
    }


# ---------------------------------------------------------------------------
# 4. 보증금 → 월차임 전환 산정률 상한
# ---------------------------------------------------------------------------
def conversion_rate_cap(lease_kind: str, base_rate_pct: float | None = None) -> dict:
    """주택: min(연 10%, 기준금리+2%p) — 법 제7조의2, 시행령 제9조
    상가: min(연 12%, 기준금리×4.5) — 법 제12조, 시행령 제5조"""
    if lease_kind not in ("housing", "commercial"):
        raise InputError("lease_kind must be 'housing' or 'commercial'")
    user_rate = base_rate_pct is not None
    br = DEFAULT_BASE_RATE_PCT if base_rate_pct is None else float(base_rate_pct)
    if not (0 <= br <= 20):
        raise InputError("base_rate_pct looks wrong (0~20)")
    if lease_kind == "housing":
        rate = min(10.0, br + 2.0)
        formula = f"min(10%, 기준금리 {br}% + 2%p)"
        basis = "주택임대차보호법 제7조의2, 시행령 제9조"
    else:
        rate = min(12.0, br * 4.5)
        formula = f"min(12%, 기준금리 {br}% × 4.5)"
        basis = "상가건물 임대차보호법 제12조, 시행령 제5조"
    notes = []
    if not user_rate:
        notes.append(
            f"기준금리는 서버 기본값 {DEFAULT_BASE_RATE_PCT}%({DEFAULT_BASE_RATE_AS_OF} 기준)를 썼습니다. "
            "계약일의 한국은행 기준금리를 base_rate_pct로 넣는 것이 정확합니다."
        )
    notes.append("계약 존속 중 또는 갱신 시 보증금을 월세로 바꿀 때의 상한입니다. 신규 계약 조건에는 일반적으로 적용되지 않습니다.")
    return {
        "cap_rate_pct": round(rate, 4),
        "formula": formula,
        "base_rate_pct_used": br,
        "base_rate_source": "caller" if user_rate else f"server default as of {DEFAULT_BASE_RATE_AS_OF}",
        "legal_basis": basis,
        "notes": notes,
        "rules_as_of": RULES_AS_OF,
        "disclaimer": DISCLAIMER,
    }


def deposit_to_rent(lease_kind: str, deposit_to_convert: int, base_rate_pct: float | None = None) -> dict:
    amt = _nonneg("deposit_to_convert", deposit_to_convert)
    cap = conversion_rate_cap(lease_kind, base_rate_pct)
    monthly = int(amt * cap["cap_rate_pct"] / 100 / 12)
    cap.update({
        "deposit_to_convert": amt,
        "max_monthly_rent_from_conversion": monthly,
        "calculation": f"{amt:,}원 × {cap['cap_rate_pct']}% ÷ 12",
    })
    return cap


# ---------------------------------------------------------------------------
# 5. 계약갱신 요구·통지 기간
# ---------------------------------------------------------------------------
def _parse(d: str, name: str) -> date:
    try:
        return date.fromisoformat(d)
    except Exception as e:  # noqa: BLE001
        raise InputError(f"{name} must be YYYY-MM-DD") from e


def _add_months(d: date, months: int) -> date:
    m = d.month - 1 + months
    y = d.year + m // 12
    m = m % 12 + 1
    day = min(d.day, calendar.monthrange(y, m)[1])
    return date(y, m, day)


def renewal_window(
    lease_kind: str,
    contract_end_date: str,
    first_contract_start_date: str | None = None,
    today: str | None = None,
) -> dict:
    if lease_kind not in ("housing", "commercial"):
        raise InputError("lease_kind must be 'housing' or 'commercial'")
    end = _parse(contract_end_date, "contract_end_date")
    now = _parse(today, "today") if today else date.today()
    start = _add_months(end, -6)
    if lease_kind == "housing":
        stop = _add_months(end, -2)
        basis = "주택임대차보호법 제6조 제1항, 제6조의3 제1항"
        notes = [
            "임차인의 갱신요구와 임대인의 갱신거절·조건변경 통지 모두 만료 6개월 전부터 2개월 전까지입니다.",
            "계약갱신요구권은 1회 행사할 수 있고 갱신 기간은 2년으로 봅니다(법 제6조의3 제2항).",
            "기간 내 아무 통지가 없으면 묵시적 갱신(법 제6조)이 될 수 있습니다.",
        ]
    else:
        stop = _add_months(end, -1)
        basis = "상가건물 임대차보호법 제10조 제1항·제2항·제4항"
        notes = [
            "임차인의 갱신요구는 만료 6개월 전부터 1개월 전까지입니다.",
            "갱신요구권은 최초 임대차기간을 포함한 전체 기간 10년을 넘지 않는 범위에서 행사할 수 있습니다.",
            "임대인이 이 기간에 갱신거절·조건변경 통지를 하지 않으면 묵시적 갱신(1년)이 될 수 있습니다(법 제10조 제4항).",
        ]
    notes.append("기간 경계일은 해석 여지가 있으니 실무에서는 며칠 여유를 두고 내용증명 등 서면으로 통지하세요.")

    result = {
        "window_start": start.isoformat(),
        "window_end": stop.isoformat(),
        "today": now.isoformat(),
        "status": "before_window" if now < start else ("open" if now <= stop else "closed"),
        "legal_basis": basis,
        "notes": notes,
        "rules_as_of": RULES_AS_OF,
        "disclaimer": DISCLAIMER,
    }
    if lease_kind == "commercial" and first_contract_start_date:
        first = _parse(first_contract_start_date, "first_contract_start_date")
        ten = _add_months(first, 120)
        result["ten_year_limit_date"] = ten.isoformat()
        result["renewal_right_remaining"] = end < ten
        if end >= ten:
            notes.append("전체 임대차기간이 10년에 도달해 갱신요구권은 더 이상 행사할 수 없습니다. 권리금 회수기회 보호는 별개로 적용될 수 있습니다.")
    return result


# ---------------------------------------------------------------------------
# 6. 상가 권리금 회수기회 보호기간 (법 제10조의4, 제10조의5)
# ---------------------------------------------------------------------------
def _add_years(d: date, years: int) -> date:
    return _add_months(d, 12 * years)


def premium_recovery_period(
    lease_end_date: str,
    actual_termination_date: str | None = None,
    today: str | None = None,
) -> dict:
    """상가 임차인의 권리금 회수기회 보호기간과 손해배상청구 소멸시효 기한."""
    end = _parse(lease_end_date, "lease_end_date")
    term = _parse(actual_termination_date, "actual_termination_date") if actual_termination_date else end
    now = _parse(today, "today") if today else date.today()
    start = _add_months(end, -6)
    stop = min(end, term)
    # 민법 제157조 초일 불산입 → 종료일 다음날부터 3년, 만료일은 3년 뒤 같은 날짜
    claim_deadline = _add_years(term, 3)
    notes = [
        "임대인은 임대차기간이 끝나기 6개월 전부터 임대차 종료 시까지 임차인이 주선한 신규임차인으로부터 "
        "권리금을 받는 것을 방해해서는 안 됩니다(법 제10조의4 제1항).",
        "방해행위: 신규임차인에게 권리금 요구·수수, 권리금 지급 방해, 현저히 고액의 차임·보증금 요구, "
        "그 밖에 정당한 사유 없이 신규임차인과의 계약 체결 거절(같은 항 제1호~제4호).",
        "임차인에게 법 제10조 제1항 각 호의 갱신거절 사유(3기 차임 연체 등)가 있으면 보호되지 않습니다(같은 항 단서).",
        "정당한 거절 사유 예: 신규임차인의 보증금·차임 지급 자력 부족, 의무 위반 우려, "
        "임대차 목적물을 1년 6개월 이상 영리목적으로 사용하지 않은 경우 등(법 제10조의4 제2항).",
        "손해배상액은 신규임차인이 지급하기로 한 권리금과 임대차 종료 당시 권리금 중 낮은 금액을 넘지 못합니다(같은 조 제3항).",
        "손해배상청구권은 임대차가 종료한 날부터 3년 안에 행사해야 합니다(같은 조 제4항). "
        "기한은 초일 불산입(민법 제157조) 기준으로 계산했으니 여유를 두세요.",
        "전체 임대차기간 10년이 지나 갱신요구권이 없어도 권리금 회수기회는 보호된다는 것이 대법원 판례입니다(대법원 2019. 5. 16. 선고 2017다225312, 225329 판결).",
        "적용 제외: 유통산업발전법상 대규모점포·준대규모점포의 일부(전통시장 제외), 국유·공유재산인 경우(법 제10조의5).",
        "환산보증금 기준을 넘는 임대차에도 적용됩니다(법 제2조 제3항).",
    ]
    if term < end:
        notes.append("실제 종료일이 약정 만료일보다 빨라 보호기간 끝을 실제 종료일로 잡았습니다. "
                     "중도 종료 사유에 따라 보호 여부가 달라질 수 있습니다.")
    if now < start:
        status = "before_period"
    elif now <= stop:
        status = "protected_now"
    elif now <= claim_deadline:
        status = "ended_claim_possible"
    else:
        status = "claim_time_barred"
    return {
        "protection_start": start.isoformat(),
        "protection_end": stop.isoformat(),
        "termination_date": term.isoformat(),
        "damages_claim_deadline": claim_deadline.isoformat(),
        "today": now.isoformat(),
        "status": status,
        "legal_basis": "상가건물 임대차보호법 제10조의4, 제10조의5, 제2조 제3항",
        "notes": notes,
        "rules_as_of": RULES_AS_OF,
        "disclaimer": DISCLAIMER,
    }


# ---------------------------------------------------------------------------
# 7. 상가 차임 3기 연체 판정 (법 제10조의8, 제10조 제1항 제1호, 제10조의4 제1항 단서)
# ---------------------------------------------------------------------------
def rent_arrears_check(
    monthly_rent: int,
    unpaid_rent_now: int,
    max_unpaid_rent_during_lease: int | None = None,
    unpaid_rent_at_notice: int | None = None,
) -> dict:
    """상가 차임 연체액이 3기분에 달하는지와 그 효과(해지·갱신거절·권리금 보호 제외)를 판정."""
    rent = _nonneg("monthly_rent", monthly_rent)
    if rent == 0:
        raise InputError("monthly_rent must be > 0")
    now = _nonneg("unpaid_rent_now", unpaid_rent_now)
    at_notice = None if unpaid_rent_at_notice is None else _nonneg("unpaid_rent_at_notice", unpaid_rent_at_notice)
    given_peak = None if max_unpaid_rent_during_lease is None else _nonneg(
        "max_unpaid_rent_during_lease", max_unpaid_rent_during_lease)
    peak = max(now, at_notice or 0, given_peak or 0)

    threshold = rent * 3
    ever = peak >= threshold
    notes = [
        "'3기'는 연속 3회 연체가 아니라 미납 차임 합계가 3개월분에 달하는지로 봅니다. 일부만 낸 달의 부족액도 합산합니다.",
        "환산보증금 기준을 넘는 상가 임대차에도 적용됩니다(법 제2조 제3항).",
        "2기 연체로 해지할 수 있다는 식으로 임차인에게 더 불리한 약정은 효력이 없습니다(법 제15조).",
    ]
    if at_notice is not None and at_notice >= threshold:
        status = "met_when_notice_given"
        notes.append(
            "해지권을 행사할 때 3기 이상 연체였다면, 해지 통지가 도달하기 전에 일부를 갚아 3기분 미만이 되어도 "
            "특별한 사정이 없는 한 해지권은 소멸하지 않습니다(대법원 2026. 6. 24. 선고 2024다320215 판결)."
        )
    elif now >= threshold:
        status = "met_now"
        notes.append("임대인은 계약을 해지할 수 있습니다. 자동으로 끝나는 것이 아니라 해지 의사표시가 임차인에게 도달해야 합니다.")
    elif ever:
        status = "met_before_but_below_now"
        notes.append(
            "과거에 3기분에 달했지만 지금은 미만입니다. 해지권 행사 전에 줄어든 경우 해지할 수 있는지는 다툼의 여지가 있어 "
            "전문가 확인이 필요합니다."
        )
    else:
        status = "not_met"
    if ever:
        notes.append(
            "임대차기간 중 한 번이라도 3기분에 달한 사실이 있으면, 나중에 갚았더라도 임대인은 갱신요구를 거절할 수 있습니다"
            "(법 제10조 제1항 제1호, 대법원 2021. 5. 13. 선고 2020다255429 판결)."
        )
        notes.append("같은 사유가 있으면 권리금 회수기회 보호도 적용되지 않습니다(법 제10조의4 제1항 단서).")
    notes += [
        "2020. 9. 29.부터 6개월간 연체한 차임은 이 판정에서 연체액으로 보지 않습니다(법 제10조의9). 그 금액은 빼고 입력하세요.",
        "관리비와 부가가치세는 빼고 순수 차임끼리 비교하세요. 이를 포함할지는 계약 내용에 따라 다툼이 있을 수 있습니다.",
        "기간 중 차임이 바뀌었거나 보증금 공제를 주장하는 경우에는 단순 계산과 결론이 다를 수 있습니다.",
    ]
    return {
        "monthly_rent": rent,
        "threshold_amount": threshold,
        "unpaid_rent_now": now,
        "unpaid_in_months": round(now / rent, 2),
        "remaining_until_threshold": max(0, threshold - now),
        "peak_unpaid_rent": peak,
        "termination_status": status,
        "renewal_refusal_ground": ever,
        "premium_protection_lost": ever,
        "legal_basis": "상가건물 임대차보호법 제10조의8, 제10조 제1항 제1호, 제10조의4 제1항 단서, 제10조의9, 제2조 제3항",
        "notes": notes,
        "rules_as_of": RULES_AS_OF,
        "disclaimer": DISCLAIMER,
    }


# ---------------------------------------------------------------------------
# 8. 상가 소액임차인 최우선변제 (법 제14조, 시행령 제6조·제7조)
# ---------------------------------------------------------------------------
# 지역 구분이 환산보증금 적용범위(시행령 제2조)와 다르다: 부산·세종·파주·화성은 여기선 '그 밖의 지역'.
SMALL_TENANT_REGIONS = {
    "seoul": ("서울특별시", 65_000_000, 22_000_000),
    "overcrowding": ("수도권정비계획법상 과밀억제권역(서울 제외)", 55_000_000, 19_000_000),
    "metro_etc": (
        "광역시(과밀억제권역·군 지역 제외), 안산·용인·김포·광주(경기)시",
        38_000_000,
        13_000_000,
    ),
    "other": ("그 밖의 지역(부산·세종·파주·화성 포함)", 30_000_000, 10_000_000),
}


def commercial_small_tenant_priority(
    region: str,
    deposit: int,
    monthly_rent: int,
    building_value: int | None = None,
    other_small_tenants_priority_total: int | None = None,
) -> dict:
    """상가 소액임차인 해당 여부와 최우선변제 받을 수 있는 금액."""
    if region not in SMALL_TENANT_REGIONS:
        raise InputError(f"region must be one of {list(SMALL_TENANT_REGIONS)}")
    deposit = _nonneg("deposit", deposit)
    monthly_rent = _nonneg("monthly_rent", monthly_rent)
    bv = None if building_value is None else _nonneg("building_value", building_value)
    others = None if other_small_tenants_priority_total is None else _nonneg(
        "other_small_tenants_priority_total", other_small_tenants_priority_total)
    if others is not None and bv is None:
        raise InputError("other_small_tenants_priority_total requires building_value")

    label, limit, cap = SMALL_TENANT_REGIONS[region]
    converted = deposit + monthly_rent * 100
    eligible = converted <= limit
    notes = [
        "소액 해당 여부는 환산보증금(보증금 + 월차임×100)으로 판단합니다(법 제14조 제3항, 제2조 제2항).",
        "지역 구분이 환산보증금 적용범위와 다릅니다. 부산·세종·파주·화성은 여기서는 '그 밖의 지역'입니다.",
    ]
    amount = 0
    half_cap_applied = False
    prorated = False
    if eligible:
        amount = min(deposit, cap)
        notes.append("최우선변제액은 실제 보증금 중 지역별 일정액까지입니다. 월차임 환산분은 돌려받는 돈이 아닙니다.")
        if bv is not None:
            half = bv // 2
            if amount > half:
                amount, half_cap_applied = half, True
            if others is not None and amount + others > half:
                amount = (amount * half) // (amount + others)
                prorated = True
            notes.append(
                "최우선변제 총액은 상가건물(대지 포함) 가액의 2분의 1을 넘지 못하며, 여러 소액임차인의 합계가 넘으면 "
                "각자의 일정액 비율로 나눕니다(시행령 제7조 제1항~제3항). 여기서 가액은 배당할 매각대금으로 넣으세요."
            )
        else:
            notes.append("건물가액을 넣지 않아 '건물가액의 2분의 1 한도'와 여러 임차인 안분은 반영하지 않았습니다.")
    else:
        notes.append("소액임차인이 아니어도 확정일자를 받았다면 순위에 따른 우선변제는 받을 수 있습니다(법 제5조).")
    notes += [
        "경매개시결정 등기 전에 건물 인도와 사업자등록 신청을 마쳐야 하고, 배당요구 종기까지 유지·배당요구해야 합니다"
        "(법 제14조 제1항, 제3조 제1항).",
        "임차권등기명령이 된 건물에 그 뒤 임차한 사람은 최우선변제를 받지 못합니다(법 제6조 제6항).",
        "선순위 담보물권이 지금 기준이 시행되기 전에 설정됐다면 그 담보권자에 대해서는 당시의 낮은 기준이 적용될 수 있습니다. "
        "등기부의 담보물권 설정일을 확인하세요.",
    ]
    return {
        "region": label,
        "converted_deposit": converted,
        "small_tenant_deposit_limit": limit,
        "is_small_tenant": eligible,
        "priority_cap": cap,
        "priority_amount": amount,
        "half_building_value_cap_applied": half_cap_applied,
        "prorated_among_tenants": prorated,
        "legal_basis": "상가건물 임대차보호법 제14조, 제2조 제2항, 시행령 제6조·제7조",
        "notes": notes,
        "rules_as_of": RULES_AS_OF,
        "disclaimer": DISCLAIMER,
    }


# ---------------------------------------------------------------------------
# 9. 상가 임대차 기간 (법 제9조, 제10조 제1항~제5항, 제2조 제3항, 민법 제635조·제639조)
# ---------------------------------------------------------------------------
def commercial_lease_term(
    contract_start_date: str,
    agreed_term_months: int | None,
    region: str,
    deposit: int,
    monthly_rent: int,
    first_contract_start_date: str | None = None,
    tenant_claims_shorter_term: bool = False,
    today: str | None = None,
) -> dict:
    """상가 임대차의 법정 존속기간, 갱신 통지 기간, 10년 갱신요구권 한도, 묵시적 갱신 효과."""
    start = _parse(contract_start_date, "contract_start_date")
    first = _parse(first_contract_start_date, "first_contract_start_date") if first_contract_start_date else start
    if first > start:
        raise InputError("first_contract_start_date must be on or before contract_start_date")
    now = _parse(today, "today") if today else date.today()
    agreed = None if not agreed_term_months else int(agreed_term_months)
    if agreed is not None and agreed < 0:
        raise InputError("agreed_term_months must be >= 0 (0 or null = no fixed term)")
    cov = commercial_converted_deposit(region, deposit, monthly_rent)
    within = cov["within_threshold"]

    notes: list[str] = []
    basis = ["상가건물 임대차보호법 제2조 제3항", "제10조 제1항~제3항"]
    if within:
        basis += ["제9조", "제10조 제4항·제5항"]
        if agreed is None:
            term_months, term_rule = 12, "no_fixed_term_deemed_1_year"
            notes.append("기간을 정하지 않은 임대차는 기간을 1년으로 봅니다(법 제9조 제1항).")
        elif agreed < 12 and not tenant_claims_shorter_term:
            term_months, term_rule = 12, "short_term_extended_to_1_year"
            notes.append("1년 미만으로 정한 임대차는 기간을 1년으로 봅니다(법 제9조 제1항 본문). "
                         "다만 임차인은 약정한 짧은 기간이 유효하다고 주장할 수 있습니다(같은 항 단서) — "
                         "tenant_claims_shorter_term=true로 다시 계산해 보세요.")
        else:
            term_months, term_rule = agreed, ("tenant_chose_shorter_term" if agreed < 12 else "as_agreed")
            if agreed < 12:
                notes.append("임차인이 1년 미만 약정기간의 유효를 주장한 경우로 계산했습니다(법 제9조 제1항 단서). "
                             "임대인은 이를 주장할 수 없습니다.")
        implied = {
            "applies": True,
            "renewed_term_months": 12,
            "tenant_termination": "언제든지 해지 통고 가능, 임대인이 통고를 받은 날부터 3개월 뒤 효력(법 제10조 제5항)",
            "ten_year_limit_applies": False,
        }
        notes.append("임대인이 만료 6개월 전부터 1개월 전까지 갱신거절·조건변경 통지를 하지 않으면 같은 조건으로 "
                     "1년 갱신된 것으로 봅니다(법 제10조 제4항).")
        notes.append("묵시적 갱신에는 10년 한도(법 제10조 제2항)가 적용되지 않습니다"
                     "(대법원 2010. 6. 10. 선고 2009다64307 판결).")
    else:
        basis += ["민법 제635조", "민법 제639조"]
        if agreed is None:
            term_months, term_rule = None, "no_fixed_term_civil_code"
            notes.append("환산보증금 기준 초과라 법 제9조(최단 1년)가 적용되지 않습니다. 기간 정함이 없는 임대차로서 "
                         "당사자는 언제든 해지 통고할 수 있고, 임대인 통고는 6개월, 임차인 통고는 1개월 뒤 효력이 생깁니다(민법 제635조).")
        else:
            term_months, term_rule = agreed, "as_agreed_civil_code"
            notes.append("환산보증금 기준 초과라 법 제9조(최단 1년)가 적용되지 않고 약정기간대로 봅니다.")
        implied = {
            "applies": False,
            "civil_code_renewal": "만료 후 임차인이 계속 사용하고 임대인이 상당한 기간 내 이의하지 않으면 같은 조건의 "
                                  "기간 정함 없는 임대차로 갱신(민법 제639조). 해지 통고: 임대인 6개월, 임차인 1개월(민법 제635조).",
            "ten_year_limit_applies": False,
        }
        notes.append("기준 초과라도 갱신요구권(10년 한도)과 권리금 회수기회 보호는 적용됩니다(법 제2조 제3항).")

    ten_limit = _add_months(first, 120)
    last_day_by_request = date.fromordinal(ten_limit.toordinal() - 1)
    result = {
        "converted_deposit": cov["converted_deposit"],
        "within_threshold": within,
        "agreed_term_months": agreed,
        "legal_term_months": term_months,
        "term_rule": term_rule,
        "contract_start": start.isoformat(),
        "first_contract_start": first.isoformat(),
        "ten_year_limit_date": ten_limit.isoformat(),
        "last_end_date_by_renewal_request": last_day_by_request.isoformat(),
        "implied_renewal": implied,
        "today": now.isoformat(),
    }
    if term_months is not None:
        end = date.fromordinal(_add_months(start, term_months).toordinal() - 1)
        w_start, w_end = _add_months(end, -6), _add_months(end, -1)
        renewal_left = end < last_day_by_request
        if now < start:
            status = "before_start"
        elif now > end:
            status = "after_end"
        elif w_start <= now <= w_end:
            status = "renewal_notice_window_open"
        else:
            status = "in_term"
        result.update({
            "legal_end_date": end.isoformat(),
            "renewal_notice_window": {"start": w_start.isoformat(), "end": w_end.isoformat()},
            "renewal_right_remaining": renewal_left,
            "status": status,
        })
        notes.append("만료일은 시작일 포함 계산(예: 2027-01-01 시작 1년 → 2027-12-31 만료)입니다. 계약서 기재일이 다르면 계약서를 따르세요.")
        if renewal_left:
            notes.append(f"임차인은 위 통지 기간에 갱신을 요구할 수 있고, 요구권으로는 {last_day_by_request.isoformat()}까지 "
                         "이어갈 수 있습니다. 갱신된 임대차는 전 임대차와 같은 조건이며 차임·보증금은 5% 상한 안에서 조정 가능합니다(법 제10조 제3항, 제11조).")
        else:
            notes.append("전체 임대차기간 10년에 도달해 갱신요구권은 더 이상 없습니다. 권리금 회수기회 보호는 별개로 적용될 수 있습니다.")
    else:
        result["status"] = "no_fixed_term" if now >= start else "before_start"
    notes.append("임대차가 끝난 경우에도 임차인이 보증금을 돌려받을 때까지는 임대차 관계가 존속하는 것으로 봅니다(법 제9조 제2항)."
                 if within else "갱신요구권 행사 기간과 10년 한도는 korea_lease_renewal_window와 같은 기준입니다.")
    result.update({
        "legal_basis": ", ".join(basis),
        "notes": notes,
        "rules_as_of": RULES_AS_OF,
        "disclaimer": DISCLAIMER,
    })
    return result
