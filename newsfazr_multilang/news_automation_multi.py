# news_automation_multi.py - 다국어 뉴스 자동화 메인 스크립트
import requests
import json
import time
import schedule
import logging
import random
import os
import csv
import re
from datetime import datetime
from pathlib import Path
import sys
from functools import wraps

# 로컬 모듈 불러오기
try:
    import config_multi as config
    from rapid_news_api import RapidNewsAPI
    from rss_news_api import RSSNewsAPI
    from claude_api import ClaudeAPI
    from coupang_affiliate import CoupangAffiliate
except ImportError as e:
    print(f"모듈 가져오기 실패: {e}")
    sys.exit(1)

# 로깅 설정
logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(config.LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("NewsFazrMulti")


def retry_on_failure(max_retries=3, delay=2, backoff=2):
    """실패 시 재시도하는 데코레이터"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            retry_delay = delay
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except requests.exceptions.RequestException as e:
                    if attempt == max_retries - 1:
                        logger.error(f"{func.__name__} 최종 실패 ({max_retries}회 시도): {e}")
                        raise
                    else:
                        logger.warning(f"{func.__name__} 실패 (시도 {attempt + 1}/{max_retries}): {e}. {retry_delay}초 후 재시도...")
                        time.sleep(retry_delay)
                        retry_delay *= backoff
                except Exception as e:
                    logger.error(f"{func.__name__} 예상치 못한 오류: {e}")
                    raise
            return None
        return wrapper
    return decorator


class WordPressAPI:
    """워드프레스 API 클라이언트"""

    def __init__(self, wp_url, wp_username, wp_password):
        self.wp_url = wp_url
        self.wp_username = wp_username
        self.wp_password = wp_password
        self.wp_api_url = f"{wp_url}/wp-json/wp/v2"
        logger.info(f"WordPress API 초기화: {wp_url}")

    @retry_on_failure(max_retries=3, delay=2)
    def create_post(self, post_data):
        """워드프레스에 새 게시물 생성"""
        endpoint = f"{self.wp_api_url}/posts"

        # UTF-8 인코딩 명시 (한글 깨짐 방지)
        headers = {
            'Content-Type': 'application/json; charset=utf-8'
        }

        # JSON 직렬화 시 ensure_ascii=False로 한글 그대로 전송
        import json as json_lib
        json_data = json_lib.dumps(post_data, ensure_ascii=False).encode('utf-8')

        response = requests.post(
            endpoint,
            auth=(self.wp_username, self.wp_password),
            data=json_data,
            headers=headers,
            timeout=30
        )
        response.raise_for_status()
        result = response.json()
        logger.info(f"게시물 생성 성공 (ID: {result.get('id')}, 제목: {post_data.get('title')})")
        return result

    @retry_on_failure(max_retries=2, delay=1)
    def upload_media(self, image_url, post_id=None, alt_text=""):
        """이미지 URL에서 워드프레스로 미디어 업로드

        Args:
            image_url: 이미지 URL
            post_id: 연결할 포스트 ID (선택)
            alt_text: 이미지 ALT 텍스트 (SEO용)
        """
        if not image_url:
            return None, None

        image_response = requests.get(image_url, stream=True, timeout=20)
        image_response.raise_for_status()

        file_name = os.path.basename(image_url.split("?")[0])
        if not file_name or '.' not in file_name:
            file_name = f"image_{int(time.time())}.jpg"

        temp_file = Path(f"/tmp/{file_name}")
        with open(temp_file, "wb") as f:
            for chunk in image_response.iter_content(chunk_size=8192):
                f.write(chunk)

        with open(temp_file, 'rb') as file_obj:
            files = {'file': file_obj}
            data = {}
            if post_id:
                data = {'post': post_id}

            # ALT 텍스트 추가 (SEO 개선)
            if alt_text:
                data['alt_text'] = alt_text

            upload_response = requests.post(
                f"{self.wp_api_url}/media",
                auth=(self.wp_username, self.wp_password),
                files=files,
                data=data,
                timeout=30
            )
            upload_response.raise_for_status()

        if temp_file.exists():
            temp_file.unlink()

        result = upload_response.json()
        media_id = result.get('id')

        # 업로드 후 ALT 텍스트 업데이트 (WordPress API 특성상 필요)
        if alt_text and media_id:
            try:
                update_response = requests.post(
                    f"{self.wp_api_url}/media/{media_id}",
                    auth=(self.wp_username, self.wp_password),
                    json={"alt_text": alt_text},
                    timeout=10
                )
                update_response.raise_for_status()
                logger.info(f"이미지 ALT 텍스트 설정 완료: {alt_text}")
            except Exception as e:
                logger.warning(f"ALT 텍스트 설정 실패 (계속 진행): {e}")

        logger.info(f"이미지 업로드 성공 (ID: {media_id})")
        return media_id, result.get('source_url')

    def set_featured_image(self, post_id, media_id):
        """포스트의 대표 이미지 설정"""
        if not post_id or not media_id:
            return False

        endpoint = f"{self.wp_api_url}/posts/{post_id}"
        try:
            response = requests.post(
                endpoint,
                auth=(self.wp_username, self.wp_password),
                json={"featured_media": media_id}
            )
            response.raise_for_status()
            logger.info(f"대표 이미지 설정 성공 (포스트 ID: {post_id}, 미디어 ID: {media_id})")
            return True
        except requests.exceptions.RequestException as e:
            logger.error(f"대표 이미지 설정 실패: {e}")
            return False

    def get_or_create_tag(self, tag_name):
        """태그 이름으로 태그 ID 가져오기 또는 생성"""
        try:
            # 태그 검색
            endpoint = f"{self.wp_api_url}/tags"
            params = {"search": tag_name}

            response = requests.get(
                endpoint,
                auth=(self.wp_username, self.wp_password),
                params=params,
                timeout=10
            )
            response.raise_for_status()
            tags = response.json()

            # 정확히 일치하는 태그 찾기
            for tag in tags:
                if tag.get('name', '').lower() == tag_name.lower():
                    logger.debug(f"기존 태그 발견: {tag_name} (ID: {tag.get('id')})")
                    return tag.get('id')

            # 태그가 없으면 생성
            create_response = requests.post(
                endpoint,
                auth=(self.wp_username, self.wp_password),
                json={"name": tag_name},
                timeout=10
            )
            create_response.raise_for_status()
            new_tag = create_response.json()
            logger.debug(f"새 태그 생성: {tag_name} (ID: {new_tag.get('id')})")
            return new_tag.get('id')

        except Exception as e:
            logger.warning(f"태그 처리 실패 ({tag_name}): {e}")
            return None

    def check_url_exists(self, source_url):
        """WordPress에 이미 같은 source_url을 가진 포스트가 있는지 확인"""
        try:
            # WordPress REST API로 meta 필드 검색
            # 최근 100개 포스트만 확인 (성능을 위해)
            endpoint = f"{self.wp_api_url}/posts"
            params = {
                "per_page": 100,
                "orderby": "date",
                "order": "desc"
            }

            response = requests.get(
                endpoint,
                auth=(self.wp_username, self.wp_password),
                params=params,
                timeout=10
            )
            response.raise_for_status()
            posts = response.json()

            # 각 포스트의 meta 데이터에서 source_url 확인
            for post in posts:
                post_meta = post.get('meta', {})
                if post_meta.get('source_url') == source_url:
                    logger.info(f"중복 URL 발견: {source_url} (포스트 ID: {post.get('id')})")
                    return True

            return False

        except Exception as e:
            logger.warning(f"WordPress 중복 확인 실패: {e}, 로컬 파일로만 확인")
            return False


class MultilangNewsAutomation:
    """다국어 뉴스 자동화 클래스"""

    def __init__(self):
        """자동화 클래스 초기화"""
        # API 클라이언트 초기화
        self.news_api = RapidNewsAPI()
        self.rss_api = RSSNewsAPI()
        self.claude_api = ClaudeAPI(
            api_key=config.CLAUDE_API_KEY,
            model=config.CLAUDE_MODEL
        )

        # 국가별 WordPress 클라이언트 초기화
        self.wp_clients = {}
        for country_code, country_config in config.COUNTRIES.items():
            if country_config['enabled'] and country_config['wordpress_url']:
                self.wp_clients[country_code] = WordPressAPI(
                    country_config['wordpress_url'],
                    config.WP_USERNAME,
                    config.WP_APP_PASSWORD
                )

        # 쿠팡 어필리에이트 초기화 (한국만)
        self.coupang = None
        kr_config = config.COUNTRIES.get('kr', {})
        if kr_config.get('use_coupang') and kr_config.get('coupang_partner_id') and kr_config.get('coupang_tracking_code'):
            try:
                self.coupang = CoupangAffiliate(
                    kr_config['coupang_partner_id'],
                    kr_config['coupang_tracking_code']
                )
                logger.info("쿠팡 어필리에이트 초기화 완료 (한국 전용)")
            except Exception as e:
                logger.warning(f"쿠팡 어필리에이트 초기화 실패: {e}")
                self.coupang = None

        # 국가별 처리된 URL 목록 로드
        self.processed_urls = {}
        for country_code in config.COUNTRIES.keys():
            self.processed_urls[country_code] = self.load_processed_urls(country_code)

        # 통계 정보
        self.stats = {
            "total_attempts": 0,
            "successful_posts": 0,
            "failed_posts": 0,
            "start_time": datetime.now(),
            "last_post_time": None,
            "total_cost": 0.0  # Claude API 비용
        }

        # 순차 게시를 위한 국가 인덱스
        self.current_country_index = 0

        logger.info("다국어 뉴스 자동화 초기화 완료")
        logger.info(f"활성화된 국가: {[code for code, cfg in config.COUNTRIES.items() if cfg['enabled']]}")

    def is_korean_entertainment_news(self, article):
        """한국 연예 뉴스인지 확인 (Nate 연예 카테고리는 이미 한국 연예 뉴스이므로 간소화)"""
        title = article.get('title', '')
        description = article.get('description', '') or article.get('excerpt', '') or ''
        full_text = f"{title} {description}".lower()

        # 1단계: 비극적/부정적 뉴스 키워드 체크 (하나라도 있으면 제외)
        for keyword in config.EXCLUDE_NEGATIVE_KEYWORDS:
            if keyword.lower() in full_text:
                logger.info(f"비극적 뉴스 제외: {title} (키워드: {keyword})")
                return False

        # 2단계: 외국 연예인 키워드 체크 (하나라도 있으면 제외)
        for keyword in config.EXCLUDE_FOREIGN_KEYWORDS:
            if keyword.lower() in full_text:
                logger.debug(f"외국 연예인 뉴스 제외: {title} (키워드: {keyword})")
                return False

        # Nate 연예 카테고리는 이미 한국 연예 뉴스이므로 나머지는 모두 포함
        logger.debug(f"한국 연예 뉴스 선택: {title}")
        return True

    def extract_focus_keyword_with_ai(self, translated_title, language):
        """AI로 포커스 키워드 추출 (제목에서 고유명사 중심, 1-2개 단어)

        Args:
            translated_title: 번역된 제목
            language: 대상 언어 (English, Japanese, Thai, etc.)

        Returns:
            str: 추출된 포커스 키워드 (1-2 단어)
        """
        prompt = f"""You are an SEO expert. Extract 1-2 focus keywords from this {language} news title.

Focus keywords should be:
- Proper nouns (person names, places, brands, food names, events, etc.)
- Most relevant to the article's main topic
- Short (1-3 words maximum)
- Good for SEO (searchable keywords)

News Title: {translated_title}

Return ONLY the keywords (1-2 words), nothing else.
If multiple keywords, separate with space (e.g., "Han Ye-seul" or "Han Ye-seul Gangnam").
Do not include any explanation or extra text.

Keywords:"""

        try:
            message = self.claude_api.client.messages.create(
                model=self.claude_api.model,
                max_tokens=50,
                temperature=0.3,
                messages=[{"role": "user", "content": prompt}]
            )

            if message.content and len(message.content) > 0:
                keywords = message.content[0].text.strip().lower()
                # 불필요한 문자 정리 (쉼표, 슬래시, 따옴표 등)
                keywords = keywords.replace(',', ' ').replace('/', ' ').replace('"', '').replace("'", '')
                # 여러 공백을 하나로
                keywords = ' '.join(keywords.split())
                # 최대 3단어로 제한
                keywords = ' '.join(keywords.split()[:3])

                logger.info(f"AI 추출 포커스 키워드: {keywords}")
                return keywords
            else:
                # AI 실패 시 제목 첫 1-2단어 사용 (백업)
                fallback = ' '.join(translated_title.split()[:2]).lower()
                logger.warning(f"AI 추출 실패, 제목 사용: {fallback}")
                return fallback

        except Exception as e:
            # 예외 발생 시 제목 첫 1-2단어 사용 (백업)
            fallback = ' '.join(translated_title.split()[:2]).lower()
            logger.warning(f"AI 포커스 키워드 추출 오류: {e}, 제목 사용: {fallback}")
            return fallback

    def load_processed_urls(self, country_code):
        """이미 처리한 URL 목록 불러오기"""
        filename = config.PROCESSED_URLS_FILE_TEMPLATE.format(country=country_code)
        try:
            if os.path.exists(filename):
                with open(filename, 'r') as f:
                    return json.load(f)
            return []
        except Exception as e:
            logger.error(f"처리된 URL 목록 로드 실패 ({country_code}): {e}")
            return []

    def save_processed_urls(self, country_code):
        """처리한 URL 목록 저장하기"""
        filename = config.PROCESSED_URLS_FILE_TEMPLATE.format(country=country_code)
        try:
            urls = self.processed_urls[country_code]
            if len(urls) > config.MAX_PROCESSED_URLS:
                logger.info(f"처리된 URL이 {len(urls)}개로 최대치를 초과하여 오래된 항목 제거 ({country_code})")
                self.processed_urls[country_code] = urls[-config.MAX_PROCESSED_URLS:]

            with open(filename, 'w') as f:
                json.dump(self.processed_urls[country_code], f, indent=2)

            logger.debug(f"처리된 URL {len(self.processed_urls[country_code])}개 저장 완료 ({country_code})")
        except Exception as e:
            logger.error(f"처리된 URL 목록 저장 실패 ({country_code}): {e}")

    def load_site_links_from_csv(self, csv_url):
        """CSV에서 사이트 링크 로드"""
        if not csv_url:
            return config.DEFAULT_SITE_LINKS

        try:
            csv_response = requests.get(csv_url, timeout=10)
            csv_response.raise_for_status()
            csv_response.encoding = 'utf-8'

            csv_content = csv_response.text
            csv_reader = csv.DictReader(csv_content.splitlines())

            site_links = []
            for row in csv_reader:
                if len(row) >= 2:
                    keys = list(row.keys())
                    name = row.get(keys[0], '').strip() if row.get(keys[0]) else ''
                    url = row.get(keys[1], '').strip() if row.get(keys[1]) else ''
                    if name and url:
                        site_links.append({"name": name, "url": url})

            logger.info(f"CSV에서 {len(site_links)}개 링크 로드 성공")
            return site_links if site_links else config.DEFAULT_SITE_LINKS

        except Exception as e:
            logger.warning(f"CSV 로드 실패, 기본 링크 사용: {e}")
            return config.DEFAULT_SITE_LINKS

    def generate_amazon_affiliate_button(self, article_content, translated_title="", country_code="us"):
        """Amazon 어필리에이트 버튼 자동 생성

        Args:
            article_content: 기사 내용 (키워드 매칭용)
            translated_title: 번역된 제목 (키워드 매칭용)
            country_code: 국가 코드 (한국은 Daily Deals만)

        Returns:
            str: Amazon 버튼 HTML
        """
        if not config.AMAZON_AFFILIATE_ENABLED:
            return ""

        # 한국은 Daily Deals 하나만
        if country_code == "kr":
            amazon_button_html = f"""
<div class="amazon-affiliate" style="background: linear-gradient(135deg, #ff9900 0%, #ff7700 100%); padding: 20px; margin: 20px 0; border-radius: 10px; box-shadow: 0 6px 12px rgba(255, 153, 0, 0.3);">
    <a href="https://amzn.to/4omCc7Z" target="_blank" rel="nofollow sponsored" style="display: block; background: white; color: #ff9900; padding: 15px 30px; text-decoration: none; border-radius: 6px; font-weight: bold; text-align: center; font-size: 16px; transition: all 0.3s ease; box-shadow: 0 3px 6px rgba(0,0,0,0.2);">⚡ 아마존 오늘의 대박 할인</a>
    <p style="margin: 12px 0 0 0; font-size: 11px; color: #ffeb3b; text-align: center;"><em>As an Amazon Associate, we earn from qualifying purchases.</em></p>
</div>
            """
            logger.info(f"[{country_code}] Amazon 어필리에이트 버튼 생성 (Daily Deals만)")
            return amazon_button_html

        # 다른 국가는 3개 버튼 (기존 로직)
        # 키워드 매칭 (제목 + 내용에서 검색)
        search_text = f"{translated_title} {article_content}".lower()

        # 매칭되는 검색어 찾기
        matched_keyword = "default"
        for keyword, search_term in config.AMAZON_SEARCH_KEYWORDS.items():
            if keyword != "default" and keyword.lower() in search_text:
                matched_keyword = keyword
                break

        # 검색어 가져오기
        search_term = config.AMAZON_SEARCH_KEYWORDS.get(matched_keyword, config.AMAZON_SEARCH_KEYWORDS["default"])

        # Amazon 검색 링크 생성
        amazon_link = f"https://www.amazon.com/s?k={search_term}&tag={config.AMAZON_AFFILIATE_TAG}"

        logger.info(f"Amazon 어필리에이트 버튼 생성 (키워드: {matched_keyword}, 검색어: {search_term})")

        # 버튼 HTML 생성 (고정 링크 사용)
        amazon_button_html = f"""
<div class="amazon-affiliate" style="background: linear-gradient(135deg, #ff9900 0%, #ff7700 100%); padding: 25px; margin: 30px 0; border-radius: 10px; box-shadow: 0 6px 12px rgba(255, 153, 0, 0.3);">
    <h4 style="margin: 0 0 15px 0; color: white; font-size: 18px; text-align: center;">🛍️ Shop Popular Products</h4>
    <a href="https://amzn.to/4omCc7Z" target="_blank" rel="nofollow sponsored" style="display: block; background: white; color: #ff9900; padding: 15px 30px; text-decoration: none; border-radius: 6px; font-weight: bold; text-align: center; font-size: 16px; transition: all 0.3s ease; box-shadow: 0 3px 6px rgba(0,0,0,0.2); margin-bottom: 10px;">⚡ Today's Daily Deals</a>
    <a href="https://amzn.to/49giNkK" target="_blank" rel="nofollow sponsored" style="display: block; background: white; color: #ff9900; padding: 15px 30px; text-decoration: none; border-radius: 6px; font-weight: bold; text-align: center; font-size: 16px; transition: all 0.3s ease; box-shadow: 0 3px 6px rgba(0,0,0,0.2); margin-bottom: 10px;">💄 Discover Beauty Products</a>
    <a href="https://amzn.to/4n4QGbz" target="_blank" rel="nofollow sponsored" style="display: block; background: white; color: #ff9900; padding: 15px 30px; text-decoration: none; border-radius: 6px; font-weight: bold; text-align: center; font-size: 16px; transition: all 0.3s ease; box-shadow: 0 3px 6px rgba(0,0,0,0.2); margin-bottom: 10px;">🍜 Try Food & Snacks</a>
    <p style="margin: 15px 0 0 0; font-size: 11px; color: #ffeb3b; text-align: center;"><em>As an Amazon Associate, we earn from qualifying purchases.</em></p>
</div>
        """

        return amazon_button_html

    def format_article_content(self, article, rewritten_content, country_code, translated_title=None, focus_keyword="", uploaded_image_url=""):
        """기사 내용을 워드프레스 포맷으로 변환

        Args:
            article: 뉴스 기사 데이터
            rewritten_content: Claude AI로 재작성된 내용
            country_code: 국가 코드
            translated_title: 번역된 제목
            focus_keyword: SEO 포커스 키워드
            uploaded_image_url: WordPress에 업로드된 이미지 URL (본문용)
        """
        # Publisher name: URL에서 도메인 추출 (API 데이터 인코딩 문제 우회)
        article_url = article.get('url', '')
        publisher_name = article.get('publisher', {}).get('name', 'Unknown')

        # 한국 주요 언론사 도메인 매핑
        domain_mapping = {
            'nate.com': 'Nate News',
            'naver.com': 'Naver News',
            'daum.net': 'Daum News',
            'chosun.com': 'Chosun Ilbo',
            'joins.com': 'JoongAng Ilbo',
            'donga.com': 'Dong-A Ilbo',
            'ytn.co.kr': 'YTN',
            'jtbc.co.kr': 'JTBC',
            'sbs.co.kr': 'SBS',
            'kbs.co.kr': 'KBS',
            'mbc.co.kr': 'MBC',
            'mk.co.kr': 'Maeil Business',
            'hankyung.com': 'Hankyung',
            'mt.co.kr': 'Money Today',
            'newsen.com': 'Newsen',
            'star.mt.co.kr': 'Star News',
            'tenasia.hankyung.com': 'TenAsia',
            'isplus.com': 'Ilgan Sports',
            'sedaily.com': 'Seoul Economics',
            'edaily.co.kr': 'Edaily',
            'news1.kr': 'News1',
            'nocutnews.co.kr': 'Nocut News',
            'newsis.com': 'Newsis'
        }

        # URL에서 도메인 추출하여 매핑
        if article_url:
            try:
                from urllib.parse import urlparse
                parsed = urlparse(article_url)
                domain = parsed.netloc.replace('www.', '').replace('news.', '')

                # 도메인 매핑 확인
                for key, value in domain_mapping.items():
                    if key in domain:
                        publisher_name = value
                        break
            except Exception as e:
                logger.warning(f"URL 파싱 실패: {e}")

        original_title = article.get('title', 'No Title')
        article_title = translated_title if translated_title else article.get('title', '제목 없음')

        country_config = config.COUNTRIES[country_code]

        # 원본 뉴스 출처 (한국은 한국어, 다른 국가는 영어)
        if country_code == "kr":
            source_header = f"""
        <div class="original-news-link" style="background: #e8f5e9; padding: 20px; margin: 20px 0 30px 0; border-left: 5px solid #4caf50; border-radius: 4px;">
            <p style="margin: 0 0 10px 0; font-size: 13px; color: #2e7d32; font-weight: bold;">📰 원본 뉴스 출처</p>
            <p style="margin: 0 0 8px 0; font-size: 14px;"><strong>언론사:</strong> {publisher_name}</p>
            <p style="margin: 0 0 12px 0; font-size: 14px;"><strong>원본 제목:</strong> {original_title}</p>
            <a href="{article_url}" target="_blank" rel="noopener" style="display: inline-block; background: #4caf50; color: white; padding: 10px 20px; text-decoration: none; border-radius: 4px; font-weight: bold; font-size: 14px;">🔗 원문 기사 보러가기</a>
            <p style="margin: 12px 0 0 0; font-size: 12px; color: #666; line-height: 1.5;">
                <em>이 기사는 원본 뉴스를 요약하고 재구성한 것입니다. 전체 내용은 위의 원문 링크를 참조하세요.</em>
            </p>
        </div>
        """
        else:
            source_header = f"""
        <div class="original-news-link" style="background: #e8f5e9; padding: 20px; margin: 20px 0 30px 0; border-left: 5px solid #4caf50; border-radius: 4px;">
            <p style="margin: 0 0 10px 0; font-size: 13px; color: #2e7d32; font-weight: bold;">📰 ORIGINAL NEWS SOURCE</p>
            <p style="margin: 0 0 8px 0; font-size: 14px;"><strong>Publisher:</strong> {publisher_name}</p>
            <p style="margin: 0 0 12px 0; font-size: 14px;"><strong>Original Title:</strong> {original_title}</p>
            <a href="{article_url}" target="_blank" rel="noopener" style="display: inline-block; background: #4caf50; color: white; padding: 10px 20px; text-decoration: none; border-radius: 4px; font-weight: bold; font-size: 14px;">🔗 Read Full Original Article</a>
            <p style="margin: 12px 0 0 0; font-size: 12px; color: #666; line-height: 1.5;">
                <em>This article is a translated and summarized version of the original Korean news. For complete information, please visit the source link above.</em>
            </p>
        </div>
        """

        # 썸네일 이미지 HTML (WordPress에 업로드된 URL 사용)
        if uploaded_image_url:
            thumbnail_html = f"""
            <div class="thumbnail-wrapper" style="margin: 20px 0;">
                <img src="{uploaded_image_url}" alt="{focus_keyword}" style="width: 100%; height: auto; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.1);" />
            </div>
            """
        else:
            thumbnail_html = ""

        # 내부 링크 제거 (수동으로 관리)
        country_config = config.COUNTRIES[country_code]
        internal_links_html = ""

        # AI 재작성된 메인 콘텐츠 (썸네일, 재작성 내용만 포함)
        main_content = f"""
        <div class="news-content">
            {thumbnail_html}
            {rewritten_content}
        </div>
        """

        # 사이트 링크 버튼 (CSV에서 로드) - 랜덤 3개 선택
        site_links = self.load_site_links_from_csv(country_config.get('csv_url'))
        num_to_select = min(3, len(site_links))
        selected_sites = random.sample(site_links, num_to_select)

        site_links_html = """
        <hr style="margin: 30px 0;" />
        <div class="fazr-links" style="padding: 20px 0;">
            <h4 style="text-align: center; margin-bottom: 20px;">🔗 More Content</h4>
            <div style="display: flex; flex-direction: column; gap: 10px; width: 100%;">
        """

        for site in selected_sites:
            site_links_html += f"""
                <a class="wp-block-button__link has-medium-font-size wp-element-button" href="{site['url']}" style="background-color: var(--ast-global-color-0); color: #ffffff; padding: 15px 24px; text-decoration: none; border-radius: 5px; display: block; width: 100%; font-weight: normal; text-align: center; transition: all 0.3s ease; box-sizing: border-box;">{site['name']}</a>
            """

        site_links_html += """
            </div>
        </div>
        """

        # 저작권 고지 (한국은 한글, 다른 국가는 영문)
        if country_code == "kr":
            copyright_notice = f"""
        <div class="copyright-notice" style="margin-top: 30px; padding: 15px; background: #fff3cd; border: 1px solid #ffc107; border-radius: 5px;">
            <p style="margin: 0; font-size: 12px; color: #856404;">
                <strong>📋 저작권 안내:</strong> 본 콘텐츠의 저작권은 원저작자 {publisher_name}에게 있습니다.
                이 페이지는 기사를 요약하고 소개하기 위해 작성되었습니다. 전체 내용은 원문 링크에서 확인하실 수 있습니다.
                무단 전재 및 재배포를 금지합니다.
            </p>
        </div>
        """
        else:
            copyright_notice = f"""
        <div class="copyright-notice" style="margin-top: 30px; padding: 15px; background: #fff3cd; border: 1px solid #ffc107; border-radius: 5px;">
            <p style="margin: 0; font-size: 12px; color: #856404;">
                <strong>📋 Copyright Notice:</strong> The copyright of this content belongs to the original author, {publisher_name}.
                This page is created for the purpose of summarizing and introducing the article. The full content can be found at the original link.
                Unauthorized reproduction and redistribution are prohibited.
            </p>
        </div>
        """

        # 포커스 키워드로 시작하는 소개 문장 (SEO 최적화 - ORIGINAL NEWS SOURCE 바로 앞에 위치)
        # 한국어는 한글로, 다른 언어는 영어로
        if country_code == "kr":
            focus_intro = f'<p><strong>{original_title}</strong>에 대한 최신 뉴스를 소개합니다.</p>'
        else:
            focus_intro = f'<p><strong>{focus_keyword.title()}</strong> has become a trending topic in Korean entertainment news.</p>'

        # 쿠팡 어필리에이트 버튼 생성 (한국만)
        coupang_buttons = ""
        if country_code == "kr" and self.coupang and country_config.get('use_coupang'):
            try:
                # 뉴스 카테고리와 제목으로 쿠팡 링크 생성
                news_category = article.get('category', 'general').lower()
                coupang_buttons = self.coupang.create_html(news_category, original_title)
                logger.info(f"쿠팡 어필리에이트 버튼 생성 완료 (카테고리: {news_category})")
            except Exception as e:
                logger.warning(f"쿠팡 버튼 생성 실패: {e}")
                coupang_buttons = ""

        # Amazon 어필리에이트 버튼 생성 (한국은 목차 바로 아래)
        amazon_buttons = ""
        if country_config.get('use_amazon'):
            amazon_buttons = self.generate_amazon_affiliate_button(rewritten_content, translated_title, country_code)

        # 캐러셀 숏코드 (한국만)
        carousel_shortcode = ""
        if country_code == "kr" and country_config.get('use_carousel'):
            carousel_shortcode = '[fazr_carousel items="5" interval="3000" gap="0" sheet="2"]'

        # 전체 콘텐츠 구성
        # 한국: Amazon 버튼을 목차 바로 아래 배치
        # 다른 국가: Amazon 버튼은 맨 아래
        if country_code == "kr":
            content = f"""
        {focus_intro}
        {source_header}
        {amazon_buttons}
        {main_content}
        {site_links_html}
        {carousel_shortcode}
        {coupang_buttons}
        {copyright_notice}
        """
        else:
            content = f"""
        {focus_intro}
        {source_header}
        {main_content}
        {site_links_html}
        {carousel_shortcode}
        {coupang_buttons}
        {copyright_notice}
        {amazon_buttons}
        """

        return content

    def publish_article(self, article, country_code, is_test=False):
        """뉴스 기사를 Claude로 재작성하고 WordPress에 게시

        Args:
            article: 뉴스 기사 데이터
            country_code: 국가 코드 (예: 'us', 'jp')
            is_test: 테스트 모드 (True이면 임시글로 저장)
        """
        self.stats["total_attempts"] += 1

        country_config = config.COUNTRIES[country_code]

        # 이미 처리한 URL인지 확인 (로컬 파일)
        article_url = article.get('url')
        if article_url in self.processed_urls[country_code]:
            logger.info(f"[로컬 파일] 이미 처리된 URL 건너뜀 ({country_code}): {article_url}")
            return False

        # WordPress에 이미 있는지 확인 (API 호출)
        wp_client = self.wp_clients.get(country_code)
        if wp_client and wp_client.check_url_exists(article_url):
            logger.info(f"[WordPress] 이미 포스팅된 URL 건너뜀 ({country_code}): {article_url}")
            # 로컬 파일에도 추가하여 다음부터는 API 호출 안 하도록
            self.processed_urls[country_code].append(article_url)
            self.save_processed_urls(country_code)
            return False

        # Claude API로 재작성
        logger.info(f"[{country_code}] AI 재작성 시작: {article.get('title')}")

        # 기사 내용 추출 (여러 필드 시도)
        original_excerpt = (
            article.get('excerpt') or
            article.get('description') or
            article.get('summary') or
            article.get('content') or
            ''
        )

        # 내용이 너무 짧거나 없으면 제목이라도 사용
        if len(original_excerpt.strip()) < 50:
            original_excerpt = f"{article.get('title', '')}. {original_excerpt}"

        # 여전히 내용이 없으면 건너뜀
        if len(original_excerpt.strip()) < 30:
            logger.warning(f"[{country_code}] 기사 내용이 너무 짧아 건너뜀: {article.get('title')}")
            self.stats["failed_posts"] += 1
            return False

        logger.info(f"[{country_code}] 원문 길이: {len(original_excerpt)} 글자")

        # 기사 정보 추출
        original_title = article.get('title', '제목 없음')
        publisher = article.get('publisher', {}).get('name', 'Unknown')

        # 초기화: focus_keyword를 미리 선언 (에러 방지)
        focus_keyword = "한국뉴스" if country_code == "kr" else "korean news"

        # 제목 번역 (한국은 번역 건너뛰기)
        if country_code == "kr":
            # 한국어는 번역하지 않고 원본 그대로 사용
            translated_title = original_title
            logger.info(f"[{country_code}] 한국어이므로 번역 건너뜀: {original_title}")
        else:
            # 다른 국가는 번역 수행
            logger.info(f"[{country_code}] 제목 번역 시작: {original_title}")

            # 제목 번역용 간단한 프롬프트
            title_translation_prompt = f"Translate the following Korean title to {country_config['language']}. Only return the translated title, nothing else:\n\n{original_title}"

            try:
                message = self.claude_api.client.messages.create(
                    model=self.claude_api.model,
                    max_tokens=100,
                    temperature=0.3,
                    messages=[
                        {"role": "user", "content": title_translation_prompt}
                    ]
                )

                if message.content and len(message.content) > 0:
                    translated_title = message.content[0].text.strip()
                    logger.info(f"[{country_code}] 번역된 제목: {translated_title}")
                else:
                    logger.warning(f"[{country_code}] 제목 번역 실패, 원본 사용")
                    translated_title = original_title
            except Exception as e:
                logger.warning(f"[{country_code}] 제목 번역 오류: {e}, 원본 사용")
                translated_title = original_title

        # 포커스 키워드 추출 (번역된 제목에서 1-2개 주요 단어)
        # 불용어 제거 - 한국만 강화된 필터 적용 (명사만), 다른 국가는 기본 필터
        if country_code == "kr":
            # 한국 전용: 명사만 남도록 동사, 형용사, 부사, 조사 등 모두 제거
            stop_words = {
                # 관사, 대명사
                'a', 'an', 'the', 'in', 'on', 'at', 'for', 'to', 'of', 'is', 'was', 'are', 'were',
                'be', 'been', 'being', 'my', 'his', 'her', 'their', 'it', 'its', 'said', 'he', 'she',
                'they', 'but', 'and', 'or', 'with', 'from', 'by', 'as', 'this', 'that', 'these', 'those',
                'have', 'has', 'had', 'will', 'would', 'could', 'should', 'own', 'about', 'after', 'before',
                # 동사 (과거/현재/미래형 포함)
                'become', 'became', 'becomes', 'becoming', 'make', 'made', 'makes', 'making', 'get', 'got', 'gets', 'getting',
                'take', 'took', 'taken', 'takes', 'taking', 'give', 'gave', 'given', 'gives', 'giving',
                'find', 'found', 'finds', 'finding', 'tell', 'told', 'tells', 'telling', 'ask', 'asked', 'asks', 'asking',
                'work', 'worked', 'works', 'working', 'seem', 'seemed', 'seems', 'seeming', 'feel', 'felt', 'feels', 'feeling',
                'try', 'tried', 'tries', 'trying', 'leave', 'left', 'leaves', 'leaving', 'call', 'called', 'calls', 'calling',
                'show', 'showed', 'shown', 'shows', 'showing', 'turn', 'turned', 'turns', 'turning', 'move', 'moved', 'moves', 'moving',
                'like', 'liked', 'likes', 'liking', 'know', 'knew', 'known', 'knows', 'knowing', 'see', 'saw', 'seen', 'sees', 'seeing',
                'come', 'came', 'comes', 'coming', 'think', 'thought', 'thinks', 'thinking', 'look', 'looked', 'looks', 'looking',
                'want', 'wanted', 'wants', 'wanting', 'use', 'used', 'uses', 'using', 'go', 'went', 'gone', 'goes', 'going',
                'announce', 'announced', 'announces', 'announcing', 'reveal', 'revealed', 'reveals', 'revealing',
                'confirm', 'confirmed', 'confirms', 'confirming', 'deny', 'denied', 'denies', 'denying',
                # 형용사
                'new', 'old', 'good', 'bad', 'great', 'small', 'large', 'big', 'little', 'long', 'short',
                'high', 'low', 'early', 'late', 'young', 'different', 'same', 'few', 'many', 'much', 'several',
                'other', 'another', 'such', 'own', 'certain', 'next', 'last', 'first', 'second', 'third',
                'public', 'private', 'general', 'special', 'possible', 'important', 'social', 'national',
                # 부사
                'very', 'well', 'just', 'even', 'also', 'still', 'only', 'never', 'always', 'often', 'sometimes',
                'however', 'therefore', 'thus', 'then', 'now', 'here', 'there', 'where', 'when', 'why', 'how',
                'too', 'so', 'more', 'most', 'less', 'least', 'really', 'quite', 'rather', 'almost', 'enough',
                # 전치사, 접속사
                'into', 'onto', 'upon', 'over', 'under', 'between', 'among', 'through', 'during', 'without',
                'within', 'toward', 'towards', 'until', 'unless', 'while', 'since', 'because', 'although',
                'though', 'if', 'whether', 'than', 'nor', 'yet', 'either', 'neither', 'both',
                # 한국어 조사 및 불용어 (로마자 표기)
                '있습니다', '했습니다', '합니다', '입니다', '됩니다', '없습니다', '했다', '한다', '이다',
                # 기타 일반 불용어
                'may', 'might', 'must', 'can', 'cannot', 'shall', 'ought', 'need', 'dare', 'who', 'whom',
                'whose', 'which', 'what', 'whatever', 'whichever', 'whoever', 'whomever', 'yes', 'no',
                'not', 'dont', "don't", 'doesnt', "doesn't", 'didnt', "didn't", 'wont', "won't", 'wouldnt', "wouldn't",
                'cant', "can't", 'couldnt', "couldn't", 'shouldnt', "shouldn't", 'isnt', "isn't", 'arent', "aren't",
                'wasnt', "wasn't", 'werent', "weren't", 'hasnt', "hasn't", 'havent', "haven't", 'hadnt', "hadn't"
            }
        else:
            # 다른 국가: 기본 불용어만 제거
            stop_words = {
                'a', 'an', 'the', 'in', 'on', 'at', 'for', 'to', 'of', 'is', 'was', 'are', 'were',
                'be', 'been', 'being', 'my', 'his', 'her', 'their', 'it', 'its', 'said', 'he', 'she',
                'they', 'but', 'and', 'or', 'with', 'from', 'by', 'as', 'this', 'that', 'these', 'those',
                'have', 'has', 'had', 'will', 'would', 'could', 'should', 'own', 'about', 'after', 'before'
            }

        # 한국은 조사 제거 로직 추가
        if country_code == "kr":
            # 한국어 조사 패턴 (포커스 키워드용)
            korean_particles_focus = r'(은|는|이|가|을|를|의|에|에서|으로|로|부터|까지|와|과|도|만|조차|마저|서|에게|한테|께|보다|처럼|같이|밖에|뿐|라도|나마|커녕|든|든지)$'

            translated_words = []
            for word in translated_title.split():
                word_clean = word.strip('.,!?\"\'()[]:-–—')

                # 기본 조건 체크
                if len(word_clean) < 2 or word_clean.lower() in stop_words:
                    continue

                # 조사로 끝나는 단어는 조사 제거
                if re.search(korean_particles_focus, word_clean):
                    word_clean = re.sub(korean_particles_focus, '', word_clean)
                    if len(word_clean) < 2:  # 조사 제거 후 너무 짧으면 제외
                        continue

                translated_words.append(word_clean)
        else:
            # 다른 국가: 고유명사(인명/회사명) 우선 추출
            # 1단계: 대문자로 시작하는 연속된 단어 찾기 (예: "Seo Se-won")
            proper_nouns = []
            title_words = translated_title.split()
            i = 0
            while i < len(title_words):
                word = title_words[i].strip('.,!?\"\'()[]:-–—')
                # 대문자로 시작하고, 길이 2 이상이며, 불용어가 아닌 경우
                if word and len(word) > 1 and word[0].isupper() and word.lower() not in stop_words:
                    # 연속된 대문자 단어들을 하나의 고유명사로 묶음
                    noun_parts = [word]
                    j = i + 1
                    while j < len(title_words) and j < i + 3:  # 최대 3개 단어까지
                        next_word = title_words[j].strip('.,!?\"\'()[]:-–—\'s')  # 소유격 제거
                        if next_word and len(next_word) > 1 and next_word[0].isupper() and next_word.lower() not in stop_words:
                            noun_parts.append(next_word)
                            j += 1
                        else:
                            break
                    proper_nouns.append(' '.join(noun_parts))
                    i = j
                else:
                    i += 1

            # 2단계: 일반 키워드 추출 (백업용)
            translated_words = [
                word.strip('.,!?\"\'()[]:-–—')
                for word in translated_title.lower().split()
                if len(word.strip('.,!?\"\'()[]:-–—')) > 2 and word.lower() not in stop_words
            ]

        # 포커스 키워드 생성 (한국은 1단어만, 다른 국가는 AI 추출)
        if country_code == "kr":
            # 한국: 1개 단어만 (짧고 간결하게)
            focus_keyword_words = translated_words[:1]
            focus_keyword = ' '.join(focus_keyword_words) if focus_keyword_words else "한국뉴스"
        else:
            # 다른 국가: AI로 포커스 키워드 추출
            focus_keyword = self.extract_focus_keyword_with_ai(
                translated_title=translated_title,
                language=country_config['language']
            )

        logger.info(f"[{country_code}] 포커스 키워드: {focus_keyword}")

        # 언어별 프롬프트 템플릿 선택
        prompt_template = config.REWRITE_PROMPT_TEMPLATES.get(
            country_config['language'],
            config.REWRITE_PROMPT_TEMPLATES["English"]  # 기본값: 영어
        )

        # Claude API로 SEO 최적화 블로그 글 작성
        rewritten_content = self.claude_api.rewrite_article(
            content=original_excerpt,
            target_language=country_config['language'],
            prompt_template=prompt_template,
            max_tokens=config.CLAUDE_MAX_TOKENS,
            temperature=config.CLAUDE_TEMPERATURE,
            title=original_title,
            publisher=publisher,
            category="Entertainment",
            focus_keyword=focus_keyword
        )

        if not rewritten_content:
            logger.error(f"[{country_code}] AI 재작성 실패")
            self.stats["failed_posts"] += 1
            return False

        # 본문의 <h1> 태그를 <p> 태그로 변환 (SEO 최적화)
        rewritten_content = re.sub(r'<h1>(.*?)</h1>', r'<p>\1</p>', rewritten_content, flags=re.DOTALL)
        rewritten_content = re.sub(r'<h1\s+[^>]*>(.*?)</h1>', r'<p>\1</p>', rewritten_content, flags=re.DOTALL)
        logger.info(f"[{country_code}] 본문의 <h1> 태그를 <p>로 변환 완료")

        # 태그 생성 (재작성된 본문에서 주요 단어 추출)

        # 한국어 조사, 동사, 형용사, 부사 필터링 (한국 사이트만)
        if country_code == "kr":
            # 한국어 조사 패턴 (은/는/이/가/을/를/의/에/에서/으로/부터/까지/와/과/도/만/...)
            korean_particles = r'(은|는|이|가|을|를|의|에|에서|으로|로|부터|까지|와|과|도|만|조차|마저|서|에게|한테|께|보다|처럼|같이|밖에|뿐|라도|나마|커녕|든|든지)$'

            # 한국어 동사/형용사 어미 패턴
            korean_verb_endings = r'(하다|되다|시키다|하는|되는|한|된|하고|되고|했다|됐다|합니다|됩니다|있습니다|없습니다|하며|하면|하지|하기|하여|하니|했는|했던|할|될|했고|됐고)$'

            # 한국어 기타 불용 단어 (동사/부사/접속사)
            korean_stopwords = {
                '있습니다', '없습니다', '했습니다', '됩니다', '합니다', '입니다', '있다', '없다', '했다', '된다', '한다', '이다',
                '있는', '없는', '하는', '되는', '있던', '없던', '했던', '됐던', '하던', '이던',
                '있고', '없고', '하고', '되고', '이고', '있어', '없어', '해서', '돼서', '이어',
                '때문', '때문에', '말다툼으로', '살림하는', '촬영중단', '아버지의', '캄보디아서',
                '통해', '대해', '위해', '함께', '같이', '그리고', '하지만', '그래서', '또한', '또', '및', '등',
                '매우', '너무', '정말', '아주', '엄청', '굉장히', '상당히', '꽤', '좀', '약간',
                '모두', '전부', '모든', '일부', '각', '여러', '다른', '같은', '새로운', '최근'
            }

            # HTML 태그 제거
            text_only = re.sub(r'<[^>]+>', ' ', rewritten_content)

            # 텍스트를 단어로 분리하고 필터링
            content_words = []
            for word in text_only.split():
                word_clean = word.strip('.,!?\"\'()[]:-–—…')

                # 기본 조건 체크
                if len(word_clean) < 2:  # 2글자 미만 제외
                    continue
                if word_clean.lower() in stop_words:  # 영어 불용어
                    continue
                if word_clean in korean_stopwords:  # 한국어 불용어
                    continue

                # 조사로 끝나는 단어 제거 (예: 서동주는, 이민우家의)
                if re.search(korean_particles, word_clean):
                    # 조사를 제거한 명사 추출
                    word_clean = re.sub(korean_particles, '', word_clean)
                    if len(word_clean) < 2:  # 조사 제거 후 너무 짧으면 제외
                        continue

                # 동사/형용사 어미로 끝나는 단어 제거
                if re.search(korean_verb_endings, word_clean):
                    continue

                # 한자가 포함된 단어 제거 (예: 이민우家)
                # 한글(가-힣), 영문(a-zA-Z), 숫자(0-9)만 허용
                if not re.match(r'^[가-힣a-zA-Z0-9]+$', word_clean):
                    continue

                content_words.append(word_clean)

            # 단어 빈도수 계산
            from collections import Counter
            word_freq = Counter(content_words)

            # 가장 많이 나온 단어 추출 (포커스 키워드 제외, 중복 제거)
            common_words = []
            for word, count in word_freq.most_common(30):
                if word not in focus_keyword.split() and word not in common_words:
                    common_words.append(word)
                if len(common_words) >= 5:
                    break

            # 태그 생성: 포커스 키워드 + 본문 빈출 단어 + 기본 태그
            tags = []
            if focus_keyword:  # 포커스 키워드 추가
                tags.append(focus_keyword)
            tags.extend(common_words[:4])  # 본문에서 4개
            tags.extend(['K-POP', 'Korean Entertainment', 'Korean News'])  # 기본 태그

            # 중복 제거
            tags = list(dict.fromkeys(tags))[:10]  # 최대 10개

            logger.info(f"[{country_code}] 태그 (한국어 필터링 완료): {', '.join(tags)}")

        else:
            # 다른 국가: 기존 로직 (영어 태그)
            # HTML 태그 제거
            text_only = re.sub(r'<[^>]+>', ' ', rewritten_content)
            # 텍스트를 단어로 분리
            content_words = [
                word.strip('.,!?\"\'()[]:-–—')
                for word in text_only.lower().split()
                if len(word.strip('.,!?\"\'()[]:-–—')) > 3 and word.lower() not in stop_words
            ]

            # 단어 빈도수 계산
            from collections import Counter
            word_freq = Counter(content_words)
            # 가장 많이 나온 단어 5개 추출 (포커스 키워드 제외)
            common_words = [word for word, count in word_freq.most_common(20) if word not in focus_keyword.split()][:5]

            # 태그 생성: 번역된 제목의 주요 단어 + 본문의 빈출 단어 + 기본 태그
            tags = []
            tags.extend(translated_words[:3])  # 제목에서 3개
            tags.extend(common_words[:3])  # 본문에서 3개
            tags.extend(['K-POP', 'Korean Entertainment', 'Korean News'])  # 기본 태그

            # 중복 제거
            tags = list(dict.fromkeys(tags))[:10]  # 최대 10개

            logger.info(f"[{country_code}] 태그: {', '.join(tags)}")

        # 이미지 먼저 업로드 (본문에 사용하기 위해)
        uploaded_image_url = ""
        thumbnail_url = article.get('thumbnail')
        if thumbnail_url:
            try:
                wp_client_temp = self.wp_clients.get(country_code)
                if wp_client_temp:
                    media_id_temp, uploaded_image_url = wp_client_temp.upload_media(thumbnail_url, alt_text=focus_keyword)
                    logger.info(f"본문용 이미지 업로드 완료 (미디어 ID: {media_id_temp}, URL: {uploaded_image_url})")
            except Exception as e:
                logger.warning(f"본문용 이미지 업로드 실패 (계속 진행): {e}")
                uploaded_image_url = ""

        # 컨텐츠 포맷팅 (업로드된 이미지 URL 포함)
        content = self.format_article_content(article, rewritten_content, country_code, translated_title, focus_keyword, uploaded_image_url)

        # 태그를 WordPress에 맞게 변환 (태그 ID 배열로 변환)
        wp_client = self.wp_clients.get(country_code)
        tag_ids = []
        if wp_client:
            for tag_name in tags:
                tag_id = wp_client.get_or_create_tag(tag_name)
                if tag_id:
                    tag_ids.append(tag_id)
            logger.info(f"[{country_code}] 태그 ID 변환 완료: {len(tag_ids)}개")

        # SEO 제목 생성 (한국은 AI로 짧게 재생성, 다른 국가는 파워워드 추가)
        if country_code == "kr":
            # 한국: AI로 제목 재생성 (30-40자 이내, 간결하고 클릭 유도)
            logger.info(f"[{country_code}] AI로 제목 재생성 시작 (원제목: {translated_title})")

            title_generation_prompt = f"""다음 뉴스 제목을 30-40자 이내로 간결하게 재작성해주세요.
핵심 내용만 남기고, 불필요한 부가 설명은 제거하세요.
클릭을 유도하는 짧고 강렬한 제목으로 만들어주세요.

원본 제목: {translated_title}

재작성된 제목만 출력하세요 (부가 설명 없이):"""

            try:
                message = self.claude_api.client.messages.create(
                    model=self.claude_api.model,
                    max_tokens=100,
                    temperature=0.7,
                    messages=[
                        {"role": "user", "content": title_generation_prompt}
                    ]
                )

                if message.content and len(message.content) > 0:
                    seo_title = message.content[0].text.strip()
                    # 따옴표 제거 (AI가 가끔 따옴표로 감쌈)
                    seo_title = seo_title.strip('"\'')
                    logger.info(f"[{country_code}] AI 생성 제목: {seo_title}")
                else:
                    logger.warning(f"[{country_code}] 제목 생성 실패, 원본 일부 사용")
                    # 원본 제목 앞 40자만 사용
                    seo_title = translated_title[:40] + "..." if len(translated_title) > 40 else translated_title
            except Exception as e:
                logger.warning(f"[{country_code}] 제목 생성 오류: {e}, 원본 일부 사용")
                seo_title = translated_title[:40] + "..." if len(translated_title) > 40 else translated_title
        else:
            # 다른 국가: AI로 자극적인 제목 재생성 + 영어 파워워드를 맨 뒤에 배치 (Yoast SEO 인식용)
            logger.info(f"[{country_code}] AI로 제목 재생성 시작 (원제목: {translated_title})")

            # 언어별 자극적인 제목 생성 프롬프트
            language_configs = {
                "English": {
                    "prompt": f"Rewrite this Korean entertainment news title in English. Make it SENSATIONAL, PROVOCATIVE, and CLICK-WORTHY (45-50 characters max). Use shocking words, drama, scandal, secrets. Start with focus keyword '{focus_keyword}'. Return ONLY the rewritten title:\n\n{translated_title}",
                },
                "Japanese": {
                    "prompt": f"この韓国エンタメニュースのタイトルを日本語で書き直してください。センセーショナルで挑発的、クリックしたくなるタイトルにしてください（45〜50文字以内）。衝撃的な言葉、ドラマ、スキャンダル、秘密などを使用してください。フォーカスキーワード「{focus_keyword}」で始めてください。書き直したタイトルのみを返してください:\n\n{translated_title}",
                },
                "Thai": {
                    "prompt": f"เขียนหัวข้อข่าวบันเทิงเกาหลีนี้ใหม่เป็นภาษาไทย ทำให้น่าตื่นเต้น ยั่วยุ และอยากคลิก (45-50 ตัวอักษรสูงสุด) ใช้คำที่ช็อก ดราม่า เปิดโปง ความลับ เริ่มต้นด้วยคำหลัก '{focus_keyword}' ส่งคืนเฉพาะหัวข้อที่เขียนใหม่:\n\n{translated_title}",
                },
                "Indonesian": {
                    "prompt": f"Tulis ulang judul berita hiburan Korea ini dalam bahasa Indonesia. Buat SENSASIONAL, PROVOKATIF, dan MENARIK untuk diklik (45-50 karakter maks). Gunakan kata-kata yang mengejutkan, drama, skandal, rahasia. Mulai dengan kata kunci '{focus_keyword}'. Kembalikan HANYA judul yang ditulis ulang:\n\n{translated_title}",
                },
                "Portuguese": {
                    "prompt": f"Reescreva este título de notícias de entretenimento coreano em português. Torne-o SENSACIONAL, PROVOCATIVO e ATRAENTE para cliques (45-50 caracteres no máximo). Use palavras chocantes, drama, escândalo, segredos. Comece com a palavra-chave '{focus_keyword}'. Retorne APENAS o título reescrito:\n\n{translated_title}",
                }
            }

            # 영어 파워워드 리스트 (Yoast SEO 인식용)
            english_power_words = {
                "positive": ["Amazing", "Incredible", "Stunning", "Exclusive", "Ultimate", "Gorgeous", "Perfect", "Legendary", "Epic", "Sexy"],
                "negative": ["Shocking", "Scandalous", "Controversial", "Explosive", "Devastating", "Dramatic", "Breaking", "Urgent", "Critical", "Exposed"]
            }

            # 현재 언어 설정 가져오기
            current_language = country_config['language']
            lang_config = language_configs.get(current_language, language_configs["English"])

            # AI로 자극적인 제목 재생성
            try:
                message = self.claude_api.client.messages.create(
                    model=self.claude_api.model,
                    max_tokens=100,
                    temperature=0.9,  # 더 창의적이고 자극적으로
                    messages=[
                        {"role": "user", "content": lang_config["prompt"]}
                    ]
                )

                if message.content and len(message.content) > 0:
                    ai_title = message.content[0].text.strip()
                    ai_title = ai_title.strip('"\'')
                    logger.info(f"[{country_code}] AI 생성 제목: {ai_title}")
                else:
                    logger.warning(f"[{country_code}] 제목 생성 실패, 원본 사용")
                    ai_title = translated_title
            except Exception as e:
                logger.warning(f"[{country_code}] 제목 생성 오류: {e}, 원본 사용")
                ai_title = translated_title

            # 제목의 감정 분석 (간단한 키워드 기반)
            title_lower = translated_title.lower()
            is_positive_story = any(word in title_lower for word in ["love", "wedding", "happy", "success", "win", "celebrate", "beautiful", "gorgeous"])
            is_negative_story = any(word in title_lower for word in ["scandal", "controversy", "divorce", "death", "accident", "tragedy", "cheat", "lie", "betray", "expose", "reveal"])

            # 적절한 영어 파워워드 선택
            if is_negative_story or "messy" in title_lower or "confess" in title_lower:
                power_word = random.choice(english_power_words["negative"])
            elif is_positive_story:
                power_word = random.choice(english_power_words["positive"])
            else:
                # 중립적인 경우 부정 단어 우선 (더 자극적)
                power_word = random.choice(english_power_words["negative"])

            # SEO 제목 생성: [AI 재생성 제목] [영어 파워워드] (Yoast SEO 인식)
            seo_title = f"{ai_title} {power_word}"

            # 제목 길이 제한 (60자 이내 권장, SEO 최적화)
            if len(seo_title) > 60:
                # 제목이 너무 길면 AI 제목 축약
                max_title_length = 60 - len(power_word) - 1  # 공백 포함
                truncated_title = ai_title[:max_title_length].rsplit(' ', 1)[0]
                seo_title = f"{truncated_title} {power_word}"

            logger.info(f"[{country_code}] SEO 제목 생성: {seo_title}")
            logger.info(f"[{country_code}] 사용된 영어 파워워드: {power_word}")

        # URL 슬러그 생성 (포커스 키워드 포함)
        # 영어 단어만 사용, 소문자, 하이픈으로 연결
        if country_code == "kr":
            # 한국: AI 생성 제목을 그대로 한글 슬러그로 사용 (WordPress가 자동 인코딩)
            # 특수문자만 하이픈으로 변환, 한글은 그대로 유지
            slug = seo_title
            # 특수문자를 하이픈으로 변환
            slug = re.sub(r'[^\w가-힣0-9]+', '-', slug)
            # 중복 하이픈 제거
            slug = re.sub(r'-+', '-', slug)
            # 양 끝 하이픈 제거
            slug = slug.strip('-')
            # 소문자 변환 (영문이 있을 경우)
            slug = slug.lower()
            logger.info(f"[{country_code}] URL 슬러그 (한글): {slug}")
        else:
            # 다른 국가: 영어 단어 기반
            slug_words = focus_keyword.lower().split()
            # 제목에서 추가 단어 가져오기 (최대 5단어)
            title_words = [w.strip('.,!?\"\'()[]:-–—').lower() for w in translated_title.split() if len(w.strip('.,!?\"\'()[]:-–—')) > 2][:3]
            slug_words.extend([w for w in title_words if w not in slug_words])
            slug = '-'.join(slug_words[:5])  # 최대 5단어
            slug = re.sub(r'[^a-z0-9-]', '', slug)  # 영문, 숫자, 하이픈만
            logger.info(f"[{country_code}] URL 슬러그: {slug}")

        # 메타 설명 생성 (포커스 키워드 포함, 첫 문장 활용)
        text_only = re.sub(r'<[^>]+>', ' ', rewritten_content)
        sentences = [s.strip() for s in text_only.split('.') if len(s.strip()) > 20]
        meta_description = ""
        if sentences:
            # 첫 문장에 포커스 키워드가 있으면 그대로, 없으면 앞에 추가
            first_sentence = sentences[0][:150]
            if focus_keyword.lower() in first_sentence.lower():
                meta_description = first_sentence + "."
            else:
                meta_description = f"{focus_keyword.title()}: {first_sentence}."
        else:
            meta_description = f"{focus_keyword.title()}: {translated_title[:100]}"

        # 메타 설명 길이 제한 (160자)
        if len(meta_description) > 160:
            meta_description = meta_description[:157] + "..."

        logger.info(f"[{country_code}] 메타 설명: {meta_description}")

        # 게시물 데이터 준비
        # is_test=True이면 무조건 draft, 아니면 config 설정 따름
        post_status = "draft" if is_test else config.DEFAULT_POST_STATUS

        post_data = {
            "title": seo_title,  # SEO 최적화 제목
            "content": content,
            "slug": slug,  # URL 슬러그 (포커스 키워드 포함)
            "excerpt": meta_description,  # 메타 설명
            "status": post_status,  # 게시 상태 (draft 또는 publish)
            "categories": [country_config['category_id']],
            "tags": tag_ids,  # 태그 ID 배열 추가
            "meta": {
                "source_url": article_url,
                "source_name": article.get('publisher', {}).get('name', ''),
                "country_code": country_code,
                "original_title": original_title,
                "focus_keyword": focus_keyword  # SEO 포커스 키워드 저장
            }
        }

        logger.info(f"[{country_code}] 게시 상태: {post_status}")

        # 게시물 생성
        try:
            wp_client = self.wp_clients.get(country_code)
            if not wp_client:
                logger.error(f"[{country_code}] WordPress 클라이언트 없음")
                return False

            post_result = wp_client.create_post(post_data)

            if post_result:
                post_id = post_result.get('id')

                # 성공적으로 게시되면 URL 목록에 추가
                self.processed_urls[country_code].append(article_url)
                self.save_processed_urls(country_code)

                # Featured Image 설정 (이미 업로드된 미디어 ID 재사용)
                if uploaded_image_url and 'media_id_temp' in locals():
                    try:
                        wp_client.set_featured_image(post_id, media_id_temp)
                        logger.info(f"Featured Image 설정 완료 (미디어 ID: {media_id_temp}, ALT: {focus_keyword})")
                    except Exception as e:
                        logger.warning(f"Featured Image 설정 실패 (계속 진행): {e}")

                # 통계 업데이트
                self.stats["successful_posts"] += 1
                self.stats["last_post_time"] = datetime.now()

                logger.info(f"[{country_code}] 기사 게시 성공: {article.get('title')} (ID: {post_id})")
                return True

        except Exception as e:
            self.stats["failed_posts"] += 1
            logger.error(f"[{country_code}] 기사 게시 실패: {article.get('title')} - {e}")
            return False

        self.stats["failed_posts"] += 1
        return False

    def run_posting_job(self):
        """포스팅 작업 실행"""
        logger.info("\n" + "🚀 다국어 뉴스 포스팅 작업 시작" + "\n")

        # 활성화된 국가 필터링
        active_countries = [code for code, cfg in config.COUNTRIES.items() if cfg['enabled']]

        if not active_countries:
            logger.warning("활성화된 국가가 없습니다.")
            return

        # 순차적으로 국가 선택 (kr -> us -> kr -> us ...)
        country_code = active_countries[self.current_country_index % len(active_countries)]
        country_config = config.COUNTRIES[country_code]

        # 다음 게시를 위해 인덱스 증가
        self.current_country_index += 1

        logger.info(f"선택된 국가 (순차): {country_config['name']} ({country_code})")

        # 국가별 뉴스 소스 선택
        news_list = []

        if country_code == "kr":
            # 한국: RSS (Nate + Naver + Daum) 사용
            logger.info(f"[{country_code}] 뉴스 소스: RSS 크롤링 (Nate + Naver + Daum)")
            try:
                news_list = self.rss_api.get_trending_news(
                    limit=config.POSTS_PER_FETCH,
                    sources=['nate', 'naver', 'daum']  # 3개 소스 모두 사용
                )
            except Exception as e:
                logger.error(f"[{country_code}] RSS 뉴스 가져오기 실패: {e}")
                return

        else:
            # 해외: Bonai API (해외 엔터테인먼트 뉴스) 사용
            logger.info(f"[{country_code}] 뉴스 소스: Bonai API (해외 엔터테인먼트 뉴스)")
            try:
                news_list = self.news_api.get_trending_news(
                    topic="entertainment",  # 연예/엔터테인먼트
                    language="en",  # 영어 기반 (해외 뉴스)
                    limit=config.POSTS_PER_FETCH
                )

                # Bonai API에서 뉴스가 없으면 한국 RSS로 폴백 (번역하여 사용)
                if not news_list:
                    logger.warning(f"[{country_code}] Bonai API에서 뉴스 없음, 한국 RSS로 폴백")
                    news_list = self.rss_api.get_trending_news(
                        limit=config.POSTS_PER_FETCH,
                        sources=['nate']  # Nate만 사용 (폴백용)
                    )
            except Exception as e:
                logger.warning(f"[{country_code}] Bonai API 실패: {e}, 한국 RSS로 폴백")
                try:
                    news_list = self.rss_api.get_trending_news(
                        limit=config.POSTS_PER_FETCH,
                        sources=['nate']  # Nate만 사용 (폴백용)
                    )
                except Exception as rss_error:
                    logger.error(f"[{country_code}] RSS 폴백도 실패: {rss_error}")
                    return

        if not news_list:
            logger.warning("뉴스를 가져오지 못했습니다.")
            return

        # 게시되지 않은 기사 찾기
        new_articles = []

        for article in news_list:
            article_url = article.get('url')

            # 현재 국가에서만 사용되지 않은 URL 확인 (모든 국가가 같은 기사 공유)
            if article_url in self.processed_urls[country_code]:
                continue

            # 필터링 없이 모든 뉴스 추가
            new_articles.append(article)

        if not new_articles:
            logger.info(f"[{country_code}] 게시할 새로운 기사가 없습니다.")
            return

        # 랜덤으로 하나 선택하여 게시
        article_to_publish = random.choice(new_articles)
        logger.info(f"[{country_code}] 게시 시도: {article_to_publish.get('title')}")

        success = self.publish_article(article_to_publish, country_code)

        # 통계 출력
        self.print_statistics()

    def print_statistics(self):
        """현재 통계 정보 출력"""
        runtime = datetime.now() - self.stats["start_time"]
        hours, remainder = divmod(runtime.total_seconds(), 3600)
        minutes, seconds = divmod(remainder, 60)

        success_rate = 0
        if self.stats["total_attempts"] > 0:
            success_rate = (self.stats["successful_posts"] / self.stats["total_attempts"]) * 100

        logger.info("=" * 60)
        logger.info("📊 다국어 뉴스 자동화 통계")
        logger.info("=" * 60)
        logger.info(f"⏱️  실행 시간: {int(hours)}시간 {int(minutes)}분 {int(seconds)}초")
        logger.info(f"📝 게시 시도: {self.stats['total_attempts']}회")
        logger.info(f"✅ 성공: {self.stats['successful_posts']}회")
        logger.info(f"❌ 실패: {self.stats['failed_posts']}회")
        logger.info(f"📈 성공률: {success_rate:.1f}%")
        logger.info(f"💰 예상 Claude API 비용: ${self.stats['total_cost']:.4f}")

        # 다음 게시 예정 시간 계산 (세밀한 카운트다운 표시)
        if self.stats["last_post_time"]:
            time_since_last = datetime.now() - self.stats["last_post_time"]
            time_until_next = config.POSTING_INTERVAL - time_since_last.total_seconds()

            if time_until_next > 0:
                # 분과 초로 변환
                minutes_remaining = int(time_until_next / 60)
                seconds_remaining = int(time_until_next % 60)

                # 1분 이상이면 분단위 표시, 1분 미만이면 초단위 표시
                if minutes_remaining >= 1:
                    # 1분 이상: "13분후" (공백 없음)
                    logger.info(f"⏰ 다음 게시 예정: {minutes_remaining}분후")
                elif time_until_next >= 30:
                    # 30초~1분: "0.5분 후" (공백 있음)
                    logger.info(f"⏰ 다음 게시 예정: 0.5분 후")
                else:
                    # 30초 미만: "N초 후" (공백 있음)
                    logger.info(f"⏰ 다음 게시 예정: {seconds_remaining}초 후")
            else:
                logger.info(f"⏰ 다음 게시 예정: 곧 시작")
        else:
            # 첫 실행인 경우
            minutes_until_next = int(config.POSTING_INTERVAL / 60)
            logger.info(f"⏰ 다음 게시 예정: {minutes_until_next}분후")

        logger.info("=" * 60)

    def schedule_jobs(self):
        """자동 포스팅 작업 스케줄링"""
        logger.info("다국어 뉴스 자동화 시작")

        # 초기 실행
        self.run_posting_job()

        # 정기적으로 실행
        schedule.every(config.POSTING_INTERVAL).seconds.do(self.run_posting_job)

        # 카운트다운 표시용 카운터
        countdown_counter = 0

        while True:
            try:
                schedule.run_pending()

                # 10초마다 카운트다운 업데이트 (너무 자주 출력하지 않도록)
                countdown_counter += 1
                if countdown_counter >= 10:
                    countdown_counter = 0
                    # 카운트다운만 표시 (통계는 생략)
                    if self.stats["last_post_time"]:
                        time_since_last = datetime.now() - self.stats["last_post_time"]
                        time_until_next = config.POSTING_INTERVAL - time_since_last.total_seconds()

                        if time_until_next > 0:
                            minutes_remaining = int(time_until_next / 60)
                            seconds_remaining = int(time_until_next % 60)

                            if minutes_remaining >= 1:
                                logger.info(f"⏰ 다음 게시 예정: {minutes_remaining}분후")
                            elif time_until_next >= 30:
                                logger.info(f"⏰ 다음 게시 예정: 0.5분 후")
                            else:
                                logger.info(f"⏰ 다음 게시 예정: {seconds_remaining}초 후")

                time.sleep(1)
            except KeyboardInterrupt:
                logger.info("사용자에 의한 중단")
                break
            except Exception as e:
                logger.error(f"예상치 못한 오류 발생: {e}")
                time.sleep(60)


def main():
    """메인 함수"""
    print("다국어 뉴스 자동화 스크립트 실행")

    try:
        automation = MultilangNewsAutomation()
        automation.schedule_jobs()
    except Exception as e:
        logger.critical(f"자동화 실행 중 심각한 오류 발생: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
