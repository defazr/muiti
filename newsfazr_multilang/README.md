# 뉴스파즈 다국어 자동화 프로젝트

RapidAPI의 News API와 Claude AI를 활용하여 전세계 뉴스를 수집하고, 각 국가 언어로 재작성하여 WordPress 사이트에 자동 게시하는 시스템입니다.

## 주요 기능

- **다국어 뉴스 자동화**: 5개 국가 지원 (미국, 일본, 태국, 인도네시아, 브라질)
- **AI 재작성**: Claude 3.5 Sonnet으로 자연스러운 블로그 스타일로 재작성
- **자동 게시**: WordPress REST API를 통한 자동 게시
- **구글 시트 연동**: 국가별 버튼 링크를 구글 시트 CSV로 관리
- **중복 방지**: URL 기반 중복 게시 방지 (국가별 분리)
- **오류 복구**: 네트워크 오류 시 자동 재시도
- **통계 및 로깅**: 실시간 통계 및 비용 추적

## 지원 국가

| 국가 | 언어 | 도메인 예시 | 상태 |
|------|------|-------------|------|
| 🇺🇸 미국 | 영어 | new.fazr.co.kr | ✅ 활성 |
| 🇯🇵 일본 | 일본어 | news-jp.fazr.co.kr | ⏳ 준비중 |
| 🇹🇭 태국 | 태국어 | news-th.fazr.co.kr | ⏳ 준비중 |
| 🇮🇩 인도네시아 | 인도네시아어 | news-id.fazr.co.kr | ⏳ 준비중 |
| 🇧🇷 브라질 | 포르투갈어 | news-br.fazr.co.kr | ⏳ 준비중 |

## 파일 구조

```
newsfazr_multilang/
├── config_multi.py              # 설정 파일 (5개 국가)
├── claude_api.py                # Claude API 클라이언트
├── rapid_news_api.py            # RapidAPI 뉴스 클라이언트
├── news_automation_multi.py     # 메인 자동화 스크립트
├── test_post_multi.py           # 테스트 스크립트
├── .env.example                 # 환경 변수 예시
├── .gitignore                   # Git 제외 파일
├── requirements.txt             # Python 의존성
├── processed_urls_us.json       # 처리된 URL (미국)
├── processed_urls_jp.json       # 처리된 URL (일본)
└── newsfazr_multilang_log.txt   # 로그 파일
```

## 설치 방법

### 1. 의존성 설치

```bash
pip install -r requirements.txt
```

### 2. 환경 변수 설정

```bash
cp .env.example .env
```

`.env` 파일에 필요한 정보 입력:

```env
# Claude API 키
CLAUDE_API_KEY=sk-ant-...

# RapidAPI 키
RAPIDAPI_KEY=your_key_here

# WordPress 설정
WP_USERNAME=fazr
WP_APP_PASSWORD=your_app_password

# 국가별 WordPress URL
WP_URL_US=https://new.fazr.co.kr
# WP_URL_JP=https://news-jp.fazr.co.kr  (추가 시)
```

### 3. Claude API 키 발급

1. [Anthropic Console](https://console.anthropic.com/) 접속
2. API Keys 메뉴에서 키 생성
3. 결제 정보 등록 (프리 크레딧 제공)
4. `.env` 파일에 입력

### 4. WordPress 설정

각 국가별 WordPress 사이트에서:
1. 관리자 페이지 로그인
2. 사용자 > 프로필 > 애플리케이션 비밀번호
3. 새 애플리케이션 비밀번호 생성
4. `.env` 파일에 입력

## 사용 방법

### 테스트 포스팅

```bash
python3 test_post_multi.py
```

### 자동화 실행 (서버)

```bash
# 백그라운드 실행
nohup python3 news_automation_multi.py > output.log 2>&1 &

# 프로세스 확인
ps aux | grep news_automation_multi

# 로그 확인
tail -f newsfazr_multilang_log.txt

# 종료
pkill -f news_automation_multi.py
```

## 비용 예상

### Claude API 비용 (Claude 3.5 Sonnet)

- 입력: $3 / 1M 토큰
- 출력: $15 / 1M 토큰
- **기사 1개당 약 $0.01~0.02**

### 월간 예상 비용

```
5개 국가 × 12개 기사/일 × $0.015 = $0.90/일
= 월 약 $27
```

### 비용 절감 팁

1. 포스팅 간격 늘리기 (2시간 → 4시간)
2. 활성 국가 수 줄이기
3. Claude 3.5 Haiku 사용 (더 저렴)

## 설정 커스터마이징

### config_multi.py

```python
# 포스팅 간격
POSTING_INTERVAL = 120 * 60  # 2시간

# Claude 모델 및 설정
CLAUDE_MODEL = "claude-3-5-sonnet-20241022"
CLAUDE_MAX_TOKENS = 2000
CLAUDE_TEMPERATURE = 0.7

# 국가 활성화/비활성화
COUNTRIES = {
    "us": {
        "enabled": True,  # True로 설정하면 활성화
        "wordpress_url": "https://new.fazr.co.kr"
    }
}
```

## 구글 시트 연동

각 국가별로 구글 시트를 만들고 CSV로 공개:

1. 구글 시트 생성
2. 컬럼: `제목` | `URL`
3. 파일 > 공유 > 웹에 게시 > CSV
4. URL을 `.env`의 `CSV_URL_XX`에 입력

## 문제 해결

### Claude API 오류

- API 키 확인
- 결제 정보 확인
- 할당량 확인

### WordPress 게시 실패

- 애플리케이션 비밀번호 확인
- WordPress URL 확인
- 카테고리 ID 확인

## 보안 주의사항

⚠️ **절대 Git에 커밋하지 마세요:**
- `.env` (API 키와 비밀번호)
- `processed_urls_*.json`
- `*.log` 파일

## 라이선스 및 저작권

- AI로 재작성된 콘텐츠이지만 원본 출처를 명시합니다
- 모든 뉴스 콘텐츠의 저작권은 원저작자(언론사)에 있습니다
- 전체 기사는 원문 링크를 통해 확인할 수 있도록 안내합니다
