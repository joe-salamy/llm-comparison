from __future__ import annotations

import argparse
import asyncio
import csv
import subprocess
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import ModuleType

import pytest
from pytest import MonkeyPatch

import llm_comparison.model_matcher as model_matcher
import llm_comparison.update_opencode_go as updater

HEADERS = ["Model", "Input", "Output", "Cached Read", "Cached Write", "Usage"]
SCRAPED_AT = "2026-07-17T14:32:05Z"
SOURCE_ROWS = [
    ["Grok 4.5", "$2.00", "$6.00", "$0.50", "-", "$15"],
    ["GLM-5.2", "$1.40", "$4.40", "$0.26", "-", "$60"],
    ["GLM-5.1", "$1.40", "$4.40", "$0.26", "-", "$60"],
    ["GPT 5.6 Luna (≤ 272K tokens)", "$0.20", "$1.20", "$0.02", "$0.25", "$15"],
    ["GPT 5.6 Luna (> 272K tokens)", "$0.40", "$1.80", "$0.04", "$0.50", "$15"],
    ["Kimi K3", "$3.00", "$15.00", "$0.30", "-", "$15"],
    ["Kimi K2.7 Code", "$0.95", "$4.00", "$0.19", "-", "$60"],
    ["Kimi K2.6", "$0.95", "$4.00", "$0.16", "-", "$60"],
    ["MiMo V2.5", "$0.14", "$0.28", "$0.0028", "-", "$60"],
    ["MiMo V2.5 Pro", "$0.435", "$0.87", "$0.003625", "-", "$15"],
    ["MiniMax M3", "$0.30", "$1.20", "$0.06", "-", "$60"],
    ["MiniMax M2.7", "$0.30", "$1.20", "$0.06", "$0.375", "$60"],
    ["MiniMax M2.5", "$0.30", "$1.20", "$0.06", "$0.375", "$60"],
    ["Qwen3.7 Max", "$2.50", "$7.50", "$0.50", "$3.125", "$60"],
    ["Qwen3.7 Plus (≤ 256K tokens)", "$0.40", "$1.60", "$0.04", "$0.50", "$60"],
    ["Qwen3.7 Plus (> 256K tokens)", "$1.20", "$4.80", "$0.12", "$1.50", "$60"],
    ["Qwen3.6 Plus (≤ 256K tokens)", "$0.50", "$3.00", "$0.05", "$0.625", "$60"],
    ["Qwen3.6 Plus (> 256K tokens)", "$2.00", "$6.00", "$0.20", "$2.50", "$60"],
    ["DeepSeek V4 Pro", "$0.435", "$0.87", "$0.003625", "-", "$15"],
    ["DeepSeek V4 Flash", "$0.14", "$0.28", "$0.0028", "-", "$60"],
]
AA_ROWS = [
    {"model": "Grok 4.5 (high)", "artificial_analysis_intelligence_index": "60"},
    {"model": "GLM-5.2", "artificial_analysis_intelligence_index": "45"},
    {"model": "GLM-5.2 (max)", "artificial_analysis_intelligence_index": "50*"},
    {"model": "GLM-5.1", "artificial_analysis_intelligence_index": "41"},
    {"model": "GPT-5.6 Luna (max)", "artificial_analysis_intelligence_index": "51"},
    {"model": "GPT-5.6 Luna (xhigh)", "artificial_analysis_intelligence_index": "49"},
    {"model": "GLM-5.1", "artificial_analysis_intelligence_index": "44"},
    {"model": "Kimi K3 (max)", "artificial_analysis_intelligence_index": "57"},
    {"model": "Kimi K3 (low)", "artificial_analysis_intelligence_index": "47"},
    {"model": "Kimi K2.7 Code", "artificial_analysis_intelligence_index": "38"},
    {"model": "Kimi K2.6", "artificial_analysis_intelligence_index": "36"},
    {"model": "Kimi K2.6", "artificial_analysis_intelligence_index": "39"},
    {"model": "MiMo-V2.5", "artificial_analysis_intelligence_index": "20"},
    {"model": "MiMo-V2.5-Pro", "artificial_analysis_intelligence_index": "31"},
    {"model": "MiMo-V2.5-Pro", "artificial_analysis_intelligence_index": "33"},
    {"model": "MiniMax-M3", "artificial_analysis_intelligence_index": "35"},
    {"model": "MiniMax-M2.7", "artificial_analysis_intelligence_index": "30"},
    {"model": "Qwen3.7 Max", "artificial_analysis_intelligence_index": "52"},
    {"model": "Qwen3.7 Plus", "artificial_analysis_intelligence_index": "42"},
    {"model": "Qwen3.6 Plus", "artificial_analysis_intelligence_index": "40"},
    {"model": "DeepSeek V4 Pro", "artificial_analysis_intelligence_index": "35"},
    {"model": "DeepSeek V4 Pro (high)", "artificial_analysis_intelligence_index": "37"},
    {"model": "DeepSeek V4 Pro (max)", "artificial_analysis_intelligence_index": "39"},
    {"model": "DeepSeek V4 Flash", "artificial_analysis_intelligence_index": "38"},
    {
        "model": "DeepSeek V4 Flash (max)",
        "artificial_analysis_intelligence_index": "40",
    },
    {
        "model": "DeepSeek V4 Flash 0731 (max)",
        "artificial_analysis_intelligence_index": "50",
    },
]


def output_rows() -> list[dict[str, str]]:
    return updater.build_output_rows(
        HEADERS, SOURCE_ROWS, AA_ROWS, scraped_at=SCRAPED_AT
    )


def by_model(rows: list[dict[str, str]], model: str) -> dict[str, str]:
    return next(row for row in rows if row["model"] == model)


def test_exact_table_collapses_tiered_rows_and_calculates_examples() -> None:
    rows = output_rows()
    assert len(rows) == 17
    assert [row["model"] for row in rows[:5]] == [
        "Grok 4.5",
        "GLM-5.2",
        "GLM-5.1",
        "GPT 5.6 Luna",
        "Kimi K3",
    ]
    assert by_model(rows, "Kimi K3")["opencode_go_blended_usd_per_1m_tokens"] == "2.31"
    kimi = by_model(rows, "Kimi K3")
    assert kimi["artificial_analysis_model"] == "Kimi K3 (max)"
    assert kimi["artificial_analysis_intelligence_index"] == "57"
    assert float(kimi["value_score"]) == pytest.approx(65.1247927916)
    assert kimi["opencode_go_effective_usd_per_1m_tokens"] == "0.154"

    flash = by_model(rows, "DeepSeek V4 Flash")
    assert flash["artificial_analysis_model"] == "DeepSeek V4 Flash 0731 (max)"
    assert flash["artificial_analysis_intelligence_index"] == "50"
    assert flash["opencode_go_blended_usd_per_1m_tokens"] == "0.05796"
    assert float(flash["value_score"]) == pytest.approx(80.1502287358)
    assert flash["opencode_go_effective_usd_per_1m_tokens"] == "0.000966"

    luna = by_model(rows, "GPT 5.6 Luna")
    assert luna["long_context_threshold_tokens"] == "272000"
    assert luna["artificial_analysis_model"] == "GPT-5.6 Luna (max)"
    assert luna["artificial_analysis_intelligence_index"] == "51"
    assert luna["opencode_go_blended_usd_per_1m_tokens"] == "0.174"
    assert luna["long_context_blended_usd_per_1m_tokens"] == "0.288"
    assert luna["opencode_go_effective_usd_per_1m_tokens"] == "0.0116"
    assert luna["long_context_effective_usd_per_1m_tokens"] == "0.0192"

    qwen = by_model(rows, "Qwen3.7 Plus")
    assert qwen["long_context_threshold_tokens"] == "256000"
    assert qwen["opencode_go_blended_usd_per_1m_tokens"] == "0.268"
    assert qwen["long_context_blended_usd_per_1m_tokens"] == "0.804"
    assert qwen["opencode_go_effective_usd_per_1m_tokens"] == "0.004466666666666666666666666667"
    assert qwen["long_context_effective_usd_per_1m_tokens"] == "0.0134"

def test_unranked_model_and_alias_selection_are_strict() -> None:
    rows = output_rows()
    minimax = by_model(rows, "MiniMax M2.5")
    assert minimax["artificial_analysis_model"] == ""
    assert minimax["artificial_analysis_intelligence_index"] == ""
    assert minimax["value_score"] == ""
    assert by_model(rows, "MiMo V2.5")["artificial_analysis_intelligence_index"] == "20"
    assert (
        by_model(rows, "MiMo V2.5 Pro")["artificial_analysis_intelligence_index"]
        == "33"
    )
    assert by_model(rows, "GLM-5.2")["artificial_analysis_model"] == "GLM-5.2 (max)"
    assert by_model(rows, "GLM-5.1")["artificial_analysis_intelligence_index"] == "44"


def test_equal_index_tie_uses_alias_then_csv_order() -> None:
    rows = [
        {"model": "DeepSeek V4 Pro", "artificial_analysis_intelligence_index": "40"},
        {
            "model": "DeepSeek V4 Pro (high)",
            "artificial_analysis_intelligence_index": "40",
        },
        {
            "model": "DeepSeek V4 Pro (max)",
            "artificial_analysis_intelligence_index": "40",
        },
        {
            "model": "DeepSeek V4 Pro (max)",
            "artificial_analysis_intelligence_index": "40",
        },
    ]
    assert updater.select_aa_candidate("DeepSeek V4 Pro", rows) == (
        "DeepSeek V4 Pro (max)",
        Decimal("40"),
    )


def test_usage_does_not_change_blend_value_or_rank() -> None:
    rows = output_rows()
    changed_source = [row.copy() for row in SOURCE_ROWS]
    changed_source[-1][-1] = "$999"
    changed = updater.build_output_rows(
        HEADERS, changed_source, AA_ROWS, scraped_at=SCRAPED_AT
    )
    # Blended price must not change when only quota (Usage) changes.
    assert by_model(rows, "DeepSeek V4 Flash")[
        "opencode_go_blended_usd_per_1m_tokens"
    ] == by_model(changed, "DeepSeek V4 Flash")[
        "opencode_go_blended_usd_per_1m_tokens"
    ]
    # Effective price and value_score must change with quota.
    assert by_model(rows, "DeepSeek V4 Flash")[
        "opencode_go_effective_usd_per_1m_tokens"
    ] != by_model(changed, "DeepSeek V4 Flash")[
        "opencode_go_effective_usd_per_1m_tokens"
    ]
    original_scores = sorted(
        ((row["model"], row["value_score"]) for row in rows),
        key=lambda item: item[1],
    )
    changed_scores = sorted(
        ((row["model"], row["value_score"]) for row in changed),
        key=lambda item: item[1],
    )
    assert original_scores != changed_scores


def test_quota_adjusted_effective_price_is_blended_divided_by_quota() -> None:
    rows = output_rows()
    for row in rows:
        blended = row["opencode_go_blended_usd_per_1m_tokens"]
        effective = row["opencode_go_effective_usd_per_1m_tokens"]
        quota = row["monthly_usage_usd"]
        if not blended or blended == "0" or not quota:
            assert effective == ""
            continue
        expected = Decimal(blended) / Decimal(quota)
        assert Decimal(effective) == expected
        if row["long_context_blended_usd_per_1m_tokens"]:
            long_blended = row["long_context_blended_usd_per_1m_tokens"]
            long_effective = row["long_context_effective_usd_per_1m_tokens"]
            assert Decimal(long_effective) == Decimal(long_blended) / Decimal(quota)



@pytest.mark.parametrize(
    ("intelligence", "price", "expected"),
    [
        (Decimal("50"), Decimal("1"), Decimal("50")),
        (Decimal("50"), Decimal("10"), Decimal("40")),
        (Decimal("50"), Decimal("0.1"), Decimal("60")),
        (Decimal("0"), Decimal("1"), Decimal("0")),
    ],
)
def test_cost_adjusted_intelligence_logarithmic_anchors(
    intelligence: Decimal, price: Decimal, expected: Decimal
) -> None:
    assert updater.cost_adjusted_intelligence(intelligence, price) == expected


def test_cost_adjusted_intelligence_has_balanced_exchange_rate() -> None:
    assert updater.cost_adjusted_intelligence(
        Decimal("50"), Decimal("1")
    ) == updater.cost_adjusted_intelligence(Decimal("60"), Decimal("10"))


@pytest.mark.parametrize(
    "intelligence", [Decimal("-1"), Decimal("NaN"), Decimal("Infinity")]
)
def test_invalid_intelligence_is_rejected(intelligence: Decimal) -> None:
    with pytest.raises(
        RuntimeError,
        match="OpenCode Go intelligence must be finite and non-negative",
    ):
        updater.cost_adjusted_intelligence(intelligence, Decimal("1"))


def test_metric_does_not_reward_low_intelligence_for_low_price() -> None:
    kimi_k3 = updater.cost_adjusted_intelligence(Decimal("57"), Decimal("2.31"))
    mimo_v25 = updater.cost_adjusted_intelligence(
        Decimal("37"), Decimal("0.05796")
    )
    assert kimi_k3 > mimo_v25


@pytest.mark.parametrize(
    ("field", "delta", "expected"),
    [
        ("cache", Decimal("1"), Decimal("0.7")),
        ("input", Decimal("1"), Decimal("0.2")),
        ("output", Decimal("1"), Decimal("0.1")),
    ],
)
def test_blend_uses_exact_721_coefficients(
    field: str, delta: Decimal, expected: Decimal
) -> None:
    prices = {"cache": Decimal("1"), "input": Decimal("1"), "output": Decimal("1")}
    baseline = updater.blended_price(prices["cache"], prices["input"], prices["output"])
    prices[field] += delta
    changed = updater.blended_price(prices["cache"], prices["input"], prices["output"])
    assert changed - baseline == expected


@pytest.mark.parametrize("value", [Decimal("0"), Decimal("NaN"), Decimal("Infinity")])
def test_invalid_blended_prices_are_rejected(value: Decimal) -> None:
    with pytest.raises(RuntimeError, match="finite and greater than zero"):
        updater.blended_price(value, Decimal("0"), Decimal("0"))


@pytest.mark.parametrize("value", ["1.00", "$nan", "$-1", "$1x", ""])
def test_malformed_required_currency_is_rejected(value: str) -> None:
    rows = [row.copy() for row in SOURCE_ROWS]
    rows[0][1] = value
    with pytest.raises(RuntimeError, match="Input"):
        updater.parse_source_rows(HEADERS, rows)


def test_dash_pricing_parses_as_free_zero() -> None:
    rows = [row.copy() for row in SOURCE_ROWS]
    rows[0][1] = "-"
    rows[0][2] = "-"
    rows[0][3] = "-"
    parsed = updater.parse_source_rows(HEADERS, rows)
    assert parsed[0]["input_price"] == Decimal(0)
    assert parsed[0]["output_price"] == Decimal(0)
    assert parsed[0]["cache_read_price"] == Decimal(0)
    # Usage dash means blank (free, no dollar limit)
    rows[0][5] = "-"
    parsed = updater.parse_source_rows(HEADERS, rows)
    assert parsed[0]["monthly_usage"] is None
def test_blank_cached_write_cells_parse_as_none() -> None:
    parsed = updater.parse_source_rows(HEADERS, SOURCE_ROWS)
    assert parsed[0]["cache_write_price"] is None
    rows = [row.copy() for row in SOURCE_ROWS]
    rows[0][4] = ""
    assert updater.parse_source_rows(HEADERS, rows)[0]["cache_write_price"] is None

@pytest.mark.parametrize("missing_index", [0, 1, 2, 3, 5])
def test_missing_required_source_cells_fail(missing_index: int) -> None:
    rows = [row.copy() for row in SOURCE_ROWS]
    rows[0][missing_index] = ""
    with pytest.raises(RuntimeError):
        updater.parse_source_rows(HEADERS, rows)


def test_duplicate_source_label_and_missing_tier_fail() -> None:
    duplicates = [row.copy() for row in SOURCE_ROWS]
    duplicates.append(SOURCE_ROWS[0].copy())
    with pytest.raises(RuntimeError, match="Duplicate OpenCode Go source label"):
        updater.parse_source_rows(HEADERS, duplicates)

    missing_tier = SOURCE_ROWS[:-5] + SOURCE_ROWS[-4:]
    with pytest.raises(RuntimeError, match="requires both pricing tiers"):
        updater.collapse_price_rows(updater.parse_source_rows(HEADERS, missing_tier))


def test_new_tiered_model_is_collapsed_without_an_allowlist() -> None:
    rows = [row.copy() for row in SOURCE_ROWS]
    rows[0:0] = [
        ["Future Model (≤ 128K tokens)", "$1", "$2", "$0.5", "-", "$60"],
        ["Future Model (> 128K tokens)", "$2", "$4", "$1", "-", "$60"],
    ]
    future = by_model(
        updater.collapse_price_rows(updater.parse_source_rows(HEADERS, rows)),
        "Future Model",
    )
    assert future["long_context_threshold_tokens"] == "128000"
    assert future["input_price_usd_per_1m_tokens"] == "1"
    assert future["long_context_input_price_usd_per_1m_tokens"] == "2"


def test_malformed_or_unpaired_tiered_source_labels_fail() -> None:
    malformed = [row.copy() for row in SOURCE_ROWS]
    malformed.insert(
        0, ["Future Model (up to 128K tokens)", "$1", "$2", "$0.5", "-", "$60"]
    )
    with pytest.raises(RuntimeError, match="Unrecognized OpenCode Go tiered"):
        updater.parse_source_rows(HEADERS, malformed)

    unpaired = [row.copy() for row in SOURCE_ROWS]
    unpaired.insert(
        0, ["Future Model (≤ 128K tokens)", "$1", "$2", "$0.5", "-", "$60"]
    )
    with pytest.raises(RuntimeError, match="requires both pricing tiers"):
        updater.collapse_price_rows(updater.parse_source_rows(HEADERS, unpaired))


def test_required_aa_headers_are_validated(tmp_path: Path) -> None:
    path = tmp_path / "results.csv"
    path.write_text("model,other\nA,1\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="artificial_analysis_intelligence_index"):
        updater.read_aa_rows(path)


def test_csv_columns_and_order_are_deterministic(tmp_path: Path) -> None:
    path = tmp_path / "opencode_go.csv"
    updater.write_csv(output_rows(), path)
    with path.open(newline="", encoding="utf-8") as input_file:
        reader = csv.DictReader(input_file)
        csv_rows = list(reader)
        assert reader.fieldnames == updater.CSV_COLUMNS
        assert reader.fieldnames[-1] == "scraped_at"
        assert [row["model"] for row in csv_rows] == [
            row["model"] for row in output_rows()
        ]
        assert {row["scraped_at"] for row in csv_rows} == {SCRAPED_AT}


def test_default_paths_resolve_from_repository_root() -> None:
    args = updater.parse_args([])
    assert args.url == "https://opencode.ai/console/go"
    assert args.csv == updater.PROJECT_ROOT / "data/opencode_go.csv"
    assert args.aa_csv == updater.PROJECT_ROOT / "data/results.csv"


@pytest.mark.parametrize("option", ["--skip-publish", "--publish-script"])
def test_publication_options_are_rejected(option: str) -> None:
    with pytest.raises(SystemExit):
        updater.parse_args([option])


@pytest.mark.parametrize(
    "value",
    [
        "",
        "2026-07-17",
        "2026-7-17T14:32:05Z",
        "2026-07-17T14:32:05+00:00",
        "2026-02-30T14:32:05Z",
    ],
)
def test_validate_scraped_at_rejects_noncanonical_or_invalid_values(value: str) -> None:
    with pytest.raises(ValueError):
        updater.validate_scraped_at(value)


def test_build_output_rows_applies_one_scrape_timestamp_to_every_row() -> None:
    rows = output_rows()

    assert updater.validate_scraped_at(SCRAPED_AT) == SCRAPED_AT
    assert {row["scraped_at"] for row in rows} == {SCRAPED_AT}


def test_async_main_writes_only_after_validation(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    aa_path = tmp_path / "results.csv"
    with aa_path.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(
            output_file, fieldnames=["model", "artificial_analysis_intelligence_index"]
        )
        writer.writeheader()
        writer.writerows(AA_ROWS)
    csv_path = tmp_path / "opencode_go.csv"
    calls: list[str] = []

    async def fake_scrape(
        url: str, *, timeout_ms: int, headed: bool
    ) -> tuple[list[str], list[list[str]]]:
        calls.append("scrape")
        return HEADERS, SOURCE_ROWS

    original_write = updater.write_csv

    def fake_write(rows: list[dict[str, str]], path: Path) -> None:
        calls.append("write")
        original_write(rows, path)

    def fake_current_scraped_at() -> str:
        calls.append("clock")
        return SCRAPED_AT


    monkeypatch.setattr(updater, "scrape_table", fake_scrape)
    monkeypatch.setattr(updater, "current_scraped_at", fake_current_scraped_at)
    monkeypatch.setattr(updater, "write_csv", fake_write)
    args = argparse.Namespace(
        url="example",
        csv=csv_path,
        aa_csv=aa_path,
        matches_json=tmp_path / "model_matches.json",
        llm_command="omp",
        llm_match=False,
        headed=False,
        timeout_ms=1,
    )
    asyncio.run(updater.async_main(args))
    assert calls == ["scrape", "clock", "write"]
    assert len(updater.read_aa_rows(csv_path)) == 17


def test_failed_join_preserves_existing_output(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    output = tmp_path / "opencode_go.csv"
    output.write_text("old data\n", encoding="utf-8")
    aa_path = tmp_path / "bad.csv"
    aa_path.write_text("model,wrong\nA,1\n", encoding="utf-8")

    async def fake_scrape(
        url: str, *, timeout_ms: int, headed: bool
    ) -> tuple[list[str], list[list[str]]]:
        return HEADERS, SOURCE_ROWS

    monkeypatch.setattr(updater, "scrape_table", fake_scrape)
    args = argparse.Namespace(
        url="example",
        csv=output,
        aa_csv=aa_path,
        matches_json=tmp_path / "model_matches.json",
        llm_command="omp",
        llm_match=False,
        headed=False,
        timeout_ms=1,
    )
    with pytest.raises(RuntimeError):
        asyncio.run(updater.async_main(args))
    assert output.read_text(encoding="utf-8") == "old data\n"

def test_invalid_scraped_at_preserves_existing_output(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    output = tmp_path / "opencode_go.csv"
    output.write_text("old data\n", encoding="utf-8")
    aa_path = tmp_path / "results.csv"
    aa_path.write_text(
        "model,artificial_analysis_intelligence_index\nA,1\n", encoding="utf-8"
    )

    async def fake_scrape(
        url: str, *, timeout_ms: int, headed: bool
    ) -> tuple[list[str], list[list[str]]]:
        return HEADERS, SOURCE_ROWS

    monkeypatch.setattr(updater, "scrape_table", fake_scrape)
    monkeypatch.setattr(updater, "current_scraped_at", lambda: "invalid")
    args = argparse.Namespace(
        url="example",
        csv=output,
        aa_csv=aa_path,
        matches_json=tmp_path / "model_matches.json",
        llm_command="omp",
        llm_match=False,
        headed=False,
        timeout_ms=1,
    )

    with pytest.raises(ValueError):
        asyncio.run(updater.async_main(args))

    assert output.read_text(encoding="utf-8") == "old data\n"



def test_direct_script_help_execution() -> None:
    result = subprocess.run(
        [sys.executable, "src/llm_comparison/update_opencode_go.py", "--help"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert "Update OpenCode Go pricing and value data." in result.stdout


def test_scrape_table_translates_missing_table_timeout_and_closes_browser(
    monkeypatch: MonkeyPatch,
) -> None:
    class SourceTimeoutError(Exception):
        pass

    class FakeLocator:
        @property
        def first(self) -> FakeLocator:
            return self

        async def wait_for(self, *, state: str, timeout: int) -> None:
            raise SourceTimeoutError

    class FakePage:
        async def goto(self, url: str, *, wait_until: str, timeout: int) -> None:
            return None

        def locator(self, selector: str) -> FakeLocator:
            return FakeLocator()

    class FakeBrowser:
        def __init__(self) -> None:
            self.closed = False

        async def new_page(self) -> FakePage:
            return FakePage()

        async def close(self) -> None:
            self.closed = True

    browser = FakeBrowser()

    class FakeChromium:
        async def launch(self, *, headless: bool) -> FakeBrowser:
            return browser

    class FakePlaywright:
        chromium = FakeChromium()

    class FakeContext:
        async def __aenter__(self) -> FakePlaywright:
            return FakePlaywright()

        async def __aexit__(self, *args: object) -> None:
            return None

    async_api = ModuleType("playwright.async_api")
    async_api.TimeoutError = SourceTimeoutError
    async_api.async_playwright = FakeContext
    monkeypatch.setitem(sys.modules, "playwright.async_api", async_api)

    with pytest.raises(RuntimeError, match="Could not find the OpenCode Go pricing"):
        asyncio.run(
            updater.scrape_table("https://example.test", timeout_ms=1, headed=False)
        )
    assert browser.closed


def test_build_source_rows_merges_limits_with_price_variants() -> None:
    price_rows: list[updater.ConsolePriceRow] = [
        {
            "model": "Kimi K3",
            "annotation": "",
            "cells": ["$3.00", "$15.00", "$0.30", "$3.00"],
        },
        {
            "model": "Grok 4.7",
            "annotation": "",
            "cells": ["$2.00", "$6.00", "$0.50", ""],
        },
        {
            "model": "Grok 4.7",
            "annotation": "Over 200K tokens",
            "cells": ["$4.00", "$12.00", "$1.00", ""],
        },
        {
            "model": "DeepSeek V4 Pro",
            "annotation": "",
            "cells": ["$0.66", "$1.98", "$0.022", ""],
        },
        {
            "model": "DeepSeek V4 Pro",
            "annotation": "Peak hours, Weekdays 01:00-04:00, 06:00-10:00 UTC",
            "cells": ["$1.32", "$3.96", "$0.044", ""],
        },
        {
            "model": "Gemini 4 Argon",
            "annotation": "",
            "cells": ["$2.00", "$10.00", "$0.10", ""],
        },
        {
            "model": "Gemini 4 Argon",
            "annotation": "From Dec 1, 2026",
            "cells": ["$4.00", "$20.00", "$0.20", ""],
        },
        {
            "model": "Beam Free",
            "annotation": "",
            "cells": ["Free", "Free", "Free", ""],
        },
    ]
    limit_rows: list[updater.ConsoleLimitRow] = [
        {"model": "Kimi K3", "quota": "Go: $15; Go Plus: $60"},
        {"model": "Grok 4.7", "quota": "Go: $15; Go Plus: $60"},
        {"model": "DeepSeek V4 Pro", "quota": "Go: $15; Go Plus: $60"},
        {"model": "Gemini 4 Argon", "quota": "Go: $30; Go Plus: $120"},
        {"model": "Beam Free", "quota": "Go: \u221e; Go Plus: \u221e"},
    ]

    rows = updater.build_source_rows(
        price_rows, limit_rows, today=date(2026, 11, 17)
    )

    assert rows == [
        ["Kimi K3", "$3.00", "$15.00", "$0.30", "$3.00", "$15"],
        ["Grok 4.7 (≤ 200K tokens)", "$2.00", "$6.00", "$0.50", "", "$15"],
        ["Grok 4.7 (> 200K tokens)", "$4.00", "$12.00", "$1.00", "", "$15"],
        [
            "DeepSeek V4 Pro (Off-Peak)",
            "$0.66",
            "$1.98",
            "$0.022",
            "",
            "$15",
        ],
        ["DeepSeek V4 Pro (Peak)", "$1.32", "$3.96", "$0.044", "", "$15"],
        ["Gemini 4 Argon", "$2.00", "$10.00", "$0.10", "", "$30"],
        ["Beam Free", "Free", "Free", "Free", "", "-"],
    ]
    collapsed = updater.collapse_price_rows(
        updater.parse_source_rows(updater.SOURCE_HEADERS, rows)
    )
    by_model = {row["model"]: row for row in collapsed}
    assert by_model["Grok 4.7"]["long_context_threshold_tokens"] == "200000"
    assert by_model["Grok 4.7"]["long_context_input_price_usd_per_1m_tokens"] == "4"
    assert by_model["Gemini 4 Argon"]["input_price_usd_per_1m_tokens"] == "2"
    assert by_model["Beam Free"]["monthly_usage_usd"] == ""


def test_build_source_rows_rejects_unrecognized_annotations_and_missing_limits() -> None:
    base: updater.ConsolePriceRow = {
        "model": "Kimi K3",
        "annotation": "",
        "cells": ["$3.00", "$15.00", "$0.30", "$3.00"],
    }
    limits: list[updater.ConsoleLimitRow] = [
        {"model": "Kimi K3", "quota": "Go: $15; Go Plus: $60"}
    ]
    with pytest.raises(RuntimeError, match="Unrecognized OpenCode Go price annotation"):
        updater.build_source_rows(
            [dict(base, annotation="Over 512K context")],
            limits,
            today=date(2026, 11, 17),
        )
    with pytest.raises(RuntimeError, match="no monthly limit"):
        updater.build_source_rows(
            [dict(base, model="Unknown Model")], limits, today=date(2026, 11, 17)
        )
    with pytest.raises(RuntimeError, match="monthly limit for"):
        updater.build_source_rows(
            [base],
            [{"model": "Kimi K3", "quota": "Go Plus: $60"}],
            today=date(2026, 11, 17),
        )


def test_classify_price_row_treats_arrived_schedule_as_current() -> None:
    row: updater.ConsolePriceRow = {
        "model": "Gemini 4 Argon",
        "annotation": "From Dec 1, 2026",
        "cells": ["$4.00", "$20.00", "$0.20", ""],
    }
    assert updater.classify_price_row(row, today=date(2026, 11, 17)) == (
        "future",
        "Dec 1, 2026",
    )
    assert updater.classify_price_row(row, today=date(2026, 12, 1)) == ("base", None)


def test_free_and_unlimited_cells_parse_as_zero_quota_blank() -> None:
    assert updater.parse_currency("Free", field="Input", source_label="M") == Decimal(0)
    assert updater.parse_usage("Unlimited", source_label="M") is None
    assert updater.parse_usage("Unlimited\nlimited time", source_label="M") is None
    rows = updater.build_output_rows(
        updater.SOURCE_HEADERS,
        [["Space Bunny Free", "Free", "Free", "Free", "-", "Unlimited\nlimited time"]],
        AA_ROWS,
        scraped_at=SCRAPED_AT,
    )
    assert rows[0]["input_price_usd_per_1m_tokens"] == "0"
    assert rows[0]["monthly_usage_usd"] == ""
    assert rows[0]["opencode_go_blended_usd_per_1m_tokens"] == "0"
    assert rows[0]["opencode_go_effective_usd_per_1m_tokens"] == ""
    assert rows[0]["value_score"] == ""


def test_failed_scrape_preserves_existing_output(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    output = tmp_path / "opencode_go.csv"
    output.write_text("old data\n", encoding="utf-8")
    aa_path = tmp_path / "results.csv"
    aa_path.write_text(
        "model,artificial_analysis_intelligence_index\nA,1\n", encoding="utf-8"
    )

    async def failed_scrape(
        url: str, *, timeout_ms: int, headed: bool
    ) -> tuple[list[str], list[list[str]]]:
        raise RuntimeError("source unavailable")

    monkeypatch.setattr(updater, "scrape_table", failed_scrape)
    args = argparse.Namespace(
        url="example",
        csv=output,
        aa_csv=aa_path,
        matches_json=tmp_path / "model_matches.json",
        llm_command="omp",
        llm_match=False,
        headed=False,
        timeout_ms=1,
    )
    with pytest.raises(RuntimeError, match="source unavailable"):
        asyncio.run(updater.async_main(args))
    assert output.read_text(encoding="utf-8") == "old data\n"


def test_promo_usage_cell_uses_current_quota(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert updater.parse_usage("$15", source_label="M") == Decimal("15")
    assert updater.parse_usage("-", source_label="M") is None
    assert updater.parse_usage(
        "$15 $60 4x · Ends Sep 20",
        source_label="DeepSeek V4.1 Flash (Off-Peak)",
    ) == Decimal("60")
    assert updater.parse_usage(
        "$60 4x · Ends Sep 20", source_label="DeepSeek V4.1 Flash (Peak)"
    ) == Decimal("60")
    assert "promo" in capsys.readouterr().err


def test_glued_promo_usage_cell_fails_loudly() -> None:
    with pytest.raises(RuntimeError, match="Ambiguous OpenCode Go Usage"):
        updater.parse_usage(
            "$15 $604x · Ends Sep 20",
            source_label="DeepSeek V4.1 Flash (Off-Peak)",
        )
    with pytest.raises(RuntimeError, match="Invalid OpenCode Go Usage"):
        updater.parse_usage("$abc", source_label="M")


def test_promo_usage_rows_join_and_score() -> None:
    source = [
        [
            "DeepSeek V4.1 Flash (Off-Peak)",
            "$0.15",
            "$0.60",
            "$0.003",
            "-",
            "$15 $60 4x · Ends Sep 20",
        ],
        [
            "DeepSeek V4.1 Flash (Peak)",
            "$0.30",
            "$1.20",
            "$0.006",
            "-",
            "$15 $60 4x · Ends Sep 20",
        ],
    ]
    aa_rows = [
        {
            "model": "DeepSeek V4.1 Flash (max)",
            "artificial_analysis_intelligence_index": "52",
        }
    ]
    rows = updater.build_output_rows(
        HEADERS, source, aa_rows, scraped_at=SCRAPED_AT
    )
    assert len(rows) == 2
    off_peak = by_model(rows, "DeepSeek V4.1 Flash (Off-Peak)")
    assert off_peak["monthly_usage_usd"] == "60"
    assert off_peak["artificial_analysis_model"] == "DeepSeek V4.1 Flash (max)"
    assert off_peak["artificial_analysis_intelligence_index"] == "52"
    assert Decimal(
        off_peak["opencode_go_effective_usd_per_1m_tokens"]
    ) == Decimal(off_peak["opencode_go_blended_usd_per_1m_tokens"]) / Decimal(
        "60"
    )
    assert Decimal(off_peak["value_score"]) > 0


def test_promo_currency_cell_uses_current_price(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert updater.parse_currency(
        "$4.00 $2.00", field="Input", source_label="Gemini 4 Argon (50% off)"
    ) == Decimal("2.00")
    assert updater.parse_currency(
        "$20.00 $10.00", field="Output", source_label="Gemini 4 Argon (50% off)"
    ) == Decimal("10.00")
    assert "promo" in capsys.readouterr().err


def test_promo_price_and_label_rows_join_and_score() -> None:
    source = [
        [
            "Gemini 4 Argon (50% off)",
            "$4.00 $2.00",
            "$20.00 $10.00",
            "$0.20 $0.10",
            "-",
            "$30",
        ]
    ]
    aa_rows = [
        {
            "model": "Gemini 4 Argon (high)",
            "artificial_analysis_intelligence_index": "50",
        }
    ]
    rows = updater.build_output_rows(
        HEADERS, source, aa_rows, scraped_at=SCRAPED_AT
    )
    assert len(rows) == 1
    argon = rows[0]
    assert argon["model"] == "Gemini 4 Argon"
    assert argon["input_price_usd_per_1m_tokens"] == "2"
    assert argon["output_price_usd_per_1m_tokens"] == "10"
    assert argon["cache_read_usd_per_1m_tokens"] == "0.1"
    assert argon["artificial_analysis_model"] == "Gemini 4 Argon (high)"
    assert argon["artificial_analysis_intelligence_index"] == "50"
    assert Decimal(argon["value_score"]) > 0


@pytest.mark.parametrize(
    ("model", "aa_model", "index"),
    [
        ("DeepSeek V4.1 Flash (Off-Peak)", "DeepSeek V4.1 Flash 1017 (max)", "33"),
        ("DeepSeek V4.1 Flash (Peak)", "DeepSeek V4.1 Flash 1017 (max)", "33"),
        ("Hy4", "Tencent Hy4", "35"),
        ("Hy4 preview", "Tencent Hy4", "35"),
        ("MiniMax M3.1 Flash", "MiniMax-M3.1-Flash", "29"),
    ],
)
def test_current_renamed_models_select_their_aa_row(
    model: str, aa_model: str, index: str
) -> None:
    aa_rows = [
        {"model": aa_model, "artificial_analysis_intelligence_index": index}
    ]
    assert updater.select_aa_candidate(model, aa_rows) == (
        aa_model,
        Decimal(index),
    )


def test_blank_aa_index_revokes_a_previous_score() -> None:
    source = [["Hy3", "$0.14", "$0.58", "$0.035", "-", "$60"]]
    aa_rows = [{"model": "Hy3", "artificial_analysis_intelligence_index": ""}]
    rows = updater.build_output_rows(
        HEADERS, source, aa_rows, scraped_at=SCRAPED_AT
    )
    hy3 = rows[0]
    assert hy3["artificial_analysis_model"] == ""
    assert hy3["artificial_analysis_intelligence_index"] == ""
    assert hy3["value_score"] == ""


@pytest.mark.parametrize(
    ("model", "aa_model"),
    [
        ("GLM-5.4", "GLM-5.4 Max"),
        ("DeepSeek V4 Pro (Off-Peak)", "DeepSeek V4 Pro 0813 Max"),
        ("Hy4 flash", "Tencent Hy4 Flash"),
        ("Gemini 4 Argon Contributor", "Gemini 4 Argon High"),
        ("Qwen3.8 Max", "Qwen3.8 Max (0902)"),
        ("GPT 5.6 Luna", "GPT-5.6 Luna (Non-reasoning)"),
        ("LongCat 2.5 Preview Free", "LongCat-2.5"),
    ],
)
def test_canonical_matching_absorbs_aa_spelling_drift(
    model: str, aa_model: str
) -> None:
    aa_rows = [{"model": aa_model, "artificial_analysis_intelligence_index": "30"}]
    assert updater.select_aa_candidate(model, aa_rows) == (aa_model, Decimal("30"))


@pytest.mark.parametrize(
    ("model", "aa_model"),
    [
        ("GLM-5.3", "Quasar 1.2 358B Max, Based on GLM-5.3"),
        ("Kimi K3", "Kimi K3.1 Pro"),
        ("MiMo V2.5", "MiMo-V2.5-Pro"),
        ("Qwen3.7 Plus", "Qwen3.7 Max"),
        ("Hy4", "Tencent Hy4 Flash"),
    ],
)
def test_canonical_matching_keeps_distinct_models_apart(
    model: str, aa_model: str
) -> None:
    aa_rows = [{"model": aa_model, "artificial_analysis_intelligence_index": "30"}]
    assert updater.select_aa_candidate(model, aa_rows) is None


def test_stale_alias_falls_through_to_canonical_match() -> None:
    aa_rows = [
        {"model": "Qwen3.8 Flash", "artificial_analysis_intelligence_index": "28"}
    ]
    assert updater.select_aa_candidate("Qwen3.8 Flash", aa_rows) == (
        "Qwen3.8 Flash",
        Decimal("28"),
    )


def test_learned_match_survives_aa_effort_relabel() -> None:
    learned = {"Kimi K3.1 Contributor": "Kimi K3.1 Thinking (xhigh)"}
    aa_rows = [
        {
            "model": "Kimi K3.1 Thinking Xhigh",
            "artificial_analysis_intelligence_index": "31",
        },
        {
            "model": "Kimi K3.1 Thinking Max",
            "artificial_analysis_intelligence_index": "33",
        },
    ]
    assert updater.select_aa_candidate(
        "Kimi K3.1 Contributor", aa_rows, learned
    ) == ("Kimi K3.1 Thinking Max", Decimal("33"))
    assert not updater.needs_llm_match("Kimi K3.1 Contributor", aa_rows, learned)
    assert updater.needs_llm_match("Kimi K3.1 Contributor", aa_rows, {})


def test_llm_proposals_must_name_a_real_row_with_the_same_version() -> None:
    accepted, rejected = model_matcher.validate_proposals(
        {
            "Hy4": "Tencent Hy4",
            "Kimi K3": "Kimi K3.1 Pro",
            "GLM-5.3": "GLM 5.3 (invented)",
            "MiniMax-M3": None,
        },
        ["Hy4", "Kimi K3", "GLM-5.3", "MiniMax-M3"],
        ["Tencent Hy4", "Kimi K3.1 Pro"],
    )
    assert accepted == {"Hy4": "Tencent Hy4"}
    assert len(rejected) == 2


def test_async_main_learns_saves_and_reuses_llm_matches(
    tmp_path: Path, monkeypatch: MonkeyPatch
) -> None:
    aa_path = tmp_path / "results.csv"
    aa_path.write_text(
        "model,artificial_analysis_intelligence_index\n"
        "Qwen3.8-Flash-Next,28\nKimi K3.1 Thinking Max,33\nMiniMax-M4,47\n",
        encoding="utf-8",
    )
    source = [
        ["Kimi K3.1 Contributor", "$0.10", "$0.20", "$0.01", "-", "$60"],
        ["MiniMax M4", "$0.80", "$3.10", "$0.08", "-", "$60"],
        ["Beam Free", "Free", "Free", "Free", "", "-"],
    ]

    async def fake_scrape(
        url: str, *, timeout_ms: int, headed: bool
    ) -> tuple[list[str], list[list[str]]]:
        return HEADERS, source

    asked: list[list[str]] = []

    def fake_propose(
        go_names: list[str], aa_names: list[str], *, command: str
    ) -> dict[str, object]:
        asked.append(list(go_names))
        return {"Kimi K3.1 Contributor": "Kimi K3.1 Thinking Max"}

    monkeypatch.setattr(updater, "scrape_table", fake_scrape)
    monkeypatch.setattr(model_matcher, "propose_matches", fake_propose)
    args = argparse.Namespace(
        url="example",
        csv=tmp_path / "opencode_go.csv",
        aa_csv=aa_path,
        matches_json=tmp_path / "model_matches.json",
        llm_command="omp",
        llm_match=True,
        headed=False,
        timeout_ms=1,
    )
    asyncio.run(updater.async_main(args))
    assert asked == [["Kimi K3.1 Contributor"]]
    assert model_matcher.load_matches(args.matches_json) == {
        "Kimi K3.1 Contributor": "Kimi K3.1 Thinking Max"
    }
    rows = updater.read_aa_rows(args.csv)
    assert by_model(rows, "Kimi K3.1 Contributor")["value_score"] != ""
    assert by_model(rows, "MiniMax M4")["artificial_analysis_model"] == "MiniMax-M4"

    asyncio.run(updater.async_main(args))
    assert len(asked) == 1


def test_matching_snapshot_date_wins_over_newer_snapshot() -> None:
    aa_rows = [
        {
            "model": "DeepSeek V4.1 Flash 1214 Max",
            "artificial_analysis_intelligence_index": "40",
        },
        {
            "model": "DeepSeek V4.1 Flash 1017 Max",
            "artificial_analysis_intelligence_index": "32",
        },
    ]
    model = "DeepSeek V4.1 Flash 1017 (Peak)"
    assert updater.select_aa_candidate(model, aa_rows) == (
        "DeepSeek V4.1 Flash 1017 Max",
        Decimal("32"),
    )
    assert updater.select_aa_candidate("DeepSeek V4.1 Flash (Peak)", aa_rows) == (
        "DeepSeek V4.1 Flash 1214 Max",
        Decimal("40"),
    )
