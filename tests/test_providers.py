from __future__ import annotations

from pathlib import Path

from cert_bot.providers import ScheduleService
from cert_bot.providers.base import extract_date_range
from cert_bot.providers.dataq import parse_dataq_html
from cert_bot.providers.toeic import parse_toeic_html


def test_extract_date_range_single_and_range() -> None:
    s1, e1 = extract_date_range("2027.01.16 (토)")
    assert str(s1) == "2027-01-16"
    assert str(e1) == "2027-01-16"

    s2, e2 = extract_date_range("2027-02-10 ~ 2027-03-05")
    assert str(s2) == "2027-02-10"
    assert str(e2) == "2027-03-05"

    s3, e3 = extract_date_range("3.3~9", default_year=2026)
    assert str(s3) == "2026-03-03"
    assert str(e3) == "2026-03-09"


def test_parse_dataq_html_with_rowspan_and_short_dates() -> None:
    html = """
    <h4 class="text-header mt-5">2026년도 일정</h4>
    <div id="tab0">
      <table class="table_schdule_all">
        <tbody>
          <tr>
            <td rowspan="2">빅데이터 분석기사</td>
            <td rowspan="2">제12회</td>
            <td>필기</td>
            <td>3.3~9</td>
            <td>3.27</td>
            <td>4.4(토)</td>
            <td>4.17~21</td>
          </tr>
          <tr>
            <td>실기</td>
            <td>5.18~22</td>
            <td>6.12</td>
            <td>6.20(토)</td>
            <td>7.10</td>
          </tr>
        </tbody>
      </table>
    </div>
    """
    sessions = parse_dataq_html(html, "빅데이터분석기사")
    assert len(sessions) == 2
    assert sessions[0].round_name == "제12회 필기"
    assert str(sessions[0].start_date) == "2026-04-04"
    assert sessions[0].registration.startswith("2026.")
    assert sessions[0].exam_date.startswith("2026.")
    assert sessions[1].round_name == "제12회 실기"
    assert sessions[1].result_date == "2026.07.10"


def test_parse_toeic_html() -> None:
    html = """
    <table>
      <tr>
        <td>제587회</td>
        <td>2027.01.16 (토) 09:20</td>
        <td>2027.01.26 (화) 12:00</td>
        <td>
          <p class="exam_schedule_date text_l">정기접수 : 2026.11.30 (월) 10:00~2027.01.04 (월)</p>
        </td>
      </tr>
    </table>
    """
    sessions = parse_toeic_html(html)
    assert len(sessions) == 1
    assert sessions[0].round_name == "제587회"
    assert str(sessions[0].start_date) == "2027-01-16"
    assert "정기접수" in sessions[0].registration


def test_resolve_cert_aliases(tmp_path: Path) -> None:
    service = ScheduleService(default_schedules_path=tmp_path / "none.json")
    assert service.resolve_cert("빅분기").cert_id == "bigdata"
    assert service.resolve_cert("정세기").cert_id == "infosec"
    assert service.resolve_cert("토익").cert_id == "toeic"
    assert service.resolve_cert("OPIc").cert_id == "opic"
    assert service.resolve_cert("리눅스마스터").cert_id == "linuxmaster"
    assert service.resolve_cert("컴활").cert_id == "comhwal"
    assert service.resolve_cert("aice").cert_id == "aice_associate"
    assert service.resolve_cert("없는자격증") is None
