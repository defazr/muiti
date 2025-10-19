import requests
import json
import logging
from datetime import datetime
import os
from typing import List, Dict, Any, Optional, Union
import time
import random
from functools import wraps

# 설정 파일 가져오기
try:
    import config_multi as config
except ImportError:
    print("설정 파일(config_multi.py)을 찾을 수 없습니다.")
    exit(1)

# 로깅 설정
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(config.LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("NewsAPI")

def api_retry(max_retries=2, delay=5, backoff=3):
    """
    API 호출 실패 시 재시도하는 데코레이터

    Args:
        max_retries (int): 최대 재시도 횟수 (기본값: 2)
        delay (int): 초기 대기 시간 (초, 기본값: 5)
        backoff (int): 재시도 시 대기 시간 증가 배수 (기본값: 3)
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            retry_delay = delay
            for attempt in range(max_retries):
                try:
                    # 429 에러 방지를 위해 각 요청 전 대기
                    if attempt > 0:
                        time.sleep(retry_delay)
                    return func(*args, **kwargs)
                except requests.exceptions.RequestException as e:
                    # 429 Too Many Requests 에러인 경우 특별 처리
                    if hasattr(e, 'response') and e.response and e.response.status_code == 429:
                        if attempt == max_retries - 1:
                            logger.error(f"{func.__name__} API 요청 제한 초과 (429). 잠시 후 다시 시도하세요.")
                            return []
                        else:
                            wait_time = retry_delay * (backoff ** attempt)
                            logger.warning(f"{func.__name__} API 요청 제한 초과 (시도 {attempt + 1}/{max_retries}). {wait_time}초 후 재시도...")
                            time.sleep(wait_time)
                            continue

                    if attempt == max_retries - 1:  # 마지막 시도
                        logger.error(f"{func.__name__} API 호출 최종 실패 ({max_retries}회 시도): {e}")
                        return []  # 빈 리스트 반환
                    else:
                        logger.warning(f"{func.__name__} API 호출 실패 (시도 {attempt + 1}/{max_retries}): {e}. {retry_delay}초 후 재시도...")
                        retry_delay *= backoff
                except Exception as e:
                    logger.error(f"{func.__name__} 예상치 못한 오류: {e}")
                    return []  # 빈 리스트 반환
            return []
        return wrapper
    return decorator

class RapidNewsAPI:
    """
    RapidAPI를 통한 뉴스 API 접근을 위한 통합 클래스
    Bonai News API와 Real-Time News Data API를 모두 지원
    """
    
    def __init__(self, api_type=None):
        """API 클라이언트 초기화"""
        self.api_key = config.RAPIDAPI_KEY

        # API 타입 결정 (기본값은 config에서 가져옴)
        if api_type is None:
            # config.ACTIVE_API 사용 (Real-Time API는 썸네일 제공, Bonai API는 미제공)
            self.api_type = config.ACTIVE_API
            logger.info(f"config에서 API 선택: {self.api_type}")
        else:
            self.api_type = api_type

        # API별 설정
        if self.api_type == "bonai":
            self.api_host = config.BONAI_API_HOST
            self.base_url = config.BONAI_API_BASE_URL
            logger.info("Bonai News API 초기화 완료")
        else:  # realtime
            self.api_host = config.REALTIME_API_HOST
            self.base_url = config.REALTIME_API_BASE_URL
            logger.info("Real-Time News Data API 초기화 완료")

        # 공통 헤더
        self.headers = {
            "X-RapidAPI-Key": self.api_key,
            "X-RapidAPI-Host": self.api_host,
            "Content-Type": "application/json"
        }
    
    def get_trending_news(self, topic="", language=None, limit=10) -> List[Dict]:
        """
        트렌딩 뉴스를 가져오는 함수
        
        Args:
            topic (str): 뉴스 토픽/카테고리 (비즈니스, 기술 등)
            language (str): 언어 코드 (기본값: config.DEFAULT_LANGUAGE)
            limit (int): 가져올 뉴스 개수
            
        Returns:
            list: 뉴스 기사 목록
        """
        if language is None:
            language = config.DEFAULT_LANGUAGE
            
        if self.api_type == "bonai":
            return self._bonai_get_trending(topic, language, limit)
        else:  # realtime
            return self._realtime_get_trending(topic, language, limit)
    
    # _bonai_get_trending 메서드 수정 (트렌딩 API 확인 필요)
    @api_retry(max_retries=2, delay=5, backoff=3)
    def _bonai_get_trending(self, topic, language, limit) -> List[Dict]:
        """Bonai API를 통한 트렌딩 뉴스 가져오기"""
        # 요청 제한 방지를 위한 대기 (요청 간 최소 2초 간격)
        time.sleep(2)

        # 트렌딩 API가 없는 경우 검색으로 대체
        endpoint = f"{self.base_url}/search/articles"

        # K-POP 관련 키워드로 검색 (entertainment만으로는 결과가 부족)
        # 100개 이상의 다양한 키워드로 검색 다양화
        kpop_keywords = [
            # 메이저 그룹 (영문)
            "BTS", "BLACKPINK", "TWICE", "NewJeans", "IVE", "aespa", "SEVENTEEN",
            "Stray Kids", "EXO", "NCT", "Red Velvet", "ITZY", "LE SSERAFIM",
            "ENHYPEN", "TXT", "ATEEZ", "THE BOYZ", "TREASURE", "NMIXX", "Kep1er",
            "IZ*ONE", "LOONA", "VIVIZ", "fromis_9", "Weeekly", "StayC", "PURPLE KISS",
            "Brave Girls", "Oh My Girl", "GFRIEND", "MAMAMOO", "Apink", "Cosmic Girls",
            "Girls' Generation", "Super Junior", "SHINee", "2NE1", "Wonder Girls",
            "BIGBANG", "GOT7", "MONSTA X", "WINNER", "iKON", "BTOB", "Pentagon",

            # 메이저 그룹 (한글)
            "방탄소년단", "블랙핑크", "트와이스", "뉴진스", "아이브", "에스파", "세븐틴",
            "스트레이키즈", "엑소", "엔시티", "레드벨벳", "있지", "르세라핌",
            "엔하이픈", "투모로우바이투게더", "에이티즈", "더보이즈", "트레저", "엔믹스", "케플러",
            "아이즈원", "이달의소녀", "비비지", "프로미스나인", "위클리", "스테이씨", "퍼플키스",
            "브레이브걸스", "오마이걸", "여자친구", "마마무", "에이핑크", "우주소녀",
            "소녀시대", "슈퍼주니어", "샤이니", "투애니원", "원더걸스",

            # 솔로 아티스트 (영문)
            "IU", "Taeyeon", "PSY", "G-Dragon", "Taeyang", "Jennie", "Lisa", "Rose",
            "Jisoo", "Jungkook", "V", "Jimin", "RM", "Suga", "Jin", "J-Hope",
            "Kang Daniel", "Chungha", "Sunmi", "HyunA", "Dawn", "Zico", "Jay Park",
            "CL", "Tiffany Young", "Amber Liu", "Eric Nam", "Dean", "Crush", "Heize",

            # 솔로 아티스트 (한글)
            "아이유", "태연", "싸이", "지드래곤", "태양", "제니", "리사", "로제",
            "지수", "정국", "뷔", "지민", "알엠", "슈가", "진", "제이홉",
            "강다니엘", "청하", "선미", "현아", "던", "지코", "박재범",

            # 일반 K-POP 키워드
            "K-POP", "케이팝", "아이돌", "걸그룹", "보이그룹", "컴백", "신곡", "뮤직비디오",
            "음악방송", "음악중심", "인기가요", "뮤직뱅크", "엠카운트다운", "쇼챔피언",
            "가요대전", "골든디스크", "서울가요대상", "멜론뮤직어워드", "마마", "MAMA",

            # 엔터테인먼트 회사
            "하이브", "HYBE", "SM엔터테인먼트", "YG엔터테인먼트", "JYP엔터테인먼트",
            "빅히트", "어도어", "ADOR", "쏘스뮤직", "스타쉽", "큐브", "플레디스",

            # 드라마/예능 키워드
            "tvN", "넷플릭스", "Netflix", "디즈니플러스", "웨이브", "티빙",
            "런닝맨", "나혼자산다", "전지적참견시점", "무한도전", "라디오스타",
            "유재석", "강호동", "신동엽", "이경규", "박나래", "전소민",

            # 드라마 배우
            "송혜교", "전지현", "손예진", "이민호", "김수현", "박서준",
            "송중기", "현빈", "박보검", "공유", "수지", "아이유",
            "박은빈", "김고은", "정해인", "남주혁", "한소희", "김태리"
        ]

        # 랜덤 키워드 선택하여 검색 다양화
        import random
        selected_keyword = random.choice(kpop_keywords)

        # 날짜 필터링: 최근 7일 이내 뉴스만 가져오기
        from datetime import datetime, timedelta
        today = datetime.now()
        week_ago = today - timedelta(days=7)

        params = {
            "query": f"{topic} {selected_keyword}" if topic else selected_keyword,  # 키워드 조합
            "language": language,
            "limit": limit
        }

        logger.info(f"API 요청: query='{params['query']}', limit={limit}")
        response = requests.get(endpoint, headers=self.headers, params=params, timeout=15)
        response.raise_for_status()

        # 한글 깨짐 방지 - raw bytes에서 UTF-8로 직접 디코딩
        try:
            # JSON을 UTF-8로 직접 디코딩
            import json as json_lib
            data = json_lib.loads(response.content.decode('utf-8'))
        except UnicodeDecodeError:
            # UTF-8 디코딩 실패 시 기본 json() 사용
            logger.warning("UTF-8 디코딩 실패, 기본 JSON 파서 사용")
            data = response.json()

        if data.get("success"):
            return self._format_bonai_articles(data.get("data", []))
        else:
            error_msg = data.get('message') or data.get('error') or f"알 수 없는 오류 (응답: {data})"
            logger.error(f"Bonai API 오류: {error_msg}")
            return []

    
    def _realtime_get_trending(self, topic, language, limit) -> List[Dict]:
        """Real-Time News Data API를 통한 트렌딩 뉴스 가져오기"""
        endpoint = f"{self.base_url}/top-headlines"
        
        # 파라미터 변환: topic -> section
        section = topic.lower() if topic else None
        
        params = {
            "country": config.DEFAULT_COUNTRY,
            "language": language,
            "limit": str(limit)
        }
        
        # 섹션이 있는 경우에만 추가
        if section:
            params["section"] = section
        
        try:
            response = requests.get(endpoint, headers=self.headers, params=params)
            response.raise_for_status()

            data = response.json()

            # Real-Time API는 status가 "OK" 또는 "success"
            if data.get("status") in ["OK", "success"]:
                return self._format_realtime_articles(data.get("data", []))
            else:
                error_msg = data.get('message') or data.get('error') or f"알 수 없는 오류 (응답: {data})"
                logger.error(f"Real-Time API 오류: {error_msg}")
                return []

        except requests.exceptions.RequestException as e:
            logger.error(f"Real-Time API 요청 오류: {e}")
            return []
    
    def search_news(self, query, language=None, limit=10) -> List[Dict]:
        """
        키워드로 뉴스를 검색하는 함수
        
        Args:
            query (str): 검색 키워드
            language (str): 언어 코드 (기본값: config.DEFAULT_LANGUAGE)
            limit (int): 가져올 뉴스 개수
            
        Returns:
            list: 검색된 뉴스 기사 목록
        """
        if language is None:
            language = config.DEFAULT_LANGUAGE
            
        if self.api_type == "bonai":
            return self._bonai_search_news(query, language, limit)
        else:  # realtime
            return self._realtime_search_news(query, language, limit)
    
    # _bonai_search_news 메서드 수정
    def _bonai_search_news(self, query, language, limit) -> List[Dict]:
        """Bonai API를 통한 뉴스 검색"""
        endpoint = f"{self.base_url}/search/articles"
        params = {
            "query": query,
            "language": language,
            "limit": limit
        }

        try:
            response = requests.get(endpoint, headers=self.headers, params=params)
            response.raise_for_status()

            # 한글 깨짐 방지 - raw bytes에서 UTF-8로 직접 디코딩
            try:
                import json as json_lib
                data = json_lib.loads(response.content.decode('utf-8'))
            except UnicodeDecodeError:
                logger.warning("UTF-8 디코딩 실패, 기본 JSON 파서 사용")
                data = response.json()
            
            if data.get("success"):
                return self._format_bonai_articles(data.get("data", []))
            else:
                logger.error(f"API 오류: {data.get('message')}")
                return []
        
        except requests.exceptions.RequestException as e:
            logger.error(f"요청 오류: {e}")
            return []
    
    def _realtime_search_news(self, query, language, limit) -> List[Dict]:
        """Real-Time News Data API를 통한 뉴스 검색"""
        endpoint = f"{self.base_url}/search"
        
        params = {
            "query": query,
            "country": config.DEFAULT_COUNTRY,
            "language": language,
            "limit": str(limit)
        }
        
        try:
            response = requests.get(endpoint, headers=self.headers, params=params)
            response.raise_for_status()

            data = response.json()

            # Real-Time API는 status가 "OK" 또는 "success"
            if data.get("status") in ["OK", "success"]:
                return self._format_realtime_articles(data.get("data", []))
            else:
                error_msg = data.get('message') or data.get('error') or f"알 수 없는 오류 (응답: {data})"
                logger.error(f"Real-Time API 검색 오류: {error_msg}")
                return []

        except requests.exceptions.RequestException as e:
            logger.error(f"Real-Time API 검색 요청 오류: {e}")
            return []
    
    def get_article_content(self, url) -> Dict:
        """
        기사 전체 내용을 가져오는 함수
        
        Args:
            url (str): 뉴스 기사 URL
            
        Returns:
            dict: 기사 내용 정보
        """
        if self.api_type == "bonai":
            return self._bonai_get_article_content(url)
        else:  # realtime
            return self._realtime_get_article_content(url)
    
    def _bonai_get_article_content(self, url) -> Dict:
        """Bonai API를 통한 기사 내용 가져오기"""
        endpoint = f"{self.base_url}/article"
        params = {
            "url": url
        }

        try:
            response = requests.get(endpoint, headers=self.headers, params=params)
            response.raise_for_status()

            # 한글 깨짐 방지 - raw bytes에서 UTF-8로 직접 디코딩
            try:
                import json as json_lib
                data = json_lib.loads(response.content.decode('utf-8'))
            except UnicodeDecodeError:
                logger.warning("UTF-8 디코딩 실패, 기본 JSON 파서 사용")
                data = response.json()
            
            if data.get("success"):
                article = data.get("data", {})
                return self._format_bonai_full_article(article)
            else:
                logger.error(f"API 오류: {data.get('message')}")
                # 기사 내용을 가져오지 못한 경우 직접 크롤링 시도
                return self._scrape_article_content(url)
        
        except requests.exceptions.RequestException as e:
            logger.error(f"요청 오류: {e}")
            return {}
    
    def _realtime_get_article_content(self, url) -> Dict:
        """
        Real-Time News Data API는 기사 내용 가져오기 엔드포인트가 없음
        URL에서 기사 내용을 스크랩하는 대체 방법 구현
        """
        logger.warning("Real-Time News Data API는 기사 내용 가져오기를 지원하지 않습니다.")
        logger.info("기사 URL에서 내용 스크랩을 시도합니다.")
        
        try:
            # 요청 헤더에 일반적인 브라우저 User-Agent 추가
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            }
            
            # 원본 기사 가져오기 시도
            response = requests.get(url, headers=headers, timeout=10)
            response.raise_for_status()
            
            # 여기서는 간단한 구현만 제공. 실제로는 BeautifulSoup 등을 이용한 파싱 필요
            # 아래 코드는 예시일 뿐, 실제 작동하지 않을 수 있음
            content = response.text[:10000]  # 임시로 처음 10000자만 가져옴
            
            return {
                "url": url,
                "content": content,
                "content_html": response.text,
                "date": datetime.now().isoformat(),
                "is_scraped": True  # 스크랩된 콘텐츠임을 표시
            }
            
        except Exception as e:
            logger.error(f"기사 스크랩 실패: {e}")
            return {
                "url": url,
                "content": f"기사 내용을 가져오지 못했습니다. 원본 링크를 참조하세요: {url}",
                "content_html": f"<p>기사 내용을 가져오지 못했습니다. <a href='{url}' target='_blank'>원본 링크</a>를 참조하세요.</p>",
                "date": datetime.now().isoformat(),
                "is_scraped": False
            }
    
    def get_random_article(self, language=None, topic="") -> Dict:
        """
        랜덤 기사를 가져오는 함수
        
        Args:
            language (str): 언어 코드 (기본값: config.DEFAULT_LANGUAGE)
            topic (str): 뉴스 토픽 (비즈니스, 기술 등)
            
        Returns:
            dict: 랜덤 기사 정보
        """
        if language is None:
            language = config.DEFAULT_LANGUAGE
            
        if self.api_type == "bonai":
            return self._bonai_get_random_article(language, topic)
        else:
            # Real-Time News API는 랜덤 기사 기능이 없으므로 대체 구현
            articles = self.get_trending_news(topic, language, 20)
            if articles:
                return random.choice(articles)
            return {}
    
    def _bonai_get_random_article(self, language, topic) -> Dict:
        """Bonai API를 통한 랜덤 기사 가져오기"""
        endpoint = f"{self.base_url}/article/random"
        params = {
            "language": language,
            "topic": topic,
            "type": "plaintext"  # HTML로 받으려면 "html"로 변경
        }

        try:
            response = requests.get(endpoint, headers=self.headers, params=params)
            response.raise_for_status()

            # 한글 깨짐 방지 - raw bytes에서 UTF-8로 직접 디코딩
            try:
                import json as json_lib
                data = json_lib.loads(response.content.decode('utf-8'))
            except UnicodeDecodeError:
                logger.warning("UTF-8 디코딩 실패, 기본 JSON 파서 사용")
                data = response.json()
            
            if data.get("success"):
                article = data.get("article", {})
                return self._format_bonai_full_article(article)
            else:
                logger.error(f"API 오류: {data.get('message')}")
                return {}
        
        except requests.exceptions.RequestException as e:
            logger.error(f"요청 오류: {e}")
            return {}

    # rapid_news_api.py 파일에 다음 메서드 추가
    def _determine_category(self, article) -> str:
        """기사의 키워드와 제목을 분석하여 카테고리 결정"""
        keywords = article.get("keywords", [])
        title = article.get("title", "").lower()
        
        # 카테고리별 키워드 매핑 (한국어 포함)
        category_keywords = {
            "business": ["비즈니스", "경제", "금융", "주식", "투자", "business", "economy", "finance", "market", "stock",
                        "자사주", "소각", "배당", "실적", "매출", "영업이익", "순이익", "기업", "시가총액", "상장", "증시",
                        "코스피", "코스닥", "나스닥", "다우", "S&P", "환율", "달러", "원화", "부동산", "아파트",
                        "그룹", "회장", "협약", "MOU", "제휴", "투자", "육성", "발굴", "인재", "산학", "협력"],
            "technology": ["기술", "테크", "IT", "it", "인공지능", "소프트웨어", "technology", "tech", "ai", "software", "digital",
                          "스마트폰", "갤럭시", "아이폰", "애플", "삼성전자", "LG전자", "반도체", "칩", "프로세서",
                          "클라우드", "빅데이터", "사이버", "보안", "해킹", "암호", "블록체인", "NFT", "메타버스",
                          "5G", "6G", "통신", "네트워크", "서버", "데이터센터", "앱", "어플", "플랫폼",
                          "구글", "마이크로소프트", "아마존", "메타", "페이스북", "트위터", "인스타그램",
                          "로봇", "드론", "자율주행", "전기차", "테슬라", "배터리", "AI", "머신러닝", "딥러닝"],
            "entertainment": ["엔터테인먼트", "연예", "영화", "음악", "드라마", "entertainment", "movie", "music", "celebrity", "drama",
                            "방탄소년단", "BTS", "bts", "아이돌", "K-POP", "k-pop", "케이팝", "가수", "배우", "블랙핑크", "BLACKPINK", "blackpink",
                            "트와이스", "TWICE", "엑소", "EXO", "뉴진스", "NewJeans", "아이브", "IVE", "세븐틴", "걸그룹", "보이그룹",
                            "영화감독", "드라마감독", "PD", "김은숙", "케데헌", "작가", "예능", "방송", "tvN", "넷플릭스", "디즈니", "화보", "패션쇼", "디올",
                            "가요", "콘서트", "앨범", "뮤직비디오", "OST", "차트", "멜론", "유튜브", "틱톡",
                            "게임", "닌텐도", "플레이스테이션", "Xbox", "스위치", "PS5", "마리오", "젤다", "포켓몬", "게임기", "콘솔",
                            "하스스톤", "와우", "배틀그라운드", "피파", "EA", "블리자드", "게이머", "RPG", "FPS", "MMORPG",
                            "스팀", "에픽게임즈", "유비소프트", "게임쇼", "E3", "지스타", "실사판", "실사화", "확장팩", "DLC", "업데이트",
                            "메이플스토리", "리니지", "던파", "서든어택", "카트라이더", "로스트아크", "PC방", "모바일게임"],
            "sports": ["스포츠", "축구", "야구", "농구", "골프", "sports", "football", "baseball", "basketball", "soccer",
                      "올림픽", "월드컵", "선수", "스포츠감독", "사령탑", "코치", "경기", "리그", "시즌", "우승", "메달",
                      "프로야구", "KBO", "MLB", "프리미어리그", "챔피언스리그", "손흥민", "김연아", "박지성",
                      "태권도", "유도", "복싱", "수영", "육상", "배구", "테니스", "배드민턴", "탁구",
                      "e스포츠", "롤", "리그오브레전드", "스타크래프트", "오버워치", "FC", "구단", "트레이드", "FA"],
            "science": ["과학", "연구", "발견", "우주", "science", "research", "discovery", "space", "physics",
                       "논문", "실험", "연구소", "교수", "박사", "석사", "학술", "이론", "가설", "검증",
                       "NASA", "우주선", "로켓", "달", "화성", "행성", "별", "은하", "블랙홀", "중력",
                       "양자", "입자", "원자", "분자", "DNA", "유전자", "세포", "생물", "진화",
                       "화학", "물리", "생명", "천문", "지질", "환경", "기후", "온난화", "탄소"],
            "health": ["건강", "의료", "질병", "코로나", "health", "medical", "disease", "covid", "virus",
                      "병원", "의사", "간호사", "치료", "수술", "약", "의약품", "백신", "예방", "진료",
                      "환자", "증상", "진단", "검사", "처방", "복용", "암", "당뇨", "고혈압", "심장",
                      "뇌", "간", "폐", "신장", "위", "장", "피부", "정신", "우울", "스트레스",
                      "다이어트", "운동", "영양", "비타민", "건강식품", "보건", "위생", "방역",
                      "전염병", "독감", "감기", "알레르기", "아토피", "천식", "관절", "통증"],
            "politics": ["정치", "대통령", "국회", "선거", "정부", "politics", "president", "government", "election", "policy",
                        "여당", "야당", "의원", "국회의원", "장관", "총리", "청와대", "국무", "법안", "입법",
                        "민주당", "국민의힘", "정의당", "진보당", "보수", "진보", "좌파", "우파", "중도",
                        "투표", "공약", "정책", "개혁", "법", "헌법", "판결", "검찰", "경찰", "사법",
                        "외교", "안보", "국방", "군사", "북한", "남북", "통일", "미국", "중국", "일본"]
        }
        
        # 점수 기반 카테고리 결정 시스템
        scores = {category: 0 for category in category_keywords.keys()}
        
        # 키워드 분석
        for category, terms in category_keywords.items():
            for term in terms:
                # 키워드에서 점수 계산
                for keyword in keywords:
                    if term in keyword.lower():
                        scores[category] += 2  # 키워드 일치는 2점
                        
                # 제목에서 점수 계산
                if term in title:
                    scores[category] += 3  # 제목 일치는 3점
        
        # 가장 높은 점수의 카테고리 선택, 동점일 경우 우선순위 적용
        # entertainment > technology 우선 (드라마/게임 기사가 technology로 잘못 분류되는 것 방지)
        # business, science > health 우선 (비즈니스/과학 기사가 health로 잘못 분류되는 것 방지)
        priority_order = ["entertainment", "technology", "business", "science", "health", "sports", "politics"]
        max_score = max(scores.values())

        # 로깅: 점수 상위 3개 출력
        top_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:3]
        logger.debug(f"카테고리 점수 상위 3개: {top_scores}")

        if max_score > 0:
            # 동점 처리
            max_categories = [c for c, s in scores.items() if s == max_score]
            if len(max_categories) > 1:
                # 우선순위 기준으로 정렬
                sorted_categories = sorted(max_categories, key=lambda c: priority_order.index(c) if c in priority_order else 999)
                selected = sorted_categories[0]
                logger.info(f"동점 카테고리 {max_categories}, 우선순위로 '{selected}' 선택 (제목: {title[:30]}...)")
                return selected
            selected = max_categories[0]
            logger.info(f"카테고리 '{selected}' 선택 (점수: {max_score}, 제목: {title[:30]}...)")
            return selected

        # 점수가 없으면 general
        logger.info(f"매칭 키워드 없음, 'general' 선택 (제목: {title[:30]}...)")
        return "general"        
    
    def _extract_og_image(self, article_url):
        """
        기사 URL에서 og:image 메타 태그를 크롤링하여 썸네일 URL 추출

        Args:
            article_url (str): 기사 URL

        Returns:
            str or None: 추출된 이미지 URL, 실패 시 None
        """
        try:
            from bs4 import BeautifulSoup

            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            }

            logger.debug(f"기사 페이지 크롤링 시작: {article_url[:100]}...")
            response = requests.get(article_url, headers=headers, timeout=10)
            response.raise_for_status()

            soup = BeautifulSoup(response.content, 'html.parser')

            # og:image 메타 태그 찾기
            og_image = soup.find("meta", property="og:image")
            if og_image and og_image.get('content'):
                image_url = og_image.get('content')
                logger.info(f"og:image 추출 성공: {image_url[:100]}...")
                return image_url

            # twitter:image 메타 태그도 확인
            twitter_image = soup.find("meta", attrs={"name": "twitter:image"})
            if twitter_image and twitter_image.get('content'):
                image_url = twitter_image.get('content')
                logger.info(f"twitter:image 추출 성공: {image_url[:100]}...")
                return image_url

            logger.warning(f"페이지에서 og:image 또는 twitter:image를 찾지 못함")
            return None

        except Exception as e:
            logger.error(f"기사 페이지 크롤링 실패: {e}")
            return None

    def _format_bonai_articles(self, articles) -> List[Dict]:
        """Bonai API 결과를 표준 형식으로 변환 (AI 글 생성 플래그 추가)"""
        formatted_articles = []

        for article in articles:
            # 모든 기사를 "news" 카테고리로 설정 (자동 분류 시스템 제거)
            category = "news"

            # excerpt가 없으면 AI 생성 플래그 설정
            excerpt = article.get("excerpt", "")
            needs_ai_content = False

            if not excerpt or len(excerpt.strip()) == 0:
                # excerpt가 없으면 AI로 생성하도록 플래그 설정
                needs_ai_content = True
                excerpt = ""  # 빈 문자열로 설정
                logger.info(f"excerpt 없음, AI 글 생성 필요: {article.get('title')}")

            # 썸네일 처리: API 제공 또는 크롤링
            thumbnail_url = article.get("thumbnail", "")

            # API가 썸네일을 제공하지 않으면 기사 URL에서 크롤링
            if not thumbnail_url:
                article_url = article.get("url", "")
                if article_url:
                    logger.info(f"API가 썸네일을 제공하지 않음 - 기사 페이지에서 og:image 크롤링 시도")
                    thumbnail_url = self._extract_og_image(article_url)

            formatted = {
                "title": article.get("title", ""),
                "url": article.get("url", ""),
                "excerpt": excerpt,
                "needs_ai_content": needs_ai_content,  # AI 생성 필요 여부
                "thumbnail": thumbnail_url,
                "publisher": {
                    "name": article.get("publisher", {}).get("name", ""),
                    "url": article.get("publisher", {}).get("url", "")
                },
                "authors": article.get("authors", []),
                "date": article.get("date", ""),
                "keywords": article.get("keywords", []),
                "category": category,
                "language": article.get("language", ""),
                "content_length": article.get("contentLength", 0),
                "paywall": article.get("paywall", False),
                "source_api": "bonai"
            }
            formatted_articles.append(formatted)

        return formatted_articles
    
    def _format_bonai_full_article(self, article) -> Dict:
        """Bonai API 전체 기사 결과를 표준 형식으로 변환"""
        return {
            "title": article.get("title", ""),
            "url": article.get("url", ""),
            "content": article.get("content", ""),
            "content_html": article.get("content_html", ""),
            "excerpt": article.get("excerpt", ""),
            "thumbnail": article.get("thumbnail", ""),
            "publisher": {
                "name": article.get("publisher", {}).get("name", ""),
                "url": article.get("publisher", {}).get("url", "")
            },
            "authors": article.get("authors", []),
            "date": article.get("date", ""),
            "keywords": article.get("keywords", []),
            "category": article.get("topic", "general"),
            "language": article.get("language", ""),
            "content_length": article.get("content_length", 0),
            "source_api": "bonai"
        }
    
    def _format_realtime_articles(self, articles) -> List[Dict]:
        """Real-Time News API 결과를 표준 형식으로 변환 (AI 글 생성 플래그 추가)"""
        formatted_articles = []

        for article in articles:
            # API에 따라 이미지 필드명이 다를 수 있음
            thumbnail = (
                article.get("photo_url", "") or  # Real-Time API는 photo_url 사용
                article.get("thumbnail_url", "") or
                article.get("image", {}).get("url", "") or
                article.get("image_url", "") or
                article.get("thumbnail", "")
            )

            # snippet을 excerpt로 사용
            excerpt = article.get("snippet", "") or article.get("description", "")
            needs_ai_content = False

            # excerpt가 없거나 너무 짧으면 AI 생성 필요
            if not excerpt or len(excerpt.strip()) < 100:
                needs_ai_content = True
                logger.info(f"excerpt 없음, AI 글 생성 필요: {article.get('title')}")

            # 모든 기사를 "news" 카테고리로 설정 (자동 분류 시스템 제거)
            category = "news"

            # source 정보 파싱 (source_id에서 실제 이름 추출)
            source_name = article.get("source_id", "").split("_")[-1] if article.get("source_id") else ""
            if not source_name:
                # link에서 도메인 추출
                link = article.get("link", "")
                if link:
                    from urllib.parse import urlparse
                    domain = urlparse(link).netloc
                    source_name = domain.replace("www.", "").replace(".com", "").replace(".co.kr", "")

            formatted = {
                "title": article.get("title", ""),
                "url": article.get("link", ""),  # Real-Time API는 'link' 필드 사용
                "excerpt": excerpt,
                "needs_ai_content": needs_ai_content,  # AI 생성 필요 여부
                "thumbnail": thumbnail,
                "publisher": {
                    "name": source_name or "Unknown",
                    "url": ""  # Real-Time API는 publisher URL 정보를 제공하지 않음
                },
                "authors": [],  # Real-Time API는 저자 정보를 제공하지 않을 수 있음
                "date": article.get("published_at", "") or article.get("pub_date", ""),
                "keywords": [],  # Real-Time API는 키워드를 제공하지 않을 수 있음
                "category": category,
                "language": article.get("language", "ko"),
                "source_api": "realtime"
            }
            formatted_articles.append(formatted)

        return formatted_articles

def format_articles_for_display(articles: List[Dict]) -> None:
    """
    뉴스 기사 목록을 출력용으로 포맷팅하는 함수
    
    Args:
        articles (list): 뉴스 기사 목록
    """
    if not articles:
        print("표시할 뉴스가 없습니다.")
        return
    
    print(f"총 {len(articles)}개의 뉴스 기사\n")
    
    for i, article in enumerate(articles, 1):
        print(f"[{i}] {article.get('title')}")
        print(f"출처: {article.get('publisher', {}).get('name')}")
        
        # 날짜 포맷팅
        if article.get('date'):
            try:
                date_str = article.get('date')
                if 'T' in date_str:  # ISO 형식 (예: 2023-10-12T15:30:45Z)
                    date_obj = datetime.fromisoformat(date_str.replace('Z', '+00:00'))
                    formatted_date = date_obj.strftime("%Y-%m-%d %H:%M")
                    print(f"게시 시간: {formatted_date}")
            except Exception as e:
                print(f"게시 시간: {date_str}")
        
        print(f"URL: {article.get('url')}")
        if article.get('excerpt'):
            print(f"요약: {article.get('excerpt')}")
        print("-" * 50)

def test_api():
    """API 테스트 함수"""
    print("\n=== 뉴스파즈 API 테스트 ===\n")
    
    # Bonai API 테스트
    print("\n[Bonai News API 테스트]")
    try:
        bonai_api = RapidNewsAPI("bonai")
        trending_news = bonai_api.get_trending_news(language="ko", limit=3)
        format_articles_for_display(trending_news)
    except Exception as e:
        print(f"Bonai API 테스트 실패: {e}")
    
    # Real-Time News API 테스트
    print("\n[Real-Time News Data API 테스트]")
    try:
        realtime_api = RapidNewsAPI("realtime")
        trending_news = realtime_api.get_trending_news(language="ko", limit=3)
        format_articles_for_display(trending_news)
    except Exception as e:
        print(f"Real-Time API 테스트 실패: {e}")
    
    # 현재 활성 API 테스트
    active_api_type = config.ACTIVE_API
    print(f"\n[현재 선택된 API ({active_api_type}) 테스트]")
    api = RapidNewsAPI()
    
    # 1. 트렌딩 뉴스 가져오기
    print("\n[트렌딩 뉴스]")
    trending_news = api.get_trending_news(language="ko", limit=3)
    format_articles_for_display(trending_news)
    
    # 2. 키워드 검색
    keyword = "인공지능"  # 검색할 키워드
    print(f"\n['{keyword}' 검색 결과]")
    search_results = api.search_news(query=keyword, language="ko", limit=3)
    format_articles_for_display(search_results)
    
    # 3. 기사 내용 가져오기 (첫 번째 검색 결과)
    if search_results:
        article_url = search_results[0].get("url")
        print(f"\n[기사 내용 가져오기: {article_url}]")
        article_content = api.get_article_content(article_url)
        if article_content:
            print(f"제목: {article_content.get('title')}")
            content = article_content.get('content', '')
            print(f"내용 일부: {content[:200]}..." if len(content) > 200 else f"내용: {content}")

if __name__ == "__main__":
    test_api()