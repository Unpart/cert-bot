# 자격증 시험 일정 디스코드 봇 (`cert-bot`)

원하는 자격증·어학시험을 즐겨찾기에 등록해 두고, 디스코드 슬래시 명령어를 호출할 때 다가오는 시험 일정을 한눈에 조회할 수 있는 봇입니다.

## 지원 자격증 / 어학시험

| ID | 시험명 | 주관 | 조회 방식 |
| --- | --- | --- | --- |
| `bigdata` | 빅데이터분석기사 | 한국데이터산업진흥원 (K-Data) | 공식 사이트 실시간 크롤링 + 백업 JSON |
| `infosec` | 정보보안기사 | 한국방송통신전파진흥원 (KCA) | 내장 공식 일정 (2027년 1·2·4회) |
| `toeic` | 토익 (TOEIC) | YBM 한국TOEIC위원회 | 공식 사이트 실시간 크롤링 + 백업 JSON |
| `opic` | 오픽 (OPIc) | 멀티캠퍼스 | 상시 시험 안내 및 공식 링크 |
| `sqld` | SQLD (SQL 개발자) | 한국데이터산업진흥원 (K-Data) | 공식 사이트 실시간 크롤링 |
| `adsp` | ADsP (데이터분석 준전문가) | 한국데이터산업진흥원 (K-Data) | 공식 사이트 실시간 크롤링 |
| `linuxmaster` | 리눅스마스터 (1·2급) | 한국정보통신진흥협회 (KAIT) | 내장 공식 일정 (2027년 2701·2702회) |
| `comhwal` | 컴퓨터활용능력 (컴활) | 대한상공회의소 | 상시 시험 안내 및 공식 링크 |
| `aice_associate` | AICE Associate | KT · 한국경제신문 | 내장 공식 일정 (2026년 6회·2027년 1회) |
| `claude_cert` | Anthropic Claude 자격증 | Anthropic (Pearson VUE) | 상시 시험 안내 및 개편 일정 |

## 슬래시 명령어

- `/일정` : **내가 즐겨찾기한 모든 자격증**의 다가오는 시험 일정 조회 (D-day 표시)
- `/일정 자격증:<선택>` : 특정 자격증 일정만 바로 조회 (`새로고침: True` 시 캐시 무시)
- `/즐겨찾기 추가 <자격증>` : 내 즐겨찾기에 자격증 추가 (자동완성 지원)
- `/즐겨찾기 삭제 <자격증>` : 내 즐겨찾기에서 자격증 제거
- `/즐겨찾기 목록` : 내가 등록한 즐겨찾기 목록 확인
- `/즐겨찾기 초기화` : 내 즐겨찾기 전체 삭제
- `/자격증목록` : 봇이 지원하는 전체 자격증 목록 확인

## 설치 및 실행 방법

1. **Python 3.11+** 설치 후 가상환경 생성 및 패키지 설치:
   ```powershell
   cd cert-bot
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   pip install -e .
   ```

2. **Discord 봇 토큰 설정**:
   - [Discord Developer Portal](https://discord.com/developers/applications)에서 애플리케이션 및 봇 생성
   - `.env.example`을 복사해 `.env` 파일 생성 후 `DISCORD_BOT_TOKEN` 입력 (선택사항: `DISCORD_GUILD_ID`, `ALLOWED_CHANNEL_ID`)
   ```powershell
   Copy-Item .env.example .env
   ```
   - 봇 초대 URL 생성 시 **OAuth2 > URL Generator**에서 `bot`, `applications.commands` 스코프를 반드시 체크하세요.

3. **봇 실행**:
   ```powershell
   python -m cert_bot.bot
   ```

4. **테스트 실행**:
   ```powershell
   pytest
   ```
